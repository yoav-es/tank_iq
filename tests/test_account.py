"""
Tests for the user's own account: data export, password change, account
deletion, the password check on delete-all, the demo sign-in and the seed script.
"""

from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app import maintenance
from app.auth import AuthService
from app.config import Settings, get_settings
from app.repositories import SessionRepository, UserRepository
from app.seed import (
    DEMO_IDLE_RESET,
    DEMO_USERNAME,
    create_dev_accounts,
    demo_entries,
    reset_demo,
    reset_demo_if_idle,
)
from app.tables import AuthSession, FuelEntry, User, Vehicle
from tests.conftest import TEST_PASSWORD, first_car, put_first_car

ENTRY = {"date": "2024-03-01", "amount": 40.0, "price_per_unit": 7.1, "distance": 640.0}
NEW_PASSWORD = "a brand new password"


@pytest.fixture
def settings(database_url):
    """As in conftest, with the demo sign-in switched on."""
    return Settings(database_url=database_url, auto_migrate=False, demo_login=True)


@pytest.fixture
def demo_user(app):
    """The demo account with its seeded data (as `python -m app.seed` creates it)."""
    with app.state.session_factory.begin() as db_session:
        return reset_demo(db_session, today=date(2026, 1, 31))


def _count(session, model, **filters) -> int:
    query = select(func.count()).select_from(model).filter_by(**filters)
    return session.scalar(query)


# --- Export ---


def test_export_contains_the_account_and_all_entries(client, user):
    client.post("/entries/", json=ENTRY)
    client.post("/entries/", json={**ENTRY, "date": "2024-03-09", "notes": "Highway"})

    response = client.get("/account/export")

    assert response.status_code == 200
    assert "attachment" in response.headers["content-disposition"]
    assert "tankiq-export-dummy1-" in response.headers["content-disposition"]
    data = response.json()
    assert data["account"]["username"] == "dummy1"
    assert data["account"]["email"] == "dummy1@example.com"
    assert data["account"]["created_at"].endswith(("Z", "+00:00"))
    assert [entry["date"] for entry in data["entries"]] == ["2024-03-09", "2024-03-01"]
    assert data["entries"][0]["notes"] == "Highway"
    assert "password" not in response.text


def test_export_contains_only_own_entries(client, make_user, sign_in, app):
    client.post("/entries/", json=ENTRY)
    with TestClient(app) as other:
        sign_in(other, make_user("dummy2"))
        assert other.get("/account/export").json()["entries"] == []


def test_export_requires_sign_in(anon_client):
    assert anon_client.get("/account/export").status_code == 401


# --- Change password ---


def _change(client, current=TEST_PASSWORD, new=NEW_PASSWORD):
    return client.post("/account/password", json={"current_password": current, "new_password": new})


def test_change_password(client, anon_client):
    assert _change(client).status_code == 204

    old = anon_client.post("/auth/login", json={"login": "dummy1", "password": TEST_PASSWORD})
    new = anon_client.post("/auth/login", json={"login": "dummy1", "password": NEW_PASSWORD})
    assert old.status_code == 401
    assert new.status_code == 200


def test_change_password_signs_out_other_browsers_only(client, user, app, sign_in):
    with TestClient(app) as other_browser:
        sign_in(other_browser, user)
        assert other_browser.get("/auth/me").status_code == 200

        assert _change(client).status_code == 204

        assert other_browser.get("/auth/me").status_code == 401
        assert client.get("/auth/me").status_code == 200


def test_change_password_needs_the_current_password(client):
    response = _change(client, current="not my password")
    assert response.status_code == 403
    assert response.json()["detail"] == "The password is incorrect."
    # Still signed in: a mistyped password must not sign the user out
    assert client.get("/auth/me").status_code == 200


def test_change_password_checks_the_new_password(client):
    response = _change(client, new="short")
    assert response.status_code == 422
    assert "12-128 characters" in response.json()["detail"]


# --- Delete account ---


