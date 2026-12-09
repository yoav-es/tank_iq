"""
TankIQ Odometer Tests

Odometer readings per fill-up: the distance worked out from two readings,
readings that must go up with the date, and what happens on edit and import.
"""

import pytest
from fastapi.testclient import TestClient

# The `client` fixture (tests/conftest.py) is an app with its own temporary database.

FILL_UP = {"amount": 40.0, "price_per_unit": 7.0}


def add(client, day: str, **values):
    """POST one fill-up on `day` with the given fields; returns the response."""
    return client.post("/entries/", json={**FILL_UP, "date": day, **values})


def test_reading_is_optional_and_stored(client):
    """A fill-up can have a reading next to its distance, or none at all."""
    with_reading = add(client, "2025-01-01", distance=500.0, odometer=10000.0)
    without = add(client, "2025-01-10", distance=400.0)
    assert with_reading.status_code == 201
    assert with_reading.json()["odometer"] == 10000.0
    assert without.status_code == 201
    assert without.json()["odometer"] is None


def test_distance_is_worked_out_from_the_previous_reading(client):
    """Without a distance, it is this reading minus the latest earlier one, less
    what fill-ups in between (without a reading) already logged."""
    add(client, "2025-01-01", distance=500.0, odometer=10000.0)
    add(client, "2025-01-05", distance=300.0)  # no reading: its 300 km are already counted
    response = add(client, "2025-01-10", odometer=10612.4)
    assert response.status_code == 201
    assert response.json()["distance"] == 312.4
    assert response.json()["km_per_unit"] == round(312.4 / 40, 2)


def test_given_distance_is_kept_next_to_a_reading(client):
    """A distance the user typed is not replaced by the one from the readings."""
    add(client, "2025-01-01", distance=500.0, odometer=10000.0)
    response = add(client, "2025-01-10", distance=590.0, odometer=10612.0)
    assert response.json()["distance"] == 590.0


def test_neither_distance_nor_reading_is_rejected(client):
    response = add(client, "2025-01-01")
    assert response.status_code == 422
    assert "distance driven, or an odometer reading" in response.json()["detail"]


def test_first_reading_needs_a_distance(client):
    """With no earlier reading there is nothing to work the distance out from."""
    response = add(client, "2025-01-01", odometer=10000.0)
    assert response.status_code == 422
    assert "no earlier odometer reading" in response.json()["detail"]


@pytest.mark.parametrize(
    "day, reading, message",
    [
        ("2025-01-20", 9000.0, "higher than 10,000 km"),  # after the reading, but lower
        ("2025-01-20", 10000.0, "higher than 10,000 km"),  # the same reading again
        ("2024-12-20", 11000.0, "lower than 10,000 km"),  # before the reading, but higher
    ],
)
def test_readings_must_go_up_with_the_date(client, day, reading, message):
    add(client, "2025-01-10", distance=500.0, odometer=10000.0)
    response = add(client, day, distance=400.0, odometer=reading)
    assert response.status_code == 422
    assert message in response.json()["detail"]


def test_same_day_fill_ups_are_ordered_by_when_they_were_added(client):
    """A second fill-up on the same day comes after the first."""
    add(client, "2025-01-10", distance=500.0, odometer=10000.0)
    response = add(client, "2025-01-10", odometer=10050.0)
    assert response.status_code == 201
    assert response.json()["distance"] == 50.0


def test_reading_too_far_from_the_previous_one_asks_for_the_distance(client):
    """More than one tank's range between readings means a fill-up is missing."""
    add(client, "2025-01-01", distance=500.0, odometer=10000.0)
    response = add(client, "2025-03-01", odometer=16000.0)
    assert response.status_code == 422
    assert "a fill-up may be missing" in response.json()["detail"]


