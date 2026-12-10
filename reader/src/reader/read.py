"""The reader's one entry point: a photo and what it shows in, the fill-up's numbers out.

    reading = read(photo_bytes, "receipt")
    reading.fields["amount"]   # Field(value=40.018, sure=True)

Every number comes with `sure`: False means the app should leave the field
empty or highlight it for the user to check. Nothing here keeps the photo or
the text read from it (design notes section 11): it is decoded in memory,
read, and dropped when the function returns.
"""

import math
import re
from dataclasses import dataclass, field
from io import BytesIO
from typing import Literal

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from reader import model, regions
from reader.display import SURE, Digit, read_pump, read_trip
from reader.fields import LITRES, PRICE, TOTAL, find_fields
from reader.privacy import MAX_SIDE
from reader.receipt import receipt_texts

Kind = Literal["receipt", "pump", "trip"]
KINDS: tuple[Kind, ...] = ("receipt", "pump", "trip")

# A phone photo is 12 to 50 megapixels. Anything larger is refused before its
# pixels are decoded, so a small file that claims to be huge (a "decompression
# bomb") cannot fill the memory. A JPEG is decoded straight at reduced size
# (see decode), so even 60 megapixels take little memory; PNG and WebP cannot
# be, so they have a lower limit: a one-colour PNG of 16 megapixels is a few
# kilobytes, but about 50 MB once decoded.
MAX_PIXELS = 60_000_000
MAX_PIXELS_FULL_DECODE = 16_000_000
FORMATS = ["JPEG", "PNG", "WEBP"]


class NotAPhoto(ValueError):
    """The bytes are not an image this reader opens (JPEG, PNG or WebP)."""


class TooLarge(ValueError):
    """The image has more pixels than MAX_PIXELS (MAX_PIXELS_FULL_DECODE for PNG, WebP)."""


@dataclass
class Field:
    value: float | None
    sure: bool


@dataclass
class Reading:
    kind: Kind
    # Named like TankIQ's entry fields: amount (litres), price_per_unit, distance (km);
    # total is not an entry field, but shows the user what was read
    fields: dict[str, Field] = field(default_factory=dict)


def decode(data: bytes) -> np.ndarray:
    """The photo as OpenCV pixels: upright (phones store the turn in the metadata)
    and shrunk to MAX_SIDE, the size the reader was tuned and measured on."""
    try:
        # formats=: only these three decoders may look at the bytes, not every
        # format Pillow knows
        with Image.open(BytesIO(data), formats=FORMATS) as image:
            pixels = image.width * image.height
            limit = MAX_PIXELS if image.format == "JPEG" else MAX_PIXELS_FULL_DECODE
            if pixels > limit:
                raise TooLarge(f"{image.width} x {image.height}")
            if image.format == "JPEG":
                # Decode at 1/2, 1/4 or 1/8 size, never below what MAX_SIDE needs
                scale = min(1.0, MAX_SIDE / max(image.size))
                image.draft("RGB", (math.ceil(image.width * scale), math.ceil(image.height * scale)))
            image.thumbnail((MAX_SIDE, MAX_SIDE))
            upright = ImageOps.exif_transpose(image).convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as err:
        raise NotAPhoto() from err
    return cv2.cvtColor(np.asarray(upright), cv2.COLOR_RGB2BGR)


def _all_sure(digits: list[Digit]) -> bool:
    return bool(digits) and all(d.margin >= SURE for d in digits)


def _read_receipt(photo: np.ndarray) -> dict[str, Field]:
    try:
        found = find_fields(receipt_texts(photo))
    except ValueError:  # no paper in the photo
        found = None
    # The three numbers passed the litres x price = total check together, or
    # none is given: a guess would be pre-filled and might be saved unchecked
    return {
        "amount": Field(found.litres if found else None, found is not None),
        "price_per_unit": Field(found.price if found else None, found is not None),
        "total": Field(found.total if found else None, found is not None),
    }


# No fill-up drives further than this on one tank: a longer "trip" is a misread
MAX_TRIP_KM = 1500.0


def _within(value: float | None, limits: tuple[float, float]) -> bool:
    return value is not None and limits[0] <= value <= limits[1]


# The display model's answer counts only when it is at least this confident
# about every character (reader.model.decode)
MODEL_SURE = 0.9
# 307.7: a trip meter has one decimal, and at least 3 digits, as the 7-segment
# reader requires (a dashboard's 9.6, e.g. litres per 100 km, is not a trip)
TRIP_FORMAT = re.compile(r"^\d{2,4}\.\d$")
MONEY_FORMAT = re.compile(r"^\d{1,4}\.\d\d$")  # 318.86: a pump's total
THREE_FORMAT = re.compile(r"^\d{1,3}\.\d{3}$")  # 42.401 litres, 7.520 a litre


