"""Reads 7-segment displays: the car's trip meter and the fuel pump's screen.

Tesseract is trained on printed fonts and reads neither. A 7-segment digit is
simpler than a font: each digit is a fixed set of lit segments, so after
finding a digit it is enough to check which of its seven segments are on.

        a
      f   b        segment order in a pattern: a b c d e f g
        g
      e   c
        d

Steps: mask the segment pixels -> find rows of equal-height blobs (the digits)
-> straighten italic digits -> measure how full each segment's zone is ->
match the nearest known pattern. How much nearer the best pattern is than the
runner-up is kept as the margin, so the app can highlight digits the reader is
unsure of.
"""

from dataclasses import dataclass

import cv2
import numpy as np

# Which segments are on for each digit; the second set covers common font
# variants (a 6 or 9 without its tail, a 7 with a hook at top left).
PATTERNS = {
    "0": "1111110", "1": "0110000", "2": "1101101", "3": "1111001", "4": "0110011",
    "5": "1011011", "6": "1011111", "7": "1110000", "8": "1111111", "9": "1111011",
}
VARIANTS = {"6": "0011111", "9": "1110011", "7": "1110010"}

# Where each segment lies inside the digit's box, as fractions (x0, x1, y0, y1).
ZONES = {
    "a": (0.25, 0.75, 0.00, 0.16), "b": (0.70, 1.00, 0.14, 0.44),
    "c": (0.70, 1.00, 0.56, 0.86), "d": (0.25, 0.75, 0.84, 1.00),
    "e": (0.00, 0.30, 0.56, 0.86), "f": (0.00, 0.30, 0.14, 0.44),
    "g": (0.25, 0.75, 0.42, 0.58),
}
NARROW = 0.38       # a blob narrower than this share of its height is a "1"
SURE = 0.5          # a margin below this marks a digit as unsure
# Every digit, a 1 included, spans nearly the row's height. A shorter piece is
# a stray segment: on displays whose segments do not touch, a lone upright
# segment looks exactly like a 1, so it is never trusted.
TALL = 0.6  # measured: real digits span 0.70 or more, a lone segment about 0.5


@dataclass
class Digit:
    char: str
    margin: float  # how much nearer the best pattern is than the runner-up; small = unsure


def lit_mask(photo: np.ndarray) -> np.ndarray:
    """Trip meter: lit segments are bright and warm (red, orange or yellow).
    The chrome is just as bright but colourless, so saturation excludes it."""
    h, s, v = cv2.split(cv2.cvtColor(photo, cv2.COLOR_BGR2HSV))
    warm = (h <= 40) | (h >= 170)
    return ((v >= 220) & (s >= 30) & warm).astype(np.uint8) * 255


def dark_mask(photo: np.ndarray) -> np.ndarray:
    """Pump screen: dark segments on a light LCD. The window is large so thick
    segments come out solid, not as outlines."""
    gray = cv2.cvtColor(photo, cv2.COLOR_BGR2GRAY)
    window = (min(gray.shape) // 8) | 1  # odd, as OpenCV requires
    return cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
                                 cv2.THRESH_BINARY_INV, window, 25)


def boxes(mask: np.ndarray, join: int) -> list[tuple[int, int, int, int]]:
    """Bounding boxes of blobs, after joining the small gaps between one digit's segments."""
    joined = cv2.morphologyEx(mask, cv2.MORPH_CLOSE,
                              cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (join, join)))
    count, _, stats, _ = cv2.connectedComponentsWithStats(joined)
    return [tuple(stats[i][:4]) for i in range(1, count)]


