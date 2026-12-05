# Changelog

All notable changes to TankIQ are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versions before 1.1.0 were assigned retroactively from the git history.

## [Unreleased]

### Added
- `GET /health` endpoint for container health checks.
- `TANKIQ_DB_PATH` environment variable to choose the database location.
- `ALLOWED_ORIGINS` environment variable to restrict CORS in production.
- Isolated test database: every test runs against its own temporary SQLite file (`tests/conftest.py`).
- Regression test for exporting via `/entries/export` without a trailing slash.
- Nginx reverse proxy: the UI calls the API through `/api` on the same origin; the Vite dev server mirrors this.
- Page controls in the Log table (10 entries per page).
- This changelog, and architecture diagrams in the README.

### Changed
- CSV export returns `204 No Content` when there is nothing to export.
- Litres must now be greater than zero (previously zero was accepted).
- Frontend image serves through `nginx-unprivileged` 1.30 on port 8080 (mapped to 80 on the host).
- Backend port 8000 is bound to `127.0.0.1` only; the UI no longer calls it directly.
- Frontend build stage uses Node 24 LTS (Node 20 reached end of life).
- Backend image runs with `DEBUG=false`.
- README rewritten and renamed to `README.md`.

### Fixed
- Backend Docker build failed because it copied the removed `main.py`.
- Frontend Docker build failed: the pinned Node image tag did not exist, and `npm ci --omit=dev` skipped Vite, which the build needs.
- Frontend container could not start as a non-root user with the standard Nginx image.
- `makefile` used spaces instead of tabs, so `make` failed.
- `/entries/export` (no trailing slash) was matched as an entry ID and returned 422.
- Efficiency insights were reversed: a higher km/L was reported as higher fuel consumption.
- The Log table only ever showed the first 5 entries, with no way to reach the rest.
- The dark mode button ignored the saved preference after a reload, so the first click did nothing visible.
- Chart text and grid colours were ignored, because Chart.js cannot read CSS variables; charts now also re-colour when switching dark mode.

### Removed
- `main.py` (the app is started with `uvicorn app.server:app`).

## [1.0.0] - 2025-12-01

### Added
- Docker packaging: separate frontend (Nginx) and backend (Uvicorn) images, `docker-compose.yml` and a `makefile`.

### Changed
- Backend and test suite overhaul; unified styling across views.
- Frontend base image updated to address vulnerabilities.

## [0.3.0] - 2025-11-28

### Changed
- Frontend restructured into composables, utils, stores and typed services.
- TypeScript and styling cleanup across all views.

## [0.2.0] - 2025-11-24

### Added
- Vue 3 frontend with Naive UI: Dashboard, Statistics and Log views.
- Create, edit and delete entries from the UI; bulk CSV import.
- Statistics screen with yearly and monthly reports.

### Changed
- Switched from Tailwind to Naive UI.

## [0.1.0] - 2025-11-11

### Added
- FastAPI backend with SQLite storage and Pydantic models.
- CRUD endpoints for fuel entries.
- Monthly, yearly and overall statistics.
- CSV export with optional date range.
- Logging across API, server, database and utilities.
- Unit and API tests.
