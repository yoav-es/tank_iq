# train/rows.py
"""
Drawn pictures of one row of a display (a trip meter, a pump's total), with the
number they show, for training and checking the display model.

Every picture is the row alone, light digits on dark, 32 pixels high and 160
wide: what the reader cuts out of a photo before asking the model. The styles
vary on purpose: 7-segment digits (thick or thin, touching or with gaps between
the segments, upright or slanted), the ordinary fonts of a TFT display, and
dot-matrix digits; then a phone's tilt, blur, glare, noise and compression.

The Liberation fonts are never used for training (HELD_OUT): checking on them
shows how the model does on a style it has not seen.
"""

import random
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from stress import FONTS, font_file, segment_row  # noqa: E402

# The same crop format as the service, from the service's own code
from reader.model import to_input  # noqa: E402

HELD_OUT = "Liberation"

# (digits before the point, digits after it): trip meters, money, litres and
# price, then whole numbers (speed, odometer) that the reader must tell apart
FORMATS = [(1, 1), (2, 1), (3, 1), (4, 1), (2, 2), (3, 2), (4, 2), (1, 3), (2, 3), (2, 0), (3, 0), (5, 0), (6, 0)]


def number(rng: random.Random) -> str:
    whole, decimals = rng.choice(FORMATS)
    text = str(rng.randint(10 ** (whole - 1) if whole > 1 else 0, 10**whole - 1))
    if decimals:
        text += "." + "".join(rng.choice("0123456789") for _ in range(decimals))
    return text


def fonts(held_out: bool, rng: random.Random) -> str:
    """A font file: only the held-out family, or anything but it."""
    for _ in range(50):
        path = font_file(rng.choice(list(FONTS)), rng)
        if (HELD_OUT in path) == held_out:
            return path
    raise RuntimeError("no font for this split")


def seven_segment(text: str, rng: random.Random) -> np.ndarray:
    digits = text.replace(".", "")
    point = len(text) - text.index(".") - 1 if "." in text else None
    h = rng.randint(40, 90)
    return segment_row(digits, h, rng.uniform(0.08, 0.22), rng.uniform(0.0, 1.2), rng.choice([0, 0.1, 0.2]), point)


def font_row(text: str, rng: random.Random, held_out: bool) -> np.ndarray:
    size = rng.randint(40, 80)
    font = ImageFont.truetype(fonts(held_out, rng), size)
    left, top, right, bottom = font.getbbox(text)
    image = Image.new("L", (right - left + 10, bottom - top + 10), 0)
    ImageDraw.Draw(image).text((5 - left, 5 - top), text, font=font, fill=255)
    row = np.array(image)
    slant = rng.choice([0, 0, 0.15])
    if slant:
        h = row.shape[0]
        row = cv2.copyMakeBorder(row, 0, 0, int(h * slant), int(h * slant), cv2.BORDER_CONSTANT, value=0)
        row = cv2.warpAffine(row, np.float32([[1, -slant, slant * h], [0, 1, 0]]), (row.shape[1], h))
    return row


def dot_matrix(text: str, rng: random.Random) -> np.ndarray:
    """The text drawn small, then every pixel turned into a round dot."""
    font = ImageFont.truetype(fonts(False, rng), 11)
    left, top, right, bottom = font.getbbox(text)
    small = Image.new("L", (right - left + 2, bottom - top + 2), 0)
    ImageDraw.Draw(small).text((1 - left, 1 - top), text, font=font, fill=255)
    grid = np.array(small) > 100
    pitch = rng.randint(5, 8)
    row = np.zeros((grid.shape[0] * pitch, grid.shape[1] * pitch), np.uint8)
    for y, x in zip(*np.nonzero(grid)):
        cv2.circle(row, (x * pitch + pitch // 2, y * pitch + pitch // 2), max(1, pitch * 2 // 5), 255, -1)
    return row


def camera(row: np.ndarray, rng: random.Random) -> np.ndarray:
    """Margins and clutter as the reader's crop would leave them, then what a phone adds."""
    h = row.shape[0]
    top, bottom = int(h * rng.uniform(0.05, 0.35)), int(h * rng.uniform(0.05, 0.35))
    left, right = int(h * rng.uniform(0.0, 0.4)), int(h * rng.uniform(0.0, 0.6))
    image = cv2.copyMakeBorder(row, top, bottom, left, right, cv2.BORDER_CONSTANT, value=0)
    if rng.random() < 0.25:  # a unit or a sliver of a neighbouring row
        y = rng.choice([0, image.shape[0] - max(2, top // 2)])
        x = rng.randint(0, image.shape[1] - 1)
        cv2.rectangle(image, (x, y), (x + rng.randint(5, h), y + max(2, top // 2)), 255, -1)
    if rng.random() < 0.6:
        turn = cv2.getRotationMatrix2D((image.shape[1] / 2, image.shape[0] / 2), rng.uniform(-4, 4), 1)
        image = cv2.warpAffine(image, turn, (image.shape[1], image.shape[0]))
    if rng.random() < 0.3:  # glow of a lit display
        image = np.maximum(image, (cv2.GaussianBlur(image, (0, 0), h / 15) * 0.7).astype(np.uint8))
    background, ink = rng.randint(0, 90), rng.randint(130, 255)
    image = background + image.astype(np.float32) / 255 * (ink - background)
    if rng.random() < 0.3:  # glare across part of the row
        image += np.linspace(0, rng.uniform(20, 70), image.shape[1])[None, :][:, :: rng.choice([1, -1])]
    blur = rng.choice([0, 0, 0.6, 1.2, 2.0])
    if blur:
        image = cv2.GaussianBlur(image, (0, 0), blur * h / 40)
    image += np.random.default_rng(rng.randint(0, 10**6)).normal(0, rng.uniform(0, 12), image.shape)
    image = np.clip(image, 0, 255).astype(np.uint8)
    ok, jpeg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, rng.randint(40, 95)])
    return cv2.imdecode(jpeg, cv2.IMREAD_GRAYSCALE)


def sample(rng: random.Random, held_out: bool = False) -> tuple[np.ndarray, str]:
    """One picture and its text."""
    text = number(rng)
    if held_out:
        row = font_row(text, rng, held_out=True)
    else:
        style = rng.random()
        row = seven_segment(text, rng) if style < 0.6 else font_row(text, rng, False) if style < 0.85 \
            else dot_matrix(text, rng)
    return to_input(camera(row, rng)), text
