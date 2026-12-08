"""Tests for picking receipt fields out of noisy text, with misreads seen on real receipts."""

from reader.fields import find_fields, spellings


def test_the_dotted_zero_read_as_8_is_corrected_by_the_check():
    # Photo 1 as Tesseract read it: 39.230 -> 39.238, 302.07 -> 302.87
    found = find_fields(["39.238 7.700 302.87 302.87 255.99 46.08"])
    assert (found.litres, found.price, found.total, found.checked) == (39.23, 7.7, 302.07, True)


def test_the_price_is_worked_out_when_it_was_not_read():
    found = find_fields(["45.283 334.19 334.19 283.21 50.98"])
    assert (found.litres, found.price, found.total, found.checked) == (45.283, 7.38, 334.19, False)


def test_dashes_and_colons_count_as_the_decimal_point():
    found = find_fields(["38-204 7:660 292.64"])
    assert (found.litres, found.price, found.total) == (38.204, 7.66, 292.64)


def test_nothing_that_adds_up_gives_none_rather_than_a_guess():
    assert find_fields(["557814167 02-6793543 11:27 noise"]) is None


def test_spellings_try_every_8_and_9_as_a_zero():
    assert spellings("8.9") == {"8.9", "0.9", "8.0", "0.0"}
