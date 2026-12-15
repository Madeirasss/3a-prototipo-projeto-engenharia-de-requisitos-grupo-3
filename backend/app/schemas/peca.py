"""Esquemas Pydantic de Peças e do Resumo Público de Origem (allowlist estrita).

Rastreabilidade: RF-23, RF-29, RF-30, RD-06, RI-04, RNF-05, RL-04.
"""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import EstadoConteudo, EstadoPeca, TipoMedia


class PecaCreate(BaseModel):
    titulo: str = Field(min_length=3, max_length=255)
    descricao: str | None = Field(default=None, max_length=2000)
    participantes_ids: list[uuid.UUID] = Field(default_factory=list)


class PecaAssociarConteudoRequest(BaseModel):
    conteudo_id: uuid.UUID


class PecaParticipanteOut(BaseModel):
    utilizador_id: uuid.UUID
    nome: str
    email: str


class PecaConteudoItemOut(BaseModel):
    conteudo_id: uuid.UUID
    titulo: str
    tipo_media: TipoMedia
    estado: EstadoConteudo
    suspeito: bool
    bloqueado_por_propagacao: bool
    direto: bool
    associado_em: datetime


class PecaOut(BaseModel):
    id: uuid.UUID
    titulo: str
    descricao: str | None
    estado: EstadoPeca
    responsavel_id: uuid.UUID
    responsavel_nome: str
    autorizado_por_id: uuid.UUID | None
    publicado_em: datetime | None
    criado_em: datetime
    conteudos: list[PecaConteudoItemOut] = Field(default_factory=list)
    participantes: list[PecaParticipanteOut] = Field(default_factory=list)


class PublicacaoResponse(BaseModel):
    mensagem: str
    peca: PecaOut
    resumos_publicos_gerados: int


class ResumoPublicoConteudoOut(BaseModel):
    """ALLOWLIST ESTRITA do resumo público de origem (RF-29, RF-30, RD-06, RNF-05).

    Nunca inclui pseudónimo da fonte, IDs ou nomes de utilizadores, localização exata,
    hashes internos, incoerências internas ou notas de redação.
    """

    model_config = ConfigDict(extra="forbid")

    conteudo_id: uuid.UUID
    estado_publico: Literal["verificado", "retirado", "nao_verificado"]
    titulo: str | None = None
    tipo_media: TipoMedia | None = None
    mensagem_estado: str
    origem_geral: str | None = None
    operacoes_gerais: list[str] = Field(default_factory=list)
    indicacao_ia: str | None = None
    organizacao_responsavel: str
    regiao_geral: str | None = None
    publicado_em: datetime | None = None


class ResumoPublicoPecaOut(BaseModel):
    """ALLOWLIST ESTRITA do resumo público de uma peça (RF-29, RF-30)."""

    model_config = ConfigDict(extra="forbid")

    peca_id: uuid.UUID
    estado_publico: Literal["publicada", "nao_verificada"]
    titulo: str | None = None
    mensagem_estado: str
    organizacao_responsavel: str
    publicado_em: datetime | None = None
    conteudos: list[ResumoPublicoConteudoOut] = Field(default_factory=list)
