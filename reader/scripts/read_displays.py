# scripts/read_displays.py
"""
Reads the trip meters and pump screens and scores them against the labels.

    docker run --rm -v "$PWD:/app" tankiq-reader python scripts/read_displays.py

Goes through reader.read.read(), as the service does: the 7-segment reader,
the display model, and the checks on what the numbers mean. Each number is
right, wrong, or not sure (left to be checked or typed in), so not sure is
better than wrong.
"""

import sys

from dataset import PHOTOS, labels, summary
from reader.read import read


def outcome(field, want) -> str:
    if not field.sure or field.value is None:
        return "unsure"
    return "right" if field.value == float(want) else "wrong"


def main() -> int:
    results = []
    for row in labels():
        data = (PHOTOS / row["photo"]).read_bytes()
        checks = []
        if row["trip_km"]:
            checks.append(("trip", "distance", row["trip_km"]))
        if row["shows"] == "pump":
            checks += [("pump", "total", row["total"]), ("pump", "amount", row["amount"])]
        readings = {kind: read(data, kind) for kind in {c[0] for c in checks}}
        for kind, name, want in checks:
            field = readings[kind].fields[name]
            result = outcome(field, want)
            results.append((row["set"], result))
            print(f"{row['set']:5} {row['photo']} {name:8} want {want:>7}  read {field.value}"
                  f"{'' if field.sure else ' (not sure)'}  {result}")
    print("\n" + summary(results, "display numbers"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
