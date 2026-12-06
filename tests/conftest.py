"""
Shared pytest fixtures for TankIQ.

Every test gets its own application, built by create_app() with settings that
point at a temporary SQLite file, so the real database in data/ is never read,
modified or deleted by the test suite.
"""

import pytest
from fastapi.testclient import TestClient

from app.config import DEFAULT_DATABASE_URL, Settings
from app.rate_limit import limiter
from app.repositories import FuelEntryRepository
from app.server import create_app
from app.tables import Base


@pytest.fixture
def settings(tmp_path):
    """Settings for a temporary database; tables are created directly, not migrated."""
    url = f"sqlite:///{(tmp_path / 'test_fuel_log.db').as_posix()}"
    assert url != DEFAULT_DATABASE_URL
    return Settings(database_url=url, auto_migrate=False, rate_limit=True)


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
