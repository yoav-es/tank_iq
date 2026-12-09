"""Cleaning a photo before it joins the dataset: pixels only, no metadata.

Phones store the GPS location, the phone model and the time a photo was taken
inside the file. A clean copy is drawn into a fresh image and saved without any
of it, then opened again to check that nothing is left.

This does not hide what can be SEEN in a photo: card numbers, number plates and
names must be covered by hand first (with a solid box, not a blur).
"""

from pathlib import Path

from PIL import Image, ImageOps

MAX_SIDE = 2000
# HEIC (iPhone) needs an extra library: share or export those photos as JPEG
PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".webp"}
# EXIF tag numbers worth naming in the report
GPS_INFO = 0x8825
MAKE, MODEL, DATE_TIME = 0x010F, 0x0110, 0x0132


class MetadataSurvived(Exception):
    """The clean copy still held metadata; it has been deleted."""


def what_it_holds(image: Image.Image) -> list[str]:
    """The kinds of personal metadata in a photo, for the report."""
    exif = image.getexif()
    found = []
    if exif.get_ifd(GPS_INFO) or GPS_INFO in exif:
        found.append("GPS location")
    if MAKE in exif or MODEL in exif:
        found.append("phone model")
    if DATE_TIME in exif:
        found.append("time taken")
    if len(exif) and not found:
        found.append("other EXIF data")
    if image.info.get("icc_profile"):
        found.append("colour profile")
    return found


def clean_copy(source: Path, target: Path) -> list[str]:
    """Save an upright, shrunk, metadata-free JPEG copy of source as target.
    Returns what was removed. The original is never changed."""
    with Image.open(source) as original:
        removed = what_it_holds(original)
        upright = ImageOps.exif_transpose(original).convert("RGB")
    upright.thumbnail((MAX_SIDE, MAX_SIDE))
    # A fresh image holds pixels only; saving without exif= or icc_profile=
    # writes no metadata at all
    pixels_only = Image.new("RGB", upright.size)
    pixels_only.paste(upright)
    pixels_only.save(target, "JPEG", quality=90)

    with Image.open(target) as check:
        if len(check.getexif()) or check.info.get("icc_profile"):
            target.unlink()
            raise MetadataSurvived(target.name)
    return removed
