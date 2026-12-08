"""
Shared pytest fixtures for TankIQ.

Every test gets its own application, built by create_app() with settings that
point at an empty test database, so the real database is never read, modified
or deleted by the test suite.

The test database is a temporary SQLite file, unless TANKIQ_TEST_DATABASE_URL
names another one (CI sets it to a PostgreSQL server). That database is wiped
before every test, so its name must contain "test".

Clients: `client` is signed in as the user `dummy1`; `anon_client` is not
signed in. `make_user` and `sign_in` set up more users (isolation tests).
"""

import os
from datetime import timedelta

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

import app.auth
from app.auth import AuthService
from app.config import Settings
from app.dependencies import SESSION_COOKIE
from app.models import DEFAULT_VEHICLE
from app.rate_limit import limiter
from app.repositories import (
    FuelEntryRepository,
    SessionRepository,
    UserRepository,
    VehicleRepository,
)
from app.server import create_app
from app.tables import Base, User, Vehicle

TEST_PASSWORD = "test password 123"

# Argon2 is slow on purpose; the tests create and sign in many users, so they
# use the cheapest settings. The algorithm (Argon2id) is the same.
app.auth._hasher = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)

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


def _auth_service(db_session) -> AuthService:
    return AuthService(UserRepository(db_session), SessionRepository(db_session), timedelta(days=7))


@pytest.fixture
def make_user(app):
    """Create an account: make_user("name") -> User (password TEST_PASSWORD)."""

    def _make_user(username: str) -> User:
        with app.state.session_factory.begin() as db_session:
            return _auth_service(db_session).create_user(
                username, f"{username}@example.com", TEST_PASSWORD
            )

    return _make_user


@pytest.fixture
def sign_in(app):
    """Sign a test client in as a user, as if it had used /auth/login."""

    def _sign_in(test_client: TestClient, user: User) -> TestClient:
        with app.state.session_factory.begin() as db_session:
            new_session = _auth_service(db_session).start_session(user)
        test_client.cookies.set(SESSION_COOKIE, new_session.token)
        return test_client

    return _sign_in


@pytest.fixture
def user(make_user):
    """The signed-in user of `client`."""
    return make_user("dummy1")


@pytest.fixture
def anon_client(app):
    """HTTP client that is not signed in (runs the app's startup and shutdown)."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def client(app, user, sign_in):
    """HTTP client signed in as `user`."""
    with TestClient(app) as test_client:
        yield sign_in(test_client, user)


@pytest.fixture
def session(app):
    """A database session on the test database, for checking stored data directly."""
    with app.state.session_factory() as db_session:
        yield db_session


def add_car(session, user_id: int, name: str = "My car") -> Vehicle:
    """A car for a user, saved to the test database (default units)."""
    car = VehicleRepository(session, user_id).add(
        Vehicle(**DEFAULT_VEHICLE.model_copy(update={"name": name}).model_dump())
    )
    session.commit()
    return car


@pytest.fixture
def vehicle(session, user):
    """A car of `user`, on the test database."""
    return add_car(session, user.id)


@pytest.fixture
def repository(session, user, vehicle):
    """The fuel entry repository of `user`'s car, on the test database."""
    return FuelEntryRepository(session, user.id, vehicle.id)


def first_car(test_client: TestClient):
    """GET the signed-in user's first car (created with the defaults if there is none)."""
    car_id = test_client.get("/vehicles").json()[0]["id"]
    return test_client.get(f"/vehicles/{car_id}")


def put_first_car(test_client: TestClient, json: dict):
    """PUT new settings on the signed-in user's first car."""
    car_id = test_client.get("/vehicles").json()[0]["id"]
    return test_client.put(f"/vehicles/{car_id}", json=json)
