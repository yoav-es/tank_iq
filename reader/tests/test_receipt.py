"""Straightening a receipt's text, on drawn lines: no photos needed."""

import numpy as np
import pytest

from reader.receipt import rotate, text_angle


def lines_of_text() -> np.ndarray:
    """Black bars like printed lines on white paper, with a ragged right edge."""
    paper = np.full((900, 500), 255, np.uint8)
    for i, top in enumerate(range(60, 840, 45)):
        paper[top:top + 22, 40:300 + (i * 37) % 160] = 0
    return paper


@pytest.mark.parametrize("tilt", [-12.0, -7.0, 0.0, 4.5, 9.0])
def test_the_tilt_of_the_text_is_found(tilt):
    tilted = rotate(lines_of_text(), tilt)
    assert text_angle(tilted) == pytest.approx(-tilt, abs=0.5)


def test_rotating_keeps_every_corner_and_fills_with_white():
    paper = lines_of_text()
    turned = rotate(paper, 10)
    assert turned.shape[0] > paper.shape[0] and turned.shape[1] > paper.shape[1]
    assert turned[0, 0] == 255
    # The ink is all still there (give or take smoothing at the edges)
    assert (turned < 128).sum() == pytest.approx((paper < 128).sum(), rel=0.03)
