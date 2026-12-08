"""
TankIQ Data Isolation Tests

The most important guarantee of accounts: a user sees and changes only their
own entries. Two users, A (the `client` fixture, dummy1) and B (dummy2), each
with their own entries; every route is checked from both sides. Visitors who
are not signed in reach no entry route at all.
"""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.repositories import FuelEntryRepository
from app.tables import FuelEntry, User
from tests.conftest import TEST_PASSWORD, add_car

A_ENTRY = {"date": "2024-11-01", "liters": 40.0, "price_per_liter": 1.5, "distance": 600.0}
B_ENTRY = {"date": "2024-11-02", "liters": 20.0, "price_per_liter": 2.0, "distance": 250.0}


@pytest.fixture
def client_b(app, make_user, sign_in):
    """A second user's client (dummy2), signed in at the same time as `client`."""
    with TestClient(app) as test_client:
        yield sign_in(test_client, make_user("dummy2"))


@pytest.fixture
def a_entry_id(client):
    response = client.post("/entries/", json=A_ENTRY)
    assert response.status_code == 201
    return response.json()["id"]


@pytest.fixture
def b_entry_id(client_b):
    response = client_b.post("/entries/", json=B_ENTRY)
    assert response.status_code == 201
    return response.json()["id"]


# --- Not signed in ---


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/entries/"),
        ("POST", "/entries/"),
        ("POST", "/entries/bulk"),
        ("GET", "/entries/export/"),
        ("GET", "/entries/1"),
        ("PUT", "/entries/1"),
        ("DELETE", "/entries/1"),
        ("DELETE", "/entries/"),
        ("GET", "/stats/"),
    ],
)
def test_entry_routes_require_sign_in(anon_client, method, path):
    body = [A_ENTRY] if path.endswith("bulk") else A_ENTRY
    json = body if method in {"POST", "PUT"} else None
    response = anon_client.request(method, path, json=json)
    assert response.status_code == 401
    assert response.json() == {"detail": "Not signed in."}


def test_health_stays_public(anon_client):
    assert anon_client.get("/health").status_code == 200


# --- Reading ---


def test_each_user_lists_only_their_own_entries(client, client_b, a_entry_id, b_entry_id):
    assert [e["id"] for e in client.get("/entries/").json()["entries"]] == [a_entry_id]
    assert [e["id"] for e in client_b.get("/entries/").json()["entries"]] == [b_entry_id]


def test_another_users_entry_is_not_found(client_b, a_entry_id):
    # 404, not 403: the answer does not even reveal that the entry exists
    response = client_b.get(f"/entries/{a_entry_id}")
    assert response.status_code == 404


def test_statistics_count_only_own_entries(client, client_b, a_entry_id, b_entry_id):
    a_stats = client.get("/stats/").json()
    assert a_stats["overall_stats"]["entry_count"] == 1
    assert a_stats["overall_stats"]["total_liters"] == A_ENTRY["liters"]
    assert [m["count"] for m in a_stats["monthly_stats"]] == [1]
    assert [y["count"] for y in a_stats["yearly_stats"]] == [1]
    assert client_b.get("/stats/").json()["overall_stats"]["total_liters"] == B_ENTRY["liters"]


def test_export_contains_only_own_entries(client, client_b, a_entry_id, b_entry_id):
    csv_text = client.get("/entries/export/").text
    assert A_ENTRY["date"] in csv_text
    assert B_ENTRY["date"] not in csv_text


# --- Changing ---


def test_cannot_update_another_users_entry(client, client_b, a_entry_id):
    response = client_b.put(f"/entries/{a_entry_id}", json={**A_ENTRY, "notes": "hijacked"})
    assert response.status_code == 404
    assert client.get(f"/entries/{a_entry_id}").json()["notes"] is None


def test_cannot_delete_another_users_entry(client, client_b, a_entry_id):
    assert client_b.delete(f"/entries/{a_entry_id}").status_code == 404
    assert client.get(f"/entries/{a_entry_id}").status_code == 200


def test_delete_all_removes_only_own_entries(client, client_b, a_entry_id, b_entry_id):
    assert (
        client_b.request("DELETE", "/entries/", json={"password": TEST_PASSWORD}).status_code == 204
    )
    assert client_b.get("/entries/").json()["entries"] == []
    assert client.get(f"/entries/{a_entry_id}").status_code == 200


def test_bulk_import_goes_to_the_importing_user(client, client_b):
    assert client_b.post("/entries/bulk", json=[B_ENTRY, B_ENTRY]).json()["imported"] == 2
    assert client.get("/stats/").json()["overall_stats"]["entry_count"] == 0
    assert client_b.get("/stats/").json()["overall_stats"]["entry_count"] == 2


def test_owner_cannot_be_chosen_in_the_request(client, client_b, session):
    """A user_id in the body is ignored: entries always belong to the signed-in user."""
    dummy2 = session.scalars(select(User).where(User.username == "dummy2")).one()
    response = client.post("/entries/", json={**A_ENTRY, "user_id": dummy2.id})
    assert response.status_code == 201
    assert client_b.get("/entries/").json()["entries"] == []


# --- Accounts and storage ---


def test_deleting_an_account_deletes_its_entries(client, client_b, a_entry_id, b_entry_id, app):
    with app.state.session_factory.begin() as db:
        db.delete(db.scalars(select(User).where(User.username == "dummy2")).one())
    with app.state.session_factory() as db:
        owners = db.scalars(select(FuelEntry.user_id)).all()
        dummy1 = db.scalars(select(User.id).where(User.username == "dummy1")).one()
    assert owners == [dummy1]


def test_repository_never_returns_other_users_rows(session, user, make_user):
    other = make_user("dummy2")
    mine = FuelEntryRepository(session, user.id, add_car(session, user.id).id)
    theirs = FuelEntryRepository(session, other.id, add_car(session, other.id).id)
    theirs.add(FuelEntry(date=date(2024, 1, 1), liters=1, price_per_liter=1, distance=1))
    session.commit()

    assert mine.list() == []
    assert mine.totals_by_period(by_month=True) == []
    assert mine.delete_all() == 0
    assert session.scalar(select(func.count()).select_from(FuelEntry)) == 1
