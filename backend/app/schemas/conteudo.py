"""Esquemas Pydantic de Fontes, Conteúdos, Cadeia de Operações, IA, Verificação, Edição e Invalidação.

Rastreabilidade: RF-01, RF-09, RF-10, RF-14, RF-18, RF-19, RF-20, RF-24, RF-25,
RD-01..RD-06, RI-01, RI-02, RI-05.
"""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    ClassificacaoIA,
    EstadoConteudo,
    EstadoPeca,
    GravidadeIncoerencia,
    NivelRiscoFonte,
    OrigemDeclarada,
    TipoIncoerencia,
    TipoMedia,
    TipoOperacao,
)


class FonteCreate(BaseModel):
    """Criação de nova fonte confidencial: NUNCA aceita identidade real (RD-03, RF-09)."""

    model_config = ConfigDict(extra="forbid")

    nivel_risco: NivelRiscoFonte = NivelRiscoFonte.MEDIO


class FonteOut(BaseModel):
    """Representação de fonte confidencial: estritamente pseudónimo e risco (RD-03)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    pseudonimo: str
    nivel_risco: NivelRiscoFonte
    criado_em: datetime


class OperacaoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ordem: int
    tipo: TipoOperacao
    autor_id: uuid.UUID | None
    autor_nome: str | None = None
    autor_sistema: str | None
    data_hora: datetime
    detalhes: dict[str, Any]
    hash_antes: str | None
    hash_depois: str | None
    registo_anterior_id: uuid.UUID | None
    hash_anterior: str | None
    hash_registo: str
    assinatura: str


class AnaliseIAOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    probabilidade_ia: float
    limiar_aplicado: float
    classificacao: ClassificacaoIA
    indicacao_textual: str
    conteudo_sensivel: bool
    modelo_nome: str
    modelo_versao: str
    detalhes: dict[str, Any]
    duracao_ms: int
    analisado_em: datetime


class IncoerenciaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tipo: TipoIncoerencia
    gravidade: GravidadeIncoerencia
    descricao: str
    resolvida: bool
    explicacao_resolucao: str | None
    detetada_em: datetime


class IntegridadeCadeiaOut(BaseModel):
    integra: bool
    total_registos: int
    erros: list[str]


class ConteudoResumoOut(BaseModel):
    id: uuid.UUID
    titulo: str
    nome_ficheiro_original: str
    tipo_media: TipoMedia
    mime_type: str
    tamanho_bytes: int
    hash_sha256: str
    data_captacao: datetime
    local_captacao: str | None = None  # Ocultado quando perfil não autorizado (RD-06)
    local_geral: str | None = None
    origem_declarada: OrigemDeclarada
    estado: EstadoConteudo
    suspeito: bool
    bloqueado_por_propagacao: bool
    fonte: FonteOut | None = None
    submetido_por_id: uuid.UUID
    ultima_analise_ia: AnaliseIAOut | None = None
    criado_em: datetime


class SubmissaoResponse(BaseModel):
    duplicado: bool = False
    mensagem: str
    estado_inicial: EstadoConteudo
    conteudo: ConteudoResumoOut


class DerivacaoResumoOut(BaseModel):
    conteudo_id: uuid.UUID
    titulo: str
    estado: EstadoConteudo
    suspeito: bool
    nivel: int = 1


class ConteudoDetalheOut(ConteudoResumoOut):
    ferramenta_declarada: str | None = None
    operacoes_previas_declaradas: str | None = None
    motivo_bloqueio: str | None = None
    bloqueado_por_id: uuid.UUID | None = None
    bloqueado_em: datetime | None = None
    armazenado_em_cofre: bool = False
    tem_original_cofre: bool = False
    origens: list[DerivacaoResumoOut] = Field(default_factory=list)
    derivados: list[DerivacaoResumoOut] = Field(default_factory=list)
    operacoes: list[OperacaoOut] = Field(default_factory=list)
    analises_ia: list[AnaliseIAOut] = Field(default_factory=list)
    incoerencias: list[IncoerenciaOut] = Field(default_factory=list)


class VistaVerificacaoOut(BaseModel):
    """Payload consolidado da vista única do verificador (RF-18, RI-01, RNF-02)."""

    conteudo: ConteudoDetalheOut
    integridade_cadeia: IntegridadeCadeiaOut
    exige_justificacao: bool
    pode_aprovar: bool
    motivos_bloqueio_aprovacao: list[str]
    tempo_carregamento_ms: int


class ParecerRequest(BaseModel):
    decisao: Literal["aprovar", "rejeitar", "devolver"]
    motivo: str | None = Field(default=None, max_length=2000)
    justificacao: str | None = Field(default=None, max_length=2000)


class ExplicarIncoerenciaRequest(BaseModel):
    explicacao: str = Field(min_length=5, max_length=2000)


class ReenvioFornecedorRequest(BaseModel):
    informacao_adicional: str = Field(min_length=5, max_length=2000)
    origem_declarada: OrigemDeclarada | None = None
    local_geral: str | None = Field(default=None, max_length=120)


class OperacaoEdicaoResponse(BaseModel):
    mensagem: str
    operacao: OperacaoOut
    conteudo_original: ConteudoResumoOut
    conteudo_derivado: ConteudoResumoOut | None = None


class InvalidacaoRequest(BaseModel):
    """Pedido de invalidação com motivo e confirmação explícita (RF-24, RI-05)."""

    motivo: str = Field(min_length=5, max_length=2000)
    confirmacao: bool = Field(
        description="Confirmação explícita obrigatória de ação crítica (RI-05)."
    )


class PecaAfetadaOut(BaseModel):
    peca_id: uuid.UUID
    titulo: str
    estado: EstadoPeca
    responsavel_id: uuid.UUID
    responsavel_nome: str
    responsavel_email: str
    publicado_em: datetime | None
    conteudos_afetados_ids: list[uuid.UUID]


class PecasAfetadasResponse(BaseModel):
    conteudo_origem_id: uuid.UUID
    conteudo_origem_titulo: str
    estado_origem: EstadoConteudo
    total_derivados: int
    derivados: list[DerivacaoResumoOut]
    total_pecas_afetadas: int
    total_pecas_publicadas_afetadas: int
    pecas_afetadas: list[PecaAfetadaOut]
    duracao_ms: int


class InvalidacaoResponse(BaseModel):
    mensagem: str
    conteudo: ConteudoResumoOut
    impacto: PecasAfetadasResponse
    notificacoes_criadas: int


class ReabrirConteudoRequest(BaseModel):
    """Pedido de reabertura de conteúdo bloqueado após registo corretivo (RF-17 / RF-27)."""

    justificacao_correcao: str = Field(min_length=5, max_length=2000)


class ReutilizarArquivoRequest(BaseModel):
    """Reutilização de conteúdo publicado ou arquivado preservando a cadeia (RF-15 / RF-34)."""

    titulo_derivado: str | None = Field(default=None, min_length=3, max_length=255)
    motivo_reutilizacao: str = Field(
        default="Reutilização editorial a partir do arquivo.",
        min_length=5,
        max_length=1000,
    )
