# scripts/baseline.py
"""
Baseline: plain Tesseract on each whole photo, with no preparation of the image.

    docker run --rm -v "$PWD:/app" tankiq-reader python scripts/baseline.py

For each photo in data/labels.csv, runs Tesseract (Hebrew + English) and checks
whether each labelled number appears anywhere in the recognised text. No field
parsing yet: this measures only whether the right characters were read at all,
which is the ceiling for everything built on top. The recognised text is saved
to reports/runs/baseline/ (ignored by git) for error analysis.
"""

import csv
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LABELS = ROOT / "data" / "labels.csv"
PHOTOS = ROOT / "data" / "photos"
OUT = ROOT / "reports" / "runs" / "baseline"
FIELDS = ["amount", "price_per_unit", "total", "trip_km"]


def ocr(photo: Path, psm: int) -> str:
    """Tesseract reads the image from stdin and writes text to stdout: no temporary files."""
    result = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "heb+eng", "--psm", str(psm)],
        input=photo.read_bytes(),
        capture_output=True,
        check=True,
    )
    return result.stdout.decode("utf-8")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(LABELS.open(encoding="utf-8")))
    for psm in (3, 6, 11):
        found = {field: 0 for field in FIELDS}
        for row in rows:
            text = ocr(PHOTOS / row["photo"], psm)
            (OUT / f"{Path(row['photo']).stem}-psm{psm}.txt").write_text(text, encoding="utf-8")
            for field in FIELDS:
                if row[field] and row[field] in text:
                    found[field] += 1
        score = "  ".join(f"{field} {found[field]}/{len(rows)}" for field in FIELDS)
        print(f"psm {psm:>2}: {score}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
