"""Serviço de verificação de origem/percurso, incoerências e parecer humano (UC-05, UC-06).

Rastreabilidade: RF-18, RF-19, RF-20, RF-21, RF-22, RNF-02, RNF-10, RNF-13, RI-01, RI-02.
"""

import time
import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.domain.chain import acrescentar_operacao
from app.domain.incoerencias import executar_detecao_incoerencias
from app.domain.state_machine import (
    ContextoTransicao,
    EventoTransicao,
    transicionar_estado,
)
from app.models.conteudo import Conteudo
from app.models.enums import (
    EstadoConteudo,
    GravidadeIncoerencia,
    PerfilNome,
    TipoOperacao,
)
from app.models.incoerencia import Incoerencia
from app.models.sistema import Notificacao
from app.models.utilizador import Utilizador
from app.schemas.conteudo import (
    IntegridadeCadeiaOut,
    ParecerRequest,
    ReenvioFornecedorRequest,
    VistaVerificacaoOut,
)
from app.services.serializacao import serializar_conteudo_detalhe


def abrir_ou_consultar_vista_verificacao(
    db: Session,
    *,
    conteudo: Conteudo,
    verificador: Utilizador,
    registar_abertura: bool,
) -> VistaVerificacaoOut:
    """Devolve vista única consolidada (RF-18, RI-01), executando UC-06/RNF-10 (< 5 s)."""
    inicio = time.perf_counter()

    # Se está em Pendente de verificação e foi aberto, transita para Em verificação (UC-05)
    if registar_abertura and conteudo.estado == EstadoConteudo.PENDENTE_VERIFICACAO:
        transicionar_estado(
            conteudo,
            EventoTransicao.ABRIR_PARA_VERIFICAR,
            ContextoTransicao(perfil_ator=verificador.perfil),
        )
        acrescentar_operacao(
            db,
            conteudo_id=conteudo.id,
            tipo=TipoOperacao.ABERTURA_VERIFICACAO,
            autor_id=verificador.id,
            detalhes={"acao": "abertura_vista_verificacao"},
            hash_antes=conteudo.hash_sha256,
            hash_depois=conteudo.hash_sha256,
        )
        db.flush()

    # RNF-10 + RF-19: executa verificação de integridade Ed25519 e incoerências sempre que abre
    integridade, incoerencias = executar_detecao_incoerencias(db, conteudo)
    db.commit()

    nao_resolvidas = [inc for inc in incoerencias if not inc.resolvida]
    motivos_bloqueio: list[str] = []
    if not integridade.integra:
        motivos_bloqueio.append(
            "A cadeia de hashes assinada apresenta quebra de integridade (RNF-10)."
        )
    if nao_resolvidas:
        motivos_bloqueio.append(
            f"Existem {len(nao_resolvidas)} incoerência(s) ou lacuna(s) ainda sem explicação (RF-20)."
        )
    if conteudo.estado not in (
        EstadoConteudo.PENDENTE_VERIFICACAO,
        EstadoConteudo.EM_VERIFICACAO,
    ):
        motivos_bloqueio.append(
            f"O conteúdo encontra-se no estado «{conteudo.estado.value}» e não está em verificação."
        )

    detalhe = serializar_conteudo_detalhe(db, conteudo, verificador)
    duracao_ms = max(1, int((time.perf_counter() - inicio) * 1000))

    return VistaVerificacaoOut(
        conteudo=detalhe,
        integridade_cadeia=IntegridadeCadeiaOut(
            integra=integridade.integra,
            total_registos=integridade.total_registos,
            erros=integridade.erros,
        ),
        exige_justificacao=conteudo.suspeito or conteudo.bloqueado_por_propagacao,
        pode_aprovar=len(motivos_bloqueio) == 0,
        motivos_bloqueio_aprovacao=motivos_bloqueio,
        tempo_carregamento_ms=duracao_ms,
    )


def explicar_incoerencia(
    db: Session,
    *,
    conteudo: Conteudo,
    incoerencia_id: uuid.UUID,
    verificador: Utilizador,
    explicacao: str,
) -> Incoerencia:
    """Regista explicação humana para uma incoerência não crítica (RF-20)."""
    inc = db.get(Incoerencia, incoerencia_id)
    if inc is None or inc.conteudo_id != conteudo.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "motivo": "Incoerência não encontrada neste conteúdo.",
                "acao_sugerida": "Atualize a vista de verificação.",
            },
        )

    if inc.gravidade == GravidadeIncoerencia.CRITICA:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "motivo": (
                    "Esta incoerência tem gravidade crítica (quebra de cadeia ou operação não autorizada) "
                    "e não pode ser descartada para aprovação."
                ),
                "acao_sugerida": "Rejeite ou invalide o conteúdo em vez de o aprovar.",
            },
        )

    inc.resolvida = True
    inc.explicacao_resolucao = explicacao.strip()
    inc.resolvida_por_id = verificador.id
    db.commit()
    return inc


