"""
TankIQ Database Tests

This module contains integration tests for database-backed FastAPI endpoints.
It verifies CRUD operations, statistics aggregation, and multi-period summaries
using a clean SQLite database file for isolation, plus repository-level
tests and a check that the migrations match the table definitions.
"""

from datetime import date

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory

from app.db import _alembic_config, create_db_engine, run_migrations
from app.tables import Base, FuelEntry
from tests.conftest import TEST_PASSWORD

# Fixtures (tests/conftest.py): `client` is an app with its own temporary
# database, `repository` and `session` work on that same database.

# --- Test Data ---
ENTRY_1 = {
    "date": "2024-11-01",
    "liters": 50.0,
    "price_per_liter": 1.5,
    "distance": 800.0,
    "notes": "Long trip (2024 Nov)",
}
ENTRY_2 = {
    "date": "2024-11-02",
    "liters": 25.0,
    "price_per_liter": 1.6,
    "distance": 300.0,
    "notes": "Short trip (2024 Nov)",
}
ENTRY_3 = {
    "date": "2023-11-15",
    "liters": 10.0,
    "price_per_liter": 1.0,
    "distance": 100.0,
    "notes": "Annual entry (2023 Nov)",
}
ENTRY_4 = {
    "date": "2024-12-05",
    "liters": 40.0,
    "price_per_liter": 2.0,
    "distance": 600.0,
    "notes": "Next month (2024 Dec)",
}
ALL_ENTRIES = [ENTRY_1, ENTRY_2, ENTRY_3, ENTRY_4]


# --- Tests ---
def test_list_entries_empty(client):
    """Verify that GET /entries returns empty list and zeroed stats when DB is empty."""
    response = client.get("/entries/")
    assert response.status_code == 200
    data = response.json()
    assert data["entries"] == []
    stats = data["overall_stats"]
    assert stats["entry_count"] == 0
    assert stats["total_distance"] == 0.0
    assert stats["average_km_per_liter"] == 0.0


@pytest.mark.parametrize(
    "entry,expected_cost,expected_kmpl",
    [
        (ENTRY_1, 75.0, 16.0),
        (ENTRY_2, 40.0, 12.0),
        (ENTRY_3, 10.0, 10.0),
        (ENTRY_4, 80.0, 15.0),
    ],
)
def test_create_entry_parametrized(client, entry, expected_cost, expected_kmpl):
    """Verify that POST /entries creates entries with correct calculated fields."""
    response = client.post("/entries/", json=entry)
    assert response.status_code == 201
    data = response.json()
    assert data["liters"] == entry["liters"]
    assert data["total_cost"] == pytest.approx(expected_cost)
    assert data["km_per_liter"] == pytest.approx(expected_kmpl)


@pytest.mark.parametrize(
    "entries,expected_count,expected_liters,expected_distance,expected_cost,expected_kmpl",
    [
        ([ENTRY_1, ENTRY_2], 2, 75.0, 1100.0, 115.0, 14.67),
        (ALL_ENTRIES, 4, 125.0, 1800.0, 205.0, 14.40),
    ],
)
def test_stats_counts(
    client,
    entries,
    expected_count,
    expected_liters,
    expected_distance,
    expected_cost,
    expected_kmpl,
):
    """Verify that GET /stats returns correct overall statistics for different sets of entries."""
    for e in entries:
        client.post("/entries/", json=e)
    response = client.get("/stats/")
    assert response.status_code == 200
    overall = response.json()["overall_stats"]
    assert overall["entry_count"] == expected_count
    assert overall["total_liters"] == pytest.approx(expected_liters)
    assert overall["total_distance"] == pytest.approx(expected_distance)
    assert overall["total_cost"] == pytest.approx(expected_cost)
    assert overall["average_km_per_liter"] == pytest.approx(expected_kmpl, rel=1e-2)


def test_get_detailed_stats_empty(client):
    """Verify that GET /stats returns zeroed stats when DB is empty."""
    response = client.get("/stats/")
    assert response.status_code == 200
    data = response.json()
    overall = data["overall_stats"]
    assert overall["entry_count"] == 0
    assert overall["total_liters"] == 0.0
    assert data["monthly_stats"] == []
    assert data["yearly_stats"] == []


def test_get_detailed_stats_multi_period(client):
    """Verify that GET /stats returns correct monthly and yearly aggregations."""
    for entry in ALL_ENTRIES:
        client.post("/entries/", json=entry)
    response = client.get("/stats/")
    assert response.status_code == 200
    data = response.json()
    overall = data["overall_stats"]
    assert overall["entry_count"] == 4
    assert overall["total_liters"] == 125.0
    assert overall["total_distance"] == 1800.0
    assert overall["total_cost"] == 205.0
    assert overall["average_km_per_liter"] == pytest.approx(14.40, rel=1e-2)

    monthly = sorted(data["monthly_stats"], key=lambda x: x["period_label"])
    assert [m["period_label"] for m in monthly] == ["2023-11", "2024-11", "2024-12"]

    yearly = sorted(data["yearly_stats"], key=lambda x: x["period_label"])
    assert [y["period_label"] for y in yearly] == ["2023", "2024"]


def _stored_entry(**overrides) -> FuelEntry:
    values = {
        "date": date(2024, 11, 1),
        "liters": 50.0,
        "price_per_liter": 1.5,
        "distance": 800.0,
        "notes": "Trip",
    }
    return FuelEntry(**{**values, **overrides})


def test_delete_all_removes_rows(repository, session):
    """delete_all removes every row and reports how many."""
    repository.add_many([_stored_entry(), _stored_entry(date=date(2024, 11, 2))])
    session.commit()

    assert repository.delete_all() == 2
    session.commit()
    assert repository.list() == []


