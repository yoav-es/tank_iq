"""Where the numbers might be in a photo of a display, for the display model to read.

Marks are joined into lines at a few scales: with a small join, segments that
do not touch become one digit and digits one number; a larger join covers
bigger or more widely spaced digits. Every line-shaped area is a candidate.
The model reads them all, and what the numbers mean (a trip has one decimal,
a pump total two) decides which is which (reader.read).
"""

import cv2
import numpy as np

# Joins, as shares of the photo's longer side: how far apart two marks may be
# and still belong to one number
JOINS = (0.006, 0.012, 0.024)
MAX_CANDIDATES = 40


def lit(photo: np.ndarray) -> np.ndarray:
    """Light digits on a dark display, any colour: the brightest channel, as gray."""
    return photo.max(axis=2)


def dark_on_light(photo: np.ndarray) -> np.ndarray:
    """Dark digits on a light LCD (a pump), turned light on dark like the others."""
    return 255 - cv2.cvtColor(photo, cv2.COLOR_BGR2GRAY)


def marks(gray: np.ndarray) -> np.ndarray:
    """Pixels clearly brighter than their surroundings."""
    size = max(31, (min(gray.shape) // 20) | 1)
    return cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, size, -25)


def _overlap(a, b) -> float:
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[0] + a[2], b[0] + b[2]), min(a[1] + a[3], b[1] + b[3])
    inter = max(0, x1 - x0) * max(0, y1 - y0)
    return inter / float(a[2] * a[3] + b[2] * b[3] - inter)


def _cut_short(mask: np.ndarray, box) -> bool:
    """True when a digit-height mark sits just left of the box: the box holds
    only the end of a number (75.1 of 575.1), which the model reads as sure as
    the whole. Only the left: a number's decimals fix where it ends."""
    x, y, w, h = box
    strip = mask[y:y + h, max(0, x - int(0.8 * h)):x]
    rows = np.flatnonzero((strip > 0).any(axis=1))
    # From its top mark to its bottom one, not one column: a digit's segments
    # need not touch, and a tilted digit is spread over several columns
    return rows.size > 0 and rows[-1] - rows[0] >= 0.5 * h


def candidates(gray: np.ndarray) -> list[np.ndarray]:
    """Crops (light on dark) of every line-shaped group of marks, largest first;
    not those that cut a number short."""
    mask = marks(gray)
    side = max(gray.shape)
    boxes = []
    for join in JOINS:
        k = max(2, int(side * join))
        closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (k, k // 2 + 1)))
        count, _, stats, _ = cv2.connectedComponentsWithStats(closed)
        for x, y, w, h, area in stats[1:]:
            # A number is wider than tall, not a hair-thin line, and not the whole photo
            box = (int(x), int(y), int(w), int(h))
            if (h >= side * 0.012 and 1.2 <= w / h <= 14 and w < 0.9 * gray.shape[1]
                    and area >= 0.15 * w * h and not _cut_short(mask, box)):
                boxes.append(box)
    boxes.sort(key=lambda b: -b[3])
    kept = []
    for box in boxes:
        if all(_overlap(box, other) < 0.7 for other in kept):
            kept.append(box)
    crops = []
    for x, y, w, h in kept[:MAX_CANDIDATES]:
        m = int(h * 0.2)
        crops.append(gray[max(0, y - m):y + h + m, max(0, x - m):x + w + m])
    return crops