def test_delete_account_removes_the_user_entries_and_sessions(client, user, session):
    client.post("/entries/", json=ENTRY)
    first_car(client)  # creates the vehicle

    response = client.request("DELETE", "/account", json={"password": TEST_PASSWORD})

    assert response.status_code == 204
    assert 'tankiq_session=""' in response.headers["set-cookie"]
    assert session.get(User, user.id) is None
    assert _count(session, FuelEntry, user_id=user.id) == 0
    assert _count(session, AuthSession, user_id=user.id) == 0
    assert _count(session, Vehicle, user_id=user.id) == 0
    assert client.get("/auth/me").status_code == 401


def test_delete_account_needs_the_password(client, user, session):
    response = client.request("DELETE", "/account", json={"password": "wrong password!"})
    assert response.status_code == 403
    assert session.get(User, user.id) is not None


def test_delete_account_leaves_other_users_alone(client, make_user, session):
    other = make_user("dummy2")
    client.request("DELETE", "/account", json={"password": TEST_PASSWORD})
    assert session.get(User, other.id) is not None


# --- Delete all entries ---


def test_delete_all_needs_the_password(client, session, user):
    client.post("/entries/", json=ENTRY)

    wrong = client.request("DELETE", "/entries/", json={"password": "wrong password!"})
    missing = client.delete("/entries/")

    assert wrong.status_code == 403
    assert missing.status_code == 422
    assert _count(session, FuelEntry, user_id=user.id) == 1


# --- Demo sign-in ---


def test_demo_availability_follows_the_setting(anon_client, app):
    assert anon_client.get("/auth/demo").json() == {"available": True}
    app.state.settings.demo_login = False
    assert anon_client.get("/auth/demo").json() == {"available": False}


def test_demo_login_signs_in_to_the_demo_account(anon_client, demo_user):
    response = anon_client.post("/auth/demo")

    assert response.status_code == 200
    assert response.json()["username"] == DEMO_USERNAME
    assert response.json()["is_demo"] is True
    assert len(anon_client.get("/entries/").json()["entries"]) > 100


def test_demo_login_is_off_unless_enabled(anon_client, app, demo_user):
    app.state.settings.demo_login = False
    assert anon_client.post("/auth/demo").status_code == 404


def test_demo_login_without_a_demo_account(anon_client):
    assert anon_client.post("/auth/demo").status_code == 404


def test_demo_account_cannot_change_password_or_be_deleted(anon_client, demo_user, session):
    anon_client.post("/auth/demo")

    change = _change(anon_client, current="anything at all")
    delete = anon_client.request("DELETE", "/account", json={"password": "anything at all"})

    assert change.status_code == 403
    assert change.json()["detail"] == "This is not available for the demo account."
    assert delete.status_code == 403
    assert session.get(User, demo_user.id) is not None


def _demo_last_used(app, ago: timedelta) -> None:
    """Pretend the last demo sign-in was `ago` before now."""
    with app.state.session_factory.begin() as db_session:
        demo = UserRepository(db_session).find_demo()
        demo.last_seen_at = datetime.now(UTC) - ago


def test_a_visitor_after_an_idle_demo_starts_with_the_original_data(app, demo_user):
    with TestClient(app) as earlier:
        earlier.post("/auth/demo")
        original = earlier.get("/entries/").json()["entries"]
        earlier.post("/entries/", json={**ENTRY, "notes": "left by an earlier visitor"})
    _demo_last_used(app, DEMO_IDLE_RESET + timedelta(minutes=1))

    with TestClient(app) as later:
        later.post("/auth/demo")
        entries = later.get("/entries/").json()["entries"]

    assert len(entries) == len(original)
    assert not any(e["notes"] == "left by an earlier visitor" for e in entries)


