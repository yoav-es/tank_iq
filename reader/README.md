# Receipt reader

Reads the numbers of a fill-up from photos, for TankIQ's receipt scanning (phase 5, [design notes section 11](../docs/design.md#11-phase-5-receipt-scanning)). Each input has its own photo:

| Photo | Gives | How it is read |
|---|---|---|
| Receipt | litres, price per litre, total | Tesseract (Hebrew + English) on the cut-out receipt, then the litres × price = total check |
| Pump screen | litres, total (and the price, when its row is read) | 7-segment reader and the display model, which check each other |
| Trip meter | km since the last fill-up | 7-segment reader and the display model, which check each other |

Each value comes with how sure the reader is, so the app can highlight what to check. When nothing adds up the reader says "not found" rather than guessing.

## What it can read

It was built and measured on one driver's photos: Israeli fuel receipts, one pump and one car's trip meter. It reads those well. On other photos it mostly says "not found", which is by design:

- **Receipts** are read when litres × price per litre = total checks out exactly. Receipts in other formats (gallons, other currencies, other languages, prices printed with 2 decimals) usually give no three numbers that check out, so nothing is filled in. Supporting them would mean new rules for each format, measured on photos of it.
- **Pump screens and trip meters** are read by a 7-segment reader written for this pump and this car, checked by the display model. The model reads other displays too, but is never trusted on its own (see step 9 below). On another car's dashboard the result is usually "not sure".
- **Photos from the internet** are often small, compressed, cropped or taken at an angle. Tried during development: none were read, and none were read wrong.

So a scan almost always either fills in a number that was checked, or leaves the field to type. On the sample photos no number was wrong. On drawn photos of other styles (3 runs of 60 receipts, 60 pump screens and 60 trip meters), 1 receipt in 180 was read wrong (a discount receipt, see "Next"), and 1 to 3 displays per run, by the 7-segment reader (see step 9 and "Next"). Reading other receipts and displays in general would need labelled photos of them, for training and for a fair test.

## Running it

Everything runs in the reader's Docker image (Python, OpenCV, and Tesseract with its Hebrew and English data), from this folder:

```bash
docker build -t tankiq-reader .
docker run --rm -v "$PWD:/app" tankiq-reader python -m pytest -q tests      # no photos needed
docker run --rm -v "$PWD:/app" tankiq-reader python scripts/read_receipts.py
docker run --rm -v "$PWD:/app" tankiq-reader python scripts/read_displays.py
```

**The service.** The image's own command starts the reader as a web service (`src/reader/api.py`), which TankIQ's backend calls (`app/scan.py`; in Docker Compose it is the `reader` service, with no published port). To try it with your own photos, start it reachable only from this computer and open http://127.0.0.1:8100/docs, then "Try it out" on `POST /read/{kind}`:

```bash
docker run --rm -p 127.0.0.1:8100:8000 tankiq-reader
```

`kind` is `receipt`, `pump` or `trip`. The answer has each number and whether the reader is sure of it, e.g. `{"kind": "trip", "fields": {"distance": {"value": 735.0, "sure": true}}}`; a number it is not sure of is meant to be typed or checked by the user. Photos are read in memory and never kept: not on disk, not in a log (design notes section 11). JPEG, PNG and WebP up to 15 MB are accepted; iPhone HEIC photos need to be shared as JPEG.

The sample photos in `data/` never enter the image (`.dockerignore`).

**Python packages** are listed with the versions allowed in `requirements.in`; `requirements.txt` is generated from it with every package pinned, like the backend's, so every build reads the photos with the same versions. CI checks the pinned packages for known vulnerabilities (pip-audit). After editing `requirements.in`, regenerate it with [uv](https://docs.astral.sh/uv/) (here from its Docker image), then rebuild and run the scores to see that nothing changed:

```bash
docker run --rm -v "$PWD:/w" -w /w ghcr.io/astral-sh/uv:python3.13-bookworm-slim   uv pip compile requirements.in --universal --python-version 3.13 --no-header -o requirements.txt
```

## Layout

