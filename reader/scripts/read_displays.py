# scripts/read_displays.py
"""
Reads the 7-segment displays (trip meter, pump screen) and scores them against the labels.

    docker run --rm -v "$PWD:/app" tankiq-reader python scripts/read_displays.py

A field counts only if the number read equals the label exactly. Each digit's
margin (how clearly it beat the runner-up) is shown in brackets
when it is below SURE: those are the digits the app would highlight.
"""

import csv
import sys
from pathlib import Path

import cv2

from reader.display import SURE, read_pump, read_trip

ROOT = Path(__file__).resolve().parent.parent
LABELS = ROOT / "data" / "labels.csv"
PHOTOS = ROOT / "data" / "photos"


def shown(digits) -> str:
    return "".join(d.char + (f"[{d.margin}]" if d.margin < SURE else "") for d in digits) or "-"


def main() -> int:
    rows = list(csv.DictReader(LABELS.open(encoding="utf-8")))
    right = total = 0
    for row in rows:
        photo = cv2.imread(str(PHOTOS / row["photo"]))
        if row["trip_km"]:
            km, digits = read_trip(photo)
            ok = km == float(row["trip_km"])
            right, total = right + ok, total + 1
            print(f"{row['photo']} trip    want {row['trip_km']:>7}  read {km}  {shown(digits)}  {'OK' if ok else 'x'}")
        if row["shows"] == "pump":
            amount, litres, digits = read_pump(photo)
            for name, want, got in (("total", row["total"], amount), ("litres", row["amount"], litres)):
                ok = got == float(want)
                right, total = right + ok, total + 1
                print(f"{row['photo']} {name:7} want {want:>7}  read {got}  {'OK' if ok else 'x'}")
            print(f"{'':12} digits {shown(digits)}")
    print(f"\n{right}/{total} display numbers read exactly")
    return 0


if __name__ == "__main__":
    sys.exit(main())