def test_a_demo_in_use_is_not_reset_for_the_next_visitor(app, demo_user):
    """Two visitors within the idle time share the demo: neither loses the other's changes."""
    with TestClient(app) as earlier:
        earlier.post("/auth/demo")
        earlier.post("/entries/", json={**ENTRY, "notes": "still being tried out"})
    _demo_last_used(app, DEMO_IDLE_RESET - timedelta(minutes=5))

    with TestClient(app) as later:
        later.post("/auth/demo")
        entries = later.get("/entries/").json()["entries"]

    assert any(e["notes"] == "still being tried out" for e in entries)


def test_a_demo_sign_in_marks_the_demo_as_used(app, demo_user, anon_client):
    """So the reset happens once, for the first visitor after the idle time."""
    _demo_last_used(app, DEMO_IDLE_RESET * 2)
    anon_client.post("/auth/demo")
    with app.state.session_factory.begin() as db_session:
        assert reset_demo_if_idle(db_session) is False


def test_reset_if_idle_without_a_demo_account(app):
    with app.state.session_factory.begin() as db_session:
        assert reset_demo_if_idle(db_session) is False


def test_demo_password_is_not_known(anon_client, demo_user):
    """The demo is only reachable through /auth/demo, never with a password."""
    for guess in ("demo", "demo password", "password123456"):
        response = anon_client.post("/auth/login", json={"login": "demo", "password": guess})
        assert response.status_code == 401


# --- Seed script ---


def test_demo_data_is_valid_and_spans_three_years():
    rows = demo_entries(date(2026, 1, 31))
    dates = [date.fromisoformat(row["date"]) for row in rows]

    assert dates == sorted(dates)
    assert dates[-1] == date(2026, 1, 31)
    assert (dates[-1] - dates[0]).days > 365 * 3 - 14
    assert all(32 <= row["amount"] <= 48 for row in rows)
    assert all(5.8 <= row["price_per_unit"] <= 8.2 for row in rows)
    assert demo_entries(date(2026, 1, 31)) == rows  # the same every time


def test_reset_demo_restores_the_data(app, demo_user, anon_client, session):
    anon_client.post("/auth/demo")
    original = len(anon_client.get("/entries/").json()["entries"])
    anon_client.request("DELETE", "/entries/", json={"password": "visitors cannot know"})
    anon_client.post("/entries/", json=ENTRY)

    with app.state.session_factory.begin() as db_session:
        again = reset_demo(db_session, today=date(2026, 1, 31))

    assert again.id == demo_user.id  # no second demo account
    assert _count(session, User, is_demo=True) == 1
    assert len(anon_client.get("/entries/").json()["entries"]) == original


def test_reset_demo_puts_the_units_back(app, demo_user, anon_client):
    """A visitor who switched the demo to miles does not leave it that way for the next."""
    anon_client.post("/auth/demo")
    put_first_car(anon_client, {"name": "Visitor's car", "distance_unit": "mi"})

    with app.state.session_factory.begin() as db_session:
        reset_demo(db_session, today=date(2026, 1, 31))

    vehicle = first_car(anon_client).json()
    assert vehicle["name"] == "My car"
    assert vehicle["distance_unit"] == "km"


def test_reset_demo_does_not_touch_other_users(app, client, user, session):
    client.post("/entries/", json=ENTRY)
    with app.state.session_factory.begin() as db_session:
        reset_demo(db_session)
    assert _count(session, FuelEntry, user_id=user.id) == 1


def test_dev_accounts_are_created_once(app, session, capsys):
    with app.state.session_factory.begin() as db_session:
        create_dev_accounts(db_session)
    with app.state.session_factory.begin() as db_session:
        create_dev_accounts(db_session)

    assert _count(session, User) == 2
    assert "already exists" in capsys.readouterr().out


# --- Change email ---


def _change_email(client, new_email="new.address@example.com", password=TEST_PASSWORD):
    return client.post("/account/email", json={"password": password, "new_email": new_email})


def test_change_email(client, anon_client):
    response = _change_email(client, " New.Address@Example.com ")

    assert response.status_code == 200
    assert response.json()["email"] == "new.address@example.com"
    login = anon_client.post(
        "/auth/login", json={"login": "new.address@example.com", "password": TEST_PASSWORD}
    )
    assert login.status_code == 200


