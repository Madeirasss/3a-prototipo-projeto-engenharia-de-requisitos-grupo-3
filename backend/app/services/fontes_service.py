"""Serviço de gestão de fontes confidenciais por pseudónimo estável (RF-09).

Rastreabilidade: RF-09, RNF-05, RD-03, RL-03, UC-01 A2.
Nunca aceita, guarda ou regista qualquer dado de identidade real da fonte.
"""

import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import NivelRiscoFonte
from app.models.fonte import Fonte


def gerar_pseudonimo_unico(db: Session) -> str:
    """Gera pseudónimo aleatório único no formato ``Fonte-XXXX`` (RF-09)."""
    for _ in range(50):
        candidato = f"Fonte-{secrets.token_hex(2).upper()}"
        existe = db.execute(
            select(Fonte.id).where(Fonte.pseudonimo == candidato)
        ).scalar_one_or_none()
        if existe is None:
            return candidato
    # Fallback com 6 dígitos hex se o espaço de 4 dígitos estiver denso
    return f"Fonte-{secrets.token_hex(3).upper()}"


def criar_fonte_confidencial(
    db: Session,
    *,
    nivel_risco: NivelRiscoFonte = NivelRiscoFonte.MEDIO,
) -> Fonte:
    """Cria nova fonte confidencial apenas com pseudónimo estável e nível de risco (RD-03)."""
    fonte = Fonte(
        pseudonimo=gerar_pseudonimo_unico(db),
        nivel_risco=nivel_risco,
    )
    db.add(fonte)
    db.flush()
    return fonte


def listar_fontes(db: Session) -> list[Fonte]:
    """Lista pseudónimos existentes para reutilização estável entre submissões (RF-09)."""
    return list(db.execute(select(Fonte).order_by(Fonte.criado_em.desc())).scalars().all())
