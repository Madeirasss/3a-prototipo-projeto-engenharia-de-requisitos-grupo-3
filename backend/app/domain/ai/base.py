"""Interface interna isolada para modelos locais de deteção de IA (RI-07).

Rastreabilidade: RF-10, RF-12, RF-13, RI-07, RD-04, RP-05, RP-06.
Permite substituir o modelo de IA concreto sem alterar o restante sistema.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.models.enums import ClassificacaoIA, TipoMedia


class ErroDetetorIA(RuntimeError):
    """Exceção lançada quando o modelo de IA está indisponível, falha ou excede o timeout."""


@dataclass(frozen=True)
class ResultadoDetecao:
    """Resultado normalizado devolvido por qualquer implementação de ``DetetorIA`` (RD-04)."""

    probabilidade_ia: float
    conteudo_sensivel: bool
    modelo_nome: str
    modelo_versao: str
    duracao_ms: int
    detalhes: dict[str, Any] = field(default_factory=dict)

    def classificar(self, limiar: float) -> ClassificacaoIA:
        """Converte probabilidade em indicação textual clara (RI-02, RL-04)."""
        if self.probabilidade_ia <= limiar:
            return ClassificacaoIA.CAPTADO
        if self.probabilidade_ia < 0.85:
            return ClassificacaoIA.ALTERADO_IA
        return ClassificacaoIA.GERADO_IA


class DetetorIA(ABC):
    """Contrato abstrato de deteção local de conteúdo gerado ou alterado por IA (RI-07)."""

    @abstractmethod
    def analisar_imagem(self, caminho: Path) -> ResultadoDetecao:
        """Analisa um ficheiro de imagem local e devolve a probabilidade de IA."""

    @abstractmethod
    def analisar_video(self, caminho: Path) -> ResultadoDetecao:
        """Extrai frames de um vídeo local e agrega a probabilidade de IA."""

    def analisar(self, caminho: Path, tipo_media: TipoMedia) -> ResultadoDetecao:
        """Encaminha a análise local consoante o tipo de média."""
        if tipo_media == TipoMedia.IMAGEM:
            return self.analisar_imagem(caminho)
        if tipo_media == TipoMedia.VIDEO:
            return self.analisar_video(caminho)
        raise ErroDetetorIA(
            f"A análise automática de IA não é suportada para o tipo «{tipo_media.value}»."
        )
