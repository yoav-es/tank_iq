"""
TankIQ Tests: More Than One Car

An account has one or more cars, and every fill-up belongs to one of them.
Entry routes work on the car named by ?vehicle_id= (the first car without it).
Another user's car is never reachable, and the database itself refuses an
entry linked to one.
"""

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from app.db import _alembic_config, create_db_engine, run_migrations
from app.models import MAX_VEHICLES
from app.seed import reset_demo
from app.tables import FuelEntry
from tests.conftest import TEST_DATABASE_URL, TEST_PASSWORD, add_car

# Fixtures (tests/conftest.py): `client` is signed in as dummy1, on its own test database.

FILL_UP = {"date": "2025-03-01", "amount": 40.0, "price_per_unit": 7.0, "distance": 600.0}
VAN = {"name": "Van", "distance_unit": "km", "amount_unit": "L", "efficiency_unit": "km_per_l"}


def new_car(client, **values) -> int:
    """Add a car after the account's first, as the app does (it lists the cars first)."""
    client.get("/vehicles")
    response = client.post("/vehicles", json={**VAN, **values})
    assert response.status_code == 201
    return response.json()["id"]


def first_car(client) -> int:
    return client.get("/vehicles").json()[0]["id"]


@pytest.fixture
def client_b(app, make_user, sign_in):
    """A second user (dummy2), signed in at the same time as `client`."""
    with TestClient(app) as test_client:
        yield sign_in(test_client, make_user("dummy2"))


# --- The list of cars ---


def test_an_account_starts_with_one_car(client):
    cars = client.get("/vehicles").json()
    assert [car["name"] for car in cars] == ["My car"]
    # Asking again does not add another
    assert client.get("/vehicles").json() == cars


def test_cars_can_be_added_read_and_renamed(client):
    van = new_car(client)
    assert [car["name"] for car in client.get("/vehicles").json()] == ["My car", "Van"]
    assert client.get(f"/vehicles/{van}").json()["name"] == "Van"

    response = client.put(f"/vehicles/{van}", json={**VAN, "name": "Work van"})
    assert response.status_code == 200
    assert client.get(f"/vehicles/{van}").json()["name"] == "Work van"


def test_a_car_added_first_is_the_first_car(client):
    """An account that adds a car before anything asked for one gets no extra default car."""
    response = client.post("/vehicles", json=VAN)
    assert [car["name"] for car in client.get("/vehicles").json()] == ["Van"]
    assert first_car(client) == response.json()["id"]


def test_the_number_of_cars_is_limited(client):
    first_car(client)
    for n in range(MAX_VEHICLES - 1):
        new_car(client, name=f"Car {n}")
    response = client.post("/vehicles", json=VAN)
    assert response.status_code == 422
    assert f"up to {MAX_VEHICLES} cars" in response.json()["detail"]


def test_an_unknown_car_is_not_found(client):
    assert client.get("/vehicles/999").status_code == 404
    assert client.put("/vehicles/999", json=VAN).status_code == 404
    assert client.get("/entries/", params={"vehicle_id": 999}).status_code == 404


def test_cars_need_sign_in(anon_client):
    assert anon_client.get("/vehicles").status_code == 401
    assert anon_client.post("/vehicles", json=VAN).status_code == 401
    assert anon_client.get("/vehicles/1").status_code == 401


# --- Each car has its own fill-ups ---


def test_fill_ups_belong_to_the_car_they_were_added_to(client):
    first = first_car(client)
    van = new_car(client)
    mine = client.post("/entries/", json=FILL_UP).json()  # no vehicle_id: the first car
    vans = client.post("/entries/", params={"vehicle_id": van}, json=FILL_UP).json()

    assert mine["vehicle_id"] == first
    assert vans["vehicle_id"] == van
    assert [e["id"] for e in client.get("/entries/").json()["entries"]] == [mine["id"]]
    listed = client.get("/entries/", params={"vehicle_id": van}).json()["entries"]
    assert [e["id"] for e in listed] == [vans["id"]]


def test_an_entry_is_reached_only_through_its_own_car(client):
    van = new_car(client)
    entry = client.post("/entries/", json=FILL_UP).json()  # the first car's
    on_van = {"vehicle_id": van}
    assert client.get(f"/entries/{entry['id']}", params=on_van).status_code == 404
    assert client.put(f"/entries/{entry['id']}", params=on_van, json=FILL_UP).status_code == 404
    assert client.delete(f"/entries/{entry['id']}", params=on_van).status_code == 404
    assert client.get(f"/entries/{entry['id']}").status_code == 200


