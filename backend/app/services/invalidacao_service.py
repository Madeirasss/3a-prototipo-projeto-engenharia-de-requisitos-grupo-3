"""Serviço de invalidação, bloqueio, propagação (UC-08) e identificação recursiva de peças afetadas (UC-09).

Rastreabilidade: RF-24, RF-25, RF-26, RNF-01 (< 60 s), RI-05, RD-05, SD-03.
Usa consulta SQL PostgreSQL ``WITH RECURSIVE`` com proteção contra ciclos via array de caminho.
"""

import logging
import time
import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, Request, status
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.domain.auth import extrair_ip_pedido, registar_auditoria
from app.domain.chain import acrescentar_operacao
from app.domain.state_machine import (
    ContextoTransicao,
    EventoTransicao,
    transicionar_estado,
)
from app.models.conteudo import Conteudo
from app.models.enums import EstadoConteudo, EstadoPeca, TipoOperacao
from app.models.peca import Peca, PecaConteudo
from app.models.sistema import Notificacao
from app.models.utilizador import Utilizador
from app.schemas.conteudo import (
    DerivacaoResumoOut,
    InvalidacaoRequest,
    InvalidacaoResponse,
    PecaAfetadaOut,
    PecasAfetadasResponse,
)
from app.services.serializacao import serializar_conteudo_resumo

logger = logging.getLogger("gic.services.invalidacao")


def identificar_derivados_e_pecas_afetadas(
    db: Session,
    *,
    conteudo_id: uuid.UUID,
) -> PecasAfetadasResponse:
    """Executa UC-09 / RF-25 via PostgreSQL ``WITH RECURSIVE`` tratando ciclos sem repetições."""
    inicio = time.perf_counter()

    origem = db.get(Conteudo, conteudo_id)
    if origem is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "motivo": "Conteúdo não encontrado para pesquisa de peças afetadas.",
                "acao_sugerida": "Verifique o identificador do conteúdo.",
            },
        )

    # Consulta recursiva PostgreSQL (RD-05, RF-25, RNF-01) com prevenção de ciclos via ARRAY caminho
    sql_derivados = text(
        """
        WITH RECURSIVE arvore_derivados (conteudo_id, nivel, caminho) AS (
            SELECT
                d.derivado_id AS conteudo_id,
                1 AS nivel,
                ARRAY[CAST(:raiz_id AS uuid), d.derivado_id] AS caminho
            FROM derivacoes d
            WHERE d.origem_id = CAST(:raiz_id AS uuid)
              AND d.derivado_id <> CAST(:raiz_id AS uuid)

            UNION ALL

            SELECT
                d.derivado_id AS conteudo_id,
                a.nivel + 1 AS nivel,
                a.caminho || d.derivado_id AS caminho
            FROM derivacoes d
            JOIN arvore_derivados a ON d.origem_id = a.conteudo_id
            WHERE NOT (d.derivado_id = ANY(a.caminho))
        )
        SELECT conteudo_id, MIN(nivel) AS nivel_minimo
        FROM arvore_derivados
        GROUP BY conteudo_id
        ORDER BY nivel_minimo ASC, conteudo_id ASC
        """
    )

    rows_derivados = db.execute(sql_derivados, {"raiz_id": str(conteudo_id)}).all()
    nivel_por_id: dict[uuid.UUID, int] = {
        uuid.UUID(str(row[0])): int(row[1]) for row in rows_derivados
    }

    derivados_ids = list(nivel_por_id.keys())
    derivados_objs: list[Conteudo] = []
    if derivados_ids:
        derivados_objs = list(
            db.execute(select(Conteudo).where(Conteudo.id.in_(derivados_ids))).scalars().all()
        )
    derivados_por_id = {c.id: c for c in derivados_objs}

    derivados_out = [
        DerivacaoResumoOut(
            conteudo_id=cid,
            titulo=derivados_por_id[cid].titulo,
            estado=derivados_por_id[cid].estado,
            suspeito=derivados_por_id[cid].suspeito,
            nivel=nivel_por_id[cid],
        )
        for cid in derivados_ids
        if cid in derivados_por_id
    ]

    # Conjunto completo de conteúdos afetados (o próprio + todos os derivados sem repetição)
    todos_afetados_ids = [conteudo_id, *derivados_ids]

    associacoes = db.execute(
        select(PecaConteudo, Peca, Utilizador)
        .join(Peca, Peca.id == PecaConteudo.peca_id)
        .join(Utilizador, Utilizador.id == Peca.responsavel_id)
        .where(PecaConteudo.conteudo_id.in_(todos_afetados_ids))
        .order_by(Peca.criado_em.desc())
    ).all()

    pecas_mapa: dict[uuid.UUID, PecaAfetadaOut] = {}
    for assoc, peca, responsavel in associacoes:
        if peca.id not in pecas_mapa:
            pecas_mapa[peca.id] = PecaAfetadaOut(
                peca_id=peca.id,
                titulo=peca.titulo,
                estado=peca.estado,
                responsavel_id=responsavel.id,
                responsavel_nome=responsavel.nome,
                responsavel_email=responsavel.email,
                publicado_em=peca.publicado_em,
                conteudos_afetados_ids=[assoc.conteudo_id],
            )
        elif assoc.conteudo_id not in pecas_mapa[peca.id].conteudos_afetados_ids:
            pecas_mapa[peca.id].conteudos_afetados_ids.append(assoc.conteudo_id)

    pecas_lista = sorted(
        pecas_mapa.values(),
        key=lambda p: (p.estado != EstadoPeca.PUBLICADA, p.titulo.lower()),
    )
    total_publicadas = sum(1 for p in pecas_lista if p.estado == EstadoPeca.PUBLICADA)
    duracao_ms = max(1, int((time.perf_counter() - inicio) * 1000))

    logger.info(
        "RF-25 peças afetadas para conteudo=%s: derivados=%d, pecas=%d (publicadas=%d), duracao=%dms",
        conteudo_id,
        len(derivados_out),
        len(pecas_lista),
        total_publicadas,
        duracao_ms,
    )

    return PecasAfetadasResponse(
        conteudo_origem_id=origem.id,
        conteudo_origem_titulo=origem.titulo,
        estado_origem=origem.estado,
        total_derivados=len(derivados_out),
        derivados=derivados_out,
        total_pecas_afetadas=len(pecas_lista),
        total_pecas_publicadas_afetadas=total_publicadas,
        pecas_afetadas=pecas_lista,
        duracao_ms=duracao_ms,
    )


