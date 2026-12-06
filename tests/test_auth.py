"""
TankIQ Authentication Tests

Accounts, sign-in and sign-out, the session cookie, session expiry, the
cross-site request check, CORS and the account CLI.
"""

import io
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import cli
from app.auth import AccountError, AuthService, hash_token, utc_now
from app.config import Settings, get_settings
from app.dependencies import SESSION_COOKIE
from app.repositories import SessionRepository, UserRepository
from app.server import create_app
from app.tables import AuthSession, User

PASSWORD = "correct horse battery"
ENTRY = {"date": "2024-11-01", "liters": 40.0, "price_per_liter": 1.5, "distance": 600.0}


@pytest.fixture
def auth(session):
    return AuthService(
        UserRepository(session), SessionRepository(session), session_lifetime=timedelta(days=7)
    )


@pytest.fixture
def alice(auth, session):
    """A stored account: alice / alice@example.com / PASSWORD."""
    user = auth.create_user("Alice", "Alice@Example.com", PASSWORD)
    session.commit()
    return user


def _login(client, login="alice", password=PASSWORD):
    return client.post("/auth/login", json={"login": login, "password": password})


def _set_cookie_header(response) -> str:
    return next(h for h in response.headers.get_list("set-cookie") if h.startswith(SESSION_COOKIE))


# --- Accounts ---


def test_password_is_stored_as_argon2id_hash(alice):
    assert alice.password_hash.startswith("$argon2id$")
    assert PASSWORD not in alice.password_hash


def test_username_and_email_are_stored_in_lower_case(alice):
    assert (alice.username, alice.email) == ("alice", "alice@example.com")


@pytest.mark.parametrize(
    "username,email,password,message",
    [
        ("al", "a@example.com", PASSWORD, "Username"),
        ("has space", "a@example.com", PASSWORD, "Username"),
        ("bob", "not-an-email", PASSWORD, "Email"),
        ("bob", "bob@example.com", "short", "Password"),
        ("bob", "bob@example.com", "x" * 129, "Password"),
    ],
)
def test_create_user_rejects_invalid_values(auth, username, email, password, message):
    with pytest.raises(AccountError, match=message):
        auth.create_user(username, email, password)


def test_create_user_rejects_taken_username_or_email(auth, alice):
    with pytest.raises(AccountError, match="already in use"):
        auth.create_user("ALICE", "other@example.com", PASSWORD)
    with pytest.raises(AccountError, match="already in use"):
        auth.create_user("other", "alice@example.com", PASSWORD)


# --- Signing in and out ---


@pytest.mark.parametrize("login", ["alice", "ALICE", "alice@example.com", " Alice@Example.COM "])
def test_login_with_username_or_email_ignores_case(anon_client, alice, login):
    response = _login(anon_client, login=login)
    assert response.status_code == 200
    assert response.json() == {
        "id": alice.id,
        "username": "alice",
        "email": "alice@example.com",
        "is_demo": False,
    }


def test_login_sets_httponly_samesite_cookie(anon_client, alice):
    header = _set_cookie_header(_login(anon_client)).lower()
    assert "httponly" in header
    assert "samesite=lax" in header
    assert "secure" not in header  # off by default: http://localhost has no HTTPS


def test_cookie_is_secure_when_configured(settings, alice):
    app = create_app(settings.model_copy(update={"cookie_secure": True}))
    with TestClient(app, base_url="https://testserver") as client:
        assert "secure" in _set_cookie_header(_login(client)).lower()


@pytest.mark.parametrize("login,password", [("alice", "wrong password!"), ("nobody", PASSWORD)])
def test_wrong_password_and_unknown_user_get_the_same_answer(anon_client, alice, login, password):
    response = _login(anon_client, login=login, password=password)
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid username or password."}
    assert SESSION_COOKIE not in response.cookies


def test_me_requires_a_session(anon_client, alice):
    assert anon_client.get("/auth/me").status_code == 401
    _login(anon_client)
    response = anon_client.get("/auth/me")
    assert response.status_code == 200
    assert response.json()["username"] == "alice"


def test_logout_ends_the_session_on_the_server(anon_client, alice):
    _login(anon_client)
    token = anon_client.cookies[SESSION_COOKIE]
    assert anon_client.post("/auth/logout").status_code == 204
    assert anon_client.get("/auth/me").status_code == 401

    # Reusing the old token (e.g. a copied cookie) no longer works either
    anon_client.cookies.set(SESSION_COOKIE, token)
    assert anon_client.get("/auth/me").status_code == 401


