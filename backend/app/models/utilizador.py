"""Modelos ORM de utilizadores internos e sessões ativas.

Rastreabilidade: RF-31, RF-32, RNF-06, RNF-07, RNF-09, UC-14, UC-11.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import PerfilNome


def utcnow() -> datetime:
    """Retorna timestamp UTC com fuso horário."""
    return datetime.now(UTC)


class Utilizador(Base):
    """Utilizador interno autenticado no GIC com perfil de menor privilégio (RF-31)."""

    __tablename__ = "utilizadores"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    nome: Mapped[str] = mapped_column(String(160), nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    perfil: Mapped[PerfilNome] = mapped_column(
        SAEnum(
            PerfilNome,
            values_callable=lambda obj: [e.value for e in obj],
            native_enum=False,
            length=40,
            create_constraint=True,
        ),
        nullable=False,
    )
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    pseudonimizado: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    tentativas_falhadas: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    bloqueado_ate: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    sessoes: Mapped[list["Sessao"]] = relationship(back_populates="utilizador")


class Sessao(Base):
    """Sessão de utilizador para controlo de inatividade de 30 min e logout (RNF-07, UC-14)."""

    __tablename__ = "sessoes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    utilizador_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilizadores.id"), nullable=False, index=True
    )
    token_jti: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    ultima_atividade_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    expira_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ativa: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    utilizador: Mapped["Utilizador"] = relationship(back_populates="sessoes")
