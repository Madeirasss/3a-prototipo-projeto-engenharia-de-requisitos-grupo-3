"""Serviço de arquivamento, reabertura de conteúdos bloqueados e reutilização em arquivo.

Rastreabilidade:
- RF-15 (relatório) / RF-34 (docs): pesquisa e reutilização de conteúdos publicados/arquivados.
- RF-17 / RF-27: registo corretivo e reabertura (Bloqueado -> Em verificação).
- Secção 10.2 (diagrama de estados): transições ARQUIVAR e REABRIR.
"""

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.auth import extrair_ip_pedido, registar_auditoria
from app.domain.chain import acrescentar_operacao
from app.domain.state_machine import (
    ContextoTransicao,
    EventoTransicao,
    transicionar_estado,
)
from app.models.conteudo import Conteudo
from app.models.enums import EstadoConteudo, EstadoPeca, PerfilNome, TipoOperacao
from app.models.operacao import Operacao
from app.models.peca import Peca, PecaConteudo
from app.models.utilizador import Utilizador
from app.schemas.conteudo import (
    ConteudoResumoOut,
    ReabrirConteudoRequest,
    ReutilizarArquivoRequest,
)
from app.schemas.peca import PecaOut
from app.services.pecas_service import _obter_antecessores_recursivo
from app.services.serializacao import serializar_conteudo_resumo, serializar_peca


def arquivar_conteudo(
    db: Session,
    *,
    conteudo: Conteudo,
    ator: Utilizador,
    request: Request | None = None,
) -> ConteudoResumoOut:
    """Transita um conteúdo Publicado ou Rejeitado para Arquivado (Secção 10.2)."""
    peca_concluida = False
    if conteudo.estado == EstadoConteudo.PUBLICADO:
        tem_peca_pub = db.execute(
            select(1)
            .select_from(PecaConteudo)
            .join(Peca, Peca.id == PecaConteudo.peca_id)
            .where(
                PecaConteudo.conteudo_id == conteudo.id,
                Peca.estado == EstadoPeca.PUBLICADA,
            )
            .limit(1)
        ).first()
        peca_concluida = tem_peca_pub is not None

    transicionar_estado(
        conteudo,
        EventoTransicao.ARQUIVAR,
        ContextoTransicao(perfil_ator=ator.perfil, peca_concluida=peca_concluida),
    )
    acrescentar_operacao(
        db,
        conteudo_id=conteudo.id,
        tipo=TipoOperacao.ARQUIVAMENTO,
        autor_id=ator.id,
        detalhes={"acao": "arquivamento", "perfil_ator": ator.perfil.value},
        hash_antes=conteudo.hash_sha256,
        hash_depois=conteudo.hash_sha256,
    )
    registar_auditoria(
        db,
        acao="arquivar_conteudo",
        resultado="sucesso",
        utilizador=ator,
        recurso=f"/api/conteudos/{conteudo.id}/arquivar",
        detalhes={"conteudo_id": str(conteudo.id)},
        ip_origem=extrair_ip_pedido(request),
    )
    db.commit()
    db.refresh(conteudo)
    return serializar_conteudo_resumo(db, conteudo, ator)


def reabrir_conteudo_bloqueado(
    db: Session,
    *,
    conteudo: Conteudo,
    ator: Utilizador,
    payload: ReabrirConteudoRequest,
    request: Request | None = None,
) -> ConteudoResumoOut:
    """Reabre conteúdo Bloqueado após registo corretivo confirmado (Bloqueado -> Em verificação)."""
    justificacao = payload.justificacao_correcao.strip()
    transicionar_estado(
        conteudo,
        EventoTransicao.REABRIR,
        ContextoTransicao(perfil_ator=ator.perfil, registo_corrigido=bool(justificacao)),
    )
    conteudo.bloqueado_por_propagacao = False
    conteudo.motivo_bloqueio = None

    acrescentar_operacao(
        db,
        conteudo_id=conteudo.id,
        tipo=TipoOperacao.REABERTURA,
        autor_id=ator.id,
        detalhes={"justificacao_correcao": justificacao},
        hash_antes=conteudo.hash_sha256,
        hash_depois=conteudo.hash_sha256,
    )
    registar_auditoria(
        db,
        acao="reabrir_conteudo_bloqueado",
        resultado="sucesso",
        utilizador=ator,
        recurso=f"/api/conteudos/{conteudo.id}/reabrir",
        detalhes={"conteudo_id": str(conteudo.id), "justificacao": justificacao},
        ip_origem=extrair_ip_pedido(request),
    )
    db.commit()
    db.refresh(conteudo)
    return serializar_conteudo_resumo(db, conteudo, ator)