def test_change_email_needs_the_password(client, session, user):
    assert _change_email(client, password="wrong password!").status_code == 403
    assert session.get(User, user.id).email == "dummy1@example.com"


def test_change_email_rejects_a_taken_or_invalid_address(client, make_user):
    make_user("dummy2")
    taken = _change_email(client, "dummy2@example.com")
    invalid = _change_email(client, "not-an-email")

    assert taken.status_code == 422
    assert taken.json()["detail"] == "This email address is already in use."
    assert invalid.status_code == 422


def test_change_email_to_the_same_address_is_allowed(client):
    assert _change_email(client, "dummy1@example.com").status_code == 200


def test_demo_account_cannot_change_email(anon_client, demo_user):
    anon_client.post("/auth/demo")
    assert _change_email(anon_client, password="anything at all").status_code == 403


# --- Inactive accounts (storage limitation) ---


def _set_last_seen(app, user_id, when):
    with app.state.session_factory.begin() as db_session:
        db_session.get(User, user_id).last_seen_at = when


def _delete_inactive(app, days=730) -> int:
    with app.state.session_factory.begin() as db_session:
        return _auth_service(db_session).delete_inactive_accounts(timedelta(days=days))


def _auth_service(db_session):
    return AuthService(UserRepository(db_session), SessionRepository(db_session), timedelta(days=7))


def test_signing_in_records_last_use(app, anon_client, make_user, session):
    user = make_user("dummy2")
    long_ago = datetime(2020, 1, 1, tzinfo=UTC)
    _set_last_seen(app, user.id, long_ago)

    anon_client.post("/auth/login", json={"login": "dummy2", "password": TEST_PASSWORD})

    last_seen = session.get(User, user.id).last_seen_at.replace(tzinfo=UTC)
    assert last_seen > datetime.now(UTC) - timedelta(minutes=1)


def test_inactive_accounts_are_deleted_with_their_entries(app, client, user, make_user, session):
    client.post("/entries/", json=ENTRY)
    recent = make_user("dummy2")
    _set_last_seen(app, user.id, datetime.now(UTC) - timedelta(days=731))
    _set_last_seen(app, recent.id, datetime.now(UTC) - timedelta(days=729))

    assert _delete_inactive(app) == 1

    assert session.get(User, user.id) is None
    assert _count(session, FuelEntry, user_id=user.id) == 0
    assert session.get(User, recent.id) is not None


def test_the_demo_account_is_never_deleted_as_inactive(app, demo_user, session):
    _set_last_seen(app, demo_user.id, datetime(2000, 1, 1, tzinfo=UTC))
    assert _delete_inactive(app) == 0
    assert session.get(User, demo_user.id) is not None


def test_maintenance_script(app, settings, user, monkeypatch, capsys):
    _set_last_seen(app, user.id, datetime(2000, 1, 1, tzinfo=UTC))
    monkeypatch.setenv("TANKIQ_DATABASE_URL", settings.database_url)
    monkeypatch.setenv("TANKIQ_AUTO_MIGRATE", "off")
    get_settings.cache_clear()
    try:
        assert maintenance.main([]) == 0
    finally:
        get_settings.cache_clear()
    assert "Deleted 1 accounts unused for 730 days" in capsys.readouterr().out


def test_the_demos_cars_hold_fewer_entries(anon_client, demo_user, monkeypatch):
    """The shared demo is open to anyone: its own, smaller limit applies."""
    anon_client.post("/auth/demo")
    count = len(anon_client.get("/entries/").json()["entries"])
    monkeypatch.setattr("app.dependencies.DEMO_MAX_ENTRIES_PER_CAR", count)
    fill_up = {"date": "2026-12-01", "amount": 40.0, "price_per_unit": 7.0, "distance": 600.0}
    response = anon_client.post("/entries/", json=fill_up)
    assert response.status_code == 422
    assert f"can hold up to {count:,} entries" in response.json()["detail"]
