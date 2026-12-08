"""
TankIQ Energy Tests

A car runs on fuel or electricity (app/energy.py). Entries are generic (an
amount and a price per unit); the car's energy type says what they mean, which
units fit, and how much one entry can be.
"""

from datetime import date
from typing import get_args

import pytest
from alembic import command

from app.db import _alembic_config, create_db_engine, run_migrations
from app.energy import ELECTRIC, ENERGY_TYPES, FUEL, MAX_AMOUNT, Energy
from app.models import VehicleSettings
from app.seed import demo_charges, demo_entries, reset_demo
from tests.conftest import first_car, put_first_car

# Fixtures (tests/conftest.py): `client` is signed in as dummy1, on its own test database.

EV = {"name": "City EV", "energy": "electric"}
CHARGE = {"date": "2025-03-01", "amount": 42.0, "price_per_unit": 0.64, "distance": 280.0}


def add_car(client, **values) -> int:
    client.get("/vehicles")  # the first car exists, as in the app
    response = client.post("/vehicles", json=values)
    assert response.status_code == 201, response.json()
    return response.json()["id"]


# --- The energy types themselves ---


def test_every_energy_the_api_accepts_has_a_type():
    assert set(get_args(Energy)) == set(ENERGY_TYPES)


@pytest.mark.parametrize("kind", ENERGY_TYPES.values(), ids=lambda kind: kind.key)
def test_each_energy_has_valid_default_units(kind):
    """A car of each kind, sent without units, gets units that suit it."""
    settings = VehicleSettings(name="Car", energy=kind.key)
    assert settings.amount_unit == kind.amount_units[0]
    assert settings.efficiency_unit == kind.efficiency_units[0]


def test_the_api_limit_is_the_largest_of_any_kind():
    assert MAX_AMOUNT == max(FUEL.max_amount, ELECTRIC.max_amount)


# --- Electric cars ---


def test_an_electric_car_gets_kwh_and_kwh_per_100_km(client):
    car = client.get(f"/vehicles/{add_car(client, **EV)}").json()
    assert car["energy"] == "electric"
    assert car["amount_unit"] == "kWh"
    assert car["efficiency_unit"] == "kwh_per_100km"


@pytest.mark.parametrize(
    "car, message",
    [
        ({**EV, "amount_unit": "L"}, "amounts are in kWh"),
        ({**EV, "efficiency_unit": "km_per_l"}, "efficiency is shown in"),
        ({"name": "Van", "amount_unit": "kWh"}, "amounts are in L, gal_us, gal_uk"),
        ({"name": "Van", "efficiency_unit": "km_per_kwh"}, "efficiency is shown in"),
    ],
)
def test_units_must_suit_what_the_car_runs_on(client, car, message):
    client.get("/vehicles")
    response = client.post("/vehicles", json=car)
    assert response.status_code == 422
    assert message in str(response.json())


def test_a_charge_is_stored_in_kwh_and_its_efficiency_is_km_per_kwh(client):
    ev = add_car(client, **EV)
    response = client.post("/entries/", params={"vehicle_id": ev}, json=CHARGE)
    assert response.status_code == 201
    entry = response.json()
    assert entry["amount"] == 42.0
    assert entry["total_cost"] == round(42.0 * 0.64, 2)
    assert entry["km_per_unit"] == round(280.0 / 42.0, 2)

    stats = client.get("/stats/", params={"vehicle_id": ev}).json()["overall_stats"]
    assert stats["total_amount"] == 42.0
    assert stats["average_km_per_unit"] == round(280.0 / 42.0, 2)


# --- Limits per kind of car ---


def test_each_kind_of_car_has_its_own_limit(client):
    """220 is too much for a fuel tank, but a big battery can take 220 kWh."""
    ev = add_car(client, **EV)
    big = {**CHARGE, "amount": 220.0}

    fuel = client.post("/entries/", json=big)
    assert fuel.status_code == 422
    assert fuel.json()["detail"] == "The amount cannot exceed 200 L per fill-up."

    assert client.post("/entries/", params={"vehicle_id": ev}, json=big).status_code == 201


def test_no_car_takes_more_than_the_api_limit(client):
    ev = add_car(client, **EV)
    too_much = {**CHARGE, "amount": MAX_AMOUNT + 1}
    assert client.post("/entries/", params={"vehicle_id": ev}, json=too_much).status_code == 422


def test_bulk_import_skips_rows_over_the_cars_limit(client):
    rows = [CHARGE, {**CHARGE, "amount": 220.0}]
    result = client.post("/entries/bulk", json=rows).json()
    assert result["imported"] == 1
    assert result["skipped"] == [
        {"index": 1, "error": "The amount cannot exceed 200 L per fill-up."}
    ]


# --- Changing what a car runs on ---


def test_what_a_car_runs_on_can_change_while_it_has_no_entries(client):
    car = add_car(client, name="New car")
    response = client.put(f"/vehicles/{car}", json={"name": "New car", "energy": "electric"})
    assert response.status_code == 200
    assert response.json()["amount_unit"] == "kWh"


