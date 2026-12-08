"""
TankIQ Vehicle Tests

The user's vehicle: its name and the units and currency the app shows. Entries
stay in km, litres and price per litre whatever the units.
"""

import pytest
from fastapi.testclient import TestClient

from tests.conftest import first_car, put_first_car

# The `client` fixture (tests/conftest.py) is an app with its own temporary database.

DEFAULTS = {
    "name": "My car",
    "energy": "fuel",
    "distance_unit": "km",
    "amount_unit": "L",
    "efficiency_unit": "km_per_l",
    "currency": "ILS",
}
US_CAR = {
    "name": "Pickup",
    "energy": "fuel",
    "distance_unit": "mi",
    "amount_unit": "gal_us",
    "efficiency_unit": "mpg_us",
    "currency": "USD",
}


def test_an_account_starts_with_the_default_vehicle(client):
    """What the app showed before vehicles existed: km, litres, km/L and shekels."""
    first = first_car(client)
    assert first.status_code == 200
    assert {k: v for k, v in first.json().items() if k != "id"} == DEFAULTS
    # Asking again gives the same vehicle, not a new one
    assert first_car(client).json()["id"] == first.json()["id"]


def test_units_and_currency_can_be_changed(client):
    response = put_first_car(client, US_CAR)
    assert response.status_code == 200
    assert {k: v for k, v in first_car(client).json().items() if k != "id"} == US_CAR


def test_changing_units_does_not_change_stored_entries(client):
    """Entries are stored in km and litres; the units only change how they are shown."""
    entry = client.post(
        "/entries/",
        json={"date": "2025-01-01", "distance": 612.5, "amount": 41.2, "price_per_unit": 7.05},
    ).json()
    put_first_car(client, US_CAR)
    again = client.get(f"/entries/{entry['id']}").json()
    assert again == entry


def test_name_is_trimmed_and_required(client):
    response = put_first_car(client, {**DEFAULTS, "name": "  Family car  "})
    assert response.json()["name"] == "Family car"
    assert put_first_car(client, {**DEFAULTS, "name": "   "}).status_code == 422


@pytest.mark.parametrize(
    "field, value",
    [
        ("distance_unit", "furlongs"),
        ("amount_unit", "barrel"),
        ("efficiency_unit", "km_per_gal"),
        ("currency", "usd"),  # ISO codes are upper case
        ("currency", "DOLLAR"),
        ("name", "x" * 61),
    ],
)
def test_unknown_units_and_bad_currencies_are_rejected(client, field, value):
    assert put_first_car(client, {**DEFAULTS, field: value}).status_code == 422


def test_each_user_has_their_own_vehicle(client, app, make_user, sign_in):
    put_first_car(client, US_CAR)
    with TestClient(app) as other:
        sign_in(other, make_user("dummy2"))
        assert first_car(other).json()["currency"] == "ILS"


def test_vehicle_needs_sign_in(anon_client):
    assert anon_client.get("/vehicles/1").status_code == 401
    assert anon_client.put("/vehicles/1", json=DEFAULTS).status_code == 401


def test_odometer_messages_use_the_users_distance_unit(client):
    """Readings are stored in km; a driver who uses miles reads the message in miles."""
    put_first_car(client, US_CAR)
    client.post(
        "/entries/",
        json={
            "date": "2025-01-10",
            "distance": 500.0,
            "odometer": 16093.44,  # 10,000 miles
            "amount": 40.0,
            "price_per_unit": 1.0,
        },
    )
    response = client.post(
        "/entries/",
        json={"date": "2025-01-20", "odometer": 15000.0, "amount": 40.0, "price_per_unit": 1.0},
    )
    assert response.status_code == 422
    assert "higher than 10,000 mi" in response.json()["detail"]


def test_account_export_includes_the_vehicle(client):
    put_first_car(client, US_CAR)
    export = client.get("/account/export").json()
    assert export["vehicles"][0]["name"] == "Pickup"
    assert export["vehicles"][0]["currency"] == "USD"