def test_fill_ups_without_a_reading_in_between_are_counted_once(client):
    """10,000 then 11,000 km, with a 500 km fill-up logged in between without a
    reading: the second reading adds 500 km, not 1,000 (total 1,500, not 2,000)."""
    add(client, "2025-01-01", distance=500.0, odometer=10000.0)
    add(client, "2025-01-10", distance=500.0)
    response = add(client, "2025-01-20", odometer=11000.0)
    assert response.status_code == 201
    assert response.json()["distance"] == 500.0
    total = sum(e["distance"] for e in client.get("/entries/").json()["entries"])
    assert total == 1500.0


def test_fill_ups_in_between_adding_up_to_more_than_the_reading_are_refused(client):
    """The logged distances and the readings disagree: ask instead of guessing."""
    add(client, "2025-01-01", distance=500.0, odometer=10000.0)
    add(client, "2025-01-10", distance=700.0)
    response = add(client, "2025-01-20", odometer=10600.0)
    assert response.status_code == 422
    assert "already add up to 700 km" in response.json()["detail"]


def test_editing_a_fill_up_does_not_count_its_own_distance(client):
    """Re-saving the later reading leaves out its own stored distance."""
    add(client, "2025-01-01", distance=500.0, odometer=10000.0)
    add(client, "2025-01-10", distance=300.0)
    later = add(client, "2025-01-20", odometer=11000.0).json()
    assert later["distance"] == 700.0
    again = client.put(f"/entries/{later['id']}", json={**later, "distance": None})
    assert again.json()["distance"] == 700.0


def test_edit_checks_against_the_other_readings_not_its_own(client):
    """An entry is not compared with its own stored reading, even when its date moves."""
    first = add(client, "2025-01-01", distance=500.0, odometer=10000.0).json()
    second = add(client, "2025-01-10", odometer=10600.0).json()

    # Same values again: fine (it is not "the same reading" as itself)
    same = client.put(f"/entries/{second['id']}", json={**second, "distance": None})
    assert same.status_code == 200
    assert same.json()["distance"] == 600.0

    # Moving the first fill-up after the second, with its old lower reading, is refused
    moved = client.put(f"/entries/{first['id']}", json={**first, "date": "2025-01-20"})
    assert moved.status_code == 422
    assert "higher than 10,600 km" in moved.json()["detail"]


def test_deleting_a_fill_up_keeps_the_next_distance(client):
    """A distance is worked out once, when saved; later changes do not touch it."""
    first = add(client, "2025-01-01", distance=500.0, odometer=10000.0).json()
    second = add(client, "2025-01-10", odometer=10600.0).json()
    client.delete(f"/entries/{first['id']}")
    assert client.get(f"/entries/{second['id']}").json()["distance"] == 600.0


def test_only_the_users_own_readings_count(client, app, make_user, sign_in):
    """Another account's readings are neither compared with nor used for distances."""
    with TestClient(app) as other:
        sign_in(other, make_user("dummy2"))
        add(other, "2025-01-01", distance=500.0, odometer=50000.0)

    # Lower than the other account's reading, and no reading of its own before it
    response = add(client, "2025-01-10", odometer=10000.0)
    assert response.status_code == 422
    assert "no earlier odometer reading" in response.json()["detail"]


def test_bulk_import_stores_readings_and_needs_distances(client):
    """Import keeps readings as given; a row without a distance is skipped."""
    response = client.post(
        "/entries/bulk",
        json=[
            {**FILL_UP, "date": "2025-01-01", "distance": 500.0, "odometer": 10000.0},
            {**FILL_UP, "date": "2025-01-10", "odometer": 10600.0},
        ],
    )
    body = response.json()
    assert body["imported"] == 1
    assert body["skipped"] == [{"index": 1, "error": "Distance is required."}]
    assert client.get("/entries/").json()["entries"][0]["odometer"] == 10000.0


@pytest.mark.parametrize("reading", [-1.0, 2_000_001.0])
def test_unrealistic_readings_are_rejected(client, reading):
    response = add(client, "2025-01-01", distance=500.0, odometer=reading)
    assert response.status_code == 422
