"""Implementação determinística de ``DetetorIA`` para testes automatizados e CI (RI-07).

Rastreabilidade: RF-10, RF-12, RF-13, RI-07, RP-04.
"""

import time
from pathlib import Path

from app.domain.ai.base import DetetorIA, ErroDetetorIA, ResultadoDetecao
from app.domain.crypto import calcular_sha256_ficheiro


class DetetorFake(DetetorIA):
    """Detetor determinístico para testes unitários, integração e simulação de falhas."""

    def __init__(
        self,
        *,
        simular_falha: bool = False,
        falhar_primeira_vez: bool = False,
        probabilidade_fixa: float | None = None,
        probabilidades_por_hash: dict[str, float] | None = None,
        conteudo_sensivel_padrao: bool = False,
    ) -> None:
        self.simular_falha = simular_falha
        self.falhar_primeira_vez = falhar_primeira_vez
        self.probabilidade_fixa = probabilidade_fixa
        self.probabilidades_por_hash = probabilidades_por_hash or {}
        self.conteudo_sensivel_padrao = conteudo_sensivel_padrao
        self.chamadas = 0

    def _verificar_falha(self) -> None:
        self.chamadas += 1
        if self.simular_falha:
            raise ErroDetetorIA("Serviço de IA local temporariamente indisponível (simulado).")
        if self.falhar_primeira_vez and self.chamadas == 1:
            raise ErroDetetorIA("Resposta inválida transitória do serviço de IA (1.ª tentativa).")

    def _calcular_probabilidade(self, caminho: Path) -> float:
        if self.probabilidade_fixa is not None:
            return float(min(max(self.probabilidade_fixa, 0.0), 1.0))

        file_hash = calcular_sha256_ficheiro(caminho)
        if file_hash in self.probabilidades_por_hash:
            return float(min(max(self.probabilidades_por_hash[file_hash], 0.0), 1.0))

        nome = caminho.name.lower()
        if any(tag in nome for tag in ("gerado_ia", "ai_gen", "sintetico_ia", "fake_ia")):
            return 0.92
        if any(tag in nome for tag in ("alterado_ia", "suspeito")):
            return 0.72
        if any(tag in nome for tag in ("real", "captado", "foto", "campo")):
            return 0.12

        # Fallback determinístico suave entre 0.08 e 0.36 com base no hash
        bucket = int(file_hash[:4], 16) % 29
        return round(0.08 + bucket / 100.0, 2)

    def analisar_imagem(self, caminho: Path) -> ResultadoDetecao:
        inicio = time.perf_counter()
        self._verificar_falha()
        prob = self._calcular_probabilidade(caminho)
        duracao_ms = max(1, int((time.perf_counter() - inicio) * 1000))
        return ResultadoDetecao(
            probabilidade_ia=prob,
            conteudo_sensivel=self.conteudo_sensivel_padrao,
            modelo_nome="gic/detetor-fake-deterministico",
            modelo_versao="1.0.0",
            duracao_ms=duracao_ms,
            detalhes={"modo": "fake", "tipo": "imagem"},
        )

    def analisar_video(self, caminho: Path) -> ResultadoDetecao:
        inicio = time.perf_counter()
        self._verificar_falha()
        prob_base = self._calcular_probabilidade(caminho)
        frames = [
            round(max(0.0, prob_base - 0.03), 3),
            round(prob_base, 3),
            round(min(1.0, prob_base + 0.02), 3),
        ]
        prob_max = max(frames)
        prob_media = round(sum(frames) / len(frames), 3)
        duracao_ms = max(1, int((time.perf_counter() - inicio) * 1000))
        return ResultadoDetecao(
            probabilidade_ia=prob_max,
            conteudo_sensivel=self.conteudo_sensivel_padrao,
            modelo_nome="gic/detetor-fake-deterministico",
            modelo_versao="1.0.0",
            duracao_ms=duracao_ms,
            detalhes={
                "modo": "fake",
                "tipo": "video",
                "frames_analisados": len(frames),
                "probabilidade_maxima": prob_max,
                "probabilidade_media": prob_media,
                "probabilidades_frames": frames,
            },
        )