def reutilizar_conteudo_arquivo(
    db: Session,
    *,
    conteudo: Conteudo,
    ator: Utilizador,
    payload: ReutilizarArquivoRequest,
    request: Request | None = None,
) -> PecaOut:
    """Reutiliza conteúdo publicado/arquivado (não bloqueado) numa nova peça preservando origens."""
    if ator.perfil not in (PerfilNome.ARQUIVO, PerfilNome.EDITOR_RESPONSAVEL):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "motivo": "Apenas o perfil de Arquivo ou Editor Responsável pode reutilizar conteúdos do arquivo.",
                "acao_sugerida": "Solicite a reutilização ao responsável pelo arquivo.",
            },
        )

    if conteudo.estado == EstadoConteudo.BLOQUEADO or conteudo.bloqueado_por_propagacao:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "motivo": "Não é permitido reutilizar um conteúdo bloqueado ou afetado por bloqueio propagado.",
                "acao_sugerida": "Selecione outro conteúdo do arquivo sem bloqueios.",
            },
        )

    if conteudo.estado not in (EstadoConteudo.PUBLICADO, EstadoConteudo.ARQUIVADO):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "motivo": f"Apenas conteúdos publicados ou arquivados podem ser reutilizados a partir do arquivo (estado atual: «{conteudo.estado.value}»).",
                "acao_sugerida": "Aguarde a publicação do conteúdo antes de o reutilizar em arquivo.",
            },
        )

    # Garante que um conteúdo arquivado foi previamente publicado (não rejeitado)
    if conteudo.estado == EstadoConteudo.ARQUIVADO:
        foi_publicado = db.execute(
            select(Operacao.id)
            .where(
                Operacao.conteudo_id == conteudo.id,
                Operacao.tipo == TipoOperacao.AUTORIZACAO_PUBLICACAO,
            )
            .limit(1)
        ).first()
        if foi_publicado is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "motivo": "Este conteúdo foi arquivado após rejeição e não pode ser reutilizado para publicação.",
                    "acao_sugerida": "Selecione apenas conteúdos aprovados e publicados anteriormente.",
                },
            )

    titulo_peca = (
        payload.titulo_derivado.strip()
        if payload.titulo_derivado and payload.titulo_derivado.strip()
        else f"Reutilização de arquivo: {conteudo.titulo}"
    )
    nova_peca = Peca(
        titulo=titulo_peca,
        descricao=payload.motivo_reutilizacao.strip(),
        estado=EstadoPeca.RASCUNHO,
        responsavel_id=ator.id,
    )
    db.add(nova_peca)
    db.flush()

    db.add(PecaConteudo(peca_id=nova_peca.id, conteudo_id=conteudo.id, direto=True))
    for origem_id in _obter_antecessores_recursivo(db, conteudo.id):
        if db.get(PecaConteudo, (nova_peca.id, origem_id)) is None:
            db.add(PecaConteudo(peca_id=nova_peca.id, conteudo_id=origem_id, direto=False))

    registar_auditoria(
        db,
        acao="reutilizacao_arquivo",
        resultado="sucesso",
        utilizador=ator,
        recurso=f"/api/conteudos/{conteudo.id}/reutilizar",
        detalhes={"conteudo_id": str(conteudo.id), "nova_peca_id": str(nova_peca.id)},
        ip_origem=extrair_ip_pedido(request),
    )
    db.commit()
    db.refresh(nova_peca)
    return serializar_peca(nova_peca)
