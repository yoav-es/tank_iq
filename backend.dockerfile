# 1) Base image: small, secure Python runtime
FROM python:3.15-slim AS runtime

# 2) Set working directory inside the container
WORKDIR /app

# 3) Install system dependencies (optional: for building wheels or SSL/locales)
# Uncomment if you need build tools or ca-certificates
# RUN apt-get update && apt-get install -y --no-install-recommends \
#     build-essential \
#     curl \
#     && rm -rf /var/lib/apt/lists/*

# 4) Copy only dependency manifest first to leverage Docker layer caching
COPY requirements.txt .

# 5) Install Python dependencies (no cache to keep image small)
RUN pip install --no-cache-dir -r requirements.txt

# 6) Copy application source
COPY app/ ./app/

# 7) (Optional) Set environment for performance and predictable behavior
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    LOG_LEVEL=info \
    DEBUG=false

# 8) Expose service port
EXPOSE 8000

# 9) Default command: run FastAPI via Uvicorn
# --proxy-headers / --forwarded-allow-ips: take the client IP from nginx's
# X-Forwarded-For header, so rate limits apply per user rather than to nginx.
# Trusting any sender is safe here only because port 8000 is not reachable from
# other machines (bound to 127.0.0.1 in docker-compose.yml).
CMD ["uvicorn", "app.server:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]

# # Healthcheck for backend (requires a /health endpoint in FastAPI)
# HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
#   CMD curl -f http://localhost:8000/health || exit 1