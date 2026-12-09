# TankIQ: before and after

TankIQ began as a working single-user fuel log: a FastAPI backend on a SQLite file and a Vue 3 frontend. It was then rebuilt step by step into a multi-user application that is secure, tested and ready to deploy. This document compares the two.

- **Before:** git tag [`baseline`](../../../tree/baseline), the project as it was before this work.
- **Between:** git tag [`phase-1`](../../../tree/phase-1), after the first round of work: repository clean-up, configuration, migrations, CI, security headers and rate limits.
- **After:** git tag [`phase-2`](../../../tree/phase-2), after the second round: accounts, PostgreSQL, privacy and backups. The figures below were measured here.
- **Since then:** git tag [`phase-3`](../../../tree/phase-3): the redesign, odometer entry, the installable app, and units and currency. It changed how the app looks and what it does, not the foundations measured below; see [design.md](design.md).
- **And then:** git tag [`phase-4`](../../../tree/phase-4): more than one car per account and electric cars, also recorded in the design notes.

Every number below can be reproduced from these tags (see [How the numbers were measured](#how-the-numbers-were-measured)).

---

## At a glance

| | Before (`baseline`) | After |
|---|---|---|
| Users | None: anyone who could reach the API could read and change everything | Accounts with sign-in; every user sees only their own entries |
| Database | One SQLite file, schema created in code | PostgreSQL 18 in Docker (SQLite for local development), 6 Alembic migrations |
| API routes | 8 | 19 |
| Automated tests | 33 test functions, SQLite only | 112 test functions (154 test runs), on SQLite and PostgreSQL |
| Continuous integration | None | GitHub Actions on every push: lint, format, type-check, tests on two databases, build, dependency audit, Docker smoke tests, backup and restore test, image vulnerability scans |
| Files tracked in git | 15,925, of which 15,870 in `node_modules` plus database files | 88 source files |
| Access from other websites (CORS) | Any website, with any request | None (the UI and API share one origin through nginx) |
| Security headers | None | Content-Security-Policy, X-Frame-Options, X-Content-Type-Options, Referrer-Policy, Permissions-Policy |
| Rate limits | None | nginx per IP, plus per-route limits in the API (sign-in: 5 per minute) |
| Backups | None | Daily, kept 7 days, restore tested in CI |
| Privacy | Not addressed | Data export, correction and deletion by the user; privacy notice; storage limits; IP addresses masked in logs |

---

## Security

**Before**, the API had no notion of users. Port 8000 was published on every network interface, and CORS allowed every origin, so any website a user visited could read and delete the whole fuel log through their browser. Inputs were checked only for numbers not being negative and dates being in `YYYY-MM-DD` format: there were no upper limits, no check against future dates, and notes of any length.

**After:**

- **Accounts and sessions.** Passwords are hashed with Argon2id, the algorithm OWASP recommends. A session is a 256-bit random token in an HttpOnly, SameSite=Lax cookie; the database stores only its SHA-256 hash, so a copy of the database cannot be used to sign in. Sessions can be ended at once (sign out, password change), unlike self-contained tokens.
- **No account discovery.** An unknown user and a wrong password get the same message, in the same time.
- **Isolation between users.** The data layer is scoped to the signed-in user, so every query is filtered by owner. Another user's entry returns `404`, and dedicated tests check reading, changing, deleting, exporting and counting across users.
- **Cross-site requests.** Changes must come from the app's own origin (CSRF protection), and no other website may read responses.
- **Re-authentication.** Deleting all entries or the account, and changing the email or password, ask for the password again.
- **Hardened delivery.** Security headers, a strict Content-Security-Policy (the pages load nothing from other sites), request size limits, and rate limits that a client cannot dodge by faking its IP address.
- **Supply chain.** CI audits npm dependencies and scans both Docker images with Trivy; Dependabot proposes updates weekly. The backend image applies OS security updates and ships without pip.

## Privacy

None of this existed before. The app is now built for GDPR's principles (privacy by design, article 25):

- **The user's rights in the app itself.** *Download my data* returns everything stored about the user as JSON (access and portability). Entries and the email address can be edited (rectification). Entries or the whole account can be deleted at once (erasure).
- **Storage limitation.** Accounts unused for 2 years are deleted, expired sessions are removed daily, backups are kept 7 days, and container logs are capped in size.
- **Minimal personal data in logs.** nginx logs mask the last part of IP addresses, the backend writes no request log, and the rate limiter does not log addresses.
- **A public privacy notice** at `/privacy`, linked from every page: what is stored and why (with the legal basis), where, for how long, cookies, and how to use each right. There is one strictly necessary cookie, so no consent banner is needed.

## Architecture and code quality

**Before:** routes ran SQL directly through `sqlite3`, settings were hard-coded, and the database schema was created by the application on startup. The repository tracked `node_modules`, Python bytecode and two database files.

**After:**

- **Layers with one job each.** Routes translate HTTP, services hold the rules, repositories hold every query, and SQLAlchemy and Pydantic models define what is stored and what the API accepts. FastAPI's dependency injection supplies each request with its database session, user and services.
- **One request, one transaction.** A request's changes are committed together, or not at all.
- **Typed configuration.** All settings are read from `TANKIQ_*` environment variables into one validated object, and the app is built by a factory, so tests create their own app without patching globals.
- **Schema changes as code.** Alembic migrations run on startup. A test checks that the migrations produce exactly the schema the code expects, and an existing pre-migration database is adopted with its data.
- **Style enforced, not suggested.** Ruff (Python), ESLint and Prettier (TypeScript and Vue), and `vue-tsc` type-checking all run in CI.

## Reliability and operations

- **One command to run it all.** `docker compose up` starts nginx, the API, PostgreSQL, the daily jobs (demo reset and clean-up) and the backup service. The database password lives in an untracked `.env` file.
- **Tested backups.** The backup is restored into a scratch database and compared with the live one, in CI on every push. A backup that has never been restored is only a hope.
- **Survives restarts.** nginx looks up the backend again when the container is recreated, and database connections are checked before use, so restarting the backend or the database does not break the running app.
- **Measured.** Importing 1,000 rows takes about 0.1 s. A concurrency test of 4 users sending 1,000 requests ran at about 250 requests per second, with no errors and no data shown to the wrong user.

## User interface

The look was kept on purpose, but it gained sign-in, an Account page, the privacy notice, a "Try the demo" button with a daily-reset demo account, and page controls in the Log.

| Before | After |
|---|---|
| ![Dashboard before](images/before-after/before-dashboard.png) | ![Dashboard after](images/before-after/after-dashboard.png) |
| ![Dark mode before](images/before-after/before-dashboard-dark.png) | ![Dark mode after](images/before-after/after-dashboard-dark.png) |
| ![Statistics before](images/before-after/before-stats.png) | ![Statistics after](images/before-after/after-stats.png) |
| ![Log before](images/before-after/before-log.png) | ![Log after](images/before-after/after-log.png) |

In dark mode, the old charts drew black grid lines and titles on a dark background; they are now readable.

New pages:

| Sign-in, with "Try the demo" | Account | Privacy notice |
|---|---|---|
| ![Sign-in](images/before-after/after-login.png) | ![Account](images/before-after/after-account.png) | ![Privacy notice](images/before-after/after-privacy.png) |

## Bugs found and fixed along the way

In the original code:

- **The Statistics page was empty when opened directly** or refreshed, because it showed only data that another page had loaded. Found while preparing this comparison.
- **Exporting from `/entries/export`** (without the trailing slash) returned an error, because the path was read as an entry ID.
- **Sending `NaN` or `Infinity` as a number** crashed the error handler with a `500` instead of returning a `422`.
- **Dark-mode charts were unreadable** (see above).

In new code, caught by testing before release:

- The backend failed to start on an existing database that had an empty migrations table.
- After the backend container restarted, nginx kept its old address and every request failed until nginx itself was restarted.
- The first request after a database restart failed.
- Opening the app briefly showed the signed-in layout before the sign-in page.
- The Dashboard icon in the sidebar was squeezed to a dot next to its long label. Found while preparing this comparison.

The backend fixes have regression tests; the frontend and nginx fixes were checked in a real browser and against the running containers.

## Not done yet

- **HTTPS.** It belongs to deployment: the app is ready for it (secure cookies are one setting), but a server with a certificate is needed.
- **Sign-up and password reset.** Accounts are created from the command line, and TankIQ sends no email.
- **Running it in public** also needs what code cannot provide: a named person responsible for the data, a data-breach procedure, and an agreement with the hosting provider.

---

## How the numbers were measured

- **Files tracked:** `git ls-tree -r --name-only <tag> | wc -l`
- **Test functions:** lines starting with `def test_` in `tests/*.py` at each tag; test runs as reported by pytest, since parametrised tests run once per case.
- **API routes:** route decorators in `app/*.py`.
- **Screenshots:** the same 108 sample fill-ups ([sample_data/fuel_log_sample.csv](../sample_data/fuel_log_sample.csv)), in the same browser window size (1280 × 800). The "before" app was run from the `baseline` tag.
- **Performance:** a local run on a development machine. The figures show the order of magnitude, not a benchmark.
