"""The reader's one entry point: a photo and what it shows in, the fill-up's numbers out.

    reading = read(photo_bytes, "receipt")
    reading.fields["amount"]   # Field(value=40.018, sure=True)

Every number comes with `sure`: False means the app should leave the field
empty or highlight it for the user to check. Nothing here keeps the photo or
the text read from it (design notes section 11): it is decoded in memory,
read, and dropped when the function returns.
"""

from dataclasses import dataclass, field
from io import BytesIO
from typing import Literal

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from reader.display import SURE, Digit, read_pump, read_trip
from reader.fields import LITRES, PRICE, TOTAL, find_fields
from reader.privacy import MAX_SIDE
from reader.receipt import receipt_texts

Kind = Literal["receipt", "pump", "trip"]
KINDS: tuple[Kind, ...] = ("receipt", "pump", "trip")

# A phone photo is 12 to 50 megapixels. Anything larger is refused before its
# pixels are decoded, so a small file that claims to be huge (a "decompression
# bomb") cannot fill the memory.
MAX_PIXELS = 60_000_000


class NotAPhoto(ValueError):
    """The bytes are not an image this reader opens (JPEG, PNG or WebP)."""


class TooLarge(ValueError):
    """The image has more pixels than MAX_PIXELS."""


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
        with Image.open(BytesIO(data)) as image:
            if image.format not in {"JPEG", "PNG", "WEBP"}:
                raise NotAPhoto(image.format)
            if image.width * image.height > MAX_PIXELS:
                raise TooLarge(f"{image.width} x {image.height}")
            upright = ImageOps.exif_transpose(image).convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as err:
        raise NotAPhoto() from err
    upright.thumbnail((MAX_SIDE, MAX_SIDE))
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


def _read_pump(photo: np.ndarray) -> dict[str, Field]:
    total, litres, digits = read_pump(photo)
    # The two numbers check each other, like a receipt's three: total / litres
    # must be a price per litre that exists
    sure = (_all_sure(digits) and _within(litres, LITRES) and _within(total, TOTAL)
            and _within(total / litres, PRICE))
    return {
        "amount": Field(litres, sure),
        # The screen's price line is too small to read; total / litres is not
        # exact (the total is rounded), so the price is typed in
        "price_per_unit": Field(None, False),
        "total": Field(total, sure),
    }


def _read_trip(photo: np.ndarray) -> dict[str, Field]:
    km, digits = read_trip(photo)
    # At least "12.3": one digit before the decimal and one after is too little to
    # tell a trip from a stray mark, and nobody refuels after 1 km
    # Nothing but 1s is what a display with separate segments gives when each
    # upright segment is taken for a digit
    sure = (_all_sure(digits) and len(digits) >= 3 and _within(km, (0.0, MAX_TRIP_KM))
            and any(d.char != "1" for d in digits))
    return {"distance": Field(km, sure)}


READERS = {"receipt": _read_receipt, "pump": _read_pump, "trip": _read_trip}


def read(data: bytes, kind: Kind) -> Reading:
    """Read a photo of a receipt, a pump screen or a trip meter."""
    return Reading(kind, READERS[kind](decode(data)))
