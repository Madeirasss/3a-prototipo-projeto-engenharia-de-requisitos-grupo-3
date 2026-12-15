"""Router de gestão de Peças e autorização de publicação (RF-23, UC-07).

Rastreabilidade: RF-23, RF-29, RF-31, RNF-08, UC-07.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import exists, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.domain.rbac import (
    ContextoAutenticado,
    exigir_perfis,
    obter_contexto_autenticado,
    recusar_acesso_com_auditoria,
)
from app.models.enums import EstadoPeca, PerfilNome
from app.models.peca import Peca, PecaConteudo, PecaParticipante
from app.models.utilizador import Utilizador
from app.schemas.auth import UtilizadorOut
from app.schemas.peca import (
    PecaAssociarConteudoRequest,
    PecaCreate,
    PecaOut,
    PublicacaoResponse,
)
from app.services.pecas_service import associar_conteudo_peca, criar_peca, publicar_peca
from app.services.serializacao import serializar_peca

router = APIRouter(prefix="/api/pecas", tags=["Peças e Publicação (UC-07 / RF-23)"])


def _obter_peca_ou_404(db: Session, peca_id: uuid.UUID) -> Peca:
    peca = db.get(Peca, peca_id)
    if peca is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "motivo": "Peça não encontrada.",
                "acao_sugerida": "Verifique o identificador da peça.",
            },
        )
    return peca


@router.get("/fornecedores-disponiveis", response_model=list[UtilizadorOut])
def listar_fornecedores_para_peca(
    ctx: ContextoAutenticado = Depends(exigir_perfis(PerfilNome.EDITOR_RESPONSAVEL)),
    db: Session = Depends(get_db),
) -> list[UtilizadorOut]:
    """Lista fornecedores ativos para seleção de participantes numa peça (RF-23, RF-31)."""
    _ = ctx
    users = db.execute(
        select(Utilizador)
        .where(Utilizador.perfil == PerfilNome.FORNECEDOR, Utilizador.ativo.is_(True))
        .order_by(Utilizador.nome)
    ).scalars().all()
    return [UtilizadorOut.model_validate(u) for u in users]


@router.get("", response_model=list[PecaOut])
def listar_pecas(
    request: Request,
    ctx: ContextoAutenticado = Depends(obter_contexto_autenticado),
    db: Session = Depends(get_db),
) -> list[PecaOut]:
    """Lista peças aplicando menor privilégio por perfil no servidor (RF-23, RF-31)."""
    perfil = ctx.utilizador.perfil
    if perfil == PerfilNome.ADMINISTRADOR:
        recusar_acesso_com_auditoria(
            db=db,
            utilizador=ctx.utilizador,
            request=request,
            motivo="O perfil administrador não acede a conteúdos nem peças editoriais (RF-31).",
        )

    stmt = select(Peca).order_by(Peca.criado_em.desc())
    if perfil == PerfilNome.FORNECEDOR:
        participa = exists(
            select(1).where(
                PecaParticipante.peca_id == Peca.id,
                PecaParticipante.utilizador_id == ctx.utilizador.id,
            )
        )
        stmt = stmt.where(participa)
    elif perfil == PerfilNome.ARQUIVO:
        stmt = stmt.where(
            or_(Peca.estado == EstadoPeca.PUBLICADA, Peca.responsavel_id == ctx.utilizador.id)
        )
    elif perfil not in (PerfilNome.EDITOR_RESPONSAVEL, PerfilNome.VERIFICADOR):
        recusar_acesso_com_auditoria(
            db=db,
            utilizador=ctx.utilizador,
            request=request,
            motivo=f"O perfil «{perfil.value}» não tem permissão para listar peças.",
        )

    pecas = db.execute(stmt).scalars().all()
    return [serializar_peca(p) for p in pecas]


@router.post("", response_model=PecaOut, status_code=status.HTTP_201_CREATED)
def post_criar_peca(
    payload: PecaCreate,
    ctx: ContextoAutenticado = Depends(exigir_perfis(PerfilNome.EDITOR_RESPONSAVEL)),
    db: Session = Depends(get_db),
) -> PecaOut:
    """Cria nova peça editorial mínima (RF-23)."""
    return criar_peca(db, responsavel=ctx.utilizador, payload=payload)


@router.get("/{peca_id}", response_model=PecaOut)
def get_detalhe_peca(
    peca_id: uuid.UUID,
    request: Request,
    ctx: ContextoAutenticado = Depends(obter_contexto_autenticado),
    db: Session = Depends(get_db),
) -> PecaOut:
    """Consulta detalhe de uma peça validando permissão no servidor."""
    peca = _obter_peca_ou_404(db, peca_id)
    perfil = ctx.utilizador.perfil
    if perfil in (PerfilNome.EDITOR_RESPONSAVEL, PerfilNome.VERIFICADOR):
        return serializar_peca(peca)
    if perfil == PerfilNome.FORNECEDOR:
        if any(p.utilizador_id == ctx.utilizador.id for p in peca.participantes):
            return serializar_peca(peca)
    if perfil == PerfilNome.ARQUIVO and (
        peca.estado == EstadoPeca.PUBLICADA or peca.responsavel_id == ctx.utilizador.id
    ):
        return serializar_peca(peca)

    recusar_acesso_com_auditoria(
        db=db,
        utilizador=ctx.utilizador,
        request=request,
        motivo="Não tem autorização para consultar esta peça.",
    )
    raise AssertionError("unreachable")


@router.post("/{peca_id}/conteudos", response_model=PecaOut)
def post_associar_conteudo(
    peca_id: uuid.UUID,
    payload: PecaAssociarConteudoRequest,
    ctx: ContextoAutenticado = Depends(exigir_perfis(PerfilNome.EDITOR_RESPONSAVEL)),
    db: Session = Depends(get_db),
) -> PecaOut:
    """Associa conteúdo (e liga origens dos derivados) a uma peça (RF-23)."""
    _ = ctx
    peca = _obter_peca_ou_404(db, peca_id)
    return associar_conteudo_peca(db, peca=peca, conteudo_id=payload.conteudo_id)


@router.delete("/{peca_id}/conteudos/{conteudo_id}", response_model=PecaOut)
def delete_desassociar_conteudo(
    peca_id: uuid.UUID,
    conteudo_id: uuid.UUID,
    ctx: ContextoAutenticado = Depends(exigir_perfis(PerfilNome.EDITOR_RESPONSAVEL)),
    db: Session = Depends(get_db),
) -> PecaOut:
    """Remove associação de um conteúdo de uma peça em rascunho."""
    _ = ctx
    peca = _obter_peca_ou_404(db, peca_id)
    assoc = db.get(PecaConteudo, (peca.id, conteudo_id))
    if assoc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "motivo": "Este conteúdo não está associado à peça indicada.",
                "acao_sugerida": "Atualize a página da peça.",
            },
        )
    db.delete(assoc)
    db.commit()
    db.refresh(peca)
    return serializar_peca(peca)


@router.post("/{peca_id}/publicar", response_model=PublicacaoResponse)
def post_publicar_peca(
    peca_id: uuid.UUID,
    ctx: ContextoAutenticado = Depends(exigir_perfis(PerfilNome.EDITOR_RESPONSAVEL)),
    db: Session = Depends(get_db),
) -> PublicacaoResponse:
    """Autoriza publicação só se todos os conteúdos estiverem Aprovados e não Bloqueados (RF-23)."""
    peca = _obter_peca_ou_404(db, peca_id)
    return publicar_peca(db, peca=peca, editor_responsavel=ctx.utilizador)