def invalidar_e_propagar(
    db: Session,
    *,
    conteudo: Conteudo,
    ator: Utilizador,
    payload: InvalidacaoRequest,
    request: Request | None = None,
) -> InvalidacaoResponse:
    """Executa UC-08 + UC-09 (RF-24, RF-25, RF-26, RI-05, SD-03)."""
    # Transita Qualquer estado exceto Bloqueado -> Bloqueado (guardas validam motivo + confirmação + perfil)
    transicionar_estado(
        conteudo,
        EventoTransicao.INVALIDAR,
        ContextoTransicao(
            perfil_ator=ator.perfil,
            motivo=payload.motivo,
            confirmacao_explicita=payload.confirmacao,
        ),
    )

    agora = datetime.now(UTC)
    conteudo.motivo_bloqueio = payload.motivo.strip()
    conteudo.bloqueado_por_id = ator.id
    conteudo.bloqueado_em = agora

    acrescentar_operacao(
        db,
        conteudo_id=conteudo.id,
        tipo=TipoOperacao.INVALIDACAO,
        autor_id=ator.id,
        detalhes={"motivo": conteudo.motivo_bloqueio, "confirmacao_explicita": True},
        hash_antes=conteudo.hash_sha256,
        hash_depois=conteudo.hash_sha256,
    )

    registar_auditoria(
        db,
        acao="bloqueio_conteudo",
        resultado="sucesso",
        utilizador=ator,
        recurso=f"/api/conteudos/{conteudo.id}/invalidar",
        detalhes={"conteudo_id": str(conteudo.id), "motivo": conteudo.motivo_bloqueio},
        ip_origem=extrair_ip_pedido(request),
    )
    db.flush()

    # SD-03 passo 5-7: percorre derivações recursivamente e marca derivados como Suspeitos
    impacto_inicial = identificar_derivados_e_pecas_afetadas(db, conteudo_id=conteudo.id)
    for item in impacto_inicial.derivados:
        derivado = db.get(Conteudo, item.conteudo_id)
        if derivado is not None and derivado.estado != EstadoConteudo.BLOQUEADO:
            derivado.suspeito = True
            derivado.bloqueado_por_propagacao = True
            acrescentar_operacao(
                db,
                conteudo_id=derivado.id,
                tipo=TipoOperacao.PROPAGACAO_SUSPEITO,
                autor_sistema="sistema_gic",
                detalhes={
                    "origem_invalidada_id": str(conteudo.id),
                    "motivo_origem": conteudo.motivo_bloqueio,
                    "nivel_derivacao": item.nivel,
                },
                hash_antes=derivado.hash_sha256,
                hash_depois=derivado.hash_sha256,
            )

    # RF-26 (bónus): notificar os editores responsáveis das peças afetadas
    notificacoes_criadas = 0
    for peca_af in impacto_inicial.pecas_afetadas:
        db.add(
            Notificacao(
                destinatario_id=peca_af.responsavel_id,
                tipo="peca_afetada_bloqueio",
                titulo=f"Peça afetada por bloqueio: {peca_af.titulo}",
                mensagem=(
                    f"O conteúdo «{conteudo.titulo}» foi invalidado ({conteudo.motivo_bloqueio}). "
                    f"A peça «{peca_af.titulo}» (estado: {peca_af.estado.value}) utiliza este conteúdo "
                    "ou derivados dele e requer revisão imediata."
                ),
                conteudo_id=conteudo.id,
                peca_id=peca_af.peca_id,
            )
        )
        notificacoes_criadas += 1

    db.commit()

    impacto_final = identificar_derivados_e_pecas_afetadas(db, conteudo_id=conteudo.id)
    return InvalidacaoResponse(
        mensagem=(
            f"Conteúdo «{conteudo.titulo}» bloqueado com sucesso. "
            f"{impacto_final.total_derivados} derivado(s) marcado(s) como Suspeito(s) e "
            f"{impacto_final.total_pecas_afetadas} peça(s) afetada(s) identificada(s) "
            f"em {impacto_final.duracao_ms} ms."
        ),
        conteudo=serializar_conteudo_resumo(db, conteudo, ator),
        impacto=impacto_final,
        notificacoes_criadas=notificacoes_criadas,
    )
