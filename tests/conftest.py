"""
Shared pytest fixtures for TankIQ.

Every test gets its own application, built by create_app() with settings that
point at an empty test database, so the real database is never read, modified
or deleted by the test suite.

The test database is a temporary SQLite file, unless TANKIQ_TEST_DATABASE_URL
names another one (CI sets it to a PostgreSQL server). That database is wiped
before every test, so its name must contain "test".
"""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.config import Settings
from app.rate_limit import limiter
from app.repositories import FuelEntryRepository
from app.server import create_app
from app.tables import Base

TEST_DATABASE_URL = os.environ.get("TANKIQ_TEST_DATABASE_URL")


def _wipe(database_url: str) -> None:
    """Drop every table the app or its migrations create."""
    engine = create_engine(database_url)
    with engine.begin() as connection:
        Base.metadata.drop_all(connection)
        connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
    engine.dispose()


@pytest.fixture
def database_url(tmp_path):
    """URL of an empty database for one test."""
    if TEST_DATABASE_URL:
        name = make_url(TEST_DATABASE_URL).database or ""
        assert "test" in name, f"refusing to wipe {name!r}: test database names contain 'test'"
        _wipe(TEST_DATABASE_URL)
        return TEST_DATABASE_URL
    return f"sqlite:///{(tmp_path / 'test_fuel_log.db').as_posix()}"


@pytest.fixture
def settings(database_url):
    """Settings for the test database; tables are created directly, not migrated."""
    return Settings(database_url=database_url, auto_migrate=False, rate_limit=True)


@pytest.fixture
def app(settings):
    """A fresh application with empty tables."""
    application = create_app(settings)
    Base.metadata.create_all(application.state.engine)
    # Rate-limit counters live in memory; start every test with a clean slate.
    limiter.reset()
    yield application
    application.state.engine.dispose()


@pytest.fixture
def client(app):
    """HTTP client for the test application (runs its startup and shutdown)."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def session(app):
    """A database session on the test database, for checking stored data directly."""
    with app.state.session_factory() as db_session:
        yield db_session


@pytest.fixture
def repository(session):
    """The fuel entry repository on the test database."""
    return FuelEntryRepository(session)
