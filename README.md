# TankIQ – Fuel Logging System

TankIQ tracks every fill-up of your car and turns them into insight: fuel efficiency, cost over time, and how each month or year compares to your average. It works for petrol and electric cars, in kilometres or miles, litres, gallons or kWh, and installs on a phone like an app.

I built it to replace the Excel files I used to track my car, after trying a fuel-tracking app that lacked features I needed.

<p>
  <img src="docs/images/demo.gif" alt="A short tour: Try the demo, the Dashboard's numbers counting up and its chart drawing itself, adding a fill-up on the Log, the Dashboard again with the new numbers, the demo's electric car from the Car menu, then dark mode" width="68%">
  <img src="docs/images/design/b3-phone.png" alt="The Dashboard on a phone, with the menu at the bottom" width="25%">
</p>

[![CI](https://github.com/yoav-es/tank_iq/actions/workflows/ci.yml/badge.svg?branch=develop)](https://github.com/yoav-es/tank_iq/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/tag/yoav-es/tank_iq?label=version&sort=semver)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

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
- **Security and privacy by design** – server-side sessions with hashed tokens, Argon2id passwords, CSRF origin checks, rate limits in nginx and the API, a strict content security policy, masked IP addresses in logs, data export and account deletion, and a [privacy notice](ui/src/views/PrivacyView.vue), and photos for scanning that are never stored.
- **Careful domain logic** – money stored as exact decimals and totals rounded like a till, not floats; fuel stored in one system and converted only at the screen ([ui/src/utils/units.ts](ui/src/utils/units.ts)), so L/100 km (where lower is better) needed no special cases; distances worked out from odometer readings, checked against each other.
- **Tests at every level** – about 275 backend tests (pytest), frontend unit tests for the unit conversions and the CSV format (Vitest) and 66 browser tests (Playwright) that drive the real app in Docker, including accessibility scans.
- **CI on every push** ([.github/workflows/ci.yml](.github/workflows/ci.yml)) – lint, formatting, types, both test suites (the backend's also on PostgreSQL), the Docker build with smoke and browser tests, dependency audits (pip-audit and npm audit) and an image scan. Python packages are pinned to exact versions, so every build installs the same ones.
- **An interface designed on purpose** – the [design document](docs/design.md) records the review of the old design, the options and the decisions, with before-and-after screenshots; light and dark themes, keyboard and screen-reader support, an installable PWA.
- **A separate service for reading photos** – a receipt reader ([reader/](reader/README.md)) with Tesseract, OpenCV and a small digit model trained for pump and trip-meter displays, in its own locked-down container; it never guesses: a number it is not sure of is left for the user to type.
- **Upkeep that runs itself** – Dependabot updates merge on their own when CI passes; backups run daily and CI proves they restore.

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

The browser talks only to nginx, which serves the Vue app and forwards `/api/*` to the backend. The backend, the database and the receipt reader publish no ports: only the containers that need them can reach them, and the reader cannot reach the internet at all. More in [docs/architecture.md](docs/architecture.md).

## Documentation

| Document | What it covers |
|---|---|
| [Running TankIQ](docs/running.md) | Starting it by hand, accounts and the demo, installing it on a phone, backups |
| [Architecture](docs/architecture.md) | Containers, code layers, scanning, sign-in security, privacy by design |
| [API](docs/api.md) | Every route, limits, units |
| [Development](docs/development.md) | Running without Docker, migrations, settings, tests, versioning, code style |
| [Design notes](docs/design.md) | The redesign and every later step: options considered and decisions made, and ideas for later |
| [Before and after](docs/before-after.md) | How it grew from a single-user prototype |
| [Receipt reader](reader/README.md) | How photos are read, how well, and how to teach it other receipts |
| [Changelog](CHANGELOG.md) | Every release |

## License

MIT, see [LICENSE](LICENSE).

