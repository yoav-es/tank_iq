# scripts/diagnose_receipts.py
"""
Where does each receipt that is not read break? Tuned and dev photos only:
the test set is never looked at while tuning.

    docker run --rm -v "$PWD:/app" tankiq-reader python scripts/diagnose_receipts.py

For each receipt: was each true number read by Tesseract at least once (in any
pass, allowing the dotted-zero misread), and what the check picked. Writes the
cut-out receipts to reports/crops/ (ignored by git) to look at.
"""

import sys
from pathlib import Path

import cv2

from dataset import PHOTOS, ROOT, labels
from reader.fields import find_fields, numbers, spellings
from reader.receipt import clean, crop_receipt, find_receipt, receipt_texts, rotate, text_angle

CROPS = ROOT / "reports" / "crops"


def seen(value: str, counter) -> str:
    """How the true value turned up among the numbers read: exact, via a zero fix, or not at all."""
    if value in counter:
        return f"x{counter[value]}"
    fixed = [read for read in counter if value in spellings(read)]
    return f"as {fixed[0]}" if fixed else "MISSING"


def main() -> int:
    CROPS.mkdir(parents=True, exist_ok=True)
    for row in [r for r in labels() if "receipt" in r["shows"] and r["set"] != "test"]:
        photo = cv2.imread(str(PHOTOS / row["photo"]))
        try:
            outline = find_receipt(photo)
        except ValueError:
            print(f"{row['photo']}  NO RECEIPT FOUND")
            continue
        cut = crop_receipt(photo, outline)
        share = cv2.contourArea(outline) / (photo.shape[0] * photo.shape[1])
        receipt = clean(cut)
        tilt = text_angle(receipt)
        cv2.imwrite(str(CROPS / row["photo"]), cut)
        cv2.imwrite(str(CROPS / row["photo"].replace(".jpg", "-clean.png")), rotate(receipt, tilt))
        texts = receipt_texts(photo)
        three, two = numbers(texts)
        want = {"litres": f"{float(row['amount']):.3f}", "price": f"{float(row['price_per_unit']):.3f}",
                "total": f"{float(row['total']):.2f}"}
        found = find_fields(texts)
        got = f"{found.litres}/{found.price}/{found.total}" if found else "-"
        right = found and (found.litres, found.price, found.total) == tuple(float(v) for v in want.values())
        status = "OK " if right else "-- "
        print(f"{status}{row['photo']} ({row['set']}) receipt {cut.shape[1]}x{cut.shape[0]} "
              f"= {share:.0%} of photo, tilt {tilt:+.1f} | litres {want['litres']} {seen(want['litres'], three)}"
              f" | price {want['price']} {seen(want['price'], three)}"
              f" | total {want['total']} {seen(want['total'], two)} | picked {got}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
