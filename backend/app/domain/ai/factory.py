"""Fábrica e injeção da instância ativa de ``DetetorIA`` (RI-07).

Permite alternar entre ``DetetorHuggingFace`` (produção/demo) e ``DetetorFake`` (testes)
sem modificar nenhuma regra de negócio.
"""

from app.config import get_settings
from app.domain.ai.base import DetetorIA
from app.domain.ai.fake import DetetorFake
from app.domain.ai.huggingface import DetetorHuggingFace

_detetor_override: DetetorIA | None = None
_detetor_singleton: DetetorIA | None = None


def definir_detetor_ia_override(detetor: DetetorIA | None) -> None:
    """Injeta um detetor específico (ex.: em testes para simular falha/limiares)."""
    global _detetor_override
    _detetor_override = detetor


def obter_detetor_ia() -> DetetorIA:
    """Obtém a implementação configurada de ``DetetorIA`` (RI-07)."""
    global _detetor_singleton
    if _detetor_override is not None:
        return _detetor_override

    settings = get_settings()
    if settings.ai_detector_mode.lower() == "fake":
        return DetetorFake()

    if _detetor_singleton is None or not isinstance(_detetor_singleton, DetetorHuggingFace):
        _detetor_singleton = DetetorHuggingFace(
            model_name=settings.ai_model_name,
            timeout_seconds=settings.ai_timeout_seconds,
            max_video_frames=settings.ai_video_max_frames,
        )
    return _detetor_singleton