def join_stacked(blobs: list[tuple[int, int, int, int]]) -> list[tuple[int, int, int, int]]:
    """Join blobs lying one above the other with a small gap: the pieces of one digit.

    The trip meter's 7 has no middle segment, so its top (a, b) and its lower
    stroke (c) do not touch. Each piece is half a digit tall and was dropped as
    too short, so a leading 7 went missing (728.7 read as 72.8).

    Each piece joins at most once, and only with a piece of similar height into
    a digit-shaped box: joining in a chain once merged a whole display with its
    lit frame."""
    result, used = [], set()
    for i, (x, y, w, h) in enumerate(blobs):
        if i in used:
            continue
        for j in range(i + 1, len(blobs)):
            if j in used:
                continue
            x2, y2, w2, h2 = blobs[j]
            overlap = min(x + w, x2 + w2) - max(x, x2)
            gap = max(y, y2) - min(y + h, y2 + h2)
            left, top = min(x, x2), min(y, y2)
            width, height = max(x + w, x2 + w2) - left, max(y + h, y2 + h2) - top
            if (overlap >= 0.3 * min(w, w2) and 0 <= gap <= 0.5 * min(h, h2)
                    and max(h, h2) <= 2 * min(h, h2) and 1 <= height / width <= 3):
                x, y, w, h = left, top, width, height
                used.add(j)
                break
        result.append((x, y, w, h))
    return result