def _whole(texts: set[str]) -> list[str]:
    """The readings that are not part of a longer one: 74.08 inside 174.08 is an
    area that cut the number short."""
    return [t for t in texts if not any(t != longer and t in longer for longer in texts)]


def _confident(gray: np.ndarray) -> list[str]:
    """What the display model reads, confidently and whole, in the candidate areas."""
    if not model.available():
        return []
    return _whole({text for text, sure in model.read_rows(regions.candidates(gray))
                   if sure >= MODEL_SURE})


def _model_pump(texts: list[str]) -> tuple[float, float, float] | None:
    """(total, litres, price) when the model read all three rows and they check
    out (litres x price = total) one way only. Total and litres alone are not
    enough: the price row read as the litres can also give a plausible price."""
    totals = {float(t) for t in texts if MONEY_FORMAT.match(t) and _within(float(t), TOTAL)}
    threes = {float(t) for t in texts if THREE_FORMAT.match(t)}
    checked = {(t, litres, price) for litres in threes for price in threes for t in totals
               if litres != price and _within(litres, LITRES) and _within(price, PRICE)
               and round(litres * price + 1e-9, 2) == t}
    return checked.pop() if len(checked) == 1 else None


def _read_pump(photo: np.ndarray) -> dict[str, Field]:
    total, litres, digits = read_pump(photo)
    # The two numbers check each other, like a receipt's three: total / litres
    # must be a price per litre that exists
    sure = (_all_sure(digits) and _within(litres, LITRES) and _within(total, TOTAL)
            and _within(total / litres, PRICE))
    price = None
    texts = _confident(regions.dark_on_light(photo))
    # The model read a longer number that holds one of these: the 7-segment
    # reader took part of a row (28.50 of 28.504)
    if sure and any(n != t and n in t for n in (f"{total:.2f}", f"{litres:.3f}") for t in texts):
        sure = False
    found = _model_pump(texts)
    if found:
        if sure and (total, litres) != found[:2]:
            sure = False  # both readers sure, of different numbers: neither is trusted
        else:
            (total, litres, price), sure = found, True
    return {
        "amount": Field(litres, sure),
        # Given only when the model read the pump's price row and litres x price =
        # total; total / litres alone is not exact (the total is rounded)
        "price_per_unit": Field(price, price is not None and sure),
        "total": Field(total, sure),
    }


def _model_trip(photo: np.ndarray) -> tuple[float | None, set[str]]:
    """(the one confident reading shaped like a trip, or None; all confident readings).
    A trip has one decimal and is up to 1,500 km: a speedometer or a clock has no
    single decimal, and two different trips is no answer."""
    texts = set(_confident(regions.lit(photo)))
    found = {float(t) for t in texts if TRIP_FORMAT.match(t) and 0 < float(t) <= MAX_TRIP_KM}
    return (found.pop() if len(found) == 1 else None), texts


def _one_digit_apart(km: float | None, found: float) -> bool:
    """The model corrects one digit the 7-segment reader read (434.9 to 834.9):
    the same number of digits, different in one place at most."""
    if km is None:
        return False
    a, b = f"{km:.1f}", f"{found:.1f}"
    return len(a) == len(b) and sum(x != y for x, y in zip(a, b)) <= 1


def _read_trip(photo: np.ndarray) -> dict[str, Field]:
    km, digits = read_trip(photo)
    # At least "12.3": one digit before the decimal and one after is too little to
    # tell a trip from a stray mark, and nobody refuels after 1 km
    # Nothing but 1s is what a display with separate segments gives when each
    # upright segment is taken for a digit
    sure = (_all_sure(digits) and len(digits) >= 3 and _within(km, (0.0, MAX_TRIP_KM))
            and any(d.char != "1" for d in digits))
    found, texts = _model_trip(photo)
    if found is not None:
        if sure and km != found:
            sure = False  # both readers sure, of different numbers: neither is trusted
        elif sure or _one_digit_apart(km, found):
            km, sure = found, True
        # else: the model alone, on a number the 7-segment reader did not see as
        # such; it can misread a whole style the same way (4 as 1), so not sure
        else:
            km, sure = found, False
    elif km is not None and len(digits) >= 3 and _within(km, (0.0, MAX_TRIP_KM)):
        # The trip meter's decimal point is small, and the model often misses it:
        # the same digits read by both readers, each on its own, is agreement
        sure = sure or f"{km:.1f}".replace(".", "") in texts
    return {"distance": Field(km, sure)}


READERS = {"receipt": _read_receipt, "pump": _read_pump, "trip": _read_trip}


def read(data: bytes, kind: Kind) -> Reading:
    """Read a photo of a receipt, a pump screen or a trip meter."""
    return Reading(kind, READERS[kind](decode(data)))
