"""Router de gestão de fontes confidenciais por pseudónimo estável (RF-09, RD-03).

Rastreabilidade: RF-09, RNF-05, RD-03, RL-03, UC-01 A2.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.domain.rbac import ContextoAutenticado, exigir_perfis
from app.models.enums import PerfilNome
from app.schemas.conteudo import FonteCreate, FonteOut
from app.services.fontes_service import criar_fonte_confidencial, listar_fontes

router = APIRouter(prefix="/api/fontes", tags=["Fontes Confidenciais (RF-09)"])


@router.get("", response_model=list[FonteOut])
def get_fontes(
    ctx: ContextoAutenticado = Depends(
        exigir_perfis(
            PerfilNome.FORNECEDOR,
            PerfilNome.VERIFICADOR,
            PerfilNome.EDITOR_RESPONSAVEL,
        )
    ),
    db: Session = Depends(get_db),
) -> list[FonteOut]:
    """Lista pseudónimos de fontes existentes (nunca contém identidade real — RF-09, RNF-05)."""
    _ = ctx
    return [FonteOut.model_validate(f) for f in listar_fontes(db)]


@router.post("", response_model=FonteOut, status_code=status.HTTP_201_CREATED)
def post_fonte(
    payload: FonteCreate,
    ctx: ContextoAutenticado = Depends(exigir_perfis(PerfilNome.FORNECEDOR)),
    db: Session = Depends(get_db),
) -> FonteOut:
    """Cria nova fonte confidencial gerando pseudónimo único «Fonte-XXXX» (RF-09)."""
    _ = ctx
    fonte = criar_fonte_confidencial(db, nivel_risco=payload.nivel_risco)
    db.commit()
    return FonteOut.model_validate(fonte)
