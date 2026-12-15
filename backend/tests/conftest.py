"""Fixtures partilhadas de pytest sobre PostgreSQL real (gic_test_db).

Rastreabilidade: Secção 2.5, RP-04, RF-31, RF-01..RF-25.
"""

import os
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

# Configura variáveis de ambiente de teste ANTES de importar app.*
TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://gic_user:gic_dev_password_change_me@127.0.0.1:5433/gic_test_db",
)
os.environ["DATABASE_URL"] = TEST_DB_URL
os.environ["AI_DETECTOR_MODE"] = "fake"

from app.config import get_settings  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.domain.auth import hash_password  # noqa: E402
from app.domain.config_service import garantir_configuracoes_padrao  # noqa: E402
from app.domain.crypto import limpar_cache_chaves  # noqa: E402
from app.main import app  # noqa: E402
from app.models.enums import PerfilNome  # noqa: E402
from app.models.utilizador import Utilizador  # noqa: E402

TEST_ENGINE = create_engine(TEST_DB_URL, pool_pre_ping=True, future=True)
TestingSessionLocal = sessionmaker(
    bind=TEST_ENGINE, autoflush=False, autocommit=False, expire_on_commit=False
)


@pytest.fixture(scope="session", autouse=True)
def preparar_esquema_bd() -> Generator[None, None, None]:
    """Garante o esquema completo em PostgreSQL no início da sessão de testes."""
    import app.models  # noqa: F401

    Base.metadata.drop_all(bind=TEST_ENGINE)
    Base.metadata.create_all(bind=TEST_ENGINE)
    yield
    Base.metadata.drop_all(bind=TEST_ENGINE)


@pytest.fixture(autouse=True)
def limpar_bd_e_storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[None, None, None]:
    """Limpa todas as tabelas PostgreSQL e isola o diretório de armazenamento por teste."""
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path / "storage"))
    monkeypatch.setenv("AI_DETECTOR_MODE", "fake")
    get_settings.cache_clear()
    limpar_cache_chaves()

    with TEST_ENGINE.begin() as conn:
        tabelas = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
        conn.execute(text(f"TRUNCATE TABLE {tabelas} RESTART IDENTITY CASCADE"))

    with TestingSessionLocal() as db:
        garantir_configuracoes_padrao(db)
        db.commit()

    yield


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Sessão SQLAlchemy ligada ao PostgreSQL de testes."""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Cliente HTTP FastAPI com a sessão de BD de testes injetada."""

    def _override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def utilizadores_demo(db_session: Session) -> dict[str, Utilizador]:
    """Cria um conjunto completo de utilizadores por perfil para testes."""
    definicoes = [
        ("fornecedor1", "jornalista1@gic.pt", "Ana Jornalista", PerfilNome.FORNECEDOR),
        ("fornecedor2", "jornalista2@gic.pt", "Bruno Repórter", PerfilNome.FORNECEDOR),
        ("editor_imagem", "editor.imagem@gic.pt", "Carla Editora Imagem", PerfilNome.EDITOR_IMAGEM),
        ("verificador", "verificador@gic.pt", "Diogo Verificador", PerfilNome.VERIFICADOR),
        (
            "editor_responsavel",
            "editor.resp@gic.pt",
            "Eva Editora Responsável",
            PerfilNome.EDITOR_RESPONSAVEL,
        ),
        ("administrador", "admin@gic.pt", "Filipe Administrador", PerfilNome.ADMINISTRADOR),
        ("arquivo", "arquivo@gic.pt", "Gisela Arquivo", PerfilNome.ARQUIVO),
        ("direcao", "direcao@gic.pt", "Henrique Direção", PerfilNome.DIRECAO),
    ]
    pw_hash = hash_password("GicDemo2026!")
    criados: dict[str, Utilizador] = {}
    for chave, email, nome, perfil in definicoes:
        u = Utilizador(email=email, nome=nome, password_hash=pw_hash, perfil=perfil, ativo=True)
        db_session.add(u)
        criados[chave] = u
    db_session.commit()
    return criados


def autenticar_header(client: TestClient, email: str, password: str = "GicDemo2026!") -> dict[str, str]:
    """Efetua login via API e devolve o cabeçalho Authorization Bearer."""
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, f"Login falhou para {email}: {resp.text}"
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
