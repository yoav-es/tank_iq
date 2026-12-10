# TankIQ – Fuel Logging System

TankIQ tracks every fill-up of your car and turns them into insight: fuel efficiency, cost over time, and how each month or year compares to your average. It works for petrol and electric cars, in kilometres or miles, litres, gallons or kWh, and installs on a phone like an app.

I built it to replace the Excel files I used to track my car, after trying a fuel-tracking app that lacked features I needed.

<p>
  <img src="docs/images/demo.gif" alt="A short tour: Try the demo, the Dashboard's numbers counting up and its chart drawing itself, adding a fill-up on the Log, the Dashboard again with the new numbers, the demo's electric car from the Car menu, then dark mode" width="68%">
  <img src="docs/images/design/b3-phone.png" alt="The Dashboard on a phone, with the menu at the bottom" width="25%">
</p>

[![CI](https://github.com/yoav-es/tank_iq/actions/workflows/ci.yml/badge.svg?branch=develop)](https://github.com/yoav-es/tank_iq/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/tag/yoav-es/tank_iq?label=version&sort=semver)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](license.txt)

![Python](https://img.shields.io/badge/Python_3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-D71F00?logo=sqlalchemy&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL_18-4169E1?logo=postgresql&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)
![Alembic](https://img.shields.io/badge/Alembic-6BA81E)
![Vue 3](https://img.shields.io/badge/Vue_3-4FC08D?logo=vuedotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Pinia](https://img.shields.io/badge/Pinia-FFD859?logo=pinia&logoColor=black)
![Chart.js](https://img.shields.io/badge/Chart.js-FF6384?logo=chartdotjs&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![Nginx](https://img.shields.io/badge/Nginx-009639?logo=nginx&logoColor=white)
![Vitest](https://img.shields.io/badge/Vitest-6E9F18?logo=vitest&logoColor=white)
![Playwright](https://img.shields.io/badge/Playwright-2EAD33?logo=playwright&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-2088FF?logo=githubactions&logoColor=white)

## Try it

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) (or Docker with Compose), running.

```bash
git clone https://github.com/yoav-es/tank_iq.git
cd tank_iq
./start.sh                                               # macOS, Linux, Git Bash
powershell -ExecutionPolicy Bypass -File .\start.ps1     # Windows PowerShell
```

The script creates the settings file with a random database password, builds and starts everything (a few minutes the first time), and opens <http://localhost>. Press **Try the demo** to look around with sample data, a petrol car with three years of fill-ups and an electric car with a year of charges: nothing to set up, no account to create. Stop with `docker compose down`.

## What this project shows

- **A layered backend** – routes ([app/api.py](app/api.py)) only translate HTTP; rules live in a service layer ([app/services.py](app/services.py)); all SQL is in repositories scoped to the signed-in user ([app/repositories.py](app/repositories.py)), so one user can never reach another's data; everything is wired by dependency injection ([app/dependencies.py](app/dependencies.py)).
- **A database that changes safely** – Alembic migrations ([migrations/versions/](migrations/versions/)) with a test that fails when a table changes without one; new columns never rewrite existing data.
- **Security and privacy by design** – server-side sessions with hashed tokens, Argon2id passwords, CSRF origin checks, rate limits in nginx and the API, a strict content security policy, masked IP addresses in logs, data export and account deletion, and a [privacy notice](ui/src/views/PrivacyView.vue).
- **Careful domain logic** – money stored as exact decimals and totals rounded like a till, not floats; fuel stored in one system and converted only at the screen ([ui/src/utils/units.ts](ui/src/utils/units.ts)), so L/100 km (where lower is better) needed no special cases; distances worked out from odometer readings, checked against each other.
- **Tests at every level** – about 250 backend tests (pytest), frontend unit tests for the unit conversions and the CSV format (Vitest) and 61 browser test runs (Playwright) that drive the real app in Docker, including accessibility scans.
- **CI on every push** ([.github/workflows/ci.yml](.github/workflows/ci.yml)) – lint, formatting, types, both test suites (the backend's also on PostgreSQL), the Docker build with smoke and browser tests, dependency audits (pip-audit and npm audit) and an image scan. Python packages are pinned to exact versions, so every build installs the same ones.
- **An interface designed on purpose** – the [design document](docs/design.md) records the review of the old design, the options and the decisions, with before-and-after screenshots; light and dark themes, keyboard and screen-reader support, an installable PWA.

---

A [before-and-after comparison](docs/before-after.md) shows how the project grew from a single-user prototype into what it is now.

The [design notes](docs/design.md) explain how the app looks and works, and why: the review of the old design and the redesign, then each later step (odometer readings, units and currencies, more than one car, electric cars) with the options considered and the decisions made, and the ideas for later.

## Features

- **Log** – add, edit and delete fill-ups (with Undo); enter the odometer reading and the distance is worked out for you; search notes, sort by date, efficiency, cost or distance, page through results; on a phone, one card per fill-up; bulk import and export as CSV.
- **Dashboard** – the latest month's (or year's) efficiency compared with your average, distance, spending and average price, a chart of the last 12 months (or every year) with your average as a dashed line, and the three latest fill-ups.
- **Statistics** – a report for any year or month: distance, efficiency, spending and fill-ups, a summary in plain language with insights ("you drove a lot more than usual"), efficiency, cost and distance charts described in words for screen readers, and how efficient all your fill-ups were.
- **Dark mode**, persisted between visits.
- **Installable app** – on a phone or computer, install TankIQ from the browser: it gets its own icon and window and opens at once (the app's files are kept on the device; your data always comes from the server).
- **Accounts** – sign-in page (username or email, and password); server-side sessions. Each user sees only their own entries. Pages need a signed-in user; an expired session leads back to sign-in and then to the page you were on. Accounts are created from the command line (no public sign-up yet).
- **More than one car** – add cars on the Account page and switch between them with the Car menu; each car has its own fill-ups, statistics, odometer and units.
- **Fuel and electric cars** – each car runs on fuel (fill-ups) or electricity (charges); the app's words, units and limits follow the car shown.
- **Units and currency** – kilometres or miles, litres or US or UK gallons (kWh for an electric car), km/L, L/100 km, mpg, kWh/100 km, km/kWh or mi/kWh, and your own currency, chosen on the Account page. Every page, form and chart follows; your fill-ups are stored the same way whatever you choose, so switching never changes them.
- **Account page** – each car's name, units and currency, add or delete a car; download all your data as JSON, change your email or password (signs out your other browsers), delete all entries or the whole account (both ask for the password again).
- **Try the demo** – a shared demo account with two cars of sample data (petrol and electric), one click from the sign-in page; its data is put back when nobody has used it for 30 minutes, so each visitor starts clean. It cannot scan photos.
- **Privacy notice** at `/privacy`, linked from every page: what is stored, why, where, for how long, and how to use your rights.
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
        api["FastAPI + Uvicorn (non-root)"]
    end

    subgraph database ["db container"]
        db[("PostgreSQL 18")]
    end

    subgraph readerbox ["reader container"]
        reader["Receipt reader (non-root, read-only)<br/>Tesseract, OpenCV, digit model"]
    end

    user -- "http://localhost (port 80)" --> nginx
    nginx -- "/api/* → internal network" --> api
    api -- "internal network" --> db
    api -- "photos to scan, internal network" --> reader
    db -. "named volume" .- volume[("pgdata")]
```

The browser only talks to Nginx: it serves the built Vue app and forwards `/api/*` requests to the backend over Docker's internal network. Because everything is on one origin, no CORS is needed and the backend is not exposed to the network (it has no published port at all). PostgreSQL has no published port at all: only the backend reaches it, and the same goes for the receipt reader, which reads the photos the app scans (see [Scanning](#scanning)). Its data lives in the Docker volume `pgdata`, so it survives rebuilds and `docker compose down` (only `docker compose down -v` deletes it).

### Code structure

```mermaid
flowchart TB
    subgraph ui ["ui/src (Vue 3)"]
        views["views/<br/>Login · Dashboard · Stats · Log · Account · Privacy"]
        router["router/<br/>sign-in guard"]
        components["components/<br/>EntryList · EntryDialog · PageNav · FillUpFields · CarPicker · …"]
        composables["composables/<br/>useEntries · useEntryActions · useCsv · useStats · useChart · useUnits · useToast · useCountUp"]
        stores["stores/<br/>authStore · vehicleStore · fuelStore · layoutStore"]
        service["services/api-service.ts"]
        router --> stores
        views --> components
        views --> composables
        views --> stores
        stores --> service
    end

    subgraph app ["app/ (FastAPI)"]
        server["server.py<br/>create_app: wiring, errors"]
        config["config.py<br/>Settings"]
        routes["api.py · auth_api.py · account_api.py<br/>HTTP routes"]
        deps["dependencies.py<br/>session per request"]
        services["services.py · auth.py<br/>use cases, rules"]
        repos["repositories.py<br/>queries"]
        tables["tables.py<br/>ORM tables"]
        models["models.py<br/>Pydantic schemas"]
        utils["utils.py<br/>stats, CSV"]
        server --> config
        server --> routes
        routes --> deps
        deps --> services
        services --> repos
        services --> utils
        repos --> tables
        routes -.-> models
        services -.-> models
    end

    service -- "HTTP / JSON" --> routes
    repos --> sqldb[("PostgreSQL or SQLite<br/>(via SQLAlchemy)")]
    migrations["migrations/<br/>Alembic"] --> sqldb
```

| Layer | Responsibility |
|---|---|
| `api.py`, `auth_api.py`, `account_api.py` | HTTP routes (cars and entries; sign-in, sign-out, demo sign-in, current user; data export, email and password change, account deletion): read the request, call one service method, return the response |
| `dependencies.py` | Builds each request's database session, repositories, services and signed-in user (dependency injection); commits or rolls back the request as one unit of work; the session cookie |
| `services.py` | Use cases and rules for cars (add, rename, units, delete) and entries (create/update/import, odometer distances, statistics, export). Knows neither HTTP nor SQL |
| `auth.py` | Accounts, password hashing (Argon2id) and sessions: sign in, sign out, expiry, email and password change, account deletion, inactive accounts |
| `repositories.py` | Every database query: cars, entries (add, get, list by date range, totals per month/year), users, sessions. The entry repository is scoped to the signed-in user: it filters every query by owner |
| `tables.py` | SQLAlchemy table definitions (what is stored) |
| `models.py` | Pydantic request/response schemas and validation (what the API accepts and returns) |
| `energy.py` | Fuel or electric: what a car's amounts mean (stored unit, limits, the units it can show), one object per kind (strategy pattern) |
| `utils.py` | Per-entry and overall statistics, CSV conversion |
| `config.py` | Settings from `TANKIQ_*` environment variables |
| `rate_limit.py` | Per-route request limits (SlowAPI), by client IP behind nginx |
| `scan.py` | Scanning: sends a photo to the reader service and checks its answer; the limit per user. Nothing is stored |
| `db.py` | Database engine, sessions and migrations on startup |
| `server.py` | `create_app(settings)`: builds the app, cross-site request check, rate limiting, error handlers |
| `cli.py` | Command line: create accounts |
| `seed.py` | Creates the demo account and resets its data; optional development accounts |
| `maintenance.py` | Daily clean-up: deletes accounts unused for 2 years and expired sessions |
| `migrations/` | Alembic migrations: every schema change, in order |

---

## Quick start (Docker)

Requires Docker with Compose. The start scripts do everything below in one step (see [Try it](#try-it)); by hand:

```bash
cp .env.example .env             # then set POSTGRES_PASSWORD, e.g. to the output of: openssl rand -hex 32
docker compose up -d --build
```

`.env` holds the database password and is kept out of git; Compose refuses to start without it. The project name is fixed to `tank_iq` (see `docker-compose.yml`), so a second copy on the same machine shares its database volume: give it another name with `COMPOSE_PROJECT_NAME=other-name`.

- App: <http://localhost> (on this computer only; for a phone, see [Install it on a phone](#install-it-on-a-phone))
- API docs: the backend publishes no port, so they are opened on request. Create `docker-compose.override.yml` (kept out of git; Compose reads it automatically) with the lines below, run `docker compose up -d`, and open <http://localhost:8000/docs>. Delete the file when done: through that port, the rate limits trust whatever client address a request claims.

  ```yaml
  services:
    backend:
      ports: ["127.0.0.1:8000:8000"]
  ```

Stop with `docker compose down`; follow logs with `docker compose logs -f`.

Create an account (asks for a password of at least 12 characters):

```bash
docker compose exec backend python -m app.cli create-user --username alice --email alice@example.com
```

Or press **Try the demo** on the sign-in page: the `daily-jobs` service creates a shared demo account with two cars, a petrol one with about three years of fill-ups and an electric one with a year of charges (mostly at home, now and then at a fast charger), and visitors can change anything: the next visitor after 30 quiet minutes starts with the original data again (and `daily-jobs` puts it back once a day in any case). Scanning is turned off for the demo, since anyone can open it. The demo account cannot change its password or be deleted, and nobody knows its (random) password. For a private installation, set `TANKIQ_DEMO_LOGIN=off` in `.env`.

### Install it on a phone

TankIQ is a PWA (progressive web app): the browser can install it like an app. Browsers only install from an HTTPS address (or `localhost`), so a phone needs one that reaches this computer. The optional `tunnel` service makes a temporary one with [Cloudflare's quick tunnels](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/do-more-with-tunnels/trycloudflare/) (no account, nothing to install):

With the app running, from the project folder in PowerShell:

```powershell
.\scripts\share.ps1
```

It starts the tunnel, lets sign-in work from its address, and prints the `https://….trycloudflare.com` address (also copied to the clipboard) and a QR code of it: point the phone's camera at the screen to open it. Sign in, or tap *Try the demo*. **Android (Chrome):** menu ⋮ → *Install app*; **Firefox:** menu ⋮ → *Add app to Home screen*. **iPhone (Safari):** Share → *Add to Home Screen*. The address works from any network, not only your Wi-Fi.

Press Enter in the script's window to stop sharing: the tunnel stops and sign-in is limited to this computer again. While it runs, anyone with the address can reach the app. The address is new every time, and the installed app works only while this computer and the tunnel are on: for a link that keeps working, deploy TankIQ to a server with HTTPS.

<details><summary>Without the script (any shell)</summary>

1. `docker compose --profile tunnel up tunnel` and copy the address it prints.
2. In a second terminal: `TANKIQ_TRUSTED_ORIGINS=https://….trycloudflare.com docker compose up -d backend` (PowerShell: `$env:TANKIQ_TRUSTED_ORIGINS="https://….trycloudflare.com"; docker compose up -d backend`).
3. To stop: Ctrl+C in the first terminal, then `docker compose up -d backend` without the variable.

</details>

To fill your own account with data, open the Log page and import [sample_data/fuel_log_sample.csv](sample_data/fuel_log_sample.csv) (108 sample fill-ups). Your entries are stored in PostgreSQL, in the `pgdata` volume.

### Backups

The `backup` service saves the database to `./backups` (kept out of git) when the stack starts, before the backend runs its migrations, and then once a day, and deletes backups older than 7 days. Backups contain personal data: keep the folder private, and out of synced cloud folders.

```bash
docker compose exec backup sh /scripts/backup.sh --once      # back up now
docker compose exec backup sh /scripts/restore-check.sh      # prove the newest backup restores
```

The restore check restores the newest backup into a scratch database, compares it with the live one (migration version, users, entries) and removes it; CI runs it on every push. Take a fresh backup first, since later changes show up as differences. To restore for real, stop the app and use `pg_restore --clean` against the `tankiq` database.

**On Windows, in Git Bash:** Git Bash rewrites any argument that starts with `/` into a path inside its own install folder before Docker sees it, so `/scripts/backup.sh` reaches the container as `C:/Program Files/Git/scripts/backup.sh` and fails with `sh: can't open 'C:/Program Files/Git/scripts/backup.sh': No such file or directory`. Turn the rewriting off for the command:

```bash
MSYS_NO_PATHCONV=1 docker compose exec backup sh /scripts/backup.sh --once
MSYS_NO_PATHCONV=1 docker compose exec backup sh /scripts/restore-check.sh
```

or run `export MSYS_NO_PATHCONV=1` once per Git Bash window. PowerShell, Command Prompt, macOS and Linux need nothing extra.

---

## Local development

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

### Database migrations

Schema changes are versioned with [Alembic](https://alembic.sqlalchemy.org/) in `migrations/versions/`. The backend applies pending migrations on startup; to run them by hand or add one:

```bash
alembic upgrade head                            # apply all migrations
alembic revision --autogenerate -m "add column" # draft a migration from app/tables.py, then review it
```

A test (`test_migrations_match_table_definitions`) fails if `app/tables.py` changes without a matching migration.

### Configuration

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
| `TANKIQ_INACTIVE_ACCOUNT_DAYS` | backend | `730` | Accounts not used for this many days are deleted with their entries (`python -m app.maintenance`, daily in Docker). If you change it, change the privacy page too |
| `TANKIQ_DEMO_LOGIN` | backend | `off` (`on` in Docker Compose) | Offer "Try the demo" on the sign-in page (needs the demo account from `python -m app.seed`) |
| `TANKIQ_READER_URL` | backend | none (`http://reader:8000` in Docker Compose) | The receipt reader service; without it the app does not offer scanning |
| `TANKIQ_SCANS_PER_HOUR` | backend | `30` | Photos one user may have read per hour, on top of the per-address rate limit |
| `VITE_API_BASE_URL` | frontend (build time) | `/api` | Where the UI sends API requests |
| `VITE_PROXY_TARGET` | Vite dev server | `http://localhost:8000` | Backend address the dev server forwards `/api` to |

---

## API

Paths below are relative to the backend; through the app they are prefixed with `/api` (e.g. `http://localhost/api/stats/`).

All `/entries`, `/stats` and `/vehicles` routes require a signed-in user (otherwise `401`) and work only on that user's data; another user's entry or car ID returns `404`.

An account can have up to 10 cars, and every fill-up belongs to one. A car holds up to 10,000 entries (500 on the shared demo, whose data is put back regularly). The `/entries` and `/stats` routes work on the car named by `?vehicle_id=`, or on the user's first car without it (so clients written before there could be more than one car keep working). Entries in responses carry their `vehicle_id`.

| Method | Path | Description |
|---|---|---|
| `GET` | `/entries/` | All of the car's entries plus overall statistics |
| `POST` | `/entries/` | Create an entry |
| `GET` | `/entries/{id}` | Get one entry |
| `PUT` | `/entries/{id}` | Update an entry |
| `DELETE` | `/entries/{id}` | Delete an entry |
| `DELETE` | `/entries/` | Delete all of the car's entries; body `{"password": ...}` (`403` if wrong) |
| `GET` | `/entries/export/` | CSV export, optional `start_date` / `end_date` (YYYY-MM-DD) |
| `POST` | `/entries/bulk` | Import up to 1000 entries; invalid rows are skipped and reported |
| `GET` | `/stats/` | Overall, monthly and yearly statistics |
| `GET` | `/vehicles` | The user's cars, oldest first: name, energy, units and currency (the first is created with km, litres, km/L and ILS if there is none) |
| `POST` | `/vehicles` | Add a car (`422` past 10) |
| `GET` | `/vehicles/{id}` | One car |
| `PUT` | `/vehicles/{id}` | Change a car's name, units or currency; stored entries do not change. Its `energy` can change only while it has no entries (`422`) |
| `DELETE` | `/vehicles/{id}` | Delete a car and its entries; body `{"password": ...}`; the last car cannot be deleted (`422`) |
| `GET` | `/health` | Health check: 200 when the API and its database answer, 503 when the database does not |
| `POST` | `/auth/login` | Sign in with `{"login": username or email, "password": ...}`; sets the session cookie |
| `POST` | `/auth/logout` | Sign out (ends the session on the server) |
| `GET` | `/auth/me` | The signed-in user, or `401` |
| `GET` | `/auth/demo` | `{"available": true}` when the demo sign-in is on |
| `POST` | `/auth/demo` | Sign in to the demo account (`404` when the demo is off) |
| `GET` | `/account/export` | Everything stored about the user (account details, cars and all entries) as a JSON download |
| `POST` | `/account/email` | Change the email: `{"password": ..., "new_email": ...}` |
| `POST` | `/account/password` | Change the password: `{"current_password": ..., "new_password": ...}`; signs out the user's other sessions |
| `DELETE` | `/account` | Delete the account, its cars and all entries; body `{"password": ...}` |
| `GET` | `/scan` | `{"available": true}` when photos can be read (a reader is set up) |
| `POST` | `/scan/{kind}` | Read a photo of a `receipt`, a `pump` screen or a `trip` meter, sent as the body (`image/jpeg`, `png` or `webp`, up to 4 MB). Signed-in users only. Answers each number with `sure` (see [Scanning](#scanning)) |

`distance` may be left out when `odometer` is given: the server then works it out from the latest earlier reading. Readings are per car and must go up with the date; a reading that does not, a first reading without a distance, or a gap of more than 5,000 km returns `422` with an explanation. A worked-out distance is stored like a typed one: editing or deleting another fill-up later does not change it. Bulk import stores readings as given and needs a distance in every row.

Example entry:

```json
{ "date": "2025-11-28", "amount": 42.5, "price_per_unit": 7.2, "distance": 610, "notes": "Highway trip" }
```

Rate limits (both off with `TANKIQ_RATE_LIMIT=off`): nginx allows 10 requests/second per IP; the backend adds per-route limits (reads 60/min, writes 30/min, bulk import 5/min, export 10/min, delete-all 3/hour, sign-in 5/min, scanning 10/min and 30 per user per hour). Over the limit, the API returns `429` with a `Retry-After` header.

Input limits: `amount` 0–200 L on a fuel car and 0–250 kWh on an electric one, `price_per_unit` 0–1000, distance 0–5000 km (since the previous fill-up), odometer 0–2,000,000 km (optional), notes up to 500 characters, date in `YYYY-MM-DD` format and not in the future. Invalid input returns `422` with a message per field.

**Units.** An entry's `amount` is in its car's base unit: litres for a fuel car, kWh for an electric one; `price_per_unit` is per that unit and `km_per_unit` is km/L or km/kWh. The API always speaks kilometres and the base unit (and CSV files use them too), whatever units the user has chosen: each car (`/vehicles`) only says how the app shows and takes numbers, and the frontend converts ([ui/src/utils/units.ts](ui/src/utils/units.ts)). Vehicle settings: `name` (1–60 characters), `energy` `fuel` or `electric` (default `fuel`), `distance_unit` `km` or `mi`, `amount_unit` `L`, `gal_us` or `gal_uk` (fuel) or `kWh` (electric), `efficiency_unit` `km_per_l`, `l_per_100km`, `mpg_us` or `mpg_uk` (fuel) or `kwh_per_100km`, `km_per_kwh` or `mi_per_kwh` (electric), and `currency` as an ISO 4217 code (`ILS`, `USD`...). An electric car sent without units gets kWh and kWh/100 km; units that do not suit the car's energy return `422`. The currency is a label: amounts are never converted.

### Scanning

Instead of typing a fill-up, the user can photograph the receipt (or the pump's screen) and the trip meter; the app fills in the form, and nothing is saved until the user checks it and presses Save. The reading is done by the receipt reader in [reader/](reader/README.md), a separate service in its own container: Tesseract and OpenCV stay out of the backend's image, and a photo that crashes the reader cannot take the API down. `POST /scan/{kind}` passes the photo on and checks the answer (only known fields, numbers that make sense). Every number comes with `sure`; the app fills in only those it is sure of and leaves the rest highlighted, to type in. Numbers are in litres, km and the price per litre; the app shows them in the car's units. Electric cars are not offered scanning yet.

Photos follow the policy in [docs/design.md, section 11](docs/design.md#data-protection-policy-for-photos): the browser shrinks a photo before sending it, which also leaves its metadata (location, phone model) behind; the backend and the reader hold it in memory for that one request and never write it to disk, the database or a log, and neither the photo nor the numbers read from it are logged. The reader's container is read-only, has no published port, and sits on an internal network shared only with the backend, with no way out: it cannot reach the internet even if a library tried.

### Security of sign-in

- Passwords are stored as **Argon2id** hashes (OWASP's recommended algorithm); at least 12 characters.
- The session token is 256 random bits in an **HttpOnly**, **SameSite=Lax** cookie (Secure when `TANKIQ_COOKIE_SECURE` is on). The database stores only its SHA-256 hash, so a copy of the database cannot be used to sign in.
- Signing out deletes the session on the server, so the token stops working at once. Sessions expire after 7 days without use.
- Changing the password signs out every other browser. Deleting all entries or the account asks for the password again, so a browser left signed in cannot be used to wipe the account; a wrong password returns `403` and keeps the user signed in.
- Unknown user and wrong password get the same answer in the same time, so the API does not reveal which accounts exist.
- Changes (POST/PUT/DELETE) from other websites are rejected by an Origin check (CSRF protection), and no other website may read API responses (no CORS).

### Privacy by design

The app is built so that personal data is minimal, protected and short-lived (GDPR article 25), and users can exercise their rights themselves. The [privacy notice](ui/src/views/PrivacyView.vue) at `/privacy` describes all of it to users.

| Principle | How TankIQ does it |
|---|---|
| Data minimisation | Stores a username, an email, a password hash and fill-ups or charges; no names, tracking, analytics or third-party services. Fonts and icons are bundled with the app, and the Content-Security-Policy stops the pages from loading anything from other sites (a browser test checks it) |
| Access and portability | *Account → Download my data*: everything stored about the user, as JSON (`GET /account/export`) |
| Rectification | Entries can be edited; the email can be changed (`POST /account/email`) |
| Erasure | Delete all entries or the whole account at once; the database removes entries and sessions with the account. Deleted data leaves the backups within 7 days |
| Storage limitation | Accounts unused for 2 years are deleted; expired sessions are removed daily; backups are kept 7 days; container logs are capped at 3 × 10 MB per service |
| IP addresses | nginx logs mask them (`203.0.113.57` → `203.0.113.0`); the backend writes no request log and the rate limiter does not log addresses; full addresses exist only in memory, for rate limiting |
| Cookies | One strictly necessary session cookie, so no consent banner |
| Shared demo | The demo account holds generated data only; the privacy notice warns visitors not to enter personal data there |

Not covered by code, and up to whoever runs it: HTTPS when deployed (`TANKIQ_COOKIE_SECURE=on`), naming the person responsible and a contact, a data-breach procedure, and an agreement with the hosting provider. The privacy notice is written for this project and is not legal advice.

Efficiency is calculated as `distance / amount` (km/L or km/kWh), where `distance` is the distance driven since the previous fill-up.

---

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

Frontend, in `ui/`: `npm run test:unit` (Vitest: the unit conversions in [ui/src/utils/units.ts](ui/src/utils/units.ts) against hand-worked values, the CSV format in [ui/src/utils/csv.ts](ui/src/utils/csv.ts), and what a scan fills in, in [ui/src/utils/scan.ts](ui/src/utils/scan.ts)), `npm run lint` (ESLint), `npm run format:check` (Prettier; `npm run format` fixes), `npm run type-check` (vue-tsc).

CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs all of these on every push (the tests on SQLite and on PostgreSQL), audits the dependencies (pip-audit, npm audit), then builds the Docker images, starts the stack, writes and reads an entry through nginx, tests a backup restore, runs the browser tests, and scans the images with Trivy. It also runs every Monday, to catch newly published vulnerabilities.

**Dependencies update themselves.** Dependabot ([.github/dependabot.yml](.github/dependabot.yml)) proposes new versions weekly, once they are 3 days old, and security fixes as soon as an advisory is published. Patch and minor updates merge by themselves once CI passes ([dependabot-auto-merge.yml](.github/workflows/dependabot-auto-merge.yml)); a rule on `develop` makes every merge wait for the four CI jobs. Major versions, and any update whose CI fails, stay open for a person.

The suite covers models, utilities, database operations, migrations, sign-in, data isolation between users ([tests/test_isolation.py](tests/test_isolation.py)) and every API endpoint. Each test runs against its own empty database (see [tests/conftest.py](tests/conftest.py)), so your real data is never touched: a temporary SQLite file by default, or the database in `TANKIQ_TEST_DATABASE_URL`. CI runs the suite on both SQLite and PostgreSQL.

To run the tests against PostgreSQL locally, start a throwaway server (deleted when stopped):

```bash
docker run -d --rm --name tankiq-pgtest -e POSTGRES_USER=tankiq -e POSTGRES_PASSWORD=test \
  -e POSTGRES_DB=tankiq_test -p 127.0.0.1:55432:5432 postgres:18-alpine
TANKIQ_TEST_DATABASE_URL=postgresql+psycopg://tankiq:test@127.0.0.1:55432/tankiq_test pytest
docker stop tankiq-pgtest
```

### Browser tests

[Playwright](https://playwright.dev/) tests in [ui/e2e/](ui/e2e/) drive the real app in a browser, as a user would: signing in and out, the Account page, the demo, the Log, Statistics, dark mode and the privacy notice. They run against the Docker stack, and each test file creates its own `e2e-…` accounts and deletes them afterwards, so existing accounts are not touched. Tests marked "Regression" guard bugs that were fixed.

The tests sign in many times a minute, so the API rate limits must be off while they run:

```bash
TANKIQ_RATE_LIMIT=off docker compose up -d --build   # repo root; PowerShell: $env:TANKIQ_RATE_LIMIT="off"; docker compose up -d --build
cd ui
npx playwright install chromium    # first time only (or PW_CHANNEL=msedge to use the installed Edge)
npm run test:e2e
```

This turns off nginx's per-IP limit too: the tests load pages faster than a person does. Afterwards, `docker compose up -d backend frontend` (without the variable; in PowerShell, `Remove-Item Env:TANKIQ_RATE_LIMIT` first) turns the limits back on. If the limits are still on, the tests stop at the start and say so.

---

## Versioning

TankIQ uses [semantic versioning](https://semver.org/), and every commit carries its own version: `vX.Y.Z:` at the start of the commit message and a `vX.Y.Z` git tag. MAJOR is for changes that break clients or data, MINOR for features, PATCH for fixes, docs, tests and tooling. See [CHANGELOG.md](CHANGELOG.md).

```bash
python scripts/bump_version.py 2.1.0   # updates pyproject.toml, app/__init__.py, ui/package.json and its lock file
```

The running version is shown at the bottom of the app's sidebar (on a phone, at the end of each page) and at `/api/health`.

## Code style

Python follows PEP 8, enforced by Ruff (lint and format). The frontend is linted by ESLint (Vue and type-aware TypeScript rules), formatted by Prettier and type-checked in strict mode by `vue-tsc`. CI runs all of them.

See [CHANGELOG.md](CHANGELOG.md) for the project history. Licensed under the MIT License ([license.txt](license.txt)).