def test_new_login_replaces_the_previous_session(anon_client, alice, session):
    _login(anon_client)
    first = anon_client.cookies[SESSION_COOKIE]
    _login(anon_client)
    assert anon_client.cookies[SESSION_COOKIE] != first
    assert len(session.scalars(select(AuthSession)).all()) == 1


def test_only_a_hash_of_the_token_is_stored(anon_client, alice, session):
    _login(anon_client)
    token = anon_client.cookies[SESSION_COOKIE]
    stored = session.scalars(select(AuthSession)).one()
    assert stored.token_hash == hash_token(token)
    assert stored.token_hash != token


def test_unknown_token_is_rejected_and_cookie_cleared(anon_client, alice):
    anon_client.cookies.set(SESSION_COOKIE, "made-up-token")
    response = anon_client.get("/auth/me")
    assert response.status_code == 401
    assert 'tankiq_session=""' in _set_cookie_header(response)


def test_login_is_rate_limited(anon_client, alice):
    for _ in range(5):
        assert _login(anon_client, password="wrong password!").status_code == 401
    assert _login(anon_client).status_code == 429


# --- Session expiry ---


def _set_expiry(session, expires_at):
    stored = session.scalars(select(AuthSession)).one()
    stored.expires_at = expires_at
    session.commit()


def test_expired_session_is_rejected(anon_client, alice, session):
    _login(anon_client)
    _set_expiry(session, utc_now() - timedelta(seconds=1))
    assert anon_client.get("/auth/me").status_code == 401


def test_session_in_use_is_extended(anon_client, alice, session):
    _login(anon_client)
    _set_expiry(session, utc_now() + timedelta(days=2))

    response = anon_client.get("/auth/me")
    assert response.status_code == 200
    assert _set_cookie_header(response)  # cookie lifetime extended too

    session.expire_all()
    stored = session.scalars(select(AuthSession)).one()
    remaining = stored.expires_at.replace(tzinfo=None) - utc_now().replace(tzinfo=None)
    assert remaining > timedelta(days=6)


def test_session_is_not_rewritten_on_every_request(anon_client, alice):
    _login(anon_client)
    response = anon_client.get("/auth/me")
    assert SESSION_COOKIE not in "".join(response.headers.get_list("set-cookie"))


# --- Cross-site requests (CSRF) and CORS ---


@pytest.mark.parametrize(
    "headers,expected",
    [
        ({}, 201),  # not from a web page (e.g. curl)
        ({"Origin": "http://testserver"}, 201),  # the app's own origin
        ({"Origin": "http://localhost:5173"}, 201),  # trusted: Vite dev server
        ({"Referer": "http://testserver/log"}, 201),
        ({"Origin": "https://evil.example"}, 403),
        ({"Origin": "null"}, 403),  # sandboxed or privacy-stripped origin
        ({"Referer": "https://evil.example/page"}, 403),
    ],
)
def test_changes_from_other_sites_are_blocked(client, headers, expected):
    response = client.post("/entries/", json=ENTRY, headers=headers)
    assert response.status_code == expected


def test_cross_site_reads_are_not_blocked_but_get_no_cors_headers(client):
    response = client.get("/entries/", headers={"Origin": "https://evil.example"})
    assert response.status_code == 200
    # Without CORS headers the browser does not let the other site read the response
    assert "access-control-allow-origin" not in response.headers


def test_login_from_another_site_is_blocked(anon_client, alice):
    response = anon_client.post(
        "/auth/login",
        json={"login": "alice", "password": PASSWORD},
        headers={"Origin": "https://evil.example"},
    )
    assert response.status_code == 403


# --- CLI ---


def test_cli_creates_a_user(tmp_path, monkeypatch, capsys):
    url = f"sqlite:///{(tmp_path / 'cli.db').as_posix()}"
    monkeypatch.setenv("TANKIQ_DATABASE_URL", url)
    monkeypatch.setattr("sys.stdin", io.StringIO(PASSWORD + "\n"))
    get_settings.cache_clear()
    try:
        args = ["create-user", "--username", "bob", "--email", "bob@example.com"]
        assert cli.main([*args, "--password-stdin"]) == 0
        assert "Created user bob" in capsys.readouterr().out

        # A second time fails cleanly: the account exists
        monkeypatch.setattr("sys.stdin", io.StringIO(PASSWORD + "\n"))
        assert cli.main([*args, "--password-stdin"]) == 1
        assert "already in use" in capsys.readouterr().err
    finally:
        get_settings.cache_clear()

    app = create_app(Settings(database_url=url, auto_migrate=False))
    with app.state.session_factory() as db:
        assert db.scalars(select(User.username)).all() == ["bob"]
    app.state.engine.dispose()
