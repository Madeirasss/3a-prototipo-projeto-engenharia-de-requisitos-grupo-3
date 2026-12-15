"""Router de administração: utilizadores/perfis, configurações e trilha de auditoria.

Rastreabilidade: RF-31, RF-32, RF-33, RNF-08, RNF-09, RNF-16, RD-09, UC-11.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.domain.auth import extrair_ip_pedido, hash_password, registar_auditoria
from app.domain.config_service import atualizar_configuracao, garantir_configuracoes_padrao
from app.domain.rbac import ContextoAutenticado, exigir_perfis
from app.models.enums import PerfilNome
from app.models.sistema import Auditoria, ConfiguracaoSistema
from app.models.utilizador import Sessao, Utilizador
from app.schemas.auth import (
    AuditoriaOut,
    ConfiguracaoOut,
    ConfiguracaoUpdate,
    UtilizadorCreate,
    UtilizadorOut,
    UtilizadorUpdate,
)

router = APIRouter(prefix="/api/admin", tags=["Administração e Auditoria (UC-11 / RF-31..33)"])


@router.get("/utilizadores", response_model=list[UtilizadorOut])
def listar_utilizadores(
    ctx: ContextoAutenticado = Depends(exigir_perfis(PerfilNome.ADMINISTRADOR)),
    db: Session = Depends(get_db),
) -> list[UtilizadorOut]:
    """Lista utilizadores internos (exclusivo do administrador — RF-32)."""
    _ = ctx
    utilizadores = db.execute(select(Utilizador).order_by(Utilizador.criado_em)).scalars().all()
    return [UtilizadorOut.model_validate(u) for u in utilizadores]


@router.post(
    "/utilizadores",
    response_model=UtilizadorOut,
    status_code=status.HTTP_201_CREATED,
)
def criar_utilizador(
    payload: UtilizadorCreate,
    request: Request,
    ctx: ContextoAutenticado = Depends(exigir_perfis(PerfilNome.ADMINISTRADOR)),
    db: Session = Depends(get_db),
) -> UtilizadorOut:
    """Cria novo utilizador interno com password cifrada em Argon2 (RF-32, RNF-06)."""
    email_norm = payload.email.strip().lower()
    existente = db.execute(
        select(Utilizador).where(Utilizador.email == email_norm)
    ).scalar_one_or_none()
    if existente is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "motivo": "Já existe um utilizador registado com este endereço de e-mail.",
                "acao_sugerida": "Utilize outro endereço de e-mail ou edite o utilizador existente.",
            },
        )

    novo = Utilizador(
        email=email_norm,
        nome=payload.nome.strip(),
        password_hash=hash_password(payload.password),
        perfil=payload.perfil,
        ativo=True,
    )
    db.add(novo)
    db.flush()

    registar_auditoria(
        db,
        acao="criar_utilizador",
        resultado="sucesso",
        utilizador=ctx.utilizador,
        recurso=f"/api/admin/utilizadores/{novo.id}",
        detalhes={"utilizador_criado_id": str(novo.id), "perfil": novo.perfil.value},
        ip_origem=extrair_ip_pedido(request),
    )
    db.commit()
    return UtilizadorOut.model_validate(novo)


@router.patch("/utilizadores/{utilizador_id}", response_model=UtilizadorOut)
def atualizar_utilizador(
    utilizador_id: uuid.UUID,
    payload: UtilizadorUpdate,
    request: Request,
    ctx: ContextoAutenticado = Depends(exigir_perfis(PerfilNome.ADMINISTRADOR)),
    db: Session = Depends(get_db),
) -> UtilizadorOut:
    """Altera perfil, desativa ou pseudonimiza utilizador sem quebrar cadeia (RF-32, RNF-09)."""
    alvo = db.get(Utilizador, utilizador_id)
    if alvo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "motivo": "Utilizador não encontrado.",
                "acao_sugerida": "Verifique o identificador do utilizador.",
            },
        )

    # RF-32: impedir desativação ou perda de perfil da última conta ativa de administrador
    perde_admin = (
        alvo.perfil == PerfilNome.ADMINISTRADOR
        and alvo.ativo
        and (
            payload.ativo is False
            or payload.pseudonimizar
            or (payload.perfil is not None and payload.perfil != PerfilNome.ADMINISTRADOR)
        )
    )
    if perde_admin:
        admins_ativos = db.execute(
            select(func.count(Utilizador.id)).where(
                Utilizador.perfil == PerfilNome.ADMINISTRADOR,
                Utilizador.ativo.is_(True),
            )
        ).scalar_one()
        if admins_ativos <= 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "motivo": "Não é permitido desativar ou alterar o perfil da última conta de administrador ativa (RF-32).",
                    "acao_sugerida": "Crie ou promova outro administrador antes de desativar esta conta.",
                },
            )

    alteracoes: dict[str, object] = {}
    if payload.nome is not None and not payload.pseudonimizar:
        alvo.nome = payload.nome.strip()
        alteracoes["nome"] = "atualizado"

    if payload.perfil is not None and payload.perfil != alvo.perfil:
        alteracoes["perfil_anterior"] = alvo.perfil.value
        alteracoes["perfil_novo"] = payload.perfil.value
        alvo.perfil = payload.perfil

    if payload.ativo is not None:
        alvo.ativo = payload.ativo
        alteracoes["ativo"] = payload.ativo

    # RNF-09 / RL-05: pseudonimização RGPD preservando o ID interno nas operações da cadeia
    if payload.pseudonimizar:
        codigo = str(alvo.id).split("-")[0].upper()
        alvo.nome = f"Utilizador-Pseudonimizado-{codigo}"
        alvo.email = f"pseudonimizado-{codigo.lower()}@pseudonimizado.gic.pt"
        alvo.ativo = False
        alvo.pseudonimizado = True
        alteracoes["pseudonimizado"] = True

    if not alvo.ativo:
        # Encerra imediatamente sessões ativas do utilizador desativado
        sessoes = db.execute(
            select(Sessao).where(Sessao.utilizador_id == alvo.id, Sessao.ativa.is_(True))
        ).scalars().all()
        for sessao in sessoes:
            sessao.ativa = False

    registar_auditoria(
        db,
        acao="alterar_utilizador_perfil",
        resultado="sucesso",
        utilizador=ctx.utilizador,
        recurso=f"/api/admin/utilizadores/{alvo.id}",
        detalhes={"utilizador_alvo_id": str(alvo.id), **alteracoes},
        ip_origem=extrair_ip_pedido(request),
    )
    db.commit()
    return UtilizadorOut.model_validate(alvo)


@router.get("/configuracoes", response_model=list[ConfiguracaoOut])
def listar_configuracoes(
    ctx: ContextoAutenticado = Depends(exigir_perfis(PerfilNome.ADMINISTRADOR)),
    db: Session = Depends(get_db),
) -> list[ConfiguracaoOut]:
    """Lista parâmetros configuráveis do sistema (RNF-16, RD-09)."""
    _ = ctx
    garantir_configuracoes_padrao(db)
    db.commit()
    regs = db.execute(select(ConfiguracaoSistema).order_by(ConfiguracaoSistema.chave)).scalars().all()
    return [ConfiguracaoOut.model_validate(r) for r in regs]


@router.put("/configuracoes/{chave}", response_model=ConfiguracaoOut)
def editar_configuracao(
    chave: str,
    payload: ConfiguracaoUpdate,
    request: Request,
    ctx: ContextoAutenticado = Depends(exigir_perfis(PerfilNome.ADMINISTRADOR)),
    db: Session = Depends(get_db),
) -> ConfiguracaoOut:
    """Atualiza limiar de IA, intervalo máximo ou formatos aceites sem alterar código (RNF-16)."""
    garantir_configuracoes_padrao(db)
    try:
        reg = atualizar_configuracao(
            db,
            chave=chave,
            valor=payload.valor,
            atualizado_por_id=ctx.utilizador.id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "motivo": str(exc),
                "acao_sugerida": "Corrija o valor indicado e volte a guardar.",
            },
        ) from exc

    registar_auditoria(
        db,
        acao="alterar_configuracao",
        resultado="sucesso",
        utilizador=ctx.utilizador,
        recurso=f"/api/admin/configuracoes/{chave}",
        detalhes={"chave": chave, "valor": reg.valor},
        ip_origem=extrair_ip_pedido(request),
    )
    db.commit()
    return ConfiguracaoOut.model_validate(reg)


@router.get("/auditoria", response_model=list[AuditoriaOut])
def consultar_auditoria(
    acao: str | None = Query(default=None),
    resultado: str | None = Query(default=None),
    limite: int = Query(default=100, ge=1, le=500),
    ctx: ContextoAutenticado = Depends(exigir_perfis(PerfilNome.ADMINISTRADOR)),
    db: Session = Depends(get_db),
) -> list[AuditoriaOut]:
    """Consulta a trilha de auditoria (autenticações, recusas 403, bloqueios — RF-33, RNF-08)."""
    _ = ctx
    stmt = select(Auditoria).order_by(Auditoria.data_hora.desc(), Auditoria.id.desc())
    if acao:
        stmt = stmt.where(Auditoria.acao == acao)
    if resultado:
        stmt = stmt.where(Auditoria.resultado == resultado)
    registos = db.execute(stmt.limit(limite)).scalars().all()
    return [AuditoriaOut.model_validate(r) for r in registos]
