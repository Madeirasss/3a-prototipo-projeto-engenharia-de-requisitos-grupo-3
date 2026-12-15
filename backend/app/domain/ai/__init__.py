"""Subsistema isolado de análise por IA local (RI-07, RF-10, RP-05, RP-06)."""

from app.domain.ai.base import DetetorIA, ErroDetetorIA, ResultadoDetecao
from app.domain.ai.factory import definir_detetor_ia_override, obter_detetor_ia
from app.domain.ai.fake import DetetorFake
from app.domain.ai.huggingface import DetetorHuggingFace

__all__ = [
    "DetetorFake",
    "DetetorHuggingFace",
    "DetetorIA",
    "ErroDetetorIA",
    "ResultadoDetecao",
    "definir_detetor_ia_override",
    "obter_detetor_ia",
]
