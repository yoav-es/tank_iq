# scripts/add_photos.py
"""
Add photos to the dataset: clean each one, and label it from the TankIQ log.

    docker run --rm -v "$PWD:/app" -v "PHOTO_FOLDER:/photos:ro" tankiq-reader \
        python scripts/add_photos.py /photos --log /photos/fuel_log.csv --shows receipt+trip

For each photo not added before:
- saves a clean copy as data/photos/photo-NNN.jpg (upright, shrunk, all metadata
  removed and checked: see reader.privacy);
- records which original it came from in data/sources.csv, so running again
  skips it;
- labels it from the log: the phone's file name holds the date the photo was
  taken (20260620_120709.jpg), and the fill-up logged that day gives the litres,
  price and trip distance; the total is litres x price rounded to the agorot,
  as the pump computes it.

The log is TankIQ's CSV export (Log -> Export). Photos whose date matches no
entry, or several, are added without numbers and listed at the end, to sort out
by hand. Without --log, photos are only cleaned and added.

Cover card numbers, plates and names in the photos first: cleaning removes
hidden metadata, not what can be seen.
"""

import argparse
import csv
import re
import sys
from datetime import date
from pathlib import Path

from reader.privacy import PHOTO_TYPES, MetadataSurvived, clean_copy

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
PHOTOS = DATA / "photos"
LABELS = DATA / "labels.csv"
SOURCES = DATA / "sources.csv"
# What a photo shows: the receipt held up in front of the trip meter, or one of them
SHOWS = ["", "receipt+trip", "receipt", "pump", "trip"]
LABEL_FIELDS = ["photo", "shows", "date", "amount", "price_per_unit", "total", "trip_km", "notes"]
# The date in a phone's file name: 20260620_120709.jpg, IMG_20260620_..., IMG-20260620-WA0001
DATE_IN_NAME = re.compile(r"(20\d{2})(\d{2})(\d{2})")


def date_taken(name: str) -> date | None:
    match = DATE_IN_NAME.search(name)
    if not match:
        return None
    try:
        return date(*map(int, match.groups()))
    except ValueError:
        return None


def read_log(path: Path) -> dict[date, list[dict]]:
    """Fill-ups from a TankIQ CSV export, by date."""
    by_day: dict[date, list[dict]] = {}
    for row in csv.DictReader(path.open(encoding="utf-8")):
        by_day.setdefault(date.fromisoformat(row["date"]), []).append(row)
    return by_day


def label(photo: str, taken: date | None, log: dict[date, list[dict]] | None, shows: str = "") -> dict:
    """The labels row for one photo; numbers only when exactly one fill-up matches."""
    row = {field: "" for field in LABEL_FIELDS} | {"photo": photo, "shows": shows}
    if taken:
        row["date"] = taken.isoformat()
    if log is None:
        return row
    entries = log.get(taken, []) if taken else []
    if not taken:
        row["notes"] = "no date in the file name"
    elif not entries:
        row["notes"] = "no fill-up logged that day"
    elif len(entries) > 1:
        row["notes"] = f"{len(entries)} fill-ups logged that day"
    else:
        entry = entries[0]
        litres, price = float(entry["amount"]), float(entry["price_per_unit"])
        row |= {
            "amount": f"{litres:.3f}",
            "price_per_unit": f"{price:.3f}",
            "total": f"{round(litres * price + 1e-9, 2):.2f}",
            "trip_km": f"{float(entry['distance']):.1f}",
            "notes": "from the log",
        }
    return row


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("folders", nargs="+", type=Path, help="folders of photos")
    parser.add_argument("--log", type=Path, help="TankIQ's CSV export, to label the photos")
    parser.add_argument("--shows", default="", choices=SHOWS,
                        help="what every photo in this run shows; fix the odd one out in labels.csv")
    args = parser.parse_args(argv)
    log = read_log(args.log) if args.log else None

    PHOTOS.mkdir(parents=True, exist_ok=True)
    known = {r["source"] for r in csv.DictReader(SOURCES.open(encoding="utf-8"))} if SOURCES.exists() else set()
    number = len(list(PHOTOS.glob("photo-*.jpg")))
    new_labels, new_sources, to_check = [], [], []

    sources = sorted(p for folder in args.folders for p in folder.rglob("*") if p.suffix.lower() in PHOTO_TYPES)
    for source in sources:
        if source.name in known:
            continue
        number += 1
        target = PHOTOS / f"photo-{number:03d}.jpg"
        try:
            clean_copy(source, target)
        except MetadataSurvived:
            print(f"{source.name}: metadata survived cleaning, skipped", file=sys.stderr)
            number -= 1
            continue
        known.add(source.name)
        row = label(target.name, date_taken(source.name), log, args.shows)
        new_labels.append(row)
        new_sources.append({"photo": target.name, "source": source.name})
        if log is not None and row["notes"] != "from the log":
            to_check.append(f"{target.name} ({source.name}): {row['notes']}")

    _append(LABELS, LABEL_FIELDS, new_labels)
    _append(SOURCES, ["photo", "source"], new_sources)
    print(f"Added {len(new_labels)} photos ({len(new_labels) - len(to_check)} labelled from the log).")
    if to_check:
        print("To sort out by hand:\n  " + "\n  ".join(to_check))
    return 0


def _append(path: Path, fields: list[str], rows: list[dict]) -> None:
    new_file = not path.exists()
    with path.open("a", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fields)
        if new_file:
            writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    sys.exit(main())
