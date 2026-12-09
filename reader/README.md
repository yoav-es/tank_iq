# Receipt reader

Reads the numbers of a fill-up from photos, for TankIQ's receipt scanning (phase 5, [design notes section 11](../docs/design.md#11-phase-5-receipt-scanning)). Each input has its own photo:

| Photo | Gives | How it is read |
|---|---|---|
| Receipt | litres, price per litre, total | Tesseract (Hebrew + English) on the cut-out receipt, then the litres × price = total check |
| Pump screen | litres, total (price worked out) | 7-segment reader (dark digits on a light LCD) |
| Trip meter | km since the last fill-up | 7-segment reader (lit digits) |

Each value comes with how sure the reader is, so the app can highlight what to check. When nothing adds up the reader says "not found" rather than guessing.

## Running it

Everything runs in the reader's Docker image (Python, OpenCV, and Tesseract with its Hebrew and English data), from this folder:

```bash
docker build -t tankiq-reader .
docker run --rm -v "$PWD:/app" tankiq-reader python -m pytest -q tests      # no photos needed
docker run --rm -v "$PWD:/app" tankiq-reader python scripts/read_receipts.py
docker run --rm -v "$PWD:/app" tankiq-reader python scripts/read_displays.py
```

## Layout

- `src/reader/receipt.py`: finds the receipt (the largest bright, colourless area), crops and thresholds it.
- `src/reader/fields.py`: picks litres, price and total out of the text by the litres × price = total check.
- `src/reader/display.py`: the 7-segment reader for the trip meter and the pump screen.
- `src/reader/ocr.py`: Tesseract on an in-memory image (stdin to stdout, no temporary files).
- `src/reader/privacy.py`: the clean copy of a photo (upright, shrunk, no metadata, checked).
- `scripts/`: adding photos (`add_photos.py`), and one measuring script per step, scored against the labels.
- `tests/`: unit tests on drawn digits and on text with real misreads; they need no photos.

## Sample photos

`data/photos/` and `data/labels.csv` are not in the repository (see `.gitignore`): the photos show a station, a date and a time. `scripts/add_photos.py` adds new photos: it makes every copy upright, strips all metadata (GPS, phone model, time taken), shrinks it and checks that nothing is left, then labels it from TankIQ's CSV export by the date in the phone's file name. Cover card numbers, plates and names first, with a solid box.

## Results so far

The first rows were measured on 8 labelled photos the rules were tuned on, so they are optimistic. The fair test below them used photos added afterwards.

| Step | Result |
|---|---|
| Plain Tesseract on the whole photo (baseline) | each receipt number found in at most 2 of 6 photos; displays never |
| Receipt cut out first | no better on its own (6 of 18 numbers): the printer's dotted zero is read as 8, and curved paper fails |
| + the litres × price = total check, with 8 and 9 allowed to be a misread zero | 12 of 18 fields exact, no wrong answers; the two curved receipts give "not found" |
| 7-segment reader | 8 of 9 display numbers exact; the miss (an 8 read as 4) is marked unsure |
| **First fair test: 23 new photos, no rules changed** (labels from the fill-up log) | receipts 19 of 63 fields exact; displays 16 of 24 |

What the fair test showed:
- Every receipt that passed the litres × price = total check was right (7 of 7 across all photos). The wrong answers all came from the fallback that works the price out from litres and total, which trusts a misread number.
- The trip meter's misses mostly drop a leading 7 (728.7 read as 72.8, 747.3 as 47.3).
- The only new pump-screen photo was not read at all.

Tried and dropped: turning the receipt upright from its outline. When a chrome ring merged into the outline, the estimate turned the receipt on its side.

## Next

- Fix what the fair test found: no answer rather than a worked-out price, the lost leading 7, the pump screen. Keep some photos aside to test the fixes on.
- A single `read(photo, kind)` entry point for the app.
- The machine-learning step: train a classifier on the cut-out digits and compare it with the hand-written rules.
