"""
TankIQ Money Tests

Amounts and prices are exact decimals (NUMERIC in the database, Decimal in
Python), so a total is what the pump prints, and the migration from floats
keeps every stored value as it was.
"""

from decimal import Decimal

from alembic import command
from sqlalchemy import select

from app.db import _alembic_config, create_db_engine, run_migrations
from app.tables import FuelEntry

FILL_UP = {"date": "2025-03-01", "distance": 450.0}


def test_a_total_is_rounded_like_the_pump(client):
    """30.5 L at 7.97 is 243.085: the pump prints 243.09. As floats the product is
    243.08499999999998, which rounded to 243.08 before amounts were exact."""
    response = client.post("/entries/", json={**FILL_UP, "amount": 30.5, "price_per_unit": 7.97})
    assert response.status_code == 201
    assert response.json()["total_cost"] == 243.09


def test_amounts_and_prices_come_back_as_sent(client):
    """Sent and returned as ordinary JSON numbers, with nothing gained or lost."""
    sent = {**FILL_UP, "amount": 42.401, "price_per_unit": 7.52}
    entry = client.post("/entries/", json=sent).json()
    assert (entry["amount"], entry["price_per_unit"], entry["total_cost"]) == (42.401, 7.52, 318.86)


def test_input_is_kept_to_a_millionth(client):
    """10 US gallons arrive from the browser as 37.854117840000004 L: the float
    noise past a millionth of a litre is dropped."""
    sent = {**FILL_UP, "amount": 37.854117840000004, "price_per_unit": 7.7}
    assert client.post("/entries/", json=sent).json()["amount"] == 37.854118


def test_period_and_overall_totals_add_up_exactly(client):
    """Three 0.1 kWh top-ups are 0.3 kWh, not 0.30000000000000004."""
    for day in ("2025-03-01", "2025-03-02", "2025-03-03"):
        client.post(
            "/entries/", json={"date": day, "amount": 0.1, "price_per_unit": 0.1, "distance": 1.0}
        )
    stats = client.get("/stats/").json()
    assert stats["overall_stats"]["total_amount"] == 0.3
    assert stats["monthly_stats"][0]["total_amount"] == 0.3


def test_stored_floats_keep_their_values_when_the_columns_become_exact(database_url):
    """Migration 0011 changes the column type only: 39.23 stays 39.23."""
    engine = create_db_engine(database_url)
    command.upgrade(_alembic_config(database_url), "0010")
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO users (username, email, password_hash, created_at, last_seen_at)"
            " VALUES ('owner', 'owner@example.com', 'x',"
            " '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
        )
        conn.exec_driver_sql(
            "INSERT INTO vehicles"
            " (user_id, name, distance_unit, amount_unit, efficiency_unit, currency, energy)"
            " VALUES (1, 'Car', 'km', 'L', 'km_per_l', 'ILS', 'fuel')"
        )
        conn.exec_driver_sql(
            "INSERT INTO fuel_entries (user_id, vehicle_id, date, amount, price_per_unit, distance)"
            " VALUES (1, 1, '2026-06-20', 39.23, 7.7, 727.4),"
            " (1, 1, '2026-12-05', 42.401, 7.52, 722.9)"
        )

    run_migrations(engine, database_url)

    with engine.connect() as conn:
        rows = conn.execute(
            select(FuelEntry.amount, FuelEntry.price_per_unit).order_by(FuelEntry.date)
        ).all()
    engine.dispose()
    assert [tuple(row) for row in rows] == [
        (Decimal("39.23"), Decimal("7.7")),
        (Decimal("42.401"), Decimal("7.52")),
    ]


def test_exported_amounts_read_as_written(client):
    """No trailing zeros or exponents in the CSV: 40 and 7.7, not 40.000000 or 4E+1."""
    client.post("/entries/", json={**FILL_UP, "amount": 40, "price_per_unit": 7.7})
    row = client.get("/entries/export/").text.splitlines()[1]
    assert row.startswith("2025-03-01,450.0,40,7.7,")
