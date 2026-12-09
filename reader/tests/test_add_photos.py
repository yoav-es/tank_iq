"""Tests for labelling photos from the TankIQ log, and for cleaning their metadata."""

import importlib.util
from datetime import date
from pathlib import Path

from PIL import Image

from reader.privacy import clean_copy

# scripts/ is not a package: load add_photos.py from its path
_spec = importlib.util.spec_from_file_location(
    "add_photos", Path(__file__).resolve().parent.parent / "scripts" / "add_photos.py")
add_photos = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(add_photos)

LOG = {
    date(2026, 6, 20): [{"date": "2026-06-20", "distance": "727.4", "amount": "39.23", "price_per_unit": "7.7"}],
    date(2026, 7, 1): [{"date": "2026-07-01"}, {"date": "2026-07-01"}],
}


def test_the_date_comes_from_the_phones_file_name():
    assert add_photos.date_taken("20260620_120709.jpg") == date(2026, 6, 20)
    assert add_photos.date_taken("IMG-20260620-WA0001.jpg") == date(2026, 6, 20)
    assert add_photos.date_taken("20260620_120709-edited.jpg") == date(2026, 6, 20)
    assert add_photos.date_taken("receipt.jpg") is None
    assert add_photos.date_taken("20261399_000000.jpg") is None  # not a real date


def test_one_fill_up_that_day_gives_the_labels_and_the_total():
    row = add_photos.label("photo-009.jpg", date(2026, 6, 20), LOG, "receipt+trip")
    assert row["shows"] == "receipt+trip"
    assert (row["amount"], row["price_per_unit"], row["total"], row["trip_km"]) == (
        "39.230", "7.700", "302.07", "727.4")


def test_no_fill_up_or_several_leaves_the_numbers_out():
    assert add_photos.label("p", date(2026, 6, 21), LOG)["notes"] == "no fill-up logged that day"
    several = add_photos.label("p", date(2026, 7, 1), LOG)
    assert several["notes"] == "2 fill-ups logged that day" and several["amount"] == ""


def test_a_clean_copy_holds_no_metadata(tmp_path):
    source = tmp_path / "phone.jpg"
    exif = Image.Exif()
    exif[0x010F] = "PhoneMaker"  # make
    exif[0x0132] = "2026:06:20 12:07:09"  # time taken
    Image.new("RGB", (40, 30), "white").save(source, exif=exif)
    target = tmp_path / "clean.jpg"
    removed = clean_copy(source, target)
    assert "phone model" in removed and "time taken" in removed
    with Image.open(target) as check:
        assert len(check.getexif()) == 0