- `src/reader/read.py`: the one entry point, `read(photo_bytes, kind)`: opens the photo in memory (upright, shrunk to the size the reader is measured on, too many pixels refused), runs the right reader, and marks each number sure or not.
- `src/reader/api.py`: the web service around it, with the size and type limits.
- `src/reader/receipt.py`: finds the receipt (the largest bright, colourless area), crops and thresholds it, measures the tilt of its text and reads it at three angles (`receipt_texts`, used by the service and the scores alike).
- `src/reader/fields.py`: picks litres, price and total out of the text by the litres × price = total check.
- `src/reader/display.py`: the 7-segment reader for the trip meter and the pump screen.
- `src/reader/regions.py`: where numbers might be on a display: the candidate areas the display model reads.
- `src/reader/model.py`: runs the display model (`models/digits.onnx`) with OpenCV.
- `train/`: draws training rows (`rows.py`) and trains the display model (`train.py`), in its own build stage with PyTorch; the service needs neither.
- `src/reader/ocr.py`: Tesseract on an in-memory image (stdin to stdout, no temporary files).
- `src/reader/privacy.py`: the clean copy of a photo (upright, shrunk, no metadata, checked).
- `scripts/`: adding photos (`add_photos.py`), the labels and the dev/test split (`dataset.py`), and the measuring scripts, scored against the labels.
- `tests/`: unit tests on drawn digits and on text with real misreads; they need no photos.

## Sample photos

`data/photos/` and `data/labels.csv` are not in the repository (see `.gitignore`): the photos show a station, a date and a time. `scripts/add_photos.py` adds new photos: it makes every copy upright, strips all metadata (GPS, phone model, time taken), shrinks it and checks that nothing is left, then labels it from TankIQ's CSV export by the date in the phone's file name. Cover card numbers, plates and names first, with a solid box.

## Teaching it other receipts and displays

The two halves learn differently: receipts are read by **rules** (nothing is trained), displays by the 7-segment reader and a **trained model**. Whatever is changed, it is done only when the scores say so: run them before and after (last part of this section).

### Receipts in another format

Tesseract reads the text; `src/reader/fields.py` decides which numbers are litres, price and total.

