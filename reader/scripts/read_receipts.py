# scripts/read_receipts.py
"""
Reads litres, price and total from each receipt and scores them against the labels.

    docker run --rm -v "$PWD:/app" tankiq-reader python scripts/read_receipts.py

The receipt is cut out and cleaned (reader.receipt) and read by Tesseract in a
few page segmentation modes, with and without a digits-only whitelist. The
numbers are picked by the litres x price = total check (reader.fields). Each
field is right, wrong, or not sure (no answer: the app leaves it to be typed
in). Not sure is better than wrong, since the app would pre-fill a wrong value.
"""

import sys

import cv2

from dataset import PHOTOS, labels, summary
from reader.fields import find_fields
from reader.ocr import DIGITS, ocr
from reader.receipt import clean, crop_receipt, find_receipt

FIELDS = {"amount": "litres", "price_per_unit": "price", "total": "total"}


def main() -> int:
    results = []
    for row in [r for r in labels() if "receipt" in r["shows"]]:
        photo = cv2.imread(str(PHOTOS / row["photo"]))
        receipt = clean(crop_receipt(photo, find_receipt(photo)))
        texts = [ocr(receipt, psm, only=only) for psm in (4, 6, 11) for only in (None, DIGITS)]
        found = find_fields(texts)
        marks = []
        for label, field in FIELDS.items():
            got = getattr(found, field) if found else None
            outcome = "unsure" if got is None else "right" if got == float(row[label]) else "wrong"
            results.append((row["set"], outcome))
            marks.append(f"{field} {'-' if got is None else got}"
                         + ("" if outcome == "right" else f" x ({row[label]})" if outcome == "wrong" else ""))
        print(f"{row['set']:5} {row['photo']}  " + ("  ".join(marks) if found else "not sure: typed by hand"))
    print("\n" + summary(results, "receipt fields"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
