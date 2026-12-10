# app/daily.py
"""
TankIQ daily jobs, run by the backend itself when TANKIQ_DAILY_JOBS is on
(it is in Docker Compose). Once at start-up, then every 24 hours:

- put back the demo data (app/seed.py), when the demo is offered
  (TANKIQ_DEMO_LOGIN): visitors may change anything in it;
- delete accounts unused for 2 years and expired sessions (app/maintenance.py).

These used to run in a separate container from the backend's own image. As a
background task of the API they need no container, image name or second copy
of the database settings.

Each run is one transaction. On PostgreSQL it first takes an advisory lock, so
if the backend ever runs as several processes (Uvicorn workers, or copies
behind a load balancer) only one of them runs the jobs and the others skip
that round. A failed run is logged and tried again an hour later; it never
stops the API.
"""

import asyncio
import logging

from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.maintenance import delete_stale_data
from app.repositories import UserRepository
from app.seed import reset_demo

logger = logging.getLogger(__name__)

DAILY_INTERVAL_SECONDS = 24 * 60 * 60
RETRY_SECONDS = 60 * 60

# Any fixed number, the same in every TankIQ process: the name of the lock.
_LOCK_KEY = 7_316_210


def _take_lock(session: Session) -> bool:
    """True if this process may run the jobs now (lock held until commit)."""
    if session.get_bind().dialect.name != "postgresql":
        return True  # SQLite: development and tests, one process
    acquired = session.execute(
        text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": _LOCK_KEY}
    ).scalar()
    return bool(acquired)


def run_daily_jobs(session_factory: sessionmaker[Session], settings: Settings) -> bool:
    """Run the jobs once; False if another process was running them already."""
    with session_factory.begin() as session:
        if not _take_lock(session):
            logger.info("Daily jobs skipped: another process is running them.")
            return False
        if settings.demo_login:
            # Lock the demo's row first, as a demo sign-in does before it resets
            # an idle demo: the two never reset it at the same time
            UserRepository(session).find_demo(lock=True)
            reset_demo(session)
        accounts, expired = delete_stale_data(session, settings)
    logger.info(
        "Daily jobs done: deleted %d accounts unused for %d days and %d expired sessions.",
        accounts,
        settings.inactive_account_days,
        expired,
    )
    return True


async def run_daily(
    session_factory: sessionmaker[Session],
    settings: Settings,
    interval: float = DAILY_INTERVAL_SECONDS,
    retry: float = RETRY_SECONDS,
) -> None:
    """Run the jobs now and then every `interval` seconds, until cancelled.
    The work runs in a thread, so requests are served meanwhile."""
    while True:
        try:
            await asyncio.to_thread(run_daily_jobs, session_factory, settings)
            delay = interval
        except Exception:
            logger.exception("Daily jobs failed; trying again in %d minutes.", retry // 60)
            delay = retry
        await asyncio.sleep(delay)
