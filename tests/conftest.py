"""
Shared pytest fixtures for TankIQ.

Every test runs against its own temporary SQLite file, so the real
database in data/ is never read, modified or deleted by the test suite.
"""

import pytest

import app.database as database

REAL_DATABASE_PATH = database.DATABASE_PATH


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    """
    Point the database module at a fresh temporary file for each test.

    Yields:
        Path: Location of the temporary database file.
    """
    db_path = tmp_path / "test_fuel_log.db"
    monkeypatch.setattr(database, "DATABASE_PATH", db_path)
    database.init_db()

    # Safety net: fail loudly if anything still resolves to the real DB.
    assert database._resolve_db_path(None) != REAL_DATABASE_PATH

    yield db_path
