# scripts/prepare_photos.py
"""
Prepare receipt photos for the dataset (data/photos/). The dataset stays out of
git for now (see .gitignore), but every photo is cleaned anyway, so it can be
shared or published later without leaking anything about the person who took it.

    python scripts/prepare_photos.py PHOTO_OR_FOLDER [...]

For each photo:
- turns it upright (phones often store a photo sideways plus a "rotate me" tag);
- drops every piece of metadata: GPS location, phone make and model, time taken,
  colour profile, comments;
- shrinks it so the long side is at most 2000 pixels;
- saves a clean JPEG copy as data/photos/photo-NN.jpg;
- opens the copy again and checks that no metadata is left.

The originals are never changed. This does not hide what can be SEEN in a photo:
cover or crop out card numbers, number plates and names on loyalty cards first.
"""

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageOps

OUTPUT = Path(__file__).resolve().parent.parent / "data" / "photos"
MAX_SIDE = 2000
# HEIC (iPhone) needs an extra library: share or export those photos as JPEG
PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".webp"}
# EXIF tag numbers worth naming in the report
GPS_INFO = 0x8825
MAKE, MODEL, DATE_TIME = 0x010F, 0x0110, 0x0132


def photos(paths: list[str]) -> list[Path]:
    found: list[Path] = []
    for name in paths:
        path = Path(name)
        if path.is_dir():
            found += sorted(p for p in path.iterdir() if p.suffix.lower() in PHOTO_TYPES)
        elif path.is_file():
            found.append(path)
        else:
            sys.exit(f"Not found: {path}")
    return found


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
            sys.exit(f"Metadata survived in {target.name}; the copy was deleted.")
    return removed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("paths", nargs="+", help="photos, or folders of photos")
    args = parser.parse_args(argv)

    OUTPUT.mkdir(parents=True, exist_ok=True)
    taken = {p.name for p in OUTPUT.glob("photo-*.jpg")}
    number = 1
    for source in photos(args.paths):
        while f"photo-{number:02d}.jpg" in taken:
            number += 1
        target = OUTPUT / f"photo-{number:02d}.jpg"
        removed = clean_copy(source, target)
        taken.add(target.name)
        note = f"removed: {', '.join(removed)}" if removed else "no metadata found"
        print(f"{source.name} -> {target.name} ({note})")
    print(f"\nCheck each photo in {OUTPUT} for card numbers, plates and names before sharing them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