def test_statistics_import_export_and_purge_are_per_car(client):
    van = new_car(client)
    on_van = {"vehicle_id": van}
    client.post("/entries/", json=FILL_UP)
    imported = client.post("/entries/bulk", params=on_van, json=[FILL_UP, FILL_UP]).json()
    assert imported["imported"] == 2

    assert client.get("/stats/").json()["overall_stats"]["entry_count"] == 1
    assert client.get("/stats/", params=on_van).json()["overall_stats"]["entry_count"] == 2
    assert client.get("/entries/export/", params=on_van).text.count(FILL_UP["date"]) == 2

    purge = client.request("DELETE", "/entries/", params=on_van, json={"password": TEST_PASSWORD})
    assert purge.status_code == 204
    assert client.get("/entries/", params=on_van).json()["entries"] == []
    assert len(client.get("/entries/").json()["entries"]) == 1  # the other car's stays


def test_odometer_readings_are_checked_per_car(client):
    """Two cars, two odometers: a low reading on one is not compared with the other."""
    van = new_car(client)
    client.post("/entries/", json={**FILL_UP, "odometer": 80000.0})
    response = client.post(
        "/entries/",
        params={"vehicle_id": van},
        json={**FILL_UP, "date": "2025-03-05", "odometer": 12000.0},
    )
    assert response.status_code == 201


def test_odometer_messages_use_the_cars_own_unit(client):
    """The first car in km, the second in miles: each message uses its car's unit."""
    pickup = new_car(client, name="Pickup", distance_unit="mi")
    on_pickup = {"vehicle_id": pickup}
    client.post("/entries/", params=on_pickup, json={**FILL_UP, "odometer": 16093.44})
    response = client.post(
        "/entries/",
        params=on_pickup,
        json={**FILL_UP, "date": "2025-03-05", "odometer": 15000.0},
    )
    assert "higher than 10,000 mi" in response.json()["detail"]


# --- Deleting a car ---


def test_deleting_a_car_deletes_its_fill_ups_only(client, session):
    van = new_car(client)
    client.post("/entries/", json=FILL_UP)
    client.post("/entries/", params={"vehicle_id": van}, json=FILL_UP)

    response = client.request("DELETE", f"/vehicles/{van}", json={"password": TEST_PASSWORD})
    assert response.status_code == 204
    assert client.get(f"/vehicles/{van}").status_code == 404
    assert session.query(FuelEntry).filter_by(vehicle_id=van).count() == 0
    assert len(client.get("/entries/").json()["entries"]) == 1


def test_deleting_a_car_needs_the_password(client):
    van = new_car(client)
    response = client.request("DELETE", f"/vehicles/{van}", json={"password": "wrong password!"})
    assert response.status_code == 403
    assert client.get(f"/vehicles/{van}").status_code == 200


def test_the_last_car_cannot_be_deleted(client):
    only = first_car(client)
    response = client.request("DELETE", f"/vehicles/{only}", json={"password": TEST_PASSWORD})
    assert response.status_code == 422
    assert "only car" in response.json()["detail"]


# --- Another user's car ---


def test_another_users_car_is_not_found(client, client_b):
    """404, not 403: the answer does not even reveal that the car exists."""
    theirs = new_car(client_b)
    new_car(client)  # so a delete is not refused as "the last car" first
    assert client.get(f"/vehicles/{theirs}").status_code == 404
    assert client.put(f"/vehicles/{theirs}", json={**VAN, "name": "Mine now"}).status_code == 404
    deleted = client.request("DELETE", f"/vehicles/{theirs}", json={"password": TEST_PASSWORD})
    assert deleted.status_code == 404
    assert client_b.get(f"/vehicles/{theirs}").json()["name"] == "Van"


@pytest.mark.parametrize(
    "method, path",
    [
        ("GET", "/entries/"),
        ("POST", "/entries/"),
        ("POST", "/entries/bulk"),
        ("GET", "/entries/export/"),
        ("GET", "/stats/"),
        ("DELETE", "/entries/"),
    ],
)
def test_entries_cannot_be_reached_through_another_users_car(client, client_b, method, path):
    """Naming someone else's car in ?vehicle_id= neither reads nor writes their log."""
    theirs = first_car(client_b)
    client_b.post("/entries/", json=FILL_UP)
    body = {"POST": [FILL_UP] if path.endswith("bulk") else FILL_UP}.get(method)
    if method == "DELETE":
        body = {"password": TEST_PASSWORD}

    response = client.request(method, path, params={"vehicle_id": theirs}, json=body)

    assert response.status_code == 404
    assert len(client_b.get("/entries/").json()["entries"]) == 1


def test_the_database_refuses_an_entry_on_another_users_car(session, user, make_user):
    """
    Even code that skipped the repository could not do it: the entry's
    (vehicle_id, user_id) must be a car of that same user.
    """
    other = make_user("dummy2")
    their_car = add_car(session, other.id)
    session.add(
        FuelEntry(
            user_id=user.id,
            vehicle_id=their_car.id,
            date=date(2025, 3, 1),
            amount=40,
            price_per_unit=7,
            distance=600,
        )
    )
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


# --- Export and demo ---


