# app/db.py
"""
TankIQ Database Setup

Creates the SQLAlchemy engine (the connection pool) and the session factory,
and applies schema migrations.

Pattern: Unit of Work. A SQLAlchemy Session collects every change made during
one request and writes them in a single transaction: the request either fully
succeeds or changes nothing. The per-request session is provided by
app/dependencies.py.
"""

import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import Engine, create_engine, event, inspect
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.config import BASE_DIR

logger = logging.getLogger(__name__)

# First migration; matches the schema that existed before Alembic was adopted.
BASELINE_REVISION = "0001"


def create_db_engine(database_url: str) -> Engine:
    """
    Create the engine for the given database URL.

    For SQLite: make sure the folder exists, allow use across FastAPI's worker
    threads, and turn on foreign-key enforcement (off by default in SQLite).
    """
    url = make_url(database_url)
    connect_args = {}
    if url.get_backend_name() == "sqlite":
        connect_args["check_same_thread"] = False
        if url.database and url.database != ":memory:":
            Path(url.database).parent.mkdir(parents=True, exist_ok=True)

    # pool_pre_ping: test each pooled connection before use and replace it if
    # it is dead. Without it, the first request after a database restart gets
    # a connection the server has already closed, and fails with a 500.
    engine = create_engine(database_url, connect_args=connect_args, pool_pre_ping=True)

    if url.get_backend_name() == "sqlite":

        @event.listens_for(engine, "connect")
        def _enable_sqlite_foreign_keys(dbapi_connection, _record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def create_session_factory(engine: Engine) -> sessionmaker:
    """
    Session factory bound to the engine.

    expire_on_commit=False keeps loaded objects readable after the commit at
    the end of a request, while the response is being built.
    """
    return sessionmaker(bind=engine, expire_on_commit=False)


def _alembic_config(database_url: str) -> Config:
    """Alembic configuration pointing at this project's migrations."""
    config = Config(str(BASE_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BASE_DIR / "migrations"))
    # ConfigParser treats % as special, so escape it (e.g. in URL-encoded passwords)
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    # Keep the application's logging setup when migrations run from inside the app
    config.attributes["configure_logger"] = False
    return config


def run_migrations(engine: Engine, database_url: str) -> None:
    """
    Bring the database schema up to date.

    A database created before Alembic was adopted already has the baseline
    tables but no version record; it is "stamped" as the baseline first, so
    the migration that would create those tables is skipped instead of failing.
    """
    config = _alembic_config(database_url)
    with engine.connect() as connection:
        has_tables = inspect(connection).has_table("fuel_entries")
        # None when no revision is recorded: the alembic_version table is
        # missing, or empty (some alembic commands create it without a row)
        current = MigrationContext.configure(connection).get_current_revision()
    if has_tables and current is None:
        logger.warning("Existing database without migration history: stamping as baseline.")
        command.stamp(config, BASELINE_REVISION)
    command.upgrade(config, "head")
    logger.info("Database schema is up to date.")