def registar_parecer(
    db: Session,
    *,
    conteudo: Conteudo,
    verificador: Utilizador,
    payload: ParecerRequest,
) -> VistaVerificacaoOut:
    """Regista parecer do verificador (aprovar, rejeitar com motivo ou devolver — RF-18, RF-20)."""
    # Se ainda estiver Pendente de verificação, regista primeiro a abertura (UC-05)
    if conteudo.estado == EstadoConteudo.PENDENTE_VERIFICACAO:
        transicionar_estado(
            conteudo,
            EventoTransicao.ABRIR_PARA_VERIFICAR,
            ContextoTransicao(perfil_ator=verificador.perfil),
        )
        acrescentar_operacao(
            db,
            conteudo_id=conteudo.id,
            tipo=TipoOperacao.ABERTURA_VERIFICACAO,
            autor_id=verificador.id,
            detalhes={"acao": "abertura_automatica_antes_parecer"},
            hash_antes=conteudo.hash_sha256,
            hash_depois=conteudo.hash_sha256,
        )
        db.flush()

    integridade, incoerencias = executar_detecao_incoerencias(db, conteudo)
    tem_lacunas = (not integridade.integra) or any(not i.resolvida for i in incoerencias)
    exige_just = conteudo.suspeito or conteudo.bloqueado_por_propagacao

    if payload.decisao == "aprovar":
        transicionar_estado(
            conteudo,
            EventoTransicao.APROVAR,
            ContextoTransicao(
                perfil_ator=verificador.perfil,
                tem_lacunas_por_explicar=tem_lacunas,
                conteudo_suspeito=exige_just,
                justificacao=payload.justificacao,
            ),
        )
        # A aprovação humana fundamentada resolve a revisão de suspeita,
        # incluindo suspeitas de IA e propagação por origem bloqueada.
        conteudo.suspeito = False
        conteudo.bloqueado_por_propagacao = False

        acrescentar_operacao(
            db,
            conteudo_id=conteudo.id,
            tipo=TipoOperacao.PARECER_APROVADO,
            autor_id=verificador.id,
            detalhes={
                "decisao": "aprovar",
                "justificacao": (payload.justificacao or "").strip() or None,
                "era_suspeito": exige_just,
            },
            hash_antes=conteudo.hash_sha256,
            hash_depois=conteudo.hash_sha256,
        )

    elif payload.decisao == "rejeitar":
        transicionar_estado(
            conteudo,
            EventoTransicao.REJEITAR,
            ContextoTransicao(
                perfil_ator=verificador.perfil,
                motivo=payload.motivo,
            ),
        )
        acrescentar_operacao(
            db,
            conteudo_id=conteudo.id,
            tipo=TipoOperacao.PARECER_REJEITADO,
            autor_id=verificador.id,
            detalhes={
                "decisao": "rejeitar",
                "motivo": (payload.motivo or "").strip(),
            },
            hash_antes=conteudo.hash_sha256,
            hash_depois=conteudo.hash_sha256,
        )

    elif payload.decisao == "devolver":
        transicionar_estado(
            conteudo,
            EventoTransicao.PEDIR_INFORMACAO,
            ContextoTransicao(
                perfil_ator=verificador.perfil,
                motivo=payload.motivo,
            ),
        )
        acrescentar_operacao(
            db,
            conteudo_id=conteudo.id,
            tipo=TipoOperacao.PARECER_DEVOLVIDO,
            autor_id=verificador.id,
            detalhes={
                "decisao": "devolver",
                "pedido_informacao": (payload.motivo or "").strip(),
            },
            hash_antes=conteudo.hash_sha256,
            hash_depois=conteudo.hash_sha256,
        )
        db.add(
            Notificacao(
                destinatario_id=conteudo.submetido_por_id,
                tipo="conteudo_devolvido",
                titulo=f"Pedido de informação: {conteudo.titulo}",
                mensagem=(
                    f"O conteúdo «{conteudo.titulo}» foi devolvido pela equipa de verificação. "
                    f"Pedido: {(payload.motivo or '').strip()}"
                ),
                conteudo_id=conteudo.id,
            )
        )

    db.commit()
    return abrir_ou_consultar_vista_verificacao(
        db, conteudo=conteudo, verificador=verificador, registar_abertura=False
    )


def reenviar_conteudo_devolvido(
    db: Session,
    *,
    conteudo: Conteudo,
    fornecedor: Utilizador,
    payload: ReenvioFornecedorRequest,
) -> Conteudo:
    """Permite ao fornecedor responder ao pedido de informação e reenviar (RF-21, UC-05 A2)."""
    if fornecedor.perfil != PerfilNome.FORNECEDOR or conteudo.submetido_por_id != fornecedor.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "motivo": "Apenas o fornecedor que submeteu o conteúdo pode reenviar informação adicional.",
                "acao_sugerida": "Inicie sessão com a conta do fornecedor original.",
            },
        )

    if payload.origem_declarada is not None:
        conteudo.origem_declarada = payload.origem_declarada
    if payload.local_geral is not None and payload.local_geral.strip():
        conteudo.local_geral = payload.local_geral.strip()

    transicionar_estado(
        conteudo,
        EventoTransicao.REENVIAR,
        ContextoTransicao(informacao_fornecida=bool(payload.informacao_adicional.strip())),
    )
    acrescentar_operacao(
        db,
        conteudo_id=conteudo.id,
        tipo=TipoOperacao.REENVIO_FORNECEDOR,
        autor_id=fornecedor.id,
        detalhes={"informacao_adicional": payload.informacao_adicional.strip()},
        hash_antes=conteudo.hash_sha256,
        hash_depois=conteudo.hash_sha256,
    )
    db.commit()
    return conteudo
