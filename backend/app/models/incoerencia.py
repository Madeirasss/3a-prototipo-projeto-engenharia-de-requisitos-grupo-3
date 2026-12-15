"""Modelo ORM de Incoerências detetadas na cadeia de um conteúdo.

Rastreabilidade: RF-15, RF-19, RF-20, UC-06.
"""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Text, UniqueConstraint
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import GravidadeIncoerencia, TipoIncoerencia
from app.models.utilizador import utcnow

if TYPE_CHECKING:
    from app.models.conteudo import Conteudo
    from app.models.utilizador import Utilizador


class Incoerencia(Base):
    """Incoerência detetada automaticamente durante a edição ou verificação (RF-19, RF-15)."""

    __tablename__ = "incoerencias"
    __table_args__ = (
        UniqueConstraint("conteudo_id", "tipo", name="uq_incoerencias_conteudo_tipo"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conteudo_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conteudos.id"), nullable=False, index=True
    )
    tipo: Mapped[TipoIncoerencia] = mapped_column(
        SAEnum(
            TipoIncoerencia,
            values_callable=lambda obj: [e.value for e in obj],
            native_enum=False,
            length=40,
            create_constraint=True,
        ),
        nullable=False,
    )
    gravidade: Mapped[GravidadeIncoerencia] = mapped_column(
        SAEnum(
            GravidadeIncoerencia,
            values_callable=lambda obj: [e.value for e in obj],
            native_enum=False,
            length=20,
            create_constraint=True,
        ),
        nullable=False,
        default=GravidadeIncoerencia.AVISO,
    )
    descricao: Mapped[str] = mapped_column(Text, nullable=False)
    resolvida: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    explicacao_resolucao: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolvida_por_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilizadores.id"), nullable=True
    )
    detetada_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    conteudo: Mapped["Conteudo"] = relationship("Conteudo", back_populates="incoerencias")
    resolvida_por: Mapped["Utilizador | None"] = relationship("Utilizador")
