"""Router de autenticação (login, logout, sessão atual).

Rastreabilidade: RF-31, RF-33, RNF-06, RNF-07, UC-14.
"""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.domain.auth import autenticar_utilizador, extrair_ip_pedido, registar_auditoria
from app.domain.rbac import ContextoAutenticado, obter_contexto_autenticado
from app.schemas.auth import LoginRequest, LoginResponse, UtilizadorOut

router = APIRouter(prefix="/api/auth", tags=["Autenticação (UC-14 / RF-31)"])


@router.post("/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> LoginResponse:
    """Autentica utilizador interno com Argon2, bloqueia após 5 falhas e abre sessão (UC-14)."""
    token, utilizador, sessao = autenticar_utilizador(
        db=db,
        email=payload.email,
        password=payload.password,
        request=request,
    )
    settings = get_settings()
    return LoginResponse(
        access_token=token,
        sessao_id=sessao.id,
        expira_inatividade_minutos=settings.session_idle_timeout_minutes,
        utilizador=UtilizadorOut.model_validate(utilizador),
    )


@router.post("/logout")
def logout(
    request: Request,
    ctx: ContextoAutenticado = Depends(obter_contexto_autenticado),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Termina a sessão ativa do utilizador (UC-14 A1)."""
    ctx.sessao.ativa = False
    registar_auditoria(
        db,
        acao="logout",
        resultado="sucesso",
        utilizador=ctx.utilizador,
        recurso="/api/auth/logout",
        detalhes={"sessao_id": str(ctx.sessao.id)},
        ip_origem=extrair_ip_pedido(request),
    )
    db.commit()
    return {"mensagem": "Sessão terminada com sucesso."}


@router.get("/me", response_model=UtilizadorOut)
def obter_utilizador_atual(
    ctx: ContextoAutenticado = Depends(obter_contexto_autenticado),
) -> UtilizadorOut:
    """Devolve o perfil e dados mínimos do utilizador autenticado (RF-31)."""
    return UtilizadorOut.model_validate(ctx.utilizador)
