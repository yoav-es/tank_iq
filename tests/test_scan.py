"""
Scanning (app/scan.py): the backend's side of reading a photo. The reader
service is replaced by a fake transport, so these tests need neither the
reader nor any photos: they check what reaches the reader, what comes back,
and the limits around it.
"""

import logging

import httpx
import pytest
from fastapi.testclient import TestClient

from app.scan import MAX_PHOTO_BYTES, ReaderClient, ScanQuota
from app.tables import User

PHOTO = b"\xff\xd8\xff\xe0 not really a jpeg, the reader is fake"
JPEG = {"Content-Type": "image/jpeg"}


class FakeReader:
    """Answers like the reader service, and remembers what it was sent."""

    def __init__(self, status=200, answer=None, fail=False):
        self.status = status
        self.answer = answer or {
            "kind": "receipt",
            "fields": {
                "amount": {"value": 42.401, "sure": True},
                "price_per_unit": {"value": 7.52, "sure": True},
                "total": {"value": 318.86, "sure": True},
            },
        }
        self.fail = fail
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        request.read()
        self.requests.append(request)
        if self.fail:
            raise httpx.ConnectError("connection refused")
        return httpx.Response(self.status, json=self.answer)


@pytest.fixture
def reader(app):
    """A fake reader, set up as the app's reader service."""
    fake = FakeReader()
    app.state.reader = ReaderClient("http://reader", transport=httpx.MockTransport(fake))
    return fake


# -------------------- Availability --------------------


def test_scanning_is_off_without_a_reader(client):
    assert client.get("/scan").json() == {"available": False}
    response = client.post("/scan/receipt", content=PHOTO, headers=JPEG)
    assert response.status_code == 503


def test_scanning_is_on_with_a_reader(client, reader):
    assert client.get("/scan").json() == {"available": True}


def test_the_demo_account_cannot_scan(app, user, sign_in, reader):
    """Anyone can open the demo: it must not be a way to keep the reader busy."""
    with app.state.session_factory.begin() as db_session:
        db_session.get(User, user.id).is_demo = True
    with TestClient(app) as demo_client:
        sign_in(demo_client, user)
        response = demo_client.post("/scan/receipt", content=PHOTO, headers=JPEG)

    assert response.status_code == 403
    assert "demo" in response.json()["detail"]
    assert reader.requests == []  # the photo never reached the reader


# -------------------- Reading --------------------


def test_a_receipt_is_read(client, reader):
    response = client.post("/scan/receipt", content=PHOTO, headers=JPEG)
    assert response.status_code == 200
    assert response.json() == {
        "kind": "receipt",
        "amount": {"value": 42.401, "sure": True},
        "price_per_unit": {"value": 7.52, "sure": True},
        "total": {"value": 318.86, "sure": True},
        "distance": None,
    }
    # The reader got the photo as it was sent, as the kind that was asked for
    (sent,) = reader.requests
    assert sent.url.path == "/read/receipt"
    assert PHOTO in sent.content and b"image/jpeg" in sent.content


def test_a_trip_meter_is_read(client, reader):
    reader.answer = {"kind": "trip", "fields": {"distance": {"value": 735.0, "sure": False}}}
    response = client.post("/scan/trip", content=PHOTO, headers={"Content-Type": "image/webp"})
    assert response.json()["distance"] == {"value": 735.0, "sure": False}
    assert reader.requests[0].url.path == "/read/trip"


def test_only_signed_in_users_can_scan(anon_client, app, reader):
    assert anon_client.post("/scan/receipt", content=PHOTO, headers=JPEG).status_code == 401
    assert reader.requests == []


def test_an_unknown_kind_is_refused(client, reader):
    assert client.post("/scan/passport", content=PHOTO, headers=JPEG).status_code == 422
    assert reader.requests == []


# -------------------- Photos refused before the reader --------------------


@pytest.mark.parametrize("content_type", ["application/pdf", "image/svg+xml", "text/plain", ""])
def test_only_photos_are_sent_on(client, reader, content_type):
    response = client.post("/scan/receipt", content=PHOTO, headers={"Content-Type": content_type})
    assert response.status_code == 415
    assert reader.requests == []


def test_a_photo_too_large_is_refused(client, reader):
    big = b"\xff" * (MAX_PHOTO_BYTES + 1)
    assert client.post("/scan/receipt", content=big, headers=JPEG).status_code == 413
    assert reader.requests == []


def test_an_empty_photo_is_refused(client, reader):
    assert client.post("/scan/receipt", content=b"", headers=JPEG).status_code == 422
    assert reader.requests == []


# -------------------- When the reader fails --------------------


def test_a_photo_the_reader_cannot_open_says_so(client, reader):
    reader.status, reader.answer = 422, {"detail": "anything the reader says"}
    response = client.post("/scan/receipt", content=PHOTO, headers=JPEG)
    assert response.status_code == 422
    # The backend's own words, not the reader's
    assert response.json() == {"detail": "This file could not be opened as a photo."}


def test_a_reader_that_is_down_is_a_503(client, reader):
    reader.fail = True
    response = client.post("/scan/receipt", content=PHOTO, headers=JPEG)
    assert response.status_code == 503
    assert "type the numbers in" in response.json()["detail"]


@pytest.mark.parametrize(
    "answer",
    [
        {"kind": "receipt"},  # no fields
        {"fields": {"amount": {"value": -5, "sure": True}}},  # not a possible amount
        {"fields": {"amount": {"value": "lots", "sure": True}}},
        {"fields": "nonsense"},
    ],
)
def test_an_answer_that_makes_no_sense_is_not_passed_on(client, reader, answer):
    reader.answer = answer
    assert client.post("/scan/receipt", content=PHOTO, headers=JPEG).status_code == 503


def test_neither_the_photo_nor_the_numbers_are_logged(client, reader, caplog):
    with caplog.at_level(logging.DEBUG):
        client.post("/scan/receipt", content=PHOTO, headers=JPEG)
        reader.fail = True
        client.post("/scan/receipt", content=PHOTO, headers=JPEG)
    assert "Receipt reader failed: ConnectError" in caplog.text
    for secret in ("not really a jpeg", "42.401", "318.86"):
        assert secret not in caplog.text


# -------------------- The limit per user --------------------


def test_each_user_has_a_limit_per_hour(client, app, reader, make_user, sign_in):
    app.state.scan_quota = ScanQuota(limit=2)
    for _ in range(2):
        assert client.post("/scan/trip", content=PHOTO, headers=JPEG).status_code == 200
    response = client.post("/scan/trip", content=PHOTO, headers=JPEG)
    assert response.status_code == 429
    assert len(reader.requests) == 2

    # Another user has their own count
    with TestClient(app) as other:
        sign_in(other, make_user("dummy2"))
        assert other.post("/scan/trip", content=PHOTO, headers=JPEG).status_code == 200


def test_refused_photos_do_not_count(client, app, reader):
    app.state.scan_quota = ScanQuota(limit=1)
    client.post("/scan/receipt", content=PHOTO, headers={"Content-Type": "text/plain"})
    assert client.post("/scan/receipt", content=PHOTO, headers=JPEG).status_code == 200


def test_the_limit_is_for_the_last_hour():
    quota = ScanQuota(limit=2)
    assert quota.take(1, now=0.0) and quota.take(1, now=10.0)
    assert not quota.take(1, now=20.0)
    assert quota.take(1, now=3600.5)  # the first scan is more than an hour old
    assert not quota.take(1, now=3601.0)
