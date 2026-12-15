"""Router de notificações internas (peças afetadas por bloqueio e devoluções).

Rastreabilidade: RF-26 (bónus), RF-22 (bónus), RF-31.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.domain.rbac import ContextoAutenticado, obter_contexto_autenticado
from app.models.sistema import Notificacao
from app.schemas.auth import NotificacaoOut

router = APIRouter(prefix="/api/notificacoes", tags=["Notificações internas (RF-26)"])


@router.get("", response_model=list[NotificacaoOut])
def listar_notificacoes(
    ctx: ContextoAutenticado = Depends(obter_contexto_autenticado),
    db: Session = Depends(get_db),
) -> list[NotificacaoOut]:
    """Lista as notificações internas dirigidas ao utilizador autenticado."""
    regs = db.execute(
        select(Notificacao)
        .where(Notificacao.destinatario_id == ctx.utilizador.id)
        .order_by(Notificacao.criado_em.desc())
        .limit(50)
    ).scalars().all()
    return [NotificacaoOut.model_validate(r) for r in regs]


@router.patch("/{notificacao_id}/lida", response_model=NotificacaoOut)
def marcar_notificacao_lida(
    notificacao_id: uuid.UUID,
    ctx: ContextoAutenticado = Depends(obter_contexto_autenticado),
    db: Session = Depends(get_db),
) -> NotificacaoOut:
    """Marca uma notificação do próprio utilizador como lida."""
    notificacao = db.get(Notificacao, notificacao_id)
    if notificacao is None or notificacao.destinatario_id != ctx.utilizador.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "motivo": "Notificação não encontrada.",
                "acao_sugerida": "Atualize a lista de notificações.",
            },
        )
    notificacao.lida = True
    db.commit()
    return NotificacaoOut.model_validate(notificacao)
