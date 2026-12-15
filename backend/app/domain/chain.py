"""Gestão e verificação da cadeia de operações encadeada por hash e assinada (Ed25519).

Rastreabilidade: RF-01, RF-14, RF-16, RNF-10, RD-02, RD-08, RN-4.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.crypto import (
    assinar_hash_ed25519,
    calcular_sha256_bytes,
    serializar_canonico,
    verificar_assinatura_ed25519,
)
from app.models.enums import TipoOperacao
from app.models.conteudo import Conteudo
from app.models.operacao import Operacao


@dataclass(frozen=True)
class ResultadoIntegridadeCadeia:
    """Resultado da verificação criptográfica da cadeia de operações (RNF-10)."""

    integra: bool
    total_registos: int
    erros: list[str]


def _payload_hash_operacao(
    conteudo_id: uuid.UUID,
    ordem: int,
    tipo: TipoOperacao,
    autor_id: uuid.UUID | None,
    autor_sistema: str | None,
    data_hora: datetime,
    detalhes: dict[str, Any],
    hash_antes: str | None,
    hash_depois: str | None,
    hash_anterior: str | None,
) -> dict[str, Any]:
    """Constrói representação canónica dos campos imutáveis de uma operação."""
    ts_utc = data_hora.astimezone(UTC).replace(microsecond=0).isoformat()
    return {
        "conteudo_id": str(conteudo_id),
        "ordem": ordem,
        "tipo": tipo.value,
        "autor_id": str(autor_id) if autor_id else None,
        "autor_sistema": autor_sistema,
        "data_hora": ts_utc,
        "detalhes": detalhes,
        "hash_antes": hash_antes,
        "hash_depois": hash_depois,
        "hash_anterior": hash_anterior,
    }


def acrescentar_operacao(
    db: Session,
    *,
    conteudo_id: uuid.UUID,
    tipo: TipoOperacao,
    autor_id: uuid.UUID | None = None,
    autor_sistema: str | None = None,
    detalhes: dict[str, Any] | None = None,
    hash_antes: str | None = None,
    hash_depois: str | None = None,
    data_hora: datetime | None = None,
) -> Operacao:
    """Acrescenta um novo registo imutável e assinado Ed25519 à cadeia do conteúdo (RD-02, RF-16)."""
    # Serializa todas as operações do mesmo conteúdo. Sem este bloqueio, duas
    # transações podem ler o mesmo "último" registo e criar ordens duplicadas.
    db.execute(
        select(Conteudo.id)
        .where(Conteudo.id == conteudo_id)
        .with_for_update()
    )

    ultima = db.execute(
        select(Operacao)
        .where(Operacao.conteudo_id == conteudo_id)
        .order_by(Operacao.ordem.desc())
        .limit(1)
    ).scalar_one_or_none()

    ordem = (ultima.ordem + 1) if ultima else 1
    registo_anterior_id = ultima.id if ultima else None
    hash_anterior = ultima.hash_registo if ultima else None
    agora = (data_hora or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0)
    detalhes_norm = detalhes or {}

    payload = _payload_hash_operacao(
        conteudo_id=conteudo_id,
        ordem=ordem,
        tipo=tipo,
        autor_id=autor_id,
        autor_sistema=autor_sistema,
        data_hora=agora,
        detalhes=detalhes_norm,
        hash_antes=hash_antes,
        hash_depois=hash_depois,
        hash_anterior=hash_anterior,
    )
    hash_registo = calcular_sha256_bytes(serializar_canonico(payload))
    assinatura = assinar_hash_ed25519(hash_registo)

    op = Operacao(
        conteudo_id=conteudo_id,
        ordem=ordem,
        tipo=tipo,
        autor_id=autor_id,
        autor_sistema=autor_sistema,
        data_hora=agora,
        detalhes=detalhes_norm,
        hash_antes=hash_antes,
        hash_depois=hash_depois,
        registo_anterior_id=registo_anterior_id,
        hash_anterior=hash_anterior,
        hash_registo=hash_registo,
        assinatura=assinatura,
    )
    db.add(op)
    db.flush()
    return op


def verificar_integridade_cadeia(operacoes: list[Operacao]) -> ResultadoIntegridadeCadeia:
    """Verifica 100% da integridade da cadeia: sequência, hashes e assinaturas Ed25519 (RNF-10)."""
    erros: list[str] = []
    ordenadas = sorted(operacoes, key=lambda item: item.ordem)

    if not ordenadas:
        return ResultadoIntegridadeCadeia(
            integra=False,
            total_registos=0,
            erros=["A cadeia de registos está vazia: falta o registo inicial de submissão."],
        )

    hash_esperado_anterior: str | None = None
    id_esperado_anterior: uuid.UUID | None = None

    for indice, op in enumerate(ordenadas, start=1):
        if op.ordem != indice:
            erros.append(
                f"Quebra de sequência na cadeia: esperado registo #{indice}, encontrado #{op.ordem} "
                "(possível remoção de registo)."
            )

        if op.hash_anterior != hash_esperado_anterior:
            erros.append(
                f"Ligação de hash quebrada no registo #{op.ordem} ({op.tipo.value}): "
                "o hash anterior não coincide com o registo precedente."
            )

        if op.registo_anterior_id != id_esperado_anterior:
            erros.append(
                f"Referência ao registo anterior inconsistente no registo #{op.ordem} "
                "(possível remoção ou substituição de registo)."
            )

        payload = _payload_hash_operacao(
            conteudo_id=op.conteudo_id,
            ordem=op.ordem,
            tipo=op.tipo,
            autor_id=op.autor_id,
            autor_sistema=op.autor_sistema,
            data_hora=op.data_hora,
            detalhes=op.detalhes or {},
            hash_antes=op.hash_antes,
            hash_depois=op.hash_depois,
            hash_anterior=op.hash_anterior,
        )
        hash_recalculado = calcular_sha256_bytes(serializar_canonico(payload))
        if hash_recalculado != op.hash_registo:
            erros.append(
                f"Adulteração detetada no registo #{op.ordem} ({op.tipo.value}): "
                "o hash recalculado diverge do hash guardado."
            )

        if not verificar_assinatura_ed25519(op.hash_registo, op.assinatura):
            erros.append(
                f"Assinatura digital Ed25519 inválida no registo #{op.ordem} ({op.tipo.value})."
            )

        hash_esperado_anterior = op.hash_registo
        id_esperado_anterior = op.id

    return ResultadoIntegridadeCadeia(
        integra=len(erros) == 0,
        total_registos=len(ordenadas),
        erros=erros,
    )
