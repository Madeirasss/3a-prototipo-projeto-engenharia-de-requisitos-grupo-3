"""Modelo ORM da entidade Fonte confidencial.

Rastreabilidade: RF-09, RNF-05, RD-03, RL-03, RN-2.
ATENÇÃO (RD-03 / RNF-05): Esta tabela NÃO PODE conter qualquer campo de identidade real
(nome, contacto, email, IP ou notas identificadoras). Existe apenas como pseudónimo único
estável e indicador de risco.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.enums import NivelRiscoFonte
from app.models.utilizador import utcnow


class Fonte(Base):
    """Fonte confidencial representada estritamente por pseudónimo estável e nível de risco."""

    __tablename__ = "fontes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pseudonimo: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    nivel_risco: Mapped[NivelRiscoFonte] = mapped_column(
        SAEnum(
            NivelRiscoFonte,
            values_callable=lambda obj: [e.value for e in obj],
            native_enum=False,
            length=20,
            create_constraint=True,
        ),
        nullable=False,
        default=NivelRiscoFonte.MEDIO,
    )
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
