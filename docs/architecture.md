# Architecture

How TankIQ is built: the containers, the code layers, scanning, sign-in security and privacy. Back to the [README](../README.md).

## Containers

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

The browser only talks to Nginx: it serves the built Vue app and forwards `/api/*` requests to the backend over Docker's internal network. Because everything is on one origin, no CORS is needed and the backend is not exposed to the network (it has no published port at all). PostgreSQL has no published port at all: only the backend reaches it, and the same goes for the receipt reader, which reads the photos the app scans (see [Scanning](#scanning) below). Its data lives in the Docker volume `pgdata`, so it survives rebuilds and `docker compose down` (only `docker compose down -v` deletes it).

### Why each container

Five containers run all the time. Each is there for a reason the others cannot cover; merging it would cost what the last column says.

| Container | Image | What it does | Why it is separate |
|---|---|---|---|
| `frontend` | nginx, with the built Vue app | Serves the app, forwards `/api/*`, limits requests per visitor, logs with masked addresses, gives the tunnel its own port | FastAPI could serve the files, but the rate limits, masked logs and tunnel port would have to be rebuilt in Python, and every static file would go through the API |
| `backend` | Python, FastAPI | The API; also runs the daily jobs (below) | The application itself |
| `reader` | Python with Tesseract and OpenCV | Reads the photos the app scans | Its libraries would make the backend's image several times larger; on its own it is read-only, capped at 1 GB of memory, and on a network with no way out, so a bad photo or library can neither take the API down nor reach the internet |
| `db` | PostgreSQL 18 | The database | A separate program, as with any database |
| `backup` | PostgreSQL 18 (the same as `db`) | `pg_dump` at start-up and once a day, keeps 7 days | `pg_dump` must match the database's version, which this image gives for free; it also starts before the backend, so the first backup is taken before any migration |

The sixth, `tunnel`, starts only when asked for (see [running.md](running.md)).

**Daily jobs.** Putting back the demo data and deleting data that is no longer needed (inactive accounts, expired sessions) used to run in a seventh container, `daily-jobs`, from the backend's own image with another command. They now run inside the backend ([app/daily.py](../app/daily.py)): a background task, at start-up and every 24 hours, in a thread so requests are served meanwhile. A failed run is logged and tried again an hour later. Should the backend ever run as several processes, a PostgreSQL advisory lock lets only one of them run the jobs. `python -m app.seed` and `python -m app.maintenance` still do the same by hand.

## Code structure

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

## Scanning

Instead of typing a fill-up, the user can photograph the receipt (or the pump's screen) and the trip meter; the app fills in the form, and nothing is saved until the user checks it and presses Save. The reading is done by the receipt reader in [reader/](../reader/README.md), a separate service in its own container: Tesseract and OpenCV stay out of the backend's image, and a photo that crashes the reader cannot take the API down. `POST /scan/{kind}` passes the photo on and checks the answer (only known fields, numbers that make sense). Every number comes with `sure`; the app fills in only those it is sure of and leaves the rest highlighted, to type in. Numbers are in litres, km and the price per litre; the app shows them in the car's units. Electric cars are not offered scanning yet.

Photos follow the policy in [docs/design.md, section 11](design.md#data-protection-policy-for-photos): the browser shrinks a photo before sending it, which also leaves its metadata (location, phone model) behind; the backend and the reader hold it in memory for that one request and never write it to disk, the database or a log, and neither the photo nor the numbers read from it are logged. The reader's container is read-only, has no published port, and sits on an internal network shared only with the backend, with no way out: it cannot reach the internet even if a library tried.

## Security of sign-in

- Passwords are stored as **Argon2id** hashes (OWASP's recommended algorithm); at least 12 characters.
- The session token is 256 random bits in an **HttpOnly**, **SameSite=Lax** cookie (Secure when `TANKIQ_COOKIE_SECURE` is on). The database stores only its SHA-256 hash, so a copy of the database cannot be used to sign in.
- Signing out deletes the session on the server, so the token stops working at once. Sessions expire after 7 days without use.
- Changing the password signs out every other browser. Deleting all entries or the account asks for the password again, so a browser left signed in cannot be used to wipe the account; a wrong password returns `403` and keeps the user signed in.
- Unknown user and wrong password get the same answer in the same time, so the API does not reveal which accounts exist.
- Changes (POST/PUT/DELETE) from other websites are rejected by an Origin check (CSRF protection), and no other website may read API responses (no CORS).

## Caching

- **The app's own files are cached.** nginx gives the hashed files in `/assets/` a year and checks `index.html`, the service worker and the manifest on every visit, so a new version shows up at once. The installed app keeps its files on the device ([design.md](design.md), installable app).
- **API replies are never stored.** The backend sends `Cache-Control: no-store` on every reply ([app/server.py](../app/server.py), `_add_no_store`), because they are one user's own data: without it a browser may keep a copy on disk and a proxy in between may store it. It is set in the backend, not nginx, since an `add_header` there would drop the security headers.
- **The data is not cached on the server either, on purpose.** Statistics are summed by the database from one user's own entries: a few hundred rows even after years, a matter of milliseconds. A cache would have to be cleared on every change (an entry added, edited, deleted or imported, a vehicle changed, the demo put back, an account deleted), and one missed case shows wrong numbers. With more than one backend process it would also need a shared store such as Redis, a sixth container. That changes if a measurement shows a slow request: then cache that request, with a test for each change that must clear it.

## Privacy by design

The app is built so that personal data is minimal, protected and short-lived (GDPR article 25), and users can exercise their rights themselves. The [privacy notice](../ui/src/views/PrivacyView.vue) at `/privacy` describes all of it to users.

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
