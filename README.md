# TankIQ – Fuel Logging System

TankIQ tracks every fill-up of your car and turns them into insight: fuel efficiency (km/L), cost over time, and how each month or year compares to your average.

I built it to replace the Excel files I used to track my car, after trying a fuel-tracking app that lacked features I needed.

**Stack:** FastAPI · SQLite · Pydantic · Vue 3 · TypeScript · Pinia · Chart.js · Naive UI · Docker · Nginx

---

## Features

- **Log** – add, edit and delete fill-ups; search notes, sort by any column, page through results; bulk import and export as CSV.
- **Dashboard** – average efficiency chart (monthly or yearly), with headline cards for current average, best period, total distance and total cost.
- **Statistics** – yearly and monthly reports with efficiency, cost and distance charts, plain-language insights ("you drove a lot more than usual"), and an efficiency distribution histogram.
- **Dark mode**, persisted between visits.
- **REST API** with automatic OpenAPI docs at `/docs`.

---

## Architecture

```mermaid
flowchart LR
    user([Browser])

    subgraph frontend ["frontend container"]
        nginx["Nginx (non-root)<br/>static Vue app + reverse proxy"]
    end

    subgraph backend ["backend container"]
        api["FastAPI + Uvicorn"]
        db[("SQLite<br/>data/fuel_log.db")]
        api --> db
    end

    user -- "http://localhost (port 80)" --> nginx
    nginx -- "/api/* → internal network" --> api
    db -. "volume mount" .- host[("./data on host")]
```

The browser only talks to Nginx: it serves the built Vue app and forwards `/api/*` requests to the backend over Docker's internal network. Because everything is on one origin, no CORS is needed and the backend is not exposed to the network (port 8000 is bound to `127.0.0.1` for local access to the API docs only). The SQLite file lives in `./data` on the host, so data survives container rebuilds.

### Code structure

```mermaid
flowchart TB
    subgraph ui ["ui/src (Vue 3)"]
        views["views/<br/>Dashboard · Stats · Log"]
        composables["composables/<br/>useChart · useStats · useEntries · useFeedback"]
        stores["stores/<br/>fuelStore · layoutStore"]
        service["services/api-service.ts"]
        views --> composables
        views --> stores
        stores --> service
    end

    subgraph app ["app/ (FastAPI)"]
        server["server.py<br/>app, CORS, lifespan"]
        routes["api.py<br/>routes"]
        database["database.py<br/>SQL queries, aggregation"]
        utils["utils.py<br/>stats, CSV"]
        models["models.py<br/>Pydantic schemas"]
        server --> routes
        routes --> database
        routes --> utils
        database --> utils
        routes -.-> models
        database -.-> models
    end

    service -- "HTTP / JSON" --> routes
    database --> sqlite[("SQLite")]
```

| Layer | Responsibility |
|---|---|
| `models.py` | Request/response schemas and validation (date format, positive litres, non-negative values) |
| `database.py` | SQLite connection handling, CRUD, monthly/yearly aggregation in SQL |
| `utils.py` | Per-entry and overall statistics, CSV conversion |
| `api.py` | HTTP routes, error responses, logging |
| `server.py` | App setup, CORS, database initialisation on startup |

---

## Quick start (Docker)

Requires Docker with Compose.

```bash
docker compose up -d --build
```

- App: <http://localhost>
- API docs: <http://localhost:8000/docs>

Stop with `docker compose down`; follow logs with `docker compose logs -f`.

To try it with data, open the Log page and import [sample_data/fuel_log_sample.csv](sample_data/fuel_log_sample.csv) (108 sample fill-ups). Your entries are stored in `data/fuel_log.db`, which is kept out of git.

---

## Local development

**Backend** (Python 3.10+), from the project root:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.server:app --reload  # http://localhost:8000
```

**Frontend** (Node 20.19+), in `ui/`:

```bash
npm install
npm run dev                      # http://localhost:5173
```

The dev server forwards `/api/*` to the backend on port 8000, the same way Nginx does in Docker.

### Configuration

| Variable | Used by | Default | Purpose |
|---|---|---|---|
| `TANKIQ_DB_PATH` | backend | `data/fuel_log.db` | Location of the SQLite file |
| `ALLOWED_ORIGINS` | backend | `*` | Comma-separated CORS origins; only needed if the UI is served from a different origin than the API |
| `TANKIQ_RATE_LIMIT` | backend | `on` | Set to `off` to disable API rate limits (e.g. for load testing) |
| `VITE_API_BASE_URL` | frontend (build time) | `/api` | Where the UI sends API requests |
| `VITE_PROXY_TARGET` | Vite dev server | `http://localhost:8000` | Backend address the dev server forwards `/api` to |

---

## API

Paths below are relative to the backend; through the app they are prefixed with `/api` (e.g. `http://localhost/api/stats/`).

| Method | Path | Description |
|---|---|---|
| `GET` | `/entries/` | All entries plus overall statistics |
| `POST` | `/entries/` | Create an entry |
| `GET` | `/entries/{id}` | Get one entry |
| `PUT` | `/entries/{id}` | Update an entry |
| `DELETE` | `/entries/{id}` | Delete an entry |
| `DELETE` | `/entries/` | Delete all entries |
| `GET` | `/entries/export/` | CSV export, optional `start_date` / `end_date` (YYYY-MM-DD) |
| `POST` | `/entries/bulk` | Import up to 1000 entries; invalid rows are skipped and reported |
| `GET` | `/stats/` | Overall, monthly and yearly statistics |
| `GET` | `/health` | Health check |

Example entry:

```json
{ "date": "2025-11-28", "liters": 42.5, "price_per_liter": 7.2, "distance": 610, "notes": "Highway trip" }
```

Rate limits: nginx allows 10 requests/second per IP; the backend adds per-route limits (reads 60/min, writes 30/min, bulk import 5/min, export 10/min, delete-all 3/hour). Over the limit, the API returns `429` with a `Retry-After` header.

Input limits: litres 0–200, price per litre 0–1000, distance 0–5000 km (since the previous fill-up, not the odometer), notes up to 500 characters, date in `YYYY-MM-DD` format and not in the future. Invalid input returns `422` with a message per field.

Efficiency is calculated as `distance / liters` (km/L), where `distance` is the distance driven since the previous fill-up.

---

## Tests

```bash
pip install -r requirements-dev.txt
pytest
ruff check app tests && ruff format --check app tests   # lint and format
```

Frontend type-check: `npm run type-check` in `ui/`.

CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs all of these on every push, then builds the Docker images, smoke-tests the stack through nginx and scans the images with Trivy.

The suite covers models, utilities, database operations and every API endpoint. Each test runs against its own temporary SQLite file (see [tests/conftest.py](tests/conftest.py)), so your real data is never touched.

---

## Code style

PEP 8 for Python; Airbnb JavaScript Style Guide for TypeScript.

See [CHANGELOG.md](CHANGELOG.md) for the project history. Licensed under the MIT License ([license.txt](license.txt)).
