# train/train.py
"""
Trains the display model on drawn rows (train/rows.py) and exports it for the reader.

    docker build --target train -t tankiq-reader-train .
    docker run --rm --shm-size=2g -v "$PWD:/app" -w /app/train tankiq-reader-train python train.py [steps]

The model reads a whole row at once: convolutions turn the 32 x 160 picture
into 40 columns, each giving a probability for every character and for
"nothing here" (CTC's blank). Collapsing repeats and dropping blanks gives the
text, so the model never has to find where one digit ends: what failed the
hand-written reader on displays whose segments do not touch.

Pictures are drawn as training runs, so it never sees the same one twice. It
is checked on 2,000 fixed pictures of the training styles and 1,000 in the
held-out font. Writes src/reader/models/digits.onnx (run by OpenCV in the
service, no PyTorch needed) and digits.json with the scores.
"""

import json
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, IterableDataset

from reader.model import CHARS, HEIGHT, WIDTH, decode
from rows import sample

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "src" / "reader" / "models"
SEED = 7


class Rows(IterableDataset):
    """Endless drawn rows; each loader worker draws its own."""

    def __iter__(self):
        info = torch.utils.data.get_worker_info()
        rng = random.Random(SEED * 1000 + (info.id if info else 0))
        while True:
            image, text = sample(rng)
            yield torch.from_numpy(image)[None], [CHARS.index(c) + 1 for c in text]


def collate(batch):
    images = torch.stack([b[0] for b in batch])
    labels = [torch.tensor(b[1]) for b in batch]
    return images, torch.cat(labels), torch.tensor([len(label) for label in labels])


def block(cin, cout, pool):
    layers = [nn.Conv2d(cin, cout, 3, padding=1), nn.BatchNorm2d(cout), nn.ReLU()]
    return layers + ([nn.MaxPool2d(pool)] if pool else [])


class DigitReader(nn.Module):
    """32 x 160 row -> 40 columns x (blank + 11 characters)."""

    def __init__(self):
        super().__init__()
        self.features = nn.Sequential(
            *block(1, 32, (2, 2)), *block(32, 64, (2, 2)), *block(64, 128, None), *block(128, 128, (2, 1)),
            nn.Conv2d(128, 128, (4, 1)), nn.BatchNorm2d(128), nn.ReLU(),  # height 4 -> 1
            nn.Conv2d(128, 128, (1, 3), padding=(0, 1)), nn.ReLU(),  # each column sees its neighbours
            nn.Conv2d(128, len(CHARS) + 1, 1),
        )

    def forward(self, x):
        return self.features(x)  # (batch, classes, 1, 40)


def fixed_set(count: int, seed: int, held_out: bool):
    rng = random.Random(seed)
    pictures = [sample(rng, held_out) for _ in range(count)]
    return np.stack([p for p, _ in pictures])[:, None], [t for _, t in pictures]


def accuracy(model, images, texts) -> float:
    model.eval()
    with torch.no_grad():
        logits = torch.cat([model(torch.from_numpy(images[i:i + 500])) for i in range(0, len(images), 500)])
    model.train()
    return float(np.mean([got == want for (got, _), want in zip(decode(logits.numpy()), texts)]))


def main() -> int:
    steps = int(sys.argv[1]) if len(sys.argv) > 1 else 12000
    torch.manual_seed(SEED)
    torch.set_num_threads(6)
    seen = fixed_set(2000, 1, held_out=False)
    unseen = fixed_set(1000, 2, held_out=True)
    loader = iter(DataLoader(Rows(), batch_size=128, num_workers=10, collate_fn=collate))
    model = DigitReader()
    optimiser = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=1e-4)
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimiser, max_lr=2e-3, total_steps=steps)
    ctc = nn.CTCLoss(blank=0, zero_infinity=True)
    best, start = -1.0, time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    for step in range(1, steps + 1):
        images, labels, lengths = next(loader)
        logits = model(images).squeeze(2).permute(2, 0, 1)  # (40, batch, classes)
        loss = ctc(logits.log_softmax(2), labels, torch.full((len(images),), logits.shape[0]), lengths)
        optimiser.zero_grad()
        loss.backward()
        optimiser.step()
        schedule.step()
        if step % 1000 == 0 or step == steps:
            seen_acc, unseen_acc = accuracy(model, *seen), accuracy(model, *unseen)
            print(f"step {step:6}  loss {loss.item():.3f}  training styles {seen_acc:.1%}  "
                  f"held-out font {unseen_acc:.1%}  {time.time() - start:.0f}s", flush=True)
            if seen_acc > best:
                best = seen_acc
                torch.save(model.state_dict(), OUT / "digits.pt")
                scores = {"steps": step, "training_styles": seen_acc, "held_out_font": unseen_acc}
    model.load_state_dict(torch.load(OUT / "digits.pt"))
    model.eval()
    torch.onnx.export(model, torch.zeros(1, 1, HEIGHT, WIDTH), OUT / "digits.onnx", dynamo=False,
                      opset_version=17, input_names=["row"], output_names=["columns"],
                      dynamic_axes={"row": {0: "batch"}, "columns": {0: "batch"}})
    (OUT / "digits.pt").unlink()
    (OUT / "digits.json").write_text(json.dumps({"chars": CHARS, "height": HEIGHT, "width": WIDTH, **scores},
                                                indent=2) + "\n")
    print("exported", OUT / "digits.onnx", scores)
    return 0


if __name__ == "__main__":
    sys.exit(main())