def test_what_a_car_runs_on_stays_once_it_has_entries(client):
    """Its amounts are litres: they must not turn into kWh."""
    car = add_car(client, name="Old car")
    client.post("/entries/", params={"vehicle_id": car}, json=CHARGE)
    response = client.put(f"/vehicles/{car}", json={"name": "Old car", "energy": "electric"})
    assert response.status_code == 422
    assert response.json()["detail"] == (
        "Old car already has fill-ups, so it stays a fuel car. Add another car for the other kind."
    )
    # Other changes are still fine
    renamed = client.put(f"/vehicles/{car}", json={"name": "Old banger", "energy": "fuel"})
    assert renamed.status_code == 200


# --- Upgrading an existing database ---


def test_existing_cars_become_fuel_cars_and_keep_their_numbers(tmp_path):
    """Migration 0010 renames the columns; the values stay exactly as they were."""
    url = f"sqlite:///{(tmp_path / 'energy.db').as_posix()}"
    engine = create_db_engine(url)
    command.upgrade(_alembic_config(url), "0009")
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO users (username, email, password_hash, created_at, last_seen_at)"
            " VALUES ('owner', 'owner@example.com', 'x',"
            " '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
        )
        conn.exec_driver_sql(
            "INSERT INTO vehicles"
            " (user_id, name, distance_unit, volume_unit, efficiency_unit, currency)"
            " VALUES (1, 'Pickup', 'mi', 'gal_us', 'mpg_us', 'USD')"
        )
        conn.exec_driver_sql(
            "INSERT INTO fuel_entries"
            " (user_id, vehicle_id, date, liters, price_per_liter, distance)"
            " VALUES (1, 1, '2024-11-01', 41.25, 7.12, 612.5)"
        )

    run_migrations(engine, url)

    with engine.connect() as conn:
        car = conn.exec_driver_sql("SELECT energy, amount_unit FROM vehicles").one()
        entry = conn.exec_driver_sql(
            "SELECT amount, price_per_unit, distance FROM fuel_entries"
        ).one()
    engine.dispose()
    assert tuple(car) == ("fuel", "gal_us")
    assert tuple(entry) == (41.25, 7.12, 612.5)


# --- The demo's electric car ---


def test_demo_charges_are_valid_and_span_a_year():
    rows = demo_charges(date(2026, 1, 31))
    dates = [date.fromisoformat(row["date"]) for row in rows]

    assert dates == sorted(dates)
    assert dates[-1] == date(2026, 1, 31)
    assert (dates[-1] - dates[0]).days > 365 - 7
    assert all(18 <= row["amount"] <= 45 for row in rows)
    home = [row for row in rows if row["notes"] is None]
    public = [row for row in rows if row["notes"] == "Fast charger"]
    assert home and public
    assert all(0.6 <= row["price_per_unit"] <= 0.68 for row in home)
    assert all(1.9 <= row["price_per_unit"] <= 2.6 for row in public)
    assert demo_charges(date(2026, 1, 31)) == rows  # the same every time


def _reset(app):
    with app.state.session_factory.begin() as db_session:
        reset_demo(db_session, today=date(2026, 1, 31))


def test_the_demo_has_a_fuel_car_and_an_electric_one(app, anon_client):
    app.state.settings.demo_login = True
    _reset(app)
    anon_client.post("/auth/demo")

    fuel, ev = anon_client.get("/vehicles").json()
    assert (fuel["name"], fuel["energy"], fuel["amount_unit"]) == ("My car", "fuel", "L")
    assert (ev["name"], ev["energy"], ev["amount_unit"]) == ("Electric car", "electric", "kWh")
    assert ev["efficiency_unit"] == "kwh_per_100km"

    charges = anon_client.get(f"/entries/?vehicle_id={ev['id']}").json()
    assert len(charges["entries"]) == len(demo_charges(date(2026, 1, 31)))
    assert 6 <= charges["overall_stats"]["average_km_per_unit"] <= 7
    # The first car, shown when no car is chosen, is still the fuel one
    fill_ups = anon_client.get("/entries/").json()["entries"]
    assert len(fill_ups) == len(demo_entries(date(2026, 1, 31)))


def test_reset_demo_puts_back_a_first_car_a_visitor_made_electric(app, anon_client):
    """Its energy can only change while it is empty, so the reset empties it first."""
    app.state.settings.demo_login = True
    _reset(app)
    anon_client.post("/auth/demo")
    # Visitors cannot delete everything at once (that needs the password), but
    # can delete the entries one by one
    for entry in anon_client.get("/entries/").json()["entries"]:
        anon_client.delete(f"/entries/{entry['id']}")
    put_first_car(anon_client, {"name": "Visitor EV", "energy": "electric"})
    anon_client.post(
        "/entries/",
        json={"date": "2026-01-30", "amount": 30, "price_per_unit": 0.6, "distance": 200},
    )
    assert first_car(anon_client).json()["energy"] == "electric"

    _reset(app)

    fuel, ev = anon_client.get("/vehicles").json()
    assert (fuel["name"], fuel["energy"]) == ("My car", "fuel")
    assert ev["energy"] == "electric"