def test_delete_all_on_empty_db(repository):
    """delete_all works safely when the table is already empty."""
    assert repository.delete_all() == 0
    assert repository.list() == []


def test_list_filters_by_inclusive_date_range_newest_first(repository):
    """list() keeps both boundary dates and orders newest first."""
    repository.add_many(
        [
            _stored_entry(date=date(2024, 10, 31)),
            _stored_entry(date=date(2024, 11, 1)),
            _stored_entry(date=date(2024, 11, 30)),
            _stored_entry(date=date(2024, 12, 1)),
        ]
    )
    entries = repository.list(start_date=date(2024, 11, 1), end_date=date(2024, 11, 30))
    assert [e.date for e in entries] == [date(2024, 11, 30), date(2024, 11, 1)]


def test_purge_endpoint_resets_api_stats(client):
    """DELETE /entries/ empties the log and the statistics."""
    client.post("/entries/", json=ENTRY_1)
    assert client.get("/stats/").json()["overall_stats"]["entry_count"] == 1

    assert (
        client.request("DELETE", "/entries/", json={"password": TEST_PASSWORD}).status_code == 204
    )
    assert client.get("/stats/").json()["overall_stats"]["entry_count"] == 0


def test_missing_entry_returns_404(client):
    """Reading, updating or deleting an unknown ID is a 404, not a 500."""
    assert client.get("/entries/999").status_code == 404
    assert client.put("/entries/999", json=ENTRY_1).status_code == 404
    assert client.delete("/entries/999").status_code == 404


# --- Migrations ---


def test_migrations_match_table_definitions(database_url):
    """
    Running every migration produces the schema declared in app/tables.py
    (on the test database: SQLite locally, PostgreSQL in CI).
    Fails when a table is changed without adding a migration.
    """
    engine = create_db_engine(database_url)
    run_migrations(engine, database_url)

    with engine.connect() as connection:
        differences = compare_metadata(MigrationContext.configure(connection), Base.metadata)
    engine.dispose()

    assert differences == []


@pytest.mark.parametrize("empty_version_table", [False, True])
def test_pre_migration_database_is_adopted(tmp_path, empty_version_table):
    """
    A database created by the old init_db (no migration history) keeps its rows:
    it is stamped as the baseline and only the newer migrations run.
    Also when an alembic command already created an empty version table.
    """
    url = f"sqlite:///{(tmp_path / 'legacy.db').as_posix()}"
    engine = create_db_engine(url)
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "CREATE TABLE fuel_entries (id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL,"
            " liters REAL NOT NULL, price_per_liter REAL NOT NULL, distance REAL NOT NULL,"
            " notes TEXT)"
        )
        conn.exec_driver_sql(
            "INSERT INTO fuel_entries (date, liters, price_per_liter, distance)"
            " VALUES ('2024-11-01', 50, 1.5, 800)"
        )
        if empty_version_table:
            conn.exec_driver_sql("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")

    run_migrations(engine, url)

    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT COUNT(*) FROM fuel_entries").scalar() == 1
        version = conn.exec_driver_sql("SELECT version_num FROM alembic_version").scalar()
    assert version == ScriptDirectory.from_config(_alembic_config(url)).get_current_head()

    # With no account to give it to, the old entry gets an owner that cannot sign in
    with engine.connect() as conn:
        owner = conn.exec_driver_sql(
            "SELECT u.username, u.password_hash"
            " FROM fuel_entries e JOIN users u ON u.id = e.user_id"
        ).one()
    engine.dispose()
    assert owner == ("unclaimed", "!")


def test_existing_entries_are_given_to_the_first_account(tmp_path):
    """Upgrading a database with accounts gives the existing entries to the first one."""
    url = f"sqlite:///{(tmp_path / 'accounts.db').as_posix()}"
    engine = create_db_engine(url)
    command.upgrade(_alembic_config(url), "0003")
    with engine.begin() as conn:
        for name in ("first", "second"):
            conn.exec_driver_sql(
                "INSERT INTO users (username, email, password_hash, created_at)"
                f" VALUES ('{name}', '{name}@example.com', 'x', '2026-01-01 00:00:00')"
            )
        conn.exec_driver_sql(
            "INSERT INTO fuel_entries (date, liters, price_per_liter, distance)"
            " VALUES ('2024-11-01', 50, 1.5, 800), ('2024-11-02', 20, 1.5, 300)"
        )

    run_migrations(engine, url)

    with engine.connect() as conn:
        owners = conn.exec_driver_sql(
            "SELECT DISTINCT u.username FROM fuel_entries e JOIN users u ON u.id = e.user_id"
        ).all()
        assert owners == [("first",)]
        assert conn.exec_driver_sql("SELECT COUNT(*) FROM users").scalar() == 2
    engine.dispose()


def test_requests_survive_lost_database_connections(client, app):
    """
    After the database drops its connections (e.g. it restarted), the next
    request still succeeds: dead pooled connections are replaced (pool_pre_ping).
    """
    if app.state.engine.dialect.name != "postgresql":
        pytest.skip("needs a database server that can drop connections (PostgreSQL)")
    assert client.get("/stats/").status_code == 200  # the pool now holds a connection

    killer = create_db_engine(str(app.state.engine.url.render_as_string(hide_password=False)))
    with killer.connect() as conn:
        dropped = conn.exec_driver_sql(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity"
            " WHERE datname = current_database() AND pid <> pg_backend_pid()"
        ).all()
    killer.dispose()
    assert dropped, "expected the app's pooled connection to be dropped"

    assert client.get("/stats/").status_code == 200
