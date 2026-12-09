"""Tests for picking receipt fields out of noisy text, with misreads seen on real receipts."""

from reader.fields import find_fields, spellings


def test_the_dotted_zero_read_as_8_is_corrected_by_the_check():
    # Photo 1 as Tesseract read it: 39.230 -> 39.238, 302.07 -> 302.87
    found = find_fields(["39.238 7.700 302.87 302.87 255.99 46.08"])
    assert (found.litres, found.price, found.total) == (39.23, 7.7, 302.07)


def test_without_the_price_nothing_is_worked_out_the_fields_are_typed_in():
    # Litres and total alone cannot be checked: one may be misread
    assert find_fields(["45.283 334.19 334.19 283.21 50.98"]) is None


def test_dashes_and_colons_count_as_the_decimal_point():
    found = find_fields(["38-204 7:660 292.64"])
    assert (found.litres, found.price, found.total) == (38.204, 7.66, 292.64)


def test_nothing_that_adds_up_gives_none_rather_than_a_guess():
    assert find_fields(["557814167 02-6793543 11:27 noise"]) is None


def test_spellings_try_every_8_and_9_as_a_zero():
    assert spellings("8.9") == {"8.9", "0.9", "8.0", "0.0"}


def test_a_discount_receipt_gives_no_answer():
    """Litres x list price = the total before the discount, and litres x paid price =
    the total paid: both multiply out, so the check cannot tell which was paid."""
    text = "List price 9.744\nBefore disc. 498.35\nDisc./litre 0.300\nVolume 51.144\nPrice 9.444\nTotal 483.00\n"
    assert find_fields([text] * 6) is None


def test_a_misread_that_multiplies_out_once_does_not_hide_the_printed_answer():
    """47.256 x 7.99 = 377.58 by accident, read once; 377.53 is printed and read every time."""
    texts = ["Volume 47.250\nPrice 7.990\nTotal 377.53\n377.53"] * 5 + ["47.256 7.990 377.58"]
    found = find_fields(texts)
    assert (found.litres, found.price, found.total) == (47.25, 7.99, 377.53)
