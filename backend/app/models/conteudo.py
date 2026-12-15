"""Modelos ORM de Conteúdo e relação N:N de Derivação («deriva de»).

Rastreabilidade: RF-01, RF-09, RF-10, RF-14, RF-24, RF-25, RD-01, RD-05, RD-06, Secção 2.4.
"""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy import (
    Enum as SAEnum,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import EstadoConteudo, OrigemDeclarada, TipoMedia
from app.models.utilizador import utcnow

if TYPE_CHECKING:
    from app.models.analise_ia import AnaliseIA
    from app.models.fonte import Fonte
    from app.models.incoerencia import Incoerencia
    from app.models.operacao import Operacao
    from app.models.utilizador import Utilizador


class Conteudo(Base):
    """Conteúdo digital (imagem, vídeo, etc.) registado e rastreado no GIC (RD-01)."""

    __tablename__ = "conteudos"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    titulo: Mapped[str] = mapped_column(String(255), nullable=False)
    nome_ficheiro_original: Mapped[str] = mapped_column(String(255), nullable=False)
    caminho_ficheiro: Mapped[str] = mapped_column(String(512), nullable=False)
    armazenado_em_cofre: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    tipo_media: Mapped[TipoMedia] = mapped_column(
        SAEnum(
            TipoMedia,
            values_callable=lambda obj: [e.value for e in obj],
            native_enum=False,
            length=20,
            create_constraint=True,
        ),
        nullable=False,
    )
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    tamanho_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    hash_sha256: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    data_captacao: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # RD-06: localização exata só visível a perfis internos autorizados
    local_captacao: Mapped[str] = mapped_column(String(255), nullable=False)
    # Informação geográfica geral segura para o resumo público (RF-29 / RD-06)
    local_geral: Mapped[str | None] = mapped_column(String(120), nullable=True)
    origem_declarada: Mapped[OrigemDeclarada] = mapped_column(
        SAEnum(
            OrigemDeclarada,
            values_callable=lambda obj: [e.value for e in obj],
            native_enum=False,
            length=30,
            create_constraint=True,
        ),
        nullable=False,
        default=OrigemDeclarada.NAO_DECLARADA,
    )
    ferramenta_declarada: Mapped[str | None] = mapped_column(String(120), nullable=True)
    operacoes_previas_declaradas: Mapped[str | None] = mapped_column(Text, nullable=True)
    estado: Mapped[EstadoConteudo] = mapped_column(
        SAEnum(
            EstadoConteudo,
            values_callable=lambda obj: [e.value for e in obj],
            native_enum=False,
            length=40,
            create_constraint=True,
        ),
        nullable=False,
        default=EstadoConteudo.RECEBIDO,
        index=True,
    )
    # Secção 2.4: Suspeito é atributo booleano e NÃO um estado
    suspeito: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    bloqueado_por_propagacao: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    motivo_bloqueio: Mapped[str | None] = mapped_column(Text, nullable=True)
    bloqueado_por_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilizadores.id"), nullable=True
    )
    bloqueado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    fonte_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("fontes.id"), nullable=True, index=True
    )
    submetido_por_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilizadores.id"), nullable=False, index=True
    )
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    fonte: Mapped["Fonte | None"] = relationship("Fonte")
    submetido_por: Mapped["Utilizador"] = relationship(
        "Utilizador", foreign_keys=[submetido_por_id]
    )
    bloqueado_por: Mapped["Utilizador | None"] = relationship(
        "Utilizador", foreign_keys=[bloqueado_por_id]
    )
    operacoes: Mapped[list["Operacao"]] = relationship(
        "Operacao", back_populates="conteudo", order_by="Operacao.ordem"
    )
    analises_ia: Mapped[list["AnaliseIA"]] = relationship(
        "AnaliseIA", back_populates="conteudo", order_by="AnaliseIA.analisado_em.desc()"
    )
    incoerencias: Mapped[list["Incoerencia"]] = relationship(
        "Incoerencia", back_populates="conteudo", order_by="Incoerencia.detetada_em.desc()"
    )


class Derivacao(Base):
    """Ligação N:N «deriva de» entre conteúdos (RD-05, RF-14, RF-25)."""

    __tablename__ = "derivacoes"
    __table_args__ = (UniqueConstraint("origem_id", "derivado_id", name="uq_derivacao_origem_derivado"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    origem_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conteudos.id"), nullable=False, index=True
    )
    derivado_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conteudos.id"), nullable=False, index=True
    )
    operacao_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("operacoes.id"), nullable=True
    )
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
