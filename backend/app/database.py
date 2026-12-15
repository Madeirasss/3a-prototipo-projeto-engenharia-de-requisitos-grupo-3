"""Gestão da ligação SQLAlchemy 2 ao PostgreSQL com suporte a transações ACID.

Rastreabilidade: Secção 2.5, RF-04 (UC-01 E4), RD-05.
"""

from collections.abc import Generator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """Classe base declarativa para todos os modelos ORM do GIC."""


def build_engine(database_url: str | None = None) -> Engine:
    """Cria motor SQLAlchemy 2 configurado para PostgreSQL."""
    url = database_url or get_settings().database_url
    return create_engine(url, pool_pre_ping=True, future=True)


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """Dependência FastAPI que fornece uma sessão de BD por pedido HTTP."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
