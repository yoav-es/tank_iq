# Development

Working on TankIQ: running it without Docker, migrations, settings, tests, versioning and code style. Back to the [README](../README.md).

## Running it locally, without Docker

**Backend** (Python 3.12+), from the project root:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.server:app --reload  # http://localhost:8000, using SQLite in data/
```

**Frontend** (Node 24 LTS), in `ui/`:

```bash
npm install
npm run dev                      # http://localhost:5173
```

The dev server forwards `/api/*` to the backend on port 8000, the same way Nginx does in Docker.

## Database migrations

Schema changes are versioned with [Alembic](https://alembic.sqlalchemy.org/) in `migrations/versions/`. The backend applies pending migrations on startup; to run them by hand or add one:

```bash
alembic upgrade head                            # apply all migrations
alembic revision --autogenerate -m "add column" # draft a migration from app/tables.py, then review it
```

A test (`test_migrations_match_table_definitions`) fails if `app/tables.py` changes without a matching migration.

## Configuration

| Variable | Used by | Default | Purpose |
|---|---|---|---|
| `TANKIQ_DATABASE_URL` | backend | `sqlite:///<project>/data/fuel_log.db` | SQLAlchemy database URL. Docker Compose sets it to its PostgreSQL; local development without Docker uses the SQLite default |
| `POSTGRES_PASSWORD` | docker compose (`.env`) | none, required | Password of the PostgreSQL database |
| `TANKIQ_TEST_DATABASE_URL` | tests | temporary SQLite file | Run the tests against another database; it is wiped before every test, so its name must contain `test` |
| `TANKIQ_ALLOWED_ORIGINS` | backend | none | Comma-separated origins allowed to call the API from another origin (CORS); only needed if the UI is served from a different origin than the API |
| `TANKIQ_SESSION_DAYS` | backend | `7` | Days a sign-in lasts without use; using the app extends it |
| `TANKIQ_COOKIE_SECURE` | backend | `off` | Send the session cookie over HTTPS only. **Turn on when deployed with HTTPS** |
| `TANKIQ_TRUSTED_ORIGINS` | backend | Vite dev server (`http://localhost:5173`) | Origins besides the app's own that may send changes (POST/PUT/DELETE) |
| `TANKIQ_RATE_LIMIT` | backend, frontend | `on` | Set to `off` to disable API rate limits, the backend's and nginx's (e.g. for the browser tests or load testing) |
| `TANKIQ_AUTO_MIGRATE` | backend | `on` | Apply database migrations on startup |
| `TANKIQ_INACTIVE_ACCOUNT_DAYS` | backend | `730` | Accounts not used for this many days are deleted with their entries (by the daily jobs, or `python -m app.maintenance`). If you change it, change the privacy page too |
| `TANKIQ_DEMO_LOGIN` | backend | `off` (`on` in Docker Compose) | Offer "Try the demo" on the sign-in page (needs the demo account, from the daily jobs or `python -m app.seed`) |
| `TANKIQ_DAILY_JOBS` | backend | `off` (`on` in Docker Compose) | Run the daily jobs inside the backend ([app/daily.py](../app/daily.py)), at start-up and every 24 hours: put back the demo data (when `TANKIQ_DEMO_LOGIN` is on), delete inactive accounts and expired sessions. Off for tests and `uvicorn --reload`; the commands `python -m app.seed` and `python -m app.maintenance` do the same by hand |
| `TANKIQ_READER_URL` | backend | none (`http://reader:8000` in Docker Compose) | The receipt reader service; without it the app does not offer scanning |
| `TANKIQ_SCANS_PER_HOUR` | backend | `30` | Photos one user may have read per hour, on top of the per-address rate limit |
| `VITE_API_BASE_URL` | frontend (build time) | `/api` | Where the UI sends API requests |
| `VITE_PROXY_TARGET` | Vite dev server | `http://localhost:8000` | Backend address the dev server forwards `/api` to |

## Tests

```bash
pip install -r requirements-dev.txt
pytest
ruff check app tests && ruff format --check app tests   # lint and format
pip-audit -r requirements.txt                           # known vulnerabilities
```

**API types.** The frontend's TypeScript types for the API are generated from the backend's own description of it (OpenAPI, what `/docs` shows), not written by hand. After changing a Pydantic model or a route:

```bash
python scripts/export_openapi.py   # writes ui/openapi.json
cd ui && npm run generate:api      # writes ui/src/types/api.ts
```

A backend test fails while `ui/openapi.json` is out of date, and CI's frontend job fails while `api.ts` is; then `npm run type-check` shows every place the frontend has to follow the change.

**Python dependencies** are listed with the versions allowed in `requirements.in` (runtime) and `requirements-dev.in` (tests and tools). `requirements.txt` and `requirements-dev.txt` are generated from them with every package pinned, for Linux and Windows alike. After editing an `.in` file, regenerate both with [uv](https://docs.astral.sh/uv/):

```bash
uv pip compile requirements.in --universal --python-version 3.12 --no-header -o requirements.txt
uv pip compile requirements-dev.in --universal --python-version 3.12 --no-header -c requirements.txt -o requirements-dev.txt
```

Frontend, in `ui/`: `npm run test:unit` (Vitest: the unit conversions in [ui/src/utils/units.ts](../ui/src/utils/units.ts) against hand-worked values, the CSV format in [ui/src/utils/csv.ts](../ui/src/utils/csv.ts), and what a scan fills in, in [ui/src/utils/scan.ts](../ui/src/utils/scan.ts)), `npm run lint` (ESLint), `npm run format:check` (Prettier; `npm run format` fixes), `npm run type-check` (vue-tsc).

CI ([.github/workflows/ci.yml](../.github/workflows/ci.yml)) runs all of these on every push (the tests on SQLite and on PostgreSQL), audits the dependencies (pip-audit, npm audit), then builds the Docker images, starts the stack, writes and reads an entry through nginx, tests a backup restore, runs the browser tests, and scans the images with Trivy. It also runs every Monday, to catch newly published vulnerabilities.

**Dependencies update themselves.** Dependabot ([.github/dependabot.yml](../.github/dependabot.yml)) proposes new versions weekly, once they are 3 days old, and security fixes as soon as an advisory is published. Patch and minor updates merge by themselves once CI passes ([dependabot-auto-merge.yml](../.github/workflows/dependabot-auto-merge.yml)); a rule on `develop` makes every merge wait for the four CI jobs. Major versions, and any update whose CI fails, stay open for a person.

The suite covers models, utilities, database operations, migrations, sign-in, data isolation between users ([tests/test_isolation.py](../tests/test_isolation.py)) and every API endpoint. Each test runs against its own empty database (see [tests/conftest.py](../tests/conftest.py)), so your real data is never touched: a temporary SQLite file by default, or the database in `TANKIQ_TEST_DATABASE_URL`. CI runs the suite on both SQLite and PostgreSQL.

To run the tests against PostgreSQL locally, start a throwaway server (deleted when stopped):

```bash
docker run -d --rm --name tankiq-pgtest -e POSTGRES_USER=tankiq -e POSTGRES_PASSWORD=test \
  -e POSTGRES_DB=tankiq_test -p 127.0.0.1:55432:5432 postgres:18-alpine
TANKIQ_TEST_DATABASE_URL=postgresql+psycopg://tankiq:test@127.0.0.1:55432/tankiq_test pytest
docker stop tankiq-pgtest
```

## Browser tests

[Playwright](https://playwright.dev/) tests in [ui/e2e/](../ui/e2e/) drive the real app in a browser, as a user would: signing in and out, the Account page, the demo, the Log, Statistics, dark mode and the privacy notice. They run against the Docker stack, and each test file creates its own `e2e-…` accounts and deletes them afterwards, so existing accounts are not touched. Tests marked "Regression" guard bugs that were fixed.

The tests sign in many times a minute, so the API rate limits must be off while they run:

```bash
TANKIQ_RATE_LIMIT=off docker compose up -d --build   # repo root; PowerShell: $env:TANKIQ_RATE_LIMIT="off"; docker compose up -d --build
cd ui
npx playwright install chromium    # first time only (or PW_CHANNEL=msedge to use the installed Edge)
npm run test:e2e
```

This turns off nginx's per-IP limit too: the tests load pages faster than a person does. Afterwards, `docker compose up -d backend frontend` (without the variable; in PowerShell, `Remove-Item Env:TANKIQ_RATE_LIMIT` first) turns the limits back on. If the limits are still on, the tests stop at the start and say so.

## Versioning

TankIQ uses [semantic versioning](https://semver.org/). Changes collect under *Unreleased* in [CHANGELOG.md](../CHANGELOG.md); a release is a commit "Release vX.Y.Z" with a `vX.Y.Z` git tag. MAJOR is for changes that break clients or data, MINOR for features, PATCH for fixes, docs, tests and tooling (from 2.0.0 to 3.1.15 every commit had its own version).

```bash
python scripts/bump_version.py 3.4.0   # updates pyproject.toml, app/__init__.py, ui/package.json and its lock file
```

The running version is shown at the bottom of the app's sidebar (on a phone, at the end of each page) and at `/api/health`.

## Code style

Python follows PEP 8, enforced by Ruff (lint and format). The frontend is linted by ESLint (Vue and type-aware TypeScript rules), formatted by Prettier and type-checked in strict mode by `vue-tsc`. CI runs all of them.
