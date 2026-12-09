# scripts/crop_receipt.py
"""
Step 1: cut the receipt out of the photo before Tesseract reads it.

    docker run --rm -v "$PWD:/app" tankiq-reader python scripts/crop_receipt.py

Same measure as scripts/baseline.py (is each labelled number anywhere in the
text?), so the two can be compared. Tries the cropped colour image and the
cleaned black-and-white one, each with two page segmentation modes. Crops and
text go to reports/runs/receipt/ (ignored by git) for checking by eye.
"""

import csv
import sys
from pathlib import Path

import cv2

from reader.ocr import ocr
from reader.receipt import clean, crop_receipt, find_receipt

ROOT = Path(__file__).resolve().parent.parent
LABELS = ROOT / "data" / "labels.csv"
PHOTOS = ROOT / "data" / "photos"
OUT = ROOT / "reports" / "runs" / "receipt"
FIELDS = ["amount", "price_per_unit", "total"]  # the trip meter is not on the receipt


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(LABELS.open(encoding="utf-8")))
    images = {}
    for row in rows:
        stem = Path(row["photo"]).stem
        photo = cv2.imread(str(PHOTOS / row["photo"]))
        receipt = crop_receipt(photo, find_receipt(photo))
        images[stem] = {"crop": receipt, "clean": clean(receipt)}
        for kind, image in images[stem].items():
            cv2.imwrite(str(OUT / f"{stem}-{kind}.png"), image)

    for kind in ("crop", "clean"):
        for psm in (4, 6):
            found = {field: 0 for field in FIELDS}
            for row in rows:
                stem = Path(row["photo"]).stem
                text = ocr(images[stem][kind], psm)
                (OUT / f"{stem}-{kind}-psm{psm}.txt").write_text(text, encoding="utf-8")
                for field in FIELDS:
                    if row[field] and row[field] in text:
                        found[field] += 1
            score = "  ".join(f"{field} {found[field]}/{len(rows)}" for field in FIELDS)
            print(f"{kind:>5} psm {psm}: {score}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
