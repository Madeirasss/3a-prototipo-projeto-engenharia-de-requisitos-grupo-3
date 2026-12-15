"""Esquemas agregados do painel da Direção (RF-17 / RF-35, RNG-07)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DistribuicaoEstadoOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    estado: str
    total: int


class IndicadoresAdocaoOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_pecas: int
    pecas_publicadas: int
    pecas_rascunho: int
    pecas_publicadas_com_origem: int
    percentagem_adocao: float
    meta_adocao_pct: float
    cumpre_meta_adocao: bool


class IndicadoresDesempenhoOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_verificacoes_medidas: int
    tempo_medio_verificacao_segundos: float | None
    tempo_medio_verificacao_minutos: float | None
    meta_verificacao_minutos: float
    cumpre_meta_verificacao: bool | None
    total_analises_ia: int
    tempo_medio_analise_ia_ms: float | None
    tempo_medio_submissao_publicacao_horas: float | None
    meta_rastreio_segundos: float


class IndicadoresConteudosOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total: int
    total_submissoes: int
    suspeitos: int
    bloqueados: int
    com_fonte_confidencial: int
    em_cofre_sensivel: int
    distribuicao_por_estado: list[DistribuicaoEstadoOut]


class IndicadoresDirecaoOut(BaseModel):
    """Métricas da redação sem identificadores, fontes nem localização exata."""

    model_config = ConfigDict(extra="forbid")

    periodo_dias: int
    desde: datetime
    ate: datetime
    gerado_em: datetime
    adocao: IndicadoresAdocaoOut
    desempenho: IndicadoresDesempenhoOut
    conteudos: IndicadoresConteudosOut
