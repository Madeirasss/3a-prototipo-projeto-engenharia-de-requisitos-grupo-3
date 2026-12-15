"""Modelo ORM do resultado de análise automática por IA local.

Rastreabilidade: RF-10, RF-12, RF-13, RD-04, UC-03.
"""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import ClassificacaoIA
from app.models.utilizador import utcnow

if TYPE_CHECKING:
    from app.models.conteudo import Conteudo


class AnaliseIA(Base):
    """Resultado persistido de uma execução do detetor de IA local (RD-04)."""

    __tablename__ = "analises_ia"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conteudo_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conteudos.id"), nullable=False, index=True
    )
    probabilidade_ia: Mapped[float] = mapped_column(Float, nullable=False)
    limiar_aplicado: Mapped[float] = mapped_column(Float, nullable=False)
    classificacao: Mapped[ClassificacaoIA] = mapped_column(
        SAEnum(
            ClassificacaoIA,
            values_callable=lambda obj: [e.value for e in obj],
            native_enum=False,
            length=20,
            create_constraint=True,
        ),
        nullable=False,
    )
    # RD-04: campo existe no modelo (desfoque real RF-11 fora do âmbito do protótipo)
    conteudo_sensivel: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    modelo_nome: Mapped[str] = mapped_column(String(180), nullable=False)
    modelo_versao: Mapped[str] = mapped_column(String(80), nullable=False)
    detalhes: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    duracao_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    analisado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    conteudo: Mapped["Conteudo"] = relationship("Conteudo", back_populates="analises_ia")
