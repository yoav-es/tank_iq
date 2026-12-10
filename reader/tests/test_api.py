"""The web service: what it accepts, what it refuses, and an answer for a drawn trip meter."""

from io import BytesIO

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

import reader.api
from reader.api import MAX_BYTES, app
from reader.read import MAX_PIXELS, MAX_PIXELS_FULL_DECODE, decode
from test_display import draw

client = TestClient(app)


def trip_photo(text: str = "7287") -> np.ndarray:
    """A dark dashboard with a red-orange trip meter showing `text` (one decimal)."""
    gap = np.zeros((100, 15), np.uint8)
    row = np.hstack([part for c in text for part in (draw(c), gap)])
    photo = np.zeros((1000, 800, 3), np.uint8)
    lit = cv2.cvtColor(row, cv2.COLOR_GRAY2BGR) // 255 * np.array([0, 60, 255], np.uint8)
    photo[400:500, 100:100 + row.shape[1]] = lit
    return photo


def jpeg(photo: np.ndarray) -> bytes:
    return cv2.imencode(".jpg", photo, [cv2.IMWRITE_JPEG_QUALITY, 95])[1].tobytes()


def post(kind: str, data: bytes, content_type: str = "image/jpeg"):
    return client.post(f"/read/{kind}", files={"photo": ("photo.jpg", data, content_type)})


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_a_trip_meter_is_read_and_sure():
    answer = post("trip", jpeg(trip_photo("7287")))
    assert answer.status_code == 200
    assert answer.json() == {"kind": "trip", "fields": {"distance": {"value": 728.7, "sure": True}}}


def test_a_photo_without_a_receipt_gives_no_numbers():
    """Nothing is guessed: every field is empty and marked not sure."""
    answer = post("receipt", jpeg(np.zeros((600, 400, 3), np.uint8)))
    assert answer.status_code == 200
    fields = answer.json()["fields"]
    assert set(fields) == {"amount", "price_per_unit", "total"}
    assert all(f == {"value": None, "sure": False} for f in fields.values())


def test_the_pump_never_gives_a_price():
    """The price is typed: total / litres is not exact, since the total is rounded."""
    fields = post("pump", jpeg(np.full((600, 400, 3), 200, np.uint8))).json()["fields"]
    assert fields["price_per_unit"] == {"value": None, "sure": False}


def test_an_unknown_kind_is_refused():
    assert post("selfie", jpeg(trip_photo())).status_code == 422


def test_a_file_that_is_not_a_photo_is_refused():
    assert post("trip", b"%PDF-1.7 not a photo", "application/pdf").status_code == 415
    assert post("trip", b"not really a jpeg").status_code == 422


def test_a_photo_over_the_size_limit_is_refused():
    assert post("trip", b"\xff" * (MAX_BYTES + 1)).status_code == 413


def test_a_small_file_claiming_too_many_pixels_is_refused_before_decoding():
    """A PNG of one colour compresses to almost nothing, whatever its size."""
    side = int(MAX_PIXELS**0.5) + 100
    buffer = BytesIO()
    Image.new("L", (side, side)).save(buffer, "PNG")
    assert len(buffer.getvalue()) < MAX_BYTES
    assert post("trip", buffer.getvalue(), "image/png").status_code == 413


def test_a_png_has_a_lower_pixel_limit_than_a_jpeg():
    """A PNG cannot be decoded at reduced size: its limit keeps it to about 50 MB."""
    side = int(MAX_PIXELS_FULL_DECODE**0.5) + 100
    buffer = BytesIO()
    Image.new("L", (side, side)).save(buffer, "PNG")
    assert post("trip", buffer.getvalue(), "image/png").status_code == 413


def test_a_large_jpeg_is_decoded_at_reduced_size():
    """48 megapixels: decoded at 1/4 size, then shrunk to the measured size."""
    buffer = BytesIO()
    Image.new("RGB", (8000, 6000), (90, 90, 90)).save(buffer, "JPEG")
    assert decode(buffer.getvalue()).shape[:2] == (1500, 2000)


def test_only_jpeg_png_and_webp_decoders_open_the_bytes():
    """A GIF sent as a JPEG is refused without the GIF decoder running."""
    buffer = BytesIO()
    Image.new("RGB", (50, 50)).save(buffer, "GIF")
    assert post("trip", buffer.getvalue()).status_code == 422


def test_the_reader_answers_busy_when_no_reading_slot_frees_up(monkeypatch):
    import threading

    monkeypatch.setattr(reader.api, "reading_slots", threading.BoundedSemaphore(1))
    monkeypatch.setattr(reader.api, "WAIT_SECONDS", 0.1)
    reader.api.reading_slots.acquire()
    assert post("trip", jpeg(trip_photo())).status_code == 503


def test_a_photo_is_turned_upright_and_shrunk_like_the_measured_ones():
    """Phones store "turned 90 degrees" in the metadata instead of turning the pixels."""
    image = Image.new("RGB", (4000, 3000))
    exif = image.getexif()
    exif[0x0112] = 6  # orientation: rotate 90 degrees clockwise to view
    buffer = BytesIO()
    image.save(buffer, "JPEG", exif=exif)
    assert decode(buffer.getvalue()).shape[:2] == (2000, 1500)


@pytest.mark.parametrize("kind", ["receipt", "pump", "trip"])
def test_every_kind_answers_with_values_and_sureness(kind):
    fields = post(kind, jpeg(trip_photo())).json()["fields"]
    assert fields and all(set(f) == {"value", "sure"} for f in fields.values())
