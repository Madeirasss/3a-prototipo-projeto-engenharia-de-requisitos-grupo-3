"""Modelos ORM de Peça, associação Peça–Conteúdo, Participantes e Resumo Público.

Rastreabilidade: RF-23, RF-25, RF-29, RF-30, RF-31, UC-07, UC-10, RD-06.
"""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import EstadoPeca
from app.models.utilizador import utcnow

if TYPE_CHECKING:
    from app.models.conteudo import Conteudo
    from app.models.utilizador import Utilizador


class Peca(Base):
    """Peça editorial mínima para associação de conteúdos e autorização de publicação (RF-23)."""

    __tablename__ = "pecas"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    titulo: Mapped[str] = mapped_column(String(255), nullable=False)
    descricao: Mapped[str | None] = mapped_column(Text, nullable=True)
    estado: Mapped[EstadoPeca] = mapped_column(
        SAEnum(
            EstadoPeca,
            values_callable=lambda obj: [e.value for e in obj],
            native_enum=False,
            length=20,
            create_constraint=True,
        ),
        nullable=False,
        default=EstadoPeca.RASCUNHO,
        index=True,
    )
    responsavel_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilizadores.id"), nullable=False, index=True
    )
    autorizado_por_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilizadores.id"), nullable=True
    )
    publicado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    responsavel: Mapped["Utilizador"] = relationship(
        "Utilizador", foreign_keys=[responsavel_id]
    )
    autorizado_por: Mapped["Utilizador | None"] = relationship(
        "Utilizador", foreign_keys=[autorizado_por_id]
    )
    associacoes: Mapped[list["PecaConteudo"]] = relationship(
        "PecaConteudo", back_populates="peca", cascade="all, delete-orphan"
    )
    participantes: Mapped[list["PecaParticipante"]] = relationship(
        "PecaParticipante", back_populates="peca", cascade="all, delete-orphan"
    )


class PecaConteudo(Base):
    """Ligação entre Peça e Conteúdos (diretos e antecessores de derivados — RF-23)."""

    __tablename__ = "peca_conteudos"

    peca_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("pecas.id", ondelete="CASCADE"), primary_key=True
    )
    conteudo_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conteudos.id"), primary_key=True, index=True
    )
    direto: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    associado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    peca: Mapped["Peca"] = relationship("Peca", back_populates="associacoes")
    conteudo: Mapped["Conteudo"] = relationship("Conteudo")


class PecaParticipante(Base):
    """Fornecedores/jornalistas que participam numa peça (visibilidade RF-31 / RC7)."""

    __tablename__ = "peca_participantes"

    peca_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("pecas.id", ondelete="CASCADE"), primary_key=True
    )
    utilizador_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilizadores.id"), primary_key=True, index=True
    )

    peca: Mapped["Peca"] = relationship("Peca", back_populates="participantes")
    utilizador: Mapped["Utilizador"] = relationship("Utilizador")


class ResumoPublico(Base):
    """Snapshot do resumo público gerado no momento da publicação (RF-29, UC-07 POST-4).

    Nunca contém pseudónimos, identidades, emails ou localização exata (RD-06, RNF-05).
    """

    __tablename__ = "resumos_publicos"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conteudo_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conteudos.id"), unique=True, nullable=False, index=True
    )
    peca_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("pecas.id"), nullable=True
    )
    origem_geral: Mapped[str] = mapped_column(String(255), nullable=False)
    operacoes_gerais: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    indicacao_ia: Mapped[str] = mapped_column(String(80), nullable=False)
    organizacao_responsavel: Mapped[str] = mapped_column(String(255), nullable=False)
    regiao_geral: Mapped[str | None] = mapped_column(String(120), nullable=True)
    gerado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
