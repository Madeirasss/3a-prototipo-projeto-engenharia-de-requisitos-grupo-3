"""Exportação consolidada de todos os modelos ORM para descoberta do Alembic e SQLAlchemy."""

from app.models.analise_ia import AnaliseIA
from app.models.conteudo import Conteudo, Derivacao
from app.models.enums import (
    ClassificacaoIA,
    EstadoConteudo,
    EstadoPeca,
    GravidadeIncoerencia,
    NivelRiscoFonte,
    OrigemDeclarada,
    PerfilNome,
    TipoIncoerencia,
    TipoMedia,
    TipoOperacao,
)
from app.models.fonte import Fonte
from app.models.incoerencia import Incoerencia
from app.models.operacao import Operacao
from app.models.peca import Peca, PecaConteudo, PecaParticipante, ResumoPublico
from app.models.sistema import Auditoria, ConfiguracaoSistema, Notificacao
from app.models.utilizador import Sessao, Utilizador

__all__ = [
    "AnaliseIA",
    "Auditoria",
    "ClassificacaoIA",
    "ConfiguracaoSistema",
    "Conteudo",
    "Derivacao",
    "EstadoConteudo",
    "EstadoPeca",
    "Fonte",
    "GravidadeIncoerencia",
    "Incoerencia",
    "NivelRiscoFonte",
    "Notificacao",
    "Operacao",
    "OrigemDeclarada",
    "Peca",
    "PecaConteudo",
    "PecaParticipante",
    "PerfilNome",
    "ResumoPublico",
    "Sessao",
    "TipoIncoerencia",
    "TipoMedia",
    "TipoOperacao",
    "Utilizador",
]
