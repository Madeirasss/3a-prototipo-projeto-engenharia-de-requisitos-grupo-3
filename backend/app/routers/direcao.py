"""Router exclusivo da Direção para indicadores agregados (RF-17 / RF-35)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.domain.rbac import ContextoAutenticado, exigir_perfis
from app.models.enums import PerfilNome
from app.schemas.direcao import IndicadoresDirecaoOut
from app.services.direcao_service import obter_indicadores_direcao

router = APIRouter(prefix="/api/direcao", tags=["Direção e Indicadores (RF-35)"])


@router.get("/indicadores", response_model=IndicadoresDirecaoOut)
def get_indicadores_direcao(
    periodo_dias: int = Query(default=30, ge=1, le=365),
    ctx: ContextoAutenticado = Depends(exigir_perfis(PerfilNome.DIRECAO)),
    db: Session = Depends(get_db),
) -> IndicadoresDirecaoOut:
    """Devolve estatísticas agregadas sem expor dados individuais."""
    _ = ctx
    return obter_indicadores_direcao(db, periodo_dias=periodo_dias)
