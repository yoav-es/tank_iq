"""
TankIQ API Tests

This module contains integration tests for the FastAPI endpoints
defined in app/api.py. It verifies CRUD operations, statistics
aggregation, and response validation using pytest and TestClient.
"""

import csv
import io

import pytest

from tests.conftest import TEST_PASSWORD

# The `client` fixture (tests/conftest.py) is an app with its own temporary database.


# --- Test Data ---
ENTRY_1 = {
    "date": "2024-11-01",
    "amount": 50.0,
    "price_per_unit": 1.5,
    "distance": 800.0,
    "notes": "Long trip",
}
ENTRY_2 = {
    "date": "2024-11-02",
    "amount": 25.0,
    "price_per_unit": 1.6,
    "distance": 300.0,
    "notes": "Short trip",
}
ENTRY_3 = {
    "date": "2023-11-15",
    "amount": 10.0,
    "price_per_unit": 1.0,
    "distance": 100.0,
    "notes": "Annual entry",
}
ENTRY_4 = {
    "date": "2024-12-05",
    "amount": 40.0,
    "price_per_unit": 2.0,
    "distance": 600.0,
    "notes": "Next month",
}
ALL_ENTRIES = [ENTRY_1, ENTRY_2, ENTRY_3, ENTRY_4]

# --- Tests ---


def test_list_entries_empty(client):
    """Verify that /entries returns an empty list and zero stats when no data exists."""
    response = client.get("/entries/")
    assert response.status_code == 200
    data = response.json()
    assert data["entries"] == []
    assert data["overall_stats"]["entry_count"] == 0


@pytest.mark.parametrize("entry", ALL_ENTRIES)
def test_create_entry_parametrized(client, entry):
    """Verify that creating entries returns correct fields and derived stats."""
    response = client.post("/entries/", json=entry)
    assert response.status_code == 201
    data = response.json()
    assert data["amount"] == entry["amount"]
    assert data["price_per_unit"] == entry["price_per_unit"]
    assert data["distance"] == entry["distance"]
    assert data["total_cost"] == pytest.approx(entry["amount"] * entry["price_per_unit"])
    assert data["km_per_unit"] == pytest.approx(entry["distance"] / entry["amount"])


@pytest.mark.parametrize(
    "entries,expected_count",
    [
        ([ENTRY_1, ENTRY_2], 2),
        ([ENTRY_1, ENTRY_2, ENTRY_3, ENTRY_4], 4),
    ],
)
def test_stats_counts(client, entries, expected_count):
    """Verify that /stats reports correct entry counts after inserts."""
    for e in entries:
        client.post("/entries/", json=e)
    response = client.get("/stats/")
    overall = response.json()["overall_stats"]
    assert overall["entry_count"] == expected_count


def test_get_detailed_stats_empty(client):
    """Verify that /stats returns empty stats when no entries exist."""
    response = client.get("/stats/")
    data = response.json()
    assert data["overall_stats"]["entry_count"] == 0
    assert isinstance(data["monthly_stats"], list)
    assert isinstance(data["yearly_stats"], list)


def test_update_entry(client):
    """Verify that updating an entry modifies fields and recalculates derived stats."""
    response = client.post("/entries/", json=ENTRY_1)
    entry_id = response.json()["id"]

    updated = {**ENTRY_1, "amount": 60.0, "notes": "Updated trip"}
    response = client.put(f"/entries/{entry_id}", json=updated)
    assert response.status_code == 200
    data = response.json()
    assert data["amount"] == 60.0
    assert data["notes"] == "Updated trip"
    assert data["total_cost"] == pytest.approx(60.0 * ENTRY_1["price_per_unit"])
    assert data["km_per_unit"] == pytest.approx(ENTRY_1["distance"] / 60.0, rel=1e-3)


def test_delete_entry(client):
    """Verify that deleting an entry removes it from /entries results."""
    response = client.post("/entries/", json=ENTRY_2)
    entry_id = response.json()["id"]

    response = client.delete(f"/entries/{entry_id}")
    assert response.status_code in (200, 204)

    response = client.get("/entries/")
    data = response.json()
    assert all(e["id"] != entry_id for e in data["entries"])


def test_export_csv_returns_valid_csv(client):
    """Verify that /entries/export/ returns CSV with correct headers and values."""
    # Insert a couple of entries
    client.post("/entries/", json=ENTRY_1)
    client.post("/entries/", json=ENTRY_2)

    response = client.get("/entries/export/")
    assert response.status_code == 200
    csv_text = response.text.replace("\r\n", "\n")

    # Check headers
    assert csv_text.splitlines()[0] == "date,distance,amount,price_per_unit,odometer,notes"

    # Check that at least one entry row is present
    assert "2024-11-01" in csv_text
    assert "2024-11-02" in csv_text


