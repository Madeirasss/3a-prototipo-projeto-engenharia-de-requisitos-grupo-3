"""Modelo ORM da cadeia append-only de Operações encadeadas por hash e assinadas (Ed25519).

Rastreabilidade: RF-01, RF-14, RF-16, RNF-10, RD-02, RD-08, RN-4.
"""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import TipoOperacao
from app.models.utilizador import utcnow

if TYPE_CHECKING:
    from app.models.conteudo import Conteudo
    from app.models.utilizador import Utilizador


class Operacao(Base):
    """Registo imutável da cadeia de proveniência de um conteúdo (RD-02, RF-16)."""

    __tablename__ = "operacoes"
    __table_args__ = (
        UniqueConstraint("conteudo_id", "ordem", name="uq_operacoes_conteudo_ordem"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conteudo_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conteudos.id"), nullable=False, index=True
    )
    ordem: Mapped[int] = mapped_column(Integer, nullable=False)
    tipo: Mapped[TipoOperacao] = mapped_column(
        SAEnum(
            TipoOperacao,
            values_callable=lambda obj: [e.value for e in obj],
            native_enum=False,
            length=40,
            create_constraint=True,
        ),
        nullable=False,
    )
    autor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilizadores.id"), nullable=True
    )
    autor_sistema: Mapped[str | None] = mapped_column(String(80), nullable=True)
    data_hora: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    detalhes: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    hash_antes: Mapped[str | None] = mapped_column(String(64), nullable=True)
    hash_depois: Mapped[str | None] = mapped_column(String(64), nullable=True)
    registo_anterior_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("operacoes.id"), nullable=True
    )
    hash_anterior: Mapped[str | None] = mapped_column(String(64), nullable=True)
    hash_registo: Mapped[str] = mapped_column(String(64), nullable=False)
    assinatura: Mapped[str] = mapped_column(Text, nullable=False)

    conteudo: Mapped["Conteudo"] = relationship("Conteudo", back_populates="operacoes")
    autor: Mapped["Utilizador | None"] = relationship("Utilizador")
