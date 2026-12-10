# app/maintenance.py
"""
TankIQ daily maintenance: delete data that is no longer needed.

    python -m app.maintenance

- Accounts not used for TANKIQ_INACTIVE_ACCOUNT_DAYS (default 2 years) are
  deleted with their entries. The demo account is never deleted.
- Expired sign-in sessions are removed.

GDPR's storage-limitation principle: personal data is kept only as long as it
is needed. In Docker Compose the backend runs this once a day by itself
(app/daily.py); the command is for running it by hand.
"""

import sys
from datetime import timedelta

from sqlalchemy.orm import Session

from app.auth import AuthService, utc_now
from app.config import Settings, get_settings
from app.db import create_db_engine, create_session_factory, run_migrations
from app.repositories import SessionRepository, UserRepository


def delete_stale_data(session: Session, settings: Settings) -> tuple[int, int]:
    """Delete inactive accounts and expired sessions; returns how many of each."""
    sessions = SessionRepository(session)
    auth = AuthService(
        UserRepository(session),
        sessions,
        session_lifetime=timedelta(days=settings.session_days),
    )
    accounts = auth.delete_inactive_accounts(timedelta(days=settings.inactive_account_days))
    expired = sessions.delete_expired(utc_now())
    return accounts, expired


def main(argv: list[str] | None = None) -> int:
    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    try:
        if settings.auto_migrate:
            run_migrations(engine, settings.database_url)
        with create_session_factory(engine).begin() as session:
            accounts, expired = delete_stale_data(session, settings)
        print(
            f"Deleted {accounts} accounts unused for {settings.inactive_account_days} days"
            f" and {expired} expired sessions."
        )
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    sys.exit(main())
