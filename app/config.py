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

    # Comma-separated origins allowed to call the API from another origin
    # (CORS). Empty, the default, allows none: the UI is served from the same
    # origin as the API (through nginx), so it needs no CORS.
    allowed_origins: str = ""

    # API rate limits (see app/rate_limit.py). Accepts on/off, true/false, 1/0.
    rate_limit: bool = True

    # Apply database migrations on startup. Tests turn this off and create
    # tables directly; a multi-instance deployment would run migrations once
    # as a separate step instead.
    auto_migrate: bool = True

    # --- Sign-in sessions (see app/auth.py) ---

    # How long a session lasts without use; each day of use extends it.
    session_days: int = 7

    # Send the session cookie over HTTPS only. Must be on once deployed with
    # HTTPS; off by default because http://localhost has no HTTPS.
    cookie_secure: bool = False

    # Origins, besides the app's own, allowed to send changes (POST, PUT,
    # DELETE) with the session cookie. The default is the Vite dev server,
    # whose proxy forwards requests from another port.
    trusted_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Offer "Try the demo" on the sign-in page: signs visitors in to the demo
    # account created by `python -m app.seed`, without a password. Off by
    # default, so a private installation never has a shared account.
    demo_login: bool = False

    # Accounts not used for this many days are deleted with their data
    # (by the daily jobs below, or python -m app.maintenance). GDPR sets no
    # number; it asks for a stated, justified period. 730 days = 2 years.
    inactive_account_days: int = 730

    # Run the daily jobs inside the backend (app/daily.py): at start-up and
    # every 24 hours, put back the demo data (when demo_login is on) and delete
    # inactive accounts and expired sessions. On in Docker Compose; off by
    # default, so tests and `uvicorn --reload` never start a background job.
    daily_jobs: bool = False

    # --- Scanning (see app/scan.py) ---

    # Address of the receipt reader service (reader/), e.g. http://reader:8000
    # in Docker Compose. Empty, the default, turns scanning off: the app does
    # not offer it.
    reader_url: str = ""

    # Photos one user may have read per hour, on top of the per-address rate
    # limit: reading takes a second or two of the server's CPU. A fill-up
    # takes two photos, so this leaves room for retakes.
    scans_per_hour: int = 30

    @property
    def cors_origins(self) -> list[str]:
        """The allowed CORS origins as a list (empty: no cross-origin access)."""
        return [o.strip().rstrip("/") for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def trusted_origin_list(self) -> list[str]:
        """The trusted origins as a list."""
        return [o.strip().rstrip("/") for o in self.trusted_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """
    The process-wide settings, read once from the environment and cached.
    """
    return Settings()
