"""
The daily jobs the backend runs by itself (app/daily.py): putting back the
demo data and deleting data that is no longer needed, once at start-up and
then every 24 hours, without ever stopping the API.
"""

import asyncio
import os
import time
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, func, select, text

from app import daily
from app.config import Settings
from app.repositories import UserRepository
from app.seed import reset_demo
from app.server import create_app
from app.tables import Base, FuelEntry, User


def _demo(app) -> User | None:
    with app.state.session_factory() as db_session:
        return UserRepository(db_session).find_demo()


def _entry_count(app, user_id) -> int:
    with app.state.session_factory() as db_session:
        query = select(func.count()).select_from(FuelEntry).filter_by(user_id=user_id)
        return db_session.scalar(query)


def _make_inactive(app, user_id) -> None:
    with app.state.session_factory.begin() as db_session:
        db_session.get(User, user_id).last_seen_at = datetime.now(UTC) - timedelta(days=731)


def test_the_jobs_put_back_the_demo_and_delete_inactive_accounts(app, settings, user):
    with app.state.session_factory.begin() as db_session:
        demo = reset_demo(db_session)
    with app.state.session_factory.begin() as db_session:
        db_session.execute(delete(FuelEntry).where(FuelEntry.user_id == demo.id))  # a visitor
    _make_inactive(app, user.id)

    ran = daily.run_daily_jobs(
        app.state.session_factory, settings.model_copy(update={"demo_login": True})
    )

    assert ran
    assert _entry_count(app, demo.id) > 100
    with app.state.session_factory() as db_session:
        assert db_session.get(User, user.id) is None


def test_the_jobs_create_no_demo_when_the_demo_is_off(app, settings, user):
    _make_inactive(app, user.id)

    assert daily.run_daily_jobs(app.state.session_factory, settings)  # demo_login is off

    assert _demo(app) is None
    with app.state.session_factory() as db_session:
        assert db_session.get(User, user.id) is None  # maintenance still ran


class _Stop(BaseException):
    """Ends the endless loop in a test (not an Exception, so it is not caught)."""


def test_a_failed_run_is_logged_and_tried_again(app, settings, monkeypatch, caplog):
    calls = []

    def flaky(session_factory, run_settings):
        calls.append(run_settings)
        if len(calls) == 1:
            raise RuntimeError("database unavailable")
        if len(calls) == 3:
            raise _Stop
        return True

    monkeypatch.setattr(daily, "run_daily_jobs", flaky)

    with pytest.raises(_Stop):
        asyncio.run(daily.run_daily(app.state.session_factory, settings, interval=0, retry=0))

    assert len(calls) == 3
    assert "Daily jobs failed" in caplog.text
    assert "database unavailable" in caplog.text


def test_the_backend_runs_the_jobs_at_start_up(database_url):
    app = create_app(
        Settings(database_url=database_url, auto_migrate=False, daily_jobs=True, demo_login=True)
    )
    Base.metadata.create_all(app.state.engine)
    try:
        with TestClient(app) as test_client:
            deadline = time.monotonic() + 10
            while _demo(app) is None and time.monotonic() < deadline:
                time.sleep(0.1)
            assert _demo(app) is not None
            # The API keeps answering while the task waits for its next round
            assert test_client.get("/health").status_code == 200
        # Leaving the block stops the server: the task is cancelled, not left running
    finally:
        app.state.engine.dispose()


def test_the_daily_jobs_are_off_by_default(app):
    assert Settings().daily_jobs is False
    with TestClient(app):
        time.sleep(0.2)
    assert _demo(app) is None


@pytest.mark.skipif(
    not os.environ.get("TANKIQ_TEST_DATABASE_URL", "").startswith("postgresql"),
    reason="advisory locks exist on PostgreSQL only (CI runs the tests on it)",
)
def test_only_one_process_runs_the_jobs_at_a_time(app, settings, database_url):
    """Another process holding the lock (as a second backend would): this one skips."""
    other = create_engine(database_url)
    try:
        with other.begin() as connection:
            connection.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": daily._LOCK_KEY})
            assert daily.run_daily_jobs(app.state.session_factory, settings) is False
        assert daily.run_daily_jobs(app.state.session_factory, settings) is True  # released
    finally:
        other.dispose()
