# The reader's environment: Python, Tesseract 5 with Hebrew and English, OpenCV.
# Tesseract is a program, not a Python package, so it lives here rather than in
# requirements.txt (pinned, generated from requirements.in); the same image runs
# on any machine and in CI.
FROM python:3.13-slim AS base

# The OS security updates published since the base image was built too (as in
# the backend's image: CI's Trivy scan fails on fixable HIGH/CRITICAL issues)
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-heb tesseract-ocr-eng \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
# The reader package lives in src/; scripts import it as `reader`.
ENV PYTHONPATH=/app/src
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Not root, like the backend: a flaw in an image library could otherwise
# act as root inside the container
RUN useradd --uid 10002 --no-create-home --shell /usr/sbin/nologin reader
USER reader

# The web service (reader/api.py); the tests and scripts run in the same image
# with their own command, e.g. `docker run --rm tankiq-reader python -m pytest -q tests`
EXPOSE 8000
CMD ["uvicorn", "reader.api:app", "--host", "0.0.0.0", "--port", "8000"]

# Stress test only (scripts/stress.py draws receipts and displays to read):
# fonts to draw them with, Latin and Hebrew. Built with --target stress; the
# service below does not carry them.
FROM base AS stress
USER root
RUN apt-get update  && apt-get install -y --no-install-recommends fonts-dejavu-core fonts-liberation fonts-freefont-ttf culmus  && rm -rf /var/lib/apt/lists/*
USER reader

# Training the display digit model (train/): the stress stage's fonts, plus
# PyTorch to train and export it. Built with --target train; the service only
# carries the exported model and runs it with OpenCV.
FROM stress AS train
USER root
COPY train/requirements.txt train-requirements.txt
RUN pip install --no-cache-dir -r train-requirements.txt
USER reader

# The service: the last stage, so it is what a plain `docker build` makes
FROM base AS service
# pip is only needed to build: it bundles its own old copies of urllib3,
# msgpack and setuptools code, which scanners flag (the training stage above
# keeps it)
USER root
RUN python -m pip uninstall -y pip
USER reader
