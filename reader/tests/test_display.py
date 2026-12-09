"""Tests for the 7-segment reader on drawn digits: no photos needed, so they run anywhere."""

import cv2
import numpy as np
import pytest

from reader.display import PATTERNS, as_number, classify, read_row, read_trip, Digit

# Each segment as a rectangle (x0, y0, x1, y1) in a 60 x 100 digit.
SEGMENT_BOXES = {
    "a": (8, 0, 52, 10), "b": (50, 6, 60, 48), "c": (50, 52, 60, 94),
    "d": (8, 90, 52, 100), "e": (0, 52, 10, 94), "f": (0, 6, 10, 48), "g": (8, 45, 52, 55),
}


def draw(char: str, italic: float = 0.0) -> np.ndarray:
    """A white-on-black 7-segment digit, optionally slanted like a car display."""
    image = np.zeros((100, 60), np.uint8)
    for on, (x0, y0, x1, y1) in zip(PATTERNS[char], SEGMENT_BOXES.values()):
        if on == "1":
            cv2.rectangle(image, (x0, y0), (x1 - 1, y1 - 1), 255, cv2.FILLED)
    if char == "1":  # a 1 is drawn narrow, as on a real display
        image = image[:, 48:]
    if italic:
        image = cv2.copyMakeBorder(image, 0, 0, 30, 30, cv2.BORDER_CONSTANT, value=0)
        image = cv2.warpAffine(image, np.float32([[1, -italic, italic * 50], [0, 1, 0]]),
                               (image.shape[1], 100))
    return image


@pytest.mark.parametrize("char", list(PATTERNS))
def test_each_digit_is_recognised_and_sure(char):
    digit = classify(draw(char))
    assert digit.char == char
    assert digit.margin >= 0.5


def test_a_row_of_italic_digits_is_straightened_and_read():
    digits = [draw(c, italic=0.2) for c in "7229"]
    gap = np.zeros((100, 15), np.uint8)
    row = np.hstack([part for d in digits for part in (d, gap)])
    whole = (0, 0, row.shape[1], row.shape[0])
    assert "".join(d.char for d in read_row(row, [whole])) == "7229"


def test_a_leading_7_in_two_pieces_is_not_lost():
    """The trip meter's 7 has no middle segment: its top and its lower stroke
    do not touch, and each alone is too short for a digit."""
    seven = draw("7")
    seven[46:54, :] = 0  # break between segment b and segment c
    gap = np.zeros((100, 15), np.uint8)
    row = np.hstack([seven, gap, draw("2"), gap, draw("8"), gap, draw("7")])
    photo = np.zeros((1000, 600, 3), np.uint8)
    photo[400:500, 100:100 + row.shape[1]] = cv2.cvtColor(row, cv2.COLOR_GRAY2BGR) // 255 * np.array(
        [0, 60, 255], np.uint8)  # lit red-orange, as on the car's display
    km, digits = read_trip(photo)
    assert km == 728.7


def test_a_half_covered_segment_counts_half():
    """This font's 7 bends into the bottom zone; it must not tie with a 3."""
    seven = draw("7")
    seven[92:100, 30:52] = 255  # part of the bottom zone lit by the bend
    assert classify(seven).char == "7"


def test_the_decimal_point_comes_from_the_display_format():
    digits = [Digit(c, 1.0) for c in "31886"]
    assert as_number(digits, 2) == 318.86
    assert as_number(digits[:2], 2) is None


def test_a_lone_segment_is_never_a_sure_1():
    """On displays whose segments do not touch, one upright segment is a "1"-shaped
    blob half the row's height: it must not be read as a sure 1."""
    lone = np.zeros((100, 60), np.uint8)
    lone[6:48, 50:60] = 255  # segment b alone, top half
    gap = np.zeros((100, 15), np.uint8)
    row = np.hstack([draw("4"), gap, lone, gap, draw("2")])
    digits = read_row(row, [(0, 0, row.shape[1], row.shape[0])])
    assert digits[1].margin == 0.0
