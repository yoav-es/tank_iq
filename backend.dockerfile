# 1) Base image: small, secure Python runtime
FROM python:3.12-slim AS runtime

# 2) Set working directory inside the container
WORKDIR /app

# 3) Apply OS security updates published since the base image was built
#    (the base tag is rebuilt only occasionally; CI's Trivy scan fails on
#    fixable HIGH/CRITICAL issues such as an outdated OpenSSL)
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# 4) Copy only dependency manifest first to leverage Docker layer caching
COPY requirements.txt .

# 5) Install dependencies without a download cache, then harden the image:
#    - setuptools is upgraded because the base image's copy has known vulnerabilities
#    - pip is removed: it is only needed at build time, and it bundles its own
#      old copy of setuptools code that scanners flag
RUN pip install --no-cache-dir --upgrade setuptools \
    && pip install --no-cache-dir -r requirements.txt \
    && python -m pip uninstall -y pip

# 6) Copy application source and database migrations
COPY app/ ./app/
COPY alembic.ini ./
COPY migrations/ ./migrations/

# 7) (Optional) Set environment for performance and predictable behavior
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    LOG_LEVEL=info \
    DEBUG=false

# 8) Run as an unprivileged user, not root: a flaw in the app or a library then
#    cannot change the image's files or act as root in the container. Nothing
#    here writes to disk (the data is in PostgreSQL), so the user needs no home.
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin tankiq
USER tankiq

# 9) Expose service port
EXPOSE 8000

# 10) Default command: run FastAPI via Uvicorn
# --proxy-headers / --forwarded-allow-ips: take the client IP from nginx's
# X-Forwarded-For header, so rate limits apply per user rather than to nginx.
# Trusting any sender is safe here only because port 8000 is not reachable from
# other machines (bound to 127.0.0.1 in docker-compose.yml).
# --no-access-log: nginx already logs every request, with masked IP addresses;
# Uvicorn's log would repeat each one with the full address.
CMD ["uvicorn", "app.server:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*", "--no-access-log"]

# # Healthcheck for backend (requires a /health endpoint in FastAPI)
# HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
#   CMD curl -f http://localhost:8000/health || exit 1