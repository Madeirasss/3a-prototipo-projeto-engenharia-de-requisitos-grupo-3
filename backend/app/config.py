"""Configuração central da aplicação GIC carregada a partir de variáveis de ambiente.

Rastreabilidade: RP-01, RP-02, RNF-06, RNF-07, RNF-16, RI-07.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Definições de configuração da API GIC sem segredos em código."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "GIC: Gestão e Integridade de Conteúdos Digitais"
    app_version: str = "1.0.0"

    database_url: str = (
        "postgresql+psycopg://gic_user:gic_dev_password_change_me@127.0.0.1:5433/gic_db"
    )

    # Autenticação e sessões (RF-31, RNF-06, RNF-07)
    jwt_secret_key: str = "dev-jwt-secret-alterar-em-producao-min-32-chars"
    jwt_algorithm: str = "HS256"
    session_idle_timeout_minutes: int = 30
    session_max_lifetime_hours: int = 12
    max_login_attempts: int = 5
    account_lockout_minutes: int = 15

    # Criptografia (RNF-06, RF-16, RNF-10)
    cofre_encryption_key: str = ""
    ed25519_private_key_pem: str = ""

    # Armazenamento local em pastas separadas (originais vs cofre cifrado)
    storage_root: str = str(PROJECT_ROOT / ".local_storage")
    max_upload_size_mb: int = 100

    # IA local (RF-10, RI-07, RP-05, RP-06)
    ai_detector_mode: str = "huggingface"  # "huggingface" | "fake"
    ai_model_name: str = "Ateeqq/ai-vs-human-image-detector"
    ai_timeout_seconds: int = 45
    ai_video_max_frames: int = 5

    # Organização responsável (RF-29)
    organizacao_responsavel: str = "Redação GIC (Organização de Comunicação Social)"

    # CORS e logging
    cors_origins: str = "http://localhost:3000,http://localhost:5173,http://127.0.0.1:3000,http://127.0.0.1:5173"
    auto_seed: bool = True
    log_level: str = "INFO"

    @property
    def storage_originais_dir(self) -> Path:
        path = Path(self.storage_root) / "originais"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def storage_cofre_dir(self) -> Path:
        path = Path(self.storage_root) / "cofre"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def storage_keys_dir(self) -> Path:
        path = Path(self.storage_root) / "keys"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Devolve instância singleton das configurações."""
    return Settings()
