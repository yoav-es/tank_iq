# app/maintenance.py
"""
TankIQ daily maintenance: delete data that is no longer needed.

    python -m app.maintenance

- Accounts not used for TANKIQ_INACTIVE_ACCOUNT_DAYS (default 2 years) are
  deleted with their entries. The demo account is never deleted.
- Expired sign-in sessions are removed.

GDPR's storage-limitation principle: personal data is kept only as long as it
is needed. Docker Compose runs this once a day (the daily-jobs service).
"""

import sys
from datetime import timedelta
from typing import List, Optional

from app.auth import AuthService, utc_now
from app.config import get_settings
from app.db import create_db_engine, create_session_factory, run_migrations
from app.repositories import SessionRepository, UserRepository


def main(argv: Optional[List[str]] = None) -> int:
    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    try:
        if settings.auto_migrate:
            run_migrations(engine, settings.database_url)
        with create_session_factory(engine).begin() as session:
            sessions = SessionRepository(session)
            auth = AuthService(
                UserRepository(session),
                sessions,
                session_lifetime=timedelta(days=settings.session_days),
            )
            accounts = auth.delete_inactive_accounts(timedelta(days=settings.inactive_account_days))
            expired = sessions.delete_expired(utc_now())
        print(
            f"Deleted {accounts} accounts unused for {settings.inactive_account_days} days"
            f" and {expired} expired sessions."
        )
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    sys.exit(main())