1. **Language:** Tesseract runs with Hebrew and English (`lang="heb+eng"` in `src/reader/ocr.py`). For another language, install its data in the `Dockerfile` (`tesseract-ocr-<code>`, e.g. `tesseract-ocr-ara`) and add it to `lang`.
2. **What a plausible fill-up is:** `LITRES`, `PRICE` and `TOTAL` at the top of `fields.py`. `PRICE` is 4 to 12 shekels a litre, so a price of $3.49 a gallon is never accepted. Other units or currencies need their own limits (and for gallons, the app to know the receipt's unit: today the reader always answers in litres).
3. **How the numbers are printed:** `NUMBER` in `fields.py` finds numbers with 2 or 3 decimals, and litres and price are taken from those with 3. A receipt that prints the price with 2 decimals (7.52) is not read; allowing it made wrong answers in testing (step 8), so try it only with photos to measure it on.

### The display model

The model is trained only on **drawn** rows of digits (`train/rows.py`), never on photos. Training runs in its own build stage with PyTorch, which the service does not carry:

```bash
docker build --target train -t tankiq-reader-train .
docker run --rm --shm-size=2g -v "$PWD:/app" -w /app/train tankiq-reader-train python train.py 6000
```

- About 50 minutes on a laptop CPU for 6,000 steps; it prints its scores every 1,000 steps. `--shm-size` gives the 10 processes that draw the training rows room to share them.
- It writes `src/reader/models/digits.onnx` (the model the service runs) and `digits.json` (its scores). Both scores, on the training styles and on the held-out font (`HELD_OUT` in `rows.py`, never trained on), should end near 100%. A low held-out score means the model learned the fonts, not the digits.
- Rebuild the service image afterwards (`docker build -t tankiq-reader .`): the model is copied into it.

**A new display style** (another car's trip meter, another pump): add a function to `train/rows.py` that draws a row in that style, like `seven_segment`, `font_row` and `dot_matrix`, and pick it in `sample()`. Look at real crops of the display first (thickness, gaps between segments, slant, a unit like "km" beside the number) and draw those. `scripts/stress.py` draws whole photos of displays the same way, for testing.

**Training on real photos** is not built. It would need the photos' rows cut out (`regions.candidates` in `src/reader/regions.py` gives the candidate areas), each labelled with its text, and mixed into the `Rows` dataset in `train/train.py`. Keep some photos out of training entirely, to test on.

**What the model may decide** is set in `src/reader/read.py`, not by the model: it confirms the 7-segment reader or corrects one digit of a number that reader found, and a pump reading counts only when litres × price = total. Loosen that only when a fair test shows the model is right on its own.

### Checking a change

In this order, with the scores from before the change at hand:

```bash
docker run --rm tankiq-reader python -m pytest -q -p no:cacheprovider tests
docker run --rm -v "$PWD:/app" tankiq-reader python scripts/read_receipts.py     # needs data/ (below)
docker run --rm -v "$PWD:/app" tankiq-reader python scripts/read_displays.py
docker run --rm -v "$PWD:/app" tankiq-reader-stress python scripts/stress.py 60 9   # a seed not used before
```

A wrong answer is what counts: the app fills it in. A change that reads more photos but adds a wrong answer is not an improvement; one that leaves more "not sure" but removes a wrong answer usually is. Score the **test** photos only at the end, without changing anything for them afterwards, or they stop being a fair test.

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

### After the fixes

Since the fixes, the newer photos are split: **dev** photos may be studied while fixing, and **test** photos (every third) are only scored. Each number is right, wrong, or not sure. Not sure means it is left for you to type in or check, so a wrong answer, which the app would fill in, is the one to avoid.

| | Receipt fields | Display numbers |
|---|---|---|
| tuned (photos 001–008) | 6 right, 12 not sure, **0 wrong** | 6 right, 3 not sure, **0 wrong** |
| dev | 6 right, 33 not sure, **0 wrong** | 14 right, 2 not sure, **0 wrong** |
| test | 9 right, 15 not sure, **0 wrong** | 5 right, 3 not sure, **0 wrong** |

- Receipts: the worked-out price is gone. When nothing multiplies out, all three fields are typed in.
- Trip meter: this display's 7 has no middle segment, so its two halves do not touch and each was too short to count as a digit. Pieces lying one above the other are now joined. Before, the dev set had 2 wrong and the test set 1 wrong.
- Pump screen: the sky reflected in the screen floods the threshold. No setting read it reliably, and some gave confident wrong readings, so with 2 pump photos it is left as not sure.

Tried and dropped: turning the receipt upright from its outline. When a chrome ring merged into the outline, the estimate turned the receipt on its side.

### Straightened text (step 7)

`scripts/diagnose_receipts.py` showed where receipts failed (dev and tuned photos only): in every one, at least one of the three numbers was never in Tesseract's text at all, so the check had nothing to work with. The cut-out receipts were clean; their lines sloped. A receipt held in a hand is tilted by 5 to 15 degrees, and bent.

The tilt is now measured from the text, not the paper's outline: turned the right way, lines of text become dark bands with white between them, so the ink per pixel row varies the most. The receipt is then read at that angle and 3 degrees either side (a bent receipt has no single angle), in two ways that find different numbers: as a block of text, and as scattered text limited to digits. Same number of Tesseract runs as before (6), now in parallel, one thread each: about 1 second per receipt.

| | Receipt fields before | Receipt fields now |
|---|---|---|
| tuned | 6 right, 12 not sure, **0 wrong** | 18 right, 0 not sure, **0 wrong** |
| dev | 6 right, 33 not sure, **0 wrong** | 30 right, 9 not sure, **0 wrong** |
| test | 9 right, 15 not sure, **0 wrong** | 15 right, 9 not sure, **0 wrong** |

Trying many angles (−9 to 9 degrees) also found most receipts but was 20 seconds each and gave one wrong answer: every extra angle is another chance for misread numbers to multiply out by accident. The pass set was chosen as a rule (both reading modes at every angle), not the best-scoring combination on these 19 receipts, which looked arbitrary and would have fitted these photos rather than receipts in general.

### Stress test with drawn photos (step 8)

`scripts/stress.py` draws receipts, trip meters and pump screens unlike the sample photos, with known numbers: other fonts, Hebrew or English, prices with 2 decimals, VAT and card lines, discount receipts, displays in other colours, thicknesses and slants with segments that do not touch, a second number beside the trip meter, a price row on the pump, glare, blur, perspective and JPEG compression. It needs fonts the service does not, so it runs in its own build stage:

```bash
docker build --target stress -t tankiq-reader-stress .
docker run --rm -v "$PWD:/app" tankiq-reader-stress python scripts/stress.py 60 3   # 60 of each, seed 3
```

The first run (60 of each) gave 33 wrong answers given as sure. Each kind of mistake got a safeguard, and the sample photos still score exactly as before:

- **Discount receipts** print the list price and the total before the discount, and litres × list price is that total. When a second set multiplies out and is read at least half as often as the best one, the receipt is ambiguous: no answer. (A misread that multiplies out by accident is read once or twice, against the printed numbers' ten.)
- **Displays whose segments do not touch:** a lone upright segment looked exactly like a sure 1. A digit must now span 60% of the row's height (real digits measured 70% or more); a trip of nothing but 1s is not trusted either.
- **Numbers that cannot be true:** a trip under 3 digits or over 1,500 km, and a pump reading whose total / litres is not a price per litre that exists, are never sure.
- A price printed with 2 decimals is still not read: allowing it let misread numbers multiply out (3 wrong answers on the test photos).

On a fresh set of drawings (seed 3) after the safeguards:

| | Right | Not sure | Wrong |
|---|---|---|---|
| Receipts | 29 | 31 | **0** |
| Trip meters | 0 | 59 | **1** |
| Pump screens | 2 | 55 | **3** |

So receipts carry over to other styles, and are never wrong. The displays do not: the 7-segment reader was written for one car and one pump, and on other displays it mostly answers not sure, and is still sometimes wrong where the layout differs: a speedometer taller than the trip meter is taken for it, and a pump's price row the size of the others is taken for the litres.

### The display model (step 9)

A small neural network that reads a whole row of digits at once: convolutions turn a 32 × 160 picture into 40 columns, each giving a probability for every character (0–9 and the decimal point) and for "nothing here". Joining the columns (CTC) gives the text, so the model never has to decide where one digit ends, which is what failed the 7-segment reader on displays whose segments do not touch.

It is trained only on drawn rows (`train/rows.py`): 7-segment digits of every thickness, slant and gap, display fonts, and dot-matrix digits, with glow, blur, noise and JPEG compression. One font family is never trained on, to check that the model learned digits rather than fonts. No sample photo is used, so the scores on them stay a fair test.

```bash
docker build --target train -t tankiq-reader-train .
docker run --rm --shm-size=2g -v "$PWD:/app" -w /app/train tankiq-reader-train python train.py 6000   # about 50 minutes on a CPU
```

After 6,000 steps it reads 100% of drawn test rows exactly, in the training styles and in the held-out font. It is exported to ONNX (1.4 MB) and run by OpenCV, so the service has no PyTorch. In a photo, `regions.py` proposes every line-shaped group of marks; the model reads them all, and what a number looks like decides what it is: a trip has one decimal, a pump total two, litres and price three.

The first scores showed that a model being sure is not enough:

- **A number cut short** is read as surely as the whole: an area that missed the first digit gave "75.1" for 575.1. An area with a digit-high mark just left of it is no longer read, and a reading that is part of a longer one is dropped.
- **Other numbers on the dashboard:** a "9.6" beside the trip meter was taken for it. A trip needs at least 3 digits, as in the 7-segment reader.
- **One display style misread throughout:** in one drawn style every 4 was read as a sure 1. So the model never answers alone: it may confirm the 7-segment reader, or correct one digit of a number that reader also found (434.9 to 834.9 on a real photo). Reading the same digits without the decimal point, which the model often misses on the trip meter, also counts as confirming.
- **Pump screens:** the model's answer counts only when it read all three rows and litres × price = total; that also gives the price. A 7-segment total that the model saw as part of a longer number is not trusted.

| | Display numbers before | Display numbers now |
|---|---|---|
| tuned | 6 right, 3 not sure, **0 wrong** | 8 right, 1 not sure, **0 wrong** |
| dev | 14 right, 2 not sure, **0 wrong** | 14 right, 2 not sure, **0 wrong** |
| test | 5 right, 3 not sure, **0 wrong** | 6 right, 2 not sure, **0 wrong** |

On drawn displays (seeds 3, 4 and 5) the model's own readings were mostly right, but they are shown as not sure for the reason above. The wrong answers left (1 trip and 1 to 3 pumps per 60) come from the 7-segment reader and were there before the model.

## Next

- Fewer "not sure" receipts: 3 of 13 dev receipts and 3 of 8 test receipts are still not read.
- More pump-screen photos, ideally without reflections.
- The 7-segment reader's wrong answers on other displays: a speedometer taller than the trip meter, a pump's price row as large as the others. With more real display photos the model could replace it instead of checking it.
- **Discount receipts** print the list price and the total before the discount besides what was paid. When the total paid is not read at all, the list price and the total before the discount multiply out on their own, and the reader gives the price before the discount: the one wrong receipt in 180 drawn ones (seed 5). A rule against it (two different prices both read often means unknown) was tried and dropped: on the sample photos it took right answers from 18 to 6 (tuned), 30 to 15 (dev) and 15 to 6 (test), because the same price read slightly differently across passes (7.708, 7.798) and the end of the litres (5.283 of 45.283) look like second prices. Telling a discount apart needs discount receipts to measure on; until then the form is there to check before saving.