def test_account_export_has_every_car_and_its_fill_ups(client):
    first = first_car(client)
    van = new_car(client)
    client.post("/entries/", json=FILL_UP)
    client.post("/entries/", params={"vehicle_id": van}, json=FILL_UP)

    export = client.get("/account/export").json()
    assert [car["id"] for car in export["vehicles"]] == [first, van]
    assert sorted(entry["vehicle_id"] for entry in export["entries"]) == [first, van]


def test_reset_demo_removes_the_cars_visitors_added(app, anon_client):
    app.state.settings.demo_login = True
    with app.state.session_factory.begin() as db_session:
        reset_demo(db_session, today=date(2026, 1, 31))
    anon_client.post("/auth/demo")
    entries = len(anon_client.get("/entries/").json()["entries"])
    anon_client.post("/vehicles", json=VAN)

    with app.state.session_factory.begin() as db_session:
        reset_demo(db_session, today=date(2026, 1, 31))

    assert [car["name"] for car in anon_client.get("/vehicles").json()] == [
        "My car",
        "Electric car",
    ]
    assert len(anon_client.get("/entries/").json()["entries"]) == entries


# --- Upgrading an existing database ---


def test_existing_entries_are_given_to_their_users_first_car(tmp_path):
    """
    Migration 0009: a user with a car keeps it and their entries go to it; a
    user with entries but no car gets the default one; a user with neither
    gets nothing yet (the app creates the car when it is first asked for).
    """
    url = f"sqlite:///{(tmp_path / 'cars.db').as_posix()}"
    engine = create_db_engine(url)
    command.upgrade(_alembic_config(url), "0008")
    with engine.begin() as conn:
        for name in ("has_car", "no_car", "no_entries"):
            conn.exec_driver_sql(
                "INSERT INTO users (username, email, password_hash, created_at, last_seen_at)"
                f" VALUES ('{name}', '{name}@example.com', 'x',"
                " '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
            )
        conn.exec_driver_sql(
            "INSERT INTO vehicles"
            " (user_id, name, distance_unit, volume_unit, efficiency_unit, currency)"
            " VALUES (1, 'Pickup', 'mi', 'gal_us', 'mpg_us', 'USD')"
        )
        conn.exec_driver_sql(
            "INSERT INTO fuel_entries (user_id, date, liters, price_per_liter, distance)"
            " VALUES (1, '2024-11-01', 50, 1.5, 800), (2, '2024-11-02', 20, 1.5, 300)"
        )

    run_migrations(engine, url)

    with engine.connect() as conn:
        cars = conn.exec_driver_sql(
            "SELECT u.username, v.name FROM vehicles v JOIN users u ON u.id = v.user_id"
            " ORDER BY u.id"
        ).all()
        linked = conn.exec_driver_sql(
            "SELECT u.username, v.name FROM fuel_entries e"
            " JOIN vehicles v ON v.id = e.vehicle_id AND v.user_id = e.user_id"
            " JOIN users u ON u.id = e.user_id ORDER BY e.id"
        ).all()
    engine.dispose()
    assert cars == [("has_car", "Pickup"), ("no_car", "My car")]
    assert linked == [("has_car", "Pickup"), ("no_car", "My car")]


@pytest.mark.skipif(
    not TEST_DATABASE_URL, reason="needs PostgreSQL: SQLite ignores row locks and has one writer"
)
def test_first_requests_at_the_same_time_create_one_car(app, make_user, sign_in):
    """A new account's first requests, sent together, create one default car, not one each."""
    owner = make_user("dummy3")
    clients = [sign_in(TestClient(app), owner) for _ in range(6)]
    start = threading.Barrier(len(clients))

    def first_request(test_client):
        start.wait()  # all requests leave at once
        return test_client.get("/vehicles").status_code

    with ThreadPoolExecutor(len(clients)) as pool:
        codes = list(pool.map(first_request, clients))
    assert codes == [200] * len(clients)
    assert len(clients[0].get("/vehicles").json()) == 1


def test_a_full_car_refuses_more_entries(client, monkeypatch):
    """Each car holds a limited number of entries; adding past it is a clear 422."""
    monkeypatch.setattr("app.dependencies.MAX_ENTRIES_PER_CAR", 2)
    assert client.post("/entries/", json=FILL_UP).status_code == 201
    assert client.post("/entries/", json={**FILL_UP, "date": "2025-03-08"}).status_code == 201
    response = client.post("/entries/", json={**FILL_UP, "date": "2025-03-15"})
    assert response.status_code == 422
    assert "can hold up to 2 entries" in response.json()["detail"]


def test_import_fills_a_car_up_to_its_limit_and_skips_the_rest(client, monkeypatch):
    monkeypatch.setattr("app.dependencies.MAX_ENTRIES_PER_CAR", 2)
    rows = [{**FILL_UP, "date": f"2025-03-0{day}"} for day in (1, 2, 3)]
    result = client.post("/entries/bulk", json=rows).json()
    assert result["imported"] == 2
    assert [s["index"] for s in result["skipped"]] == [2]
    assert "can hold up to 2 entries" in result["skipped"][0]["error"]
