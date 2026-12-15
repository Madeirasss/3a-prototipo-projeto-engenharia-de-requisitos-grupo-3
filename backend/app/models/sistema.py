"""Modelos ORM de apoio do sistema: Auditoria, Configurações e Notificações internas.

Rastreabilidade: RF-33, RNF-08, RNF-16, RD-09, RF-26 (bónus), RF-22 (bónus).
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.utilizador import utcnow


class Auditoria(Base):
    """Trilha de auditoria de autenticações, acessos recusados, alterações e bloqueios (RF-33)."""

    __tablename__ = "auditoria"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    data_hora: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )
    utilizador_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilizadores.id"), nullable=True, index=True
    )
    perfil: Mapped[str | None] = mapped_column(String(50), nullable=True)
    acao: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    recurso: Mapped[str | None] = mapped_column(String(180), nullable=True)
    resultado: Mapped[str] = mapped_column(String(32), nullable=False)
    detalhes: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    ip_origem: Mapped[str | None] = mapped_column(String(64), nullable=True)


class ConfiguracaoSistema(Base):
    """Parâmetros configuráveis pelo administrador sem alterar código (RNF-16, RD-09)."""

    __tablename__ = "configuracoes_sistema"

    chave: Mapped[str] = mapped_column(String(80), primary_key=True)
    valor: Mapped[str] = mapped_column(Text, nullable=False)
    descricao: Mapped[str] = mapped_column(Text, nullable=False)
    atualizado_por_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilizadores.id"), nullable=True
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class Notificacao(Base):
    """Notificações internas para editores responsáveis (peças afetadas) e fornecedores (RF-26)."""

    __tablename__ = "notificacoes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    destinatario_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilizadores.id"), nullable=False, index=True
    )
    tipo: Mapped[str] = mapped_column(String(64), nullable=False)
    titulo: Mapped[str] = mapped_column(String(200), nullable=False)
    mensagem: Mapped[str] = mapped_column(Text, nullable=False)
    conteudo_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    peca_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    lida: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )
