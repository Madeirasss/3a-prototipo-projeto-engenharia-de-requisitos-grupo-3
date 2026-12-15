"""Esquemas Pydantic para autenticação, utilizadores, configurações e auditoria.

Rastreabilidade: RF-31, RF-32, RF-33, RNF-07, RNF-08, RNF-09, RNF-16, UC-14, UC-11.
"""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import PerfilNome


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UtilizadorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    nome: str
    perfil: PerfilNome
    ativo: bool
    pseudonimizado: bool
    criado_em: datetime


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    sessao_id: uuid.UUID
    expira_inatividade_minutos: int
    utilizador: UtilizadorOut


class UtilizadorCreate(BaseModel):
    email: EmailStr
    nome: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=8, max_length=128)
    perfil: PerfilNome


class UtilizadorUpdate(BaseModel):
    nome: str | None = Field(default=None, min_length=2, max_length=160)
    perfil: PerfilNome | None = None
    ativo: bool | None = None
    pseudonimizar: bool = False


class ConfiguracaoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    chave: str
    valor: str
    descricao: str
    atualizado_em: datetime


class ConfiguracaoUpdate(BaseModel):
    valor: str = Field(min_length=1, max_length=500)


class AuditoriaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    data_hora: datetime
    utilizador_id: uuid.UUID | None
    perfil: str | None
    acao: str
    recurso: str | None
    resultado: str
    detalhes: dict[str, Any]
    ip_origem: str | None


class NotificacaoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tipo: str
    titulo: str
    mensagem: str
    conteudo_id: uuid.UUID | None
    peca_id: uuid.UUID | None
    lida: bool
    criado_em: datetime