def test_export_csv_keeps_the_odometer_reading(client):
    """The reading is exported, so an export and import does not lose it."""
    client.post("/entries/", json={**ENTRY_1, "odometer": 10000.0})
    rows = list(csv.DictReader(io.StringIO(client.get("/entries/export/").text)))
    assert rows[0]["odometer"] == "10000.0"


def test_export_csv_does_not_hand_spreadsheets_a_formula(client):
    """A note starting with = (or + - @) is exported as text, with a leading '."""
    client.post("/entries/", json={**ENTRY_1, "notes": '=HYPERLINK("http://example.com","x")'})
    rows = list(csv.DictReader(io.StringIO(client.get("/entries/export/").text)))
    assert rows[0]["notes"] == "'" + '=HYPERLINK("http://example.com","x")'


def test_export_csv_empty_returns_no_content(client):
    """Verify that /entries/export/ returns 204 No Content when no entries exist."""
    response = client.get("/entries/export/")
    assert response.status_code == 204


def test_export_csv_with_date_filters(client):
    """Verify that /entries/export/ respects start_date and end_date filters."""
    # Insert multiple entries
    for e in ALL_ENTRIES:
        client.post("/entries/", json=e)

    # Filter only November 2024 entries
    response = client.get("/entries/export/?start_date=2024-11-01&end_date=2024-11-30")
    assert response.status_code == 200
    csv_text = response.text.replace("\r\n", "\n")

    # Should include ENTRY_1 and ENTRY_2, exclude December and 2023 entries
    assert "2024-11-01" in csv_text
    assert "2024-11-02" in csv_text
    assert "2024-12-05" not in csv_text
    assert "2023-11-15" not in csv_text


def test_export_csv_without_trailing_slash(client):
    """
    Regression: /entries/export (no slash) must reach the export route,
    not be parsed as /entries/{entry_id} with entry_id="export" (422).
    """
    client.post("/entries/", json=ENTRY_1)
    response = client.get("/entries/export")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")


def test_create_entry_with_nan_returns_422_not_500(client):
    """Regression: a NaN value (valid in Python's JSON parser) must be a 422, not a server crash."""
    body = '{"date": "2024-11-01", "amount": NaN, "price_per_unit": 1.5, "distance": 800.0}'
    response = client.post("/entries/", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 422


# --- Bulk import ---


def test_bulk_import_inserts_valid_rows_and_reports_invalid_ones(client):
    """Valid rows are imported together; invalid rows are skipped with their index and reason."""
    bad_row = {**ENTRY_2, "amount": -5}
    response = client.post("/entries/bulk", json=[ENTRY_1, bad_row, ENTRY_3])
    assert response.status_code == 200
    body = response.json()
    assert body["imported"] == 2
    assert len(body["skipped"]) == 1
    assert body["skipped"][0]["index"] == 1
    assert "greater than zero" in body["skipped"][0]["error"]
    assert client.get("/entries/").json()["overall_stats"]["entry_count"] == 2


def test_bulk_import_rejects_too_many_rows(client):
    """More than MAX_BULK_ENTRIES rows in one request is rejected as a whole."""
    from app.models import MAX_BULK_ENTRIES

    response = client.post("/entries/bulk", json=[ENTRY_1] * (MAX_BULK_ENTRIES + 1))
    assert response.status_code == 422


# --- Rate limiting ---


def test_purge_is_rate_limited(client):
    """Delete-all is limited to 3 per hour; the 4th call gets 429 with a Retry-After header."""
    for _ in range(3):
        assert (
            client.request("DELETE", "/entries/", json={"password": TEST_PASSWORD}).status_code
            == 204
        )
    response = client.request("DELETE", "/entries/", json={"password": TEST_PASSWORD})
    assert response.status_code == 429
    assert "Too many requests" in response.json()["detail"]
    assert int(response.headers["Retry-After"]) > 0


def test_health_is_not_rate_limited(client):
    """The health check is used by monitoring and is never limited."""
    for _ in range(100):
        assert client.get("/health").status_code == 200


@pytest.mark.parametrize(
    "path",
    ["/entries/", "/stats/", "/vehicles", "/auth/me", "/account/export", "/entries/export/"],
)
def test_api_replies_are_never_stored(client, path):
    """Every reply with the user's data tells browsers and proxies not to keep it."""
    client.post("/entries/", json=ENTRY_1)  # so every path has data to return
    response = client.get(path)
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"


def test_error_replies_are_never_stored_either(client, anon_client):
    """Errors and the cross-site block, which other code sends, get the header too."""
    assert anon_client.get("/entries/").headers["Cache-Control"] == "no-store"  # 401
    assert client.get("/entries/999999").headers["Cache-Control"] == "no-store"  # 404
    blocked = client.post("/entries/", json=ENTRY_1, headers={"Origin": "https://evil.example"})
    assert blocked.status_code == 403
    assert blocked.headers["Cache-Control"] == "no-store"
