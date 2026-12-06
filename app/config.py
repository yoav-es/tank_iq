# app/config.py
"""
TankIQ Configuration

All settings live in one typed object, read from environment variables with the
TANKIQ_ prefix (e.g. TANKIQ_DATABASE_URL). Pydantic validates them at startup,
so a typo or a missing value fails immediately instead of in the middle of a
request.

Pattern: Settings object. Code receives a Settings instance (through
dependency injection or create_app) instead of reading os.environ itself,
which keeps configuration in one place and makes tests able to pass their own.
"""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATABASE_URL = f"sqlite:///{(BASE_DIR / 'data' / 'fuel_log.db').as_posix()}"


class Settings(BaseSettings):
    """
    Application settings, overridable with TANKIQ_* environment variables.
    """

    model_config = SettingsConfigDict(env_prefix="TANKIQ_")

    # SQLAlchemy database URL, e.g. sqlite:///path/to/file.db
    # or postgresql+psycopg://user:password@host:5432/dbname
    database_url: str = DEFAULT_DATABASE_URL

    # Comma-separated CORS origins. Empty means "allow all", which is only
    # acceptable because the UI is served from the same origin through nginx.
    allowed_origins: str = ""

    # API rate limits (see app/rate_limit.py). Accepts on/off, true/false, 1/0.
    rate_limit: bool = True

    # Apply database migrations on startup. Tests turn this off and create
    # tables directly; a multi-instance deployment would run migrations once
    # as a separate step instead.
    auto_migrate: bool = True

    @property
    def cors_origins(self) -> List[str]:
        """The allowed origins as a list; ["*"] when none are configured."""
        origins = [o.strip() for o in self.allowed_origins.split(",") if o.strip()]
        return origins or ["*"]


@lru_cache
def get_settings() -> Settings:
    """
    The process-wide settings, read once from the environment and cached.
    """
    return Settings()