def digit_rows(mask: np.ndarray, join: int, stacked: bool = False) -> list[list[tuple[int, int, int, int]]]:
    """Rows of digit-shaped blobs: about the same height, side by side, close together.
    Tallest row first. stacked: first join pieces of a digit lying one above the
    other (not on the pump, whose two rows of digits are stacked too)."""
    min_height = mask.shape[0] // 50
    found = boxes(mask, join)
    if stacked:
        found = join_stacked([b for b in found if b[3] >= min_height // 2])
    # Blurred or dotted digits can join into one wide blob, so wide blobs are kept;
    # read_row splits them again.
    blobs = [b for b in found if b[3] >= min_height and 0.25 <= b[3] / b[2] <= 10]
    rows, used = [], set()
    for seed in sorted(blobs, key=lambda b: -b[3]):
        if seed in used:
            continue
        x, y, w, h = seed
        mates = sorted((b for b in blobs if b not in used
                        and abs(b[3] - h) <= 0.25 * h
                        and abs((b[1] + b[3] / 2) - (y + h / 2)) <= 0.25 * h), key=lambda b: b[0])
        # Split where the gap is too wide to be the same number.
        run = [seed]
        for group in _runs(mates, max_gap=1.2 * h):
            if seed in group:
                run = group
        used.update(run)
        if len(run) >= 2:
            rows.append(run)
    return sorted(rows, key=lambda r: -max(b[3] for b in r))


def _runs(blobs, max_gap):
    group = []
    for b in blobs:
        if group and b[0] - (group[-1][0] + group[-1][2]) > max_gap:
            yield group
            group = []
        group.append(b)
    if group:
        yield group


def straighten(row_image: np.ndarray) -> np.ndarray:
    """Undo italics: try shears and keep the one where the digits stand narrowest."""
    h, w = row_image.shape
    pad = h // 2
    padded = cv2.copyMakeBorder(row_image, 0, 0, pad, pad, cv2.BORDER_CONSTANT, value=0)
    best, best_width = padded, None
    for k in np.linspace(-0.35, 0.35, 29):
        sheared = cv2.warpAffine(padded, np.float32([[1, k, -k * h / 2], [0, 1, 0]]),
                                 (padded.shape[1], h))
        width = int(np.count_nonzero(sheared.any(axis=0)))
        if best_width is None or width < best_width:
            best, best_width = sheared, width
    return best


def segment_fill(digit: np.ndarray) -> np.ndarray:
    """How full each segment's zone is, 0 to 1, scaled so the fullest is 1: a
    faint display then counts the same as a bright one."""
    h, w = digit.shape
    fill = np.array([
        np.count_nonzero(zone) / zone.size
        for x0, x1, y0, y1 in ZONES.values()
        for zone in [digit[int(y0 * h):max(int(y1 * h), int(y0 * h) + 1),
                           int(x0 * w):max(int(x1 * w), int(x0 * w) + 1)]]
    ])
    return fill / fill.max() if fill.max() else fill


def classify(digit: np.ndarray) -> Digit:
    """The known pattern nearest to the measured fills.

    The distance is soft (the sum of differences between fill and pattern), not
    a count of segments on or off: a segment half covered by a neighbour's
    stroke (this font's 7 bends into the bottom zone) then weighs half, instead
    of flipping to "on" and tying a 7 with a 3."""
    h, w = digit.shape
    if w < NARROW * h:
        return Digit("1", 1.0)
    fill = segment_fill(digit)
    best: dict[str, float] = {}
    for char, pattern in list(PATTERNS.items()) + list(VARIANTS.items()):
        distance = float(np.abs(fill - np.array([int(c) for c in pattern])).sum())
        best[char] = min(distance, best.get(char, distance))
    first, second = sorted(best.items(), key=lambda item: item[1])[:2]
    return Digit(first[0], round(second[1] - first[1], 2))


def split_columns(upright: np.ndarray) -> list[tuple[int, int]]:
    """Column ranges of the digits in a straightened row.

    Digits are separated by empty columns. The decimal point sits at the very
    bottom and can bridge two digits, so only the top 80% of the row is looked
    at. A range still too wide for one digit (digits blurred together) is cut
    at its thinnest columns."""
    height = upright.shape[0]
    ink = np.count_nonzero(upright[:int(0.8 * height)], axis=0)
    runs, start = [], None
    for x, filled in enumerate(list(ink > 0) + [False]):
        if filled and start is None:
            start = x
        elif not filled and start is not None:
            runs.append((start, x))
            start = None
    runs = [r for r in runs if r[1] - r[0] >= 0.08 * height]  # specks
    normal = [r[1] - r[0] for r in runs if 0.4 * height <= r[1] - r[0] <= 0.9 * height]
    width = float(np.median(normal)) if normal else 0.65 * height
    digits = []
    for x0, x1 in runs:
        count = max(1, round((x1 - x0) / width))
        cuts = [x0]
        for i in range(1, count):
            guess = x0 + i * (x1 - x0) // count
            window = slice(guess - int(0.2 * width), guess + int(0.2 * width))
            cuts.append(window.start + int(np.argmin(ink[window])))
        cuts.append(x1)
        digits += list(zip(cuts, cuts[1:]))
    return digits


def read_row(mask: np.ndarray, row) -> list[Digit]:
    """The digits of one row, left to right."""
    x0 = min(b[0] for b in row)
    y0 = min(b[1] for b in row)
    x1 = max(b[0] + b[2] for b in row)
    y1 = max(b[1] + b[3] for b in row)
    upright = straighten(mask[y0:y1, x0:x1])
    digits = []
    for left, right in split_columns(upright):
        column = upright[:, left:right]
        rows = np.flatnonzero(column.any(axis=1))
        digit = classify(column[rows[0]:rows[-1] + 1])
        if rows[-1] - rows[0] + 1 < TALL * upright.shape[0]:
            digit = Digit(digit.char, 0.0)
        digits.append(digit)
    return digits


def as_number(digits: list[Digit], decimals: int) -> float | None:
    """Digits plus the display's fixed number of decimals. Displays use a fixed
    format, so the decimal point's position is known without finding the dot."""
    if len(digits) <= decimals:
        return None
    text = "".join(d.char for d in digits)
    return float(f"{text[:-decimals]}.{text[-decimals:]}") if decimals else float(text)


def read_trip(photo: np.ndarray) -> tuple[float | None, list[Digit]]:
    """The trip distance in km (one decimal). The tallest digit row is the trip meter."""
    mask = lit_mask(photo)
    rows = digit_rows(mask, join=5, stacked=True)
    if not rows:
        return None, []
    digits = read_row(mask, rows[0])
    return as_number(digits, 1), digits


def read_pump(photo: np.ndarray) -> tuple[float | None, float | None, list[Digit]]:
    """(total, litres) from a pump screen, total on top.

    Other parts of the pump (its frame, the brand's logo) also form rows of tall
    blobs, often taller than the digits. They match no digit clearly, so the
    two rows read most clearly (highest average margin) are the screen."""
    mask = dark_mask(photo)
    rows = []
    for row in digit_rows(mask, join=15):
        digits = read_row(mask, row)
        if len(digits) >= 3:
            rows.append((float(np.mean([d.margin for d in digits])), min(b[1] for b in row), digits))
    if len(rows) < 2:
        return None, None, []
    clearest = sorted(rows, key=lambda r: -r[0])[:2]
    (_, _, total_digits), (_, _, litre_digits) = sorted(clearest, key=lambda r: r[1])
    return as_number(total_digits, 2), as_number(litre_digits, 3), total_digits + litre_digits
