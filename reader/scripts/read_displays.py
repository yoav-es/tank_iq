# scripts/read_displays.py
"""
Reads the 7-segment displays (trip meter, pump screen) and scores them against the labels.

    docker run --rm -v "$PWD:/app" tankiq-reader python scripts/read_displays.py

Each number is right, wrong, or not sure: nothing read, or a digit whose margin
(how clearly it beat the runner-up, shown in brackets) is below SURE. The app
leaves those to be checked or typed in, so not sure is better than wrong.
"""

import sys

import cv2

from dataset import PHOTOS, labels, summary
from reader.display import SURE, read_pump, read_trip


def shown(digits) -> str:
    return "".join(d.char + (f"[{d.margin}]" if d.margin < SURE else "") for d in digits) or "-"


def outcome(got, want, digits) -> str:
    if got is None or any(d.margin < SURE for d in digits):
        return "unsure"
    return "right" if got == float(want) else "wrong"


def main() -> int:
    results = []
    for row in labels():
        photo = cv2.imread(str(PHOTOS / row["photo"]))
        if row["trip_km"]:
            km, digits = read_trip(photo)
            result = outcome(km, row["trip_km"], digits)
            results.append((row["set"], result))
            print(f"{row['set']:5} {row['photo']} trip    want {row['trip_km']:>7}  read {km}  {shown(digits)}  {result}")
        if row["shows"] == "pump":
            total, litres, digits = read_pump(photo)
            for name, want, got in (("total", row["total"], total), ("litres", row["amount"], litres)):
                result = outcome(got, want, digits)
                results.append((row["set"], result))
                print(f"{row['set']:5} {row['photo']} {name:7} want {want:>7}  read {got}  {result}")
            print(f"{'':18} digits {shown(digits)}")
    print("\n" + summary(results, "display numbers"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
