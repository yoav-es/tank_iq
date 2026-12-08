# scripts/read_receipts.py
"""
Reads litres, price and total from each receipt and scores them against the labels.

    docker run --rm -v "$PWD:/app" tankiq-reader python scripts/read_receipts.py

The receipt is cut out and cleaned (reader.receipt) and read by Tesseract in a
few page segmentation modes, with and without a digits-only whitelist. The
numbers are picked by the litres x price = total check (reader.fields). A field
counts only if it equals the label exactly; "not found" is better than wrong.
"""

import csv
import sys
from pathlib import Path

import cv2

from reader.fields import find_fields
from reader.ocr import DIGITS, ocr
from reader.receipt import clean, crop_receipt, find_receipt

ROOT = Path(__file__).resolve().parent.parent
LABELS = ROOT / "data" / "labels.csv"
PHOTOS = ROOT / "data" / "photos"
FIELDS = {"amount": "litres", "price_per_unit": "price", "total": "total"}


def main() -> int:
    rows = [r for r in csv.DictReader(LABELS.open(encoding="utf-8")) if "receipt" in r["shows"]]
    right = 0
    for row in rows:
        photo = cv2.imread(str(PHOTOS / row["photo"]))
        receipt = clean(crop_receipt(photo, find_receipt(photo)))
        texts = [ocr(receipt, psm, only=only) for psm in (4, 6, 11) for only in (None, DIGITS)]
        found = find_fields(texts)
        marks = []
        for label, field in FIELDS.items():
            got = getattr(found, field) if found else None
            ok = got == float(row[label])
            right += ok
            marks.append(f"{field} {got} {'OK' if ok else 'x (' + row[label] + ')'}")
        how = "" if not found else ("  [checked]" if found.checked else "  [price worked out]")
        print(f"{row['photo']}  " + "  ".join(marks) + how)
    print(f"\n{right}/{len(rows) * len(FIELDS)} receipt fields read exactly")
    return 0


if __name__ == "__main__":
    sys.exit(main())
