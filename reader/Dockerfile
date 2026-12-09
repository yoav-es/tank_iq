# The reader's environment: Python, Tesseract 5 with Hebrew and English, OpenCV.
# Tesseract is a program, not a Python package, so it lives here rather than in
# requirements.txt (pinned, generated from requirements.in); the same image runs on any machine and in CI.
FROM python:3.13-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-heb tesseract-ocr-eng \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
# The reader package lives in src/; scripts import it as `reader`.
ENV PYTHONPATH=/app/src
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
