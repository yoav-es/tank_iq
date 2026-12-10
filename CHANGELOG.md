# Changelog

All notable changes to TankIQ are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versions follow [semantic versioning](https://semver.org/): MAJOR for changes that break clients or data, MINOR for features, PATCH for fixes, docs, tests and tooling. From 3.2.0 on, a version is a release: changes collect under Unreleased until a commit "Release vX.Y.Z" names them and is tagged `vX.Y.Z`. From 2.0.0 to 3.1.15 every commit had its own version.
Versions before 1.1.0 were assigned retroactively from the git history.

## [Unreleased]

### Fixed
- The first backup of a start is taken before the backend migrates the database, so a failed migration can be undone from it (it used to run after).
- `backup` stops at once instead of being killed after Docker's timeout (`init: true`, SIGTERM).
- Photos sent for scanning stay in nginx's memory; they were written to a temporary file in the frontend container. nginx's error log no longer records rate-limit refusals, whose lines held the full client address (the access log shows them, masked).
- Through the tunnel, each visitor has their own rate limits: nginx takes the address Cloudflare reports, on an internal port (8081) only the tunnel reaches. Before, every visitor shared the tunnel's limits, so a few failed sign-ins by anyone locked everyone out for a minute.
- API replies tell browsers and proxies not to keep them (`Cache-Control: no-store`): they hold the user's own data, which a browser or a proxy in between could otherwise keep a copy of. Errors and the cross-site block get it too. [docs/architecture.md](docs/architecture.md#caching) explains why the data itself is not cached.
- The reader can no longer be run out of memory by a few small files that decode to huge images: JPEGs are decoded at reduced size, PNG and WebP are limited to 16 megapixels, at most 2 photos are read at once (others wait, then get "busy"), each Tesseract run is stopped after 10 s, and only the JPEG, PNG and WebP decoders open the bytes.

### Changed
- **One container less:** the daily jobs (putting back the demo data, deleting inactive accounts and expired sessions) run inside the backend as a background task, at start-up and every 24 hours ([app/daily.py](app/daily.py), turned on by `TANKIQ_DAILY_JOBS`), instead of in the `daily-jobs` container. A failed run is retried after an hour and never stops the API; a PostgreSQL advisory lock keeps several backend processes from running them twice. With the demo turned off, no demo account is created any more. [docs/architecture.md](docs/architecture.md) explains why each of the five remaining containers is separate. After pulling, `docker compose up -d --remove-orphans` removes the old container.
- The README is down to what the project is, how to try it, and where to read more (120 lines, from 466). Its details moved, word for word, into `docs/`: [running.md](docs/running.md), [architecture.md](docs/architecture.md), [api.md](docs/api.md) and [development.md](docs/development.md). The license file is `LICENSE`, so GitHub recognises it.
- **Demo:** a visitor who presses "Try the demo" after 30 minutes without one starts with the original data (it was put back once a day only, which still happens). The demo account cannot scan photos; its Scan buttons say so.
- The backend publishes no port (it had `127.0.0.1:8000`, for the API docs): a direct port let any program on the computer claim any client address and so dodge the sign-in limit. The README shows how to open it for the docs.
- The app is served on `127.0.0.1:80` only: other machines on the network cannot reach it (the phone uses the tunnel).
- Dependabot also updates the reader's Python packages and base image.
- Dependency updates run on their own: Dependabot's patch and minor updates merge once CI passes (a new workflow, and a rule on `develop` that every merge waits for the four CI jobs), new versions are proposed only once 3 days old, and security fixes arrive as soon as an advisory is published. Majors and failed updates stay open for a person.
- Dependabot skips TypeScript major versions: openapi-typescript, which generates the API types, needs TypeScript 5.

## [3.3.0] - 2026-12-09

### Added
- Scan a fill-up instead of typing it: on the Log page, **Scan photos** asks for a photo of the receipt (or of the pump's screen), then of the trip meter, and opens the usual form filled in. Numbers the reader is not sure of are left empty and highlighted, to type in; nothing is saved until you press Add. The photos are read by the receipt reader ([reader/](reader/README.md): Tesseract and OpenCV for receipts, a 7-segment reader checked by a small neural network for displays), a new container with no published port. Photos are shrunk in the browser first, which leaves their metadata (location, phone model) behind, and neither the photos nor the numbers read from them are stored or logged; the privacy notice has a new section, "Photos you scan". Only signed-in users can scan, up to 30 photos an hour each. Not offered for electric cars yet.
- Unit tests for the CSV format ([ui/src/utils/csv.ts](ui/src/utils/csv.ts)): which header rows are accepted, quoted notes with commas and quotes, Windows line endings, rows that are dropped, the formula guard, and that an exported file imports back unchanged.

### Changed
- The Log page is split into parts with one job each, as an outside review suggested (`LogView.vue` was 958 lines; now 383). The list of fill-ups (table and phone cards) is `EntryList.vue`, the edit dialog `EntryDialog.vue` and the page buttons `PageNav.vue`; adding, saving and deleting with Undo are in the composable `useEntryActions.ts`, and CSV import and export in `useCsv.ts`. Nothing changes on screen. On the way, the export no longer builds columns it never writes, and the header check on import is one function (`isKnownHeader`) instead of two slightly different ones.

## [3.2.0] - 2026-12-09

### Added
- The frontend's API types are generated from the backend's OpenAPI description (`scripts/export_openapi.py` writes `ui/openapi.json`; `npm run generate:api` writes `ui/src/types/api.ts` with openapi-typescript), instead of being written by hand as a copy of the Python models. A backend test and a CI step fail when either file is out of date, so a model changed on one side and not the other no longer reaches users: the type check points at every place to follow. Found by an outside review.
- Unit tests for the frontend's unit conversions ([ui/src/utils/units.ts](ui/src/utils/units.ts): km and miles, litres and gallons, prices, km/L, L/100 km, mpg, kWh), run with Vitest by `npm run test:unit` and in CI. They check the results against values worked out by hand, that every conversion comes back to where it started, and that no data shows as 0, not as infinity. Before, the conversions were only checked through the browser tests. Found by an outside review.

### Changed
- Amounts and prices are exact decimals (PostgreSQL `NUMERIC`, Python `Decimal`) instead of floats, and totals are rounded to the cent half up, like a till: 30.5 L at 7.97 is 243.09, as the pump prints, not 243.08. Distances, the odometer and efficiency stay floats. The API still sends ordinary JSON numbers. Migration 0011 changes the column type without changing any stored value. New amounts and prices are kept to a millionth of a unit. Found by an outside review.

## [3.1.15] - 2026-12-09

### Security
- A car holds up to 10,000 entries, and a car of the shared demo account up to 500. Anyone can open the demo and, before, could import thousands of rows into it again and again, growing the database without limit until the daily reset. Adding past the limit is refused with a clear message; an import fills the car up to it and lists the rest as skipped. Found by an outside review.

## [3.1.14] - 2026-12-09

### Fixed
- A new account's first requests, sent at the same moment, could each find no car and each create the default "My car". The request that creates it now locks the user's row first (`SELECT … FOR UPDATE`) and checks again, so the others wait and find that car. A test sends six first requests at once on PostgreSQL; without the lock it fails. Found by an outside review.

## [3.1.13] - 2026-12-09

### Documentation
- README: badges for the CI status, version, license and the technologies, instead of the plain "Stack" line. Test counts brought up to date (about 240 backend tests, 61 browser test runs); the code-structure diagram and the layer table now include cars (`vehicleStore`, `useUnits`, the car routes and service), `energy.py` and `rate_limit.py`; the CI paragraph names the dependency audits; the paragraph on upgrading from the old SQLite file is gone.
- The design notes are titled "design notes", not "frontend design", since they also record phase 4 and the ideas for later. Statements from before more than one car and electric cars (litre columns, one car per account, the `/vehicle` routes, a km-only odometer) are marked as superseded. `before-after.md` lists the `phase-4` tag.
- The sample CSV uses the current header (`amount`, `price_per_unit`). Comments updated: `tables.py` (PostgreSQL in Docker, SQLite for development), `pyproject.toml` (points to the `.in` files; the `dev` extra includes ruff and pip-audit), `useChart.ts`, `account_api.py`. Leftover commented-out health checks and template remarks removed from the Dockerfiles and `docker-compose.yml`.
- Found by a review of the documentation.

## [3.1.12] - 2026-12-09

### Fixed
- The two CSV exports had their columns in different orders: `GET /entries/export/` wrote `id,date,amount,price_per_unit,distance,…`, so its files could not be imported on the Log page, which checks the header. It now writes the Log page's columns, `date,distance,amount,price_per_unit,odometer,notes` (without `id`). The Log page's hint on the import format names the odometer column. Found by a review of the documentation.

## [3.1.11] - 2026-12-09

### Changed
- The overall statistics (in `GET /entries/` and `GET /stats/`) are added up from the database's sums per year, instead of loading every fill-up into Python a second time.
- Statistics are logged at DEBUG instead of INFO on every request, and a car with no fill-ups yet is no longer a warning.

### Removed
- The warning that an average price above 20 per unit "looks unrealistic": it assumed a currency, and in yen or forints every car would trigger it. Found by an outside review.

## [3.1.10] - 2026-12-09

### Fixed
- `GET /health` answered "ok" without touching the database, so Docker kept a backend that had lost its database marked healthy. It now runs `SELECT 1` and answers 503 when the database does not respond (the reason is logged, not shown). Found by an outside review.

## [3.1.9] - 2026-12-09

### Changed
- Python dependencies are pinned: the versions allowed are listed in `requirements.in` and `requirements-dev.in`, and `requirements.txt` / `requirements-dev.txt` are generated from them with every package, including indirect ones, at an exact version (with markers for Linux- or Windows-only packages). Builds no longer pick up whatever was newest that day. Found by an outside review.

### Security
- CI audits the pinned Python packages for known vulnerabilities (`pip-audit`), next to the existing `npm audit` and image scan.

## [3.1.8] - 2026-12-09

### Security
- The backend container runs as an unprivileged user (`tankiq`, uid 10001) instead of root, like the frontend's Nginx already did. Found by an outside review.

## [3.1.7] - 2026-12-09

### Fixed
- CSV export (the Log page's Export CSV and `GET /entries/export/`) left out the odometer readings, so an export and import lost them. Both now have an `odometer` column before the notes, and the import reads it. Files without the column still import.
- CSV export: a note starting with `=`, `+`, `-` or `@` was written as is, so a spreadsheet would run it as a formula. It now gets a leading `'` and shows as text; the import removes it again.

## [3.1.6] - 2026-12-09

### Fixed
- Odometer: a distance worked out from two readings counted the fill-ups logged in between without a reading twice. With 10,000 and 11,000 km and a 500 km fill-up in between, the second reading got 1,000 km instead of 500, and the total distance and efficiency came out too high. The fill-ups in between are now subtracted, and if they already add up to more than the readings show, the distance is asked for. Found by an outside review.

## [3.1.5] - 2026-12-08

### Changed
- The README's demo GIF is recorded again: the tour now also switches to the demo's electric car in the Car menu, before dark mode (`ui/scripts/record-demo.mjs`).

### Fixed
- Dashboard: in the big efficiency card, a long unit broke in the middle ("kWh/100" and "km" on two lines). It now stays whole and moves below the number when the card is narrow.

## [3.1.4] - 2026-12-08

### Documentation
- Design notes: comparing cars (E3) is recorded as decided against, with the reason. A new section, "10. Future development options", lists ideas that fit TankIQ but are not planned: a year-end "year in review" report, cost per km per car, offline mode (parked), hosting and accounts (frozen), and social features (not planned).

## [3.1.3] - 2026-12-08

### Changed
- The efficiency charts are called "Efficiency" for every car (Statistics: "Efficiency by month, 2026"; Dashboard: "Efficiency, last 12 months"). A fuel car's said "Fuel efficiency" while an electric car's said "Efficiency"; the kind of car is already clear from the Car menu and the units.

## [3.1.2] - 2026-12-08

### Fixed
- An electric car's pages still said "Spent on fuel", "Fuel efficiency" and "fuel consumption". They now say "Spent on charging", "Efficiency" and "energy use" (the words come from the car's energy type, next to "fill-up" and "charge"). The privacy notice no longer speaks only of fuel.
- The demo's browser test now checks the electric car's pages never say "fuel".

## [3.1.1] - 2026-12-08

### Fixed
- An open or installed app kept running the old version after an update: the service worker was built without `skipWaiting`, so a new version waited until every TankIQ tab was closed, and a reload did not help. After 3.0.0 renamed the entry fields, that old app showed an electric car with no kWh or price values, empty fields in the edit dialog and charts at 0. A new version now takes over as soon as the browser finds it, and the page reloads onto it: at once right after opening, otherwise at the next move to another page, so nothing being typed is lost. An open page checks for a new version every hour. Tested by installing one build in a browser, deploying the next and opening the page once.
- `registerSW.js` is gone (the app registers the service worker itself), so nginx's no-cache rule and the PWA browser test no longer name it.

## [3.1.0] - 2026-12-08

### Added
- The demo has a second car, an electric one, so visitors see both kinds: a year of generated charges (18–45 kWh, about 6–7 km per kWh, a little less in summer), most at home at about 0.64 per kWh and about one in five at a fast charger (1.90–2.60, noted "Fast charger"). The petrol car stays first, so the demo opens as before; the Car menu now appears in it.
- Tests for the charges and the demo's two cars, and a browser test that opens the electric car in the demo.

### Fixed
- The daily demo reset would have failed if a visitor had emptied the first car, made it electric and logged a charge: a car's kind cannot change while it has entries. The reset now empties the first car before putting it back.

### Notes
- The README's demo GIF was recorded before the Car menu; it is still accurate for the petrol car, but can be re-recorded with `node scripts/record-demo.mjs` in `ui/`.

## [3.0.1] - 2026-12-08

### Fixed
- CI's smoke test through nginx still sent an entry with the old `liters` and `price_per_liter` fields, which 3.0.0 refuses (`422`), so the Docker job failed for 3.0.0. It now sends `amount` and `price_per_unit`.

## [3.0.0] - 2026-12-08

Phase 4, step E2: electric cars.

### Breaking changes
- Entries use generic names: `liters` is now `amount`, `price_per_liter` is `price_per_unit`, and the computed `km_per_liter` is `km_per_unit`. The amount is in the car's base unit: litres for a fuel car, kWh for an electric one.
- Statistics: `total_liters` is `total_amount`, `average_km_per_liter` is `average_km_per_unit`, `average_cost_per_liter` is `average_cost_per_unit`.
- Car settings: `volume_unit` is `amount_unit`.
- The deprecated `GET` and `PUT /vehicle` routes are removed; use `/vehicles` and `/vehicles/{id}`.
- CSV export's header is `date,distance,amount,price_per_unit,notes`. Import reads both this and the old header.

### Added
- A car runs on `fuel` or `electric` (`energy`, "Runs on" on the Account page). An electric car takes kWh and shows kWh/100 km, km/kWh or mi/kWh; one sent without units gets kWh and kWh/100 km.
- Each kind of energy is one object (`app/energy.py`, and `ENERGY_TYPES` in `ui/src/utils/units.ts`): its base unit, limits, words and the units that suit it.
- Limits per kind: up to 200 L per fill-up, 250 kWh per charge. Bulk import skips rows over the car's limit and says why.
- The pages say "charge" instead of "fill-up" for an electric car: forms, buttons, messages, counts and chart labels.
- A car's energy cannot change once it has entries (`422`).
- Migration 0010 renames the columns (no value changes) and adds `vehicles.energy`, `fuel` for every existing car. Downgrading refuses while there are electric cars.
- Tests (`tests/test_energy.py`) and a browser test for an electric car. The design notes explain the choices, and how such a change would be rolled out to real outside clients (expand, migrate, contract; or `/v1` and `/v2`).

## [2.14.1] - 2026-12-08

### Fixed
- The CI workflow file did not parse, so no CI job ran for 2.13.1 and 2.14.0. In 2.13.1's new nginx rate-limit step, the `\n` in curl's output format had been written as a real line break. Checked locally this time: the YAML parses, and the step runs and finds the 429s.

## [2.14.0] - 2026-12-08

Phase 4, step E1 (app): more than one car.

### Added
- A Car menu (`CarPicker.vue`) under the logo, and in the phone's top bar, that chooses the car every page shows. It appears only once there is a second car.
- Account page: "Add a car" (copies the shown car's units, named "Car 2", 3...; switches to it and selects the name to type over) and "Delete this car" in the Danger zone, with the password.
- The chosen car is remembered in the browser (its id only) and used after a reload if it is still one of the user's cars.
- Browser tests (`e2e/cars.spec.ts`): no picker with one car, a new car's own log, units per car and a reload, deleting a car.

### Changed
- The vehicle store holds all cars and the shown one. Every entry request sends `?vehicle_id=`. Switching cars reloads the fill-ups and statistics, and the Dashboard chart redraws.
- Undo after a delete puts the fill-up back on its own car, even if another car is shown by then.
- "Delete all entries" names the car whose fill-ups it deletes. The privacy notice and the data download text mention cars.
- README feature list, and a "Phase 4" section in `docs/design.md` with E1's decisions.

## [2.13.1] - 2026-12-08

### Fixed
- Browser tests that failed now and then in CI: the pages' own API requests ran into nginx's per-IP limit (10 a second, bursts of 20), which stayed on while the backend's limits were off. The tests now load pages faster than a person does. 2.12.4's `paced()` helper covered only the tests' own API calls.

### Changed
- `TANKIQ_RATE_LIMIT=off` now turns off nginx's per-IP limit too. `nginx.conf` is a template: the nginx image fills in `TANKIQ_` variables at start (only those). A `map` gives requests an empty limit key when the limit is off, and nginx does not count those. The default stays on.
- CI: a new step proves nginx's limit is on by default (40 requests at once must get some 429s), before the browser tests turn it off.

## [2.13.0] - 2026-12-08

Phase 4, step E1 (backend): more than one car per account.

### Added
- `/vehicles`: list, add (up to 10 per account), read, change and delete cars. Deleting a car asks for the password, deletes its fill-ups, and is refused for the last car.
- Every fill-up belongs to one car. The `/entries` and `/stats` routes work on the car named by `?vehicle_id=`, or the first car without it. Entries in responses carry `vehicle_id`.
- Migration 0009 in three steps: add `fuel_entries.vehicle_id`, give every account that has entries the default car if it had none and link its entries to its first car, then make the column required.
- The database refuses an entry linked to another user's car: `(vehicle_id, user_id)` is a foreign key to `(vehicles.id, vehicles.user_id)`. Deleting a car deletes its entries.
- Tests (`tests/test_cars.py`): cars per account, fill-ups and statistics per car, odometer checks per car, deleting cars, another user's car (404 on every route, refused by the database), export, demo reset and the migration.

### Changed
- Odometer readings are checked per car, and their messages use that car's distance unit.
- The account export lists `vehicles` (all cars) instead of `vehicle`, and every entry names its car.
- The daily demo reset also removes cars visitors added.
- `GET` and `PUT /vehicle` still work, on the first car, and are marked deprecated.

## [2.12.4] - 2026-12-07

### Fixed
- A browser test that failed now and then in CI: the units tests send several API calls in a row, and nginx's burst limit (10 requests a second, bursts of 20, on in the tests too) sometimes answered 429. A new `paced()` helper in `ui/e2e/helpers.ts` waits a second and sends the request again when that happens (up to three times); the units tests and the shared API sign-in use it.

## [2.12.3] - 2026-12-07

### Changed
- End of phase 3 (tag `phase-3`): `docs/design.md` marks it finished, and `docs/before-after.md` points "After" at the `phase-2` tag, where its figures were measured, with a line on what phase 3 added.

### Added
- A "Parked: offline mode (C2)" note in `docs/design.md`: what offline mode would do, and why it waits for a fixed address (hosting or a named tunnel).

## [2.12.2] - 2026-12-07

### Added
- `docs/images/demo.gif` at the top of the README: a 19-second tour (Try the demo, the Dashboard, adding a fill-up, the Dashboard again, dark mode).
- `ui/scripts/record-demo.mjs` records it again from the running app: Playwright records a video, `ffmpeg` in a throwaway Alpine container turns it into a GIF, and the fill-up added on the way is deleted so the demo data is unchanged.

## [2.12.1] - 2026-12-07

### Removed
- `formatDate` and `formatPercentage` in `ui/src/utils/format.ts`: nothing used them.

## [2.12.0] - 2026-12-07

### Added
- One-command start from a fresh clone: `start.sh` (macOS, Linux, Git Bash) and `start.ps1` (Windows PowerShell). They check that Docker is installed and running, create `.env` with a random database password the first time (keeping it on later runs), build and start everything, and open the app; `--no-browser` / `-NoBrowser` skips the last step. Tested from a fresh clone, from no `.env`, and run twice.
- README: a short pitch with screenshots, a "Try it" section with the start scripts, and "What this project shows", linking to the code behind each point.

### Documentation
- Quick start: the fixed project name means a second copy on one machine shares the database volume; `COMPOSE_PROJECT_NAME` gives it its own.

## [2.11.0] - 2026-12-07

### Added
- Units and currency (step D2): a "Your car" card on the Account page with a name and the units every page shows and every form takes: kilometres or miles; liters, US or UK gallons; km/L, L/100 km or mpg (US or UK); and the currency. Fill-ups are still stored in km, liters and price per liter: switching units never changes them.
- `GET /vehicle` and `PUT /vehicle`; database migration 0008 adds the `vehicles` table (one per account for now, created with the previous units: km, liters, km/L, ILS). The account export includes it; deleting the account deletes it; the daily demo reset puts the demo's units back.
- `ui/src/utils/units.ts`: every conversion between stored and shown values, and the unit names. Comparisons stay on the stored km/L, so in L/100 km the lower number counts as better.
- Tests: the vehicle API (defaults, validation, per-user, entries unchanged, export, demo reset), odometer messages in miles, and browser tests with hand-worked values in US, UK and L/100 km units.

### Changed
- Dashboard: the latest period is "better than" or "worse than" your average (was "below").
- Log: the sort option "Lowest efficiency" is now "Worst efficiency" (clear in L/100 km too).
- Currency symbols are the short local ones ("$", not "US$").
- Privacy notice: the car's name and the chosen units and currency are listed among the stored data.

### Removed
- `formatDistance` and `formatEfficiency` in `ui/src/utils/format.ts`, replaced by the units module.

## [2.10.3] - 2026-12-07

### Documentation
- Design notes (C1): the share script, how it finds the address and draws the QR code, and why sharing lasts only while this computer is on.
- README code-structure diagram: `useToast` and `useCountUp` instead of `useFeedback`, which was removed in 2.8.0.

## [2.10.2] - 2026-12-07

### Added
- `scripts/share.ps1` also shows the address as a QR code in the console, to open it on a phone with the camera. `qrencode` runs in a throwaway Alpine container, so nothing is installed; the code is drawn in black and white, so it scans on dark and light terminals. If it cannot be made, sharing goes on without it.

## [2.10.1] - 2026-12-07

### Added
- `scripts/share.ps1`: shares the running app at a temporary HTTPS address in one step (starts the tunnel, allows sign-in from its address, prints and copies it) and undoes both when Enter is pressed. README updated; the manual steps stay as an alternative.

## [2.10.0] - 2026-12-07

### Added
- Installable app (step C1): a web app manifest and a service worker (`vite-plugin-pwa`). Browsers offer to install TankIQ with its own icon and window; the app's files are kept on the device so it opens at once. API calls are never cached.
- App icons drawn from the logo (`ui/scripts/make-icons.mjs`): 192 and 512 px, maskable for Android, and an iPhone home-screen icon; theme colour and description in the page head.
- Optional `tunnel` service (`docker compose --profile tunnel up tunnel`): a temporary HTTPS address for trying the app on a phone. `TANKIQ_TRUSTED_ORIGINS` is passed to the backend from `.env`, so sign-in works from that address.
- Browser tests: the manifest and its icons, the service worker taking over while the API still goes to the server, cache and security headers, and Chromium's own installability check.

### Changed
- nginx: `no-cache` for `index.html`, the service worker and the manifest (served as `application/manifest+json`); a year of caching for the hashed files in `/assets/`. The security headers stay on all of them.
- Privacy notice: the app's own files are kept in the browser; they contain nothing about the user.

### Security
- `glob` under `workbox-build` is pinned to a fixed version (npm `overrides`), so `npm audit` reports nothing.

## [2.9.0] - 2026-12-07

### Added
- Odometer entry (step D1): an optional odometer reading per fill-up. With a reading, the distance may be left empty: the server works it out from the latest earlier reading. The Log shows the reading under the date.
- Readings must go up with the date; a lower or repeated reading, a first reading without a distance, or a gap of more than 5,000 km (a fill-up is probably missing) is refused with an explanation (`422`).
- Database migration 0007: a nullable `odometer` column on `fuel_entries`; existing entries have none.

### Changed
- Privacy notice: fuel entries now list the odometer reading among the stored data.
- The distance limit message points to the odometer field instead of saying not to enter the reading.

### Notes
- A worked-out distance is stored once: editing or deleting another fill-up does not change it. CSV import and export keep their columns; bulk import needs a distance in every row and stores readings without checking them against other rows.

## [2.8.0] - 2026-12-07

### Added
- Sign-in page (design step B5): the TankIQ logo, name and a one-line description above the card, and the faded wheel behind it (also behind the privacy notice when signed out).
- Privacy notice: an "On this page" list linking to each section.
- One message area for the signed-in pages (`AppToast`, `useToast`): the Log's slide-in messages with Undo, now also used by Account.
- Browser test: the privacy contents list leads to its sections, and the menu stays.

### Changed
- Account, Login and Privacy follow the design: the shared page header, cards with 18 px corners, fields with their label above, the danger zone title in red.
- Every input and list is 44 px tall with 16 px text (`main.css`); labels above fields share one style (`.field`, `.field__label`).
- Errors and notices under forms share one style with an icon (`.message`), on Login and Account.
- Page titles no longer have an icon (Log and Account had one, the other pages did not); the menu shows the icons.
- Account messages ("Password changed", "All entries were deleted") slide in at the top like the Log's.

### Removed
- `useFeedback` and the `.feedback`, `.field__separator` and `.headline__icon` styles, replaced by the above.

## [2.7.0] - 2026-12-07

### Added
- Statistics summary card (design step B4): "2025 at a glance" with four figures (distance, efficiency, spent on fuel, fill-ups), the summary sentence and the insights together, and a note on what the period is compared with.
- Every Statistics chart has a description in words for screen readers; the efficiency chart shows your average as a dashed line, with a legend.
- Browser tests: the period list by name, choosing another year, the chart descriptions, and the summary agreeing with the insights.

### Changed
- The Statistics page, design step B4: Yearly/Monthly and the period are in the page header; periods are listed as "November 2025" instead of "2025-11"; charts in cards with their heading on the card (no second title inside the chart), cost and distance side by side on a laptop; chart labels "Jan" or "5 Nov"; a year's efficiency is a line, a month's fill-ups are bars.
- The Dashboard and Statistics draw their charts with one shared helper (`drawChart`, `chartOptions`); unused chart helpers were removed.
- Bars are at most 56 px wide, so a month with two fill-ups no longer shows two giant bars, and the average line is drawn over the bars.

### Fixed
- The Statistics summary said "your efficiency was higher than in an average year" while the insight under it said "close to average". Within 10% (the margin the insights use) the sentence now says "slightly higher" or "slightly lower".

## [2.6.0] - 2026-12-07

### Added
- Dashboard key number (design step B3): the latest month's average efficiency (or the latest year's) on a deep-teal tile, with a small trend line of the last 12 periods and a note in words: "0.7 km/L better than your average", or against the year before.
- Recent fill-ups: the three latest, with their efficiency tag, and View all leading to the Log.
- A greeting ("Good afternoon") with the number of fill-ups and since when, and an Add fill-up button.
- The chart's dashed "Your average" line and a legend; the chart is described in words for screen readers.
- Motion: cards rise in one after another, numbers count up, the trend line draws itself; all off with the system setting for less motion.
- Browser tests: the key tile in both views, the chart description, the recent fill-ups and View all.

### Changed
- The Dashboard chart shows the last 12 months instead of every month since the first fill-up (the full history is on Statistics); dates read "Nov 2025".
- Three stat tiles with a note each: distance driven (since when), spent on fuel (a month on average), average price (and the latest month's). The "Best month" and "Trips logged" tiles are gone.
- The efficiency tag and the page header are shared styles (`.tag`, `.page-header` in `main.css`), used by the Log and the Dashboard.
- The accessibility check waits for animations to finish before it measures contrast.

## [2.5.0] - 2026-12-07

### Added
- Delete with Undo: a fill-up is deleted at once, and the message "Fill-up of 14 Nov 2025 deleted" offers Undo for 8 seconds, which adds it back.
- On a phone, one card per fill-up (day and month, distance, total, liters, efficiency) instead of a table wider than the screen, and a large Add fill-up button that opens the form in a dialog.
- Efficiency tags: teal when a fill-up did better than your average, with the words "better than your average" for screen readers.
- Browser tests: add, edit in the dialog, delete and Undo; the efficiency tags; the phone cards and dialog; an accessibility scan of the dialog and of the Undo message in both themes.

### Changed
- The Log page, design step B2: the new fill-up form in a card, dated today with empty fields instead of zeros, labels "Price per liter (₪)" and "Notes (optional)", button "Add fill-up"; the list in a card with a search box and one Sort by list; numbers aligned right; dates as "14 Nov 2025"; pencil and bin icon buttons named "Edit fill-up of …" and "Delete fill-up of …".
- Editing opens a dialog with the same fields, instead of turning the row into inputs; Cancel or Esc leaves it unchanged.
- Messages after adding, saving, deleting, importing and exporting slide in at the top right (at the top on a phone) instead of above the form.
- Import CSV and Export CSV are buttons in the page header; the expected CSV columns are explained under the list. Export is disabled when there is nothing to export.
- Sorting offers newest or oldest first, best or lowest efficiency, highest cost and longest distance. Sorting by liters or by price per liter is no longer offered.

### Fixed
- After a CSV file with the wrong header was rejected, the same file (once corrected) could not be chosen again.

## [2.4.1] - 2026-12-07

### Fixed
- Browser test "when the session ends elsewhere": it waits for the Dashboard to finish loading before ending the session. Before, a Dashboard request still running could send the page to sign-in before the test clicked the menu, so the test failed on slower machines (CI) although the app behaved correctly.

## [2.4.0] - 2026-12-07

### Added
- Phone layout (design step B1): a menu bar at the bottom with the four pages, and a top bar with the logo, the theme button and Sign out, so the page content comes first instead of the whole sidebar.
- A faded teal wheel behind the content, in both themes; decorative only, hidden from screen readers.
- Browser tests: the phone layout (menu at the bottom, links work, theme button and Sign out at the top) and the hidden wheel.

### Changed
- The footer is removed. The version, author and Privacy link are at the bottom of the sidebar (on a phone, at the end of each page, and on the sign-in page below the form).
- The theme switch is a sun/moon icon button at the top right of each page, named "Switch to dark mode" or "Switch to light mode" for screen readers.
- The sidebar is wider (220 px) and follows the mockup: TankIQ with "IQ" in teal, quieter links with a teal bar on the current page, the signed-in user with an initial.
- A signed-in user who opens the privacy notice keeps the menu.
- The Dashboard scrolls like the other pages; at some window sizes its bottom tiles were cut off.

## [2.3.1] - 2026-12-07

### Added
- Automated accessibility check (design step A5): axe-core scans the sign-in page, Dashboard, Statistics, Log, Account and Privacy in the light and dark theme against WCAG 2.2 A and AA, as part of the browser tests in CI.

### Fixed
- The period list on Statistics has a label linked to it, so screen readers announce it as "Period".
- The CSV file field on Log has a name for screen readers.

## [2.3.0] - 2026-12-07

### Added
- Fonts: Inter for all text and Space Grotesk for the TankIQ name, bundled with the app (`@fontsource`), so no visitor's browser contacts a font service. The browser downloads only the parts of the font it needs.
- Icons from Lucide (`lucide-vue-next`, only the icons used are bundled) in the sidebar, page titles and theme button, instead of the same 📊 emoji on every page; a deep-teal logo square with a fuel pump.
- Browser tests: Dashboard numbers are formatted, and pages load nothing from other websites.

### Changed
- Typography, step A4 of the redesign in `docs/design.md`: larger, bolder page titles without the underline, numbers in tables and tiles with equal-width digits so columns line up, charts in the same font.
- Numbers are formatted for reading: "74,023 km" instead of "74023.0 km", "₪34,270" instead of "34270.00 ₪", "₪7.48/L", and in the Log "₪280.20" and "₪7.09". The shekel sign no longer shows as a box, and the Statistics summary no longer has a stray space before the amount.
- The Statistics page title says "Statistics", like the menu.

## [2.2.1] - 2026-12-07

### Changed
- Sign-in page: "Try the demo" is the main (solid) button, since most visitors come to try the app; "Sign in" is outlined.

## [2.2.0] - 2026-12-07

### Changed
- Button system, step A3 of the redesign in `docs/design.md`: primary (solid teal, the one main action on a screen), secondary (outlined), ghost (text only, for repeated actions), danger (solid red, only for the last step of a deletion) and a red-text modifier for buttons that lead to a deletion. Buttons are at least 44 px tall (40 px in table rows and the footer), press down when clicked and show a clear focus ring for keyboard users.
- Disabled buttons are grey with a dashed border instead of a faded colour, so "Sign in" with an empty form no longer looks like a pale active button.
- The Log's Edit and Delete on each row are quiet text buttons instead of solid green and red buttons; page buttons (Previous, Next) are secondary.
- On the Account page, the buttons that start a deletion are outlined with red text; the solid red button is kept for the confirmation.
- Monthly / Yearly on the Dashboard and Statistics is one segmented control, shared by both pages, that tells screen readers which view is on.
- The theme button in the footer has a sun or moon icon.
- Animations and transitions are switched off for people who ask their system for less motion.

### Added
- Browser test: the Monthly / Yearly switch reports which view is on (`aria-pressed`).

## [2.1.1] - 2026-12-07

### Fixed
- `npm run format` and `npm run format:check` (and so CI) cover the browser tests in `ui/e2e` too, not only `ui/src`; one test file had drifted from the code style.

## [2.1.0] - 2026-12-07

### Changed
- New colours, step A2 of the redesign in `docs/design.md`: one main colour (teal) instead of green and blue, on greys with a hint of green, in light and dark mode. The design tokens in `ui/src/main.css` now have names that say what they are for (`--color-bg`, `--color-surface`, `--color-raised`, `--color-line`, `--color-input-line`, `--color-muted`, `--color-accent`, `--color-on-accent`, `--color-accent-text`, `--color-tint`, chart colours and more), each with its contrast noted. Every text colour reaches 4.5:1 (WCAG AA) in both themes; the old white on green and blue buttons reached 2.5:1 and 3.7:1.
- Charts take their colours from the theme (efficiency, cost, distance and a neutral grey) and change with it when switching between light and dark.
- Field borders are dark enough to see (3:1); in dark mode, card borders and fields were nearly invisible.
- Button labels, error messages and the active menu item use the text colour made for their background, so they keep their contrast in dark mode.
- Tables no longer have stripes; rows highlight on hover.

### Fixed
- Two components used colour tokens that did not exist (`--color-on-primary`, `--color-input-bg`).

## [2.0.7] - 2026-12-07

### Added
- Design document (`docs/design.md`, linked from the README): a review of the old interface with measured contrast (white on the green and blue buttons failed at 2.5:1 and 3.7:1; dark-mode borders were invisible), the process and review rounds, the decisions (stay with Vue, colours based on Radix, teal over blue and amber, less white, purposeful motion, a background wheel), the colour tokens for both themes with their contrast, the button system, motion, accessibility and the implementation plan for phase 3.

## [2.0.6] - 2026-12-06

### Changed
- Backend code uses what Python 3.12 offers: type hints written as `str | None`, `list[int]` and `dict[str, float]` instead of `Optional`, `List` and `Dict`, `datetime.UTC`, and `Callable`/`Sequence` from `collections.abc` (143 changes in 22 files, no change in behaviour). Ruff's `UP` (pyupgrade) rules now keep it that way. The migration template writes new migrations in the same style.
- The version test reads `pyproject.toml` with the standard library's `tomllib` instead of a regular expression.

### Fixed
- A database test left a SQLite connection open (a `ResourceWarning` on newer Python versions).

## [2.0.5] - 2026-12-06

### Changed
- Python 3.12 for the backend image, CI and the minimum supported version (was 3.11, with 3.10 claimed but untested; 3.10 no longer gets security fixes). 3.12 gets security fixes until October 2028. Tested on 3.12 with all warnings shown: nothing in the code is deprecated there.

## [2.0.4] - 2026-12-06

### Added
- Browser tests with Playwright (`ui/e2e/`, `npm run test:e2e`): 20 tests drive the real app through sign-in and sign-out, the Account page (data download, email and password change, deleting entries and the account), the demo, the Log, Statistics, dark mode, the footer version and the privacy notice. Two guard today's fixed bugs (Statistics opened directly, sidebar icon size); putting either bug back makes them fail. CI runs them against the full Docker stack and keeps the report and traces when they fail.
- `TANKIQ_RATE_LIMIT` can be set when starting Docker Compose (the browser tests turn the limits off).

## [2.0.3] - 2026-12-06

### Fixed
- Accessibility on the Log page: the labels of the new-entry form are linked to their fields (screen readers announce them, and clicking a label focuses its field), and the fields for editing an entry in the table have names.

## [2.0.2] - 2026-12-06

### Added
- CI also runs every Monday and on demand, so a newly published vulnerability in a base image or dependency is found even when nothing is pushed. (GitHub pauses scheduled runs after 60 days without activity in the repository.)

## [2.0.1] - 2026-12-06

### Fixed
- Statistics texts are written for one driver ("In 2025 you drove 15,347 km…") instead of a company fleet, say what each period is compared with (an average year, or an average month of that year), name months in full ("November 2025") and group thousands in distances. The insight sentences no longer join two clauses into broken grammar.

## [2.0.0] - 2026-12-06

Accounts, PostgreSQL, privacy and backups (the work compared in [docs/before-after.md](docs/before-after.md); tagged `phase-2`). **Breaking:** every entry and statistics route now requires signing in, and data moved from the SQLite file to PostgreSQL in Docker (see the upgrade note in the README).

### Added
- One version number for the whole app, set with `scripts/bump_version.py`: the API reports it at `/health` and in its docs, the footer shows it, and a test checks that all copies agree.
- Privacy notice at `/privacy`, linked from the footer of every page: what is stored and why (with the legal basis), where, for how long, cookies, the shared demo, and how to use each right.
- Change email on the Account page (`POST /account/email`, password required): users can correct their data themselves.
- Inactive accounts: each account records when it was last used (updated at most daily), and accounts unused for 2 years (`TANKIQ_INACTIVE_ACCOUNT_DAYS`) are deleted with their entries by `python -m app.maintenance`, which also removes expired sessions. The demo account is never deleted.
- Daily database backups: the `backup` service writes `./backups/tankiq-<time>.dump` (readable by its owner only) and keeps 7 days. `scripts/restore-check.sh` restores the newest backup into a scratch database and compares it with the live one; CI runs a backup and the restore check on every push.
- README section "Privacy by design".
- Account page: download all your data as JSON (`GET /account/export`), change your password (`POST /account/password`; signs out your other browsers), delete all entries or your account (`DELETE /account`). Deleting asks for the password again; a wrong one returns `403`.
- "Try the demo" on the sign-in page: a shared demo account with about three years of generated sample data, behind `TANKIQ_DEMO_LOGIN` (off by default, on in Docker Compose). The demo account has a random password nobody knows and cannot change its password or be deleted.
- `python -m app.seed` creates the demo account and resets its data (`--dev-accounts` adds empty `dummy1` and `dummy2`). The `daily-jobs` Compose service runs it once a day, and a backend health check makes it wait until migrations are done. CI checks the demo sign-in.
- Sign-in page, and the UI only shows pages to a signed-in user. Signing in returns to the page that was asked for (only pages inside the app, so links cannot redirect elsewhere). When the session ends, the next request leads back to sign-in with a notice. The sidebar shows the user and a sign-out button; signing out also clears the user's data from the page.
- Frontend linting with ESLint (Vue rules and type-aware TypeScript rules) and formatting with Prettier; both run in CI. Fixed what they found: unused code, unchecked `any` casts and expressions used as statements.
- Each entry belongs to a user: all entry and statistics routes require sign-in and work only on the signed-in user's entries (another user's entry returns `404`). Entries are deleted with their account. Existing entries are given to the first account (or, when there is none, to an `unclaimed` owner that cannot sign in).
- Isolation tests proving users cannot read, change, delete, export or count each other's entries.
- Accounts and sign-in: `POST /auth/login` (username or email, password), `POST /auth/logout`, `GET /auth/me`. Server-side sessions in an HttpOnly, SameSite=Lax cookie; only a SHA-256 hash of the token is stored; sessions last 7 days and extend while in use. Passwords are hashed with Argon2id. Sign-in is limited to 5 attempts per minute.
- `python -m app.cli create-user` to create accounts (there is no public sign-up).
- Protection against cross-site requests (CSRF): changes must come from the app's own origin or a trusted one (`TANKIQ_TRUSTED_ORIGINS`).
- Settings `TANKIQ_SESSION_DAYS`, `TANKIQ_COOKIE_SECURE` and `TANKIQ_TRUSTED_ORIGINS`.
- Git tags `baseline` (the project before this round of work) and `phase-1`, for before/after comparisons.
- `GET /health` endpoint for container health checks.
- Settings read from `TANKIQ_*` environment variables in one validated object (`app/config.py`): `TANKIQ_DATABASE_URL` chooses the database, `TANKIQ_ALLOWED_ORIGINS` restricts CORS in production, `TANKIQ_AUTO_MIGRATE` controls migrations on startup.
- Database migrations with Alembic (`migrations/`), applied on startup. A database created before migrations existed is adopted as is, with its data; the first new migration indexes entries by date.
- Isolated test database: every test builds its own app on an empty database (`tests/conftest.py`).
- Tests that the migrations produce the same schema as the table definitions, and that a pre-migration database keeps its rows.
- Regression test for exporting via `/entries/export` without a trailing slash.
- Nginx reverse proxy: the UI calls the API through `/api` on the same origin; the Vite dev server mirrors this.
- Page controls in the Log table (10 entries per page).
- This changelog, and architecture diagrams in the README.
- `requirements-dev.txt` and a `dev` extra in `pyproject.toml` for test dependencies.
- GitHub Actions CI: Ruff lint and format checks, pytest, frontend type-check and build, `npm audit`, a Docker smoke test through nginx, and Trivy image scans.
- Dependabot weekly updates for Python, npm, Docker base images and GitHub Actions.
- Frontend type-checking with `vue-tsc`; `npm run build` now fails on type errors.
- Security headers from nginx: Content-Security-Policy, X-Content-Type-Options, X-Frame-Options, Referrer-Policy and Permissions-Policy; the nginx version is no longer shown.
- `POST /entries/bulk`: imports up to 1000 rows in one transaction; invalid rows are skipped and reported with the reason.
- Rate limiting: nginx allows 10 requests/second per IP (bursts of 20); SlowAPI adds per-route limits (reads 60/min, writes 30/min, bulk import 5/min, export 10/min, delete-all 3/hour). Over the limit returns `429` with `Retry-After`.
- Input limits: litres up to 200, price per litre up to 1000, distance up to 5000 km, notes up to 500 characters, no dates in the future; the Log form enforces the same limits.

### Changed
- Logs keep less personal data: nginx logs mask the last part of IP addresses, the backend no longer writes its own request log (nginx already does), and rate-limit warnings no longer include IP addresses.
- Container logs are capped at 3 files of 10 MB per service. Docker's default on Linux keeps them forever, slowly filling the disk.
- The `demo-reset` Compose service is now `daily-jobs`: it resets the demo data and runs the daily clean-up.
- `DELETE /entries/` (delete all entries) needs the password in the request body, and the button moved from the Log page to the Account page.
- Frontend dependencies: Vite 8 (production builds about 4 times faster), vue-router 5, Pinia 4, Chart.js 4.6. The build no longer needs esbuild.
- The CI smoke test creates an account with the CLI, checks that entries are closed without signing in, then signs in, writes and reads an entry.
- CORS is off unless `TANKIQ_ALLOWED_ORIGINS` is set. Before, every origin was allowed with credentials, which Starlette answers by trusting whichever site is asking; with sign-in cookies that would have let other websites read users' data.
- nginx forwards the full `Host` header including the port, so the backend's same-origin check works when the app is served on a port other than 80.
- Docker Compose runs the database on PostgreSQL 18, in its own container with a named volume (`pgdata`) and no published port. The password comes from `.env` (template: `.env.example`); Compose refuses to start without it. SQLite remains the default for local development without Docker.
  **Upgrading:** entries in the old `data/fuel_log.db` are not moved automatically; export them as CSV from the previous version and import them in this one.
- Tests run on SQLite by default, or on the database in `TANKIQ_TEST_DATABASE_URL`; CI runs them on both, and its smoke test now writes and reads an entry through the full stack.
- Dependabot also watches the PostgreSQL image (patch and minor updates only; major upgrades need a dump and restore).
- Backend restructured into layers: SQLAlchemy tables (`tables.py`), a repository for all queries (`repositories.py`), a service layer for the use cases (`services.py`), dependency injection wiring them per request (`dependencies.py`) and an application factory (`create_app` in `server.py`). Raw `sqlite3` code is gone, so the database can be swapped by changing `TANKIQ_DATABASE_URL`.
- Each request runs in one database transaction, committed before the response is sent and rolled back on error.
- The export endpoint validates `start_date`/`end_date` as dates (invalid dates return `422`).
- CSV export returns `204 No Content` when there is nothing to export.
- Litres must now be greater than zero (previously zero was accepted).
- Frontend image serves through `nginx-unprivileged` 1.31 on port 8080 (mapped to 80 on the host); 1.30 lagged behind 4 critical nginx fixes.
- Backend image installs OS security updates and drops pip after installing dependencies; its Trivy scan is now clean.
- Backend port 8000 is bound to `127.0.0.1` only; the UI no longer calls it directly.
- Frontend build stage uses Node 24 LTS (Node 20 reached end of life).
- Backend image runs with `DEBUG=false`.
- Python code formatted with Ruff (replaces the unused Black, isort and Flake8 settings).
- Vite updated to 7.3 to fix 7 high-severity advisories in dev-server tooling.
- README rewritten and renamed to `README.md`.
- Sample data moved to `sample_data/fuel_log_sample.csv`.
- `pyproject.toml` lists only the real runtime dependencies (removed unused `matplotlib` and `seaborn`).
- Frontend bundle shrank from over 500 KB to 340 KB after removing Naive UI, which was loaded in full for one icon.

### Fixed
- The first request after a database restart failed with a 500 error: the backend reused a connection the database had closed. Connections are now checked before use and replaced if dead.
- After the backend container was restarted, the app showed "server not available" until nginx was restarted too: nginx kept the backend's old network address. It now looks the address up again (Docker DNS, every 10 seconds).
- Opening the app while signed out briefly showed the signed-in layout (sidebar, empty page) before the sign-in page. The app now appears once the session check is done; meanwhile it shows "Loading TankIQ…", and the check gives up after 5 seconds, so a server that hangs leads to the sign-in page instead of a blank screen.
- The current page's link in the sidebar lost its highlight while the mouse was over it.
- Backend Docker build failed because it copied the removed `main.py`.
- Frontend Docker build failed: the pinned Node image tag did not exist, and `npm ci --omit=dev` skipped Vite, which the build needs.
- Frontend container could not start as a non-root user with the standard Nginx image.
- `/entries/export` (no trailing slash) was matched as an entry ID and returned 422.
- Efficiency insights were reversed: a higher km/L was reported as higher fuel consumption.
- The Log table only ever showed the first 5 entries, with no way to reach the rest.
- The dark mode button ignored the saved preference after a reload, so the first click did nothing visible.
- Dates in compact ISO form such as `20241101` were accepted and stored, which broke monthly statistics and sorting.
- A `NaN` or `Infinity` value crashed the API with a 500 error instead of returning a 422 validation error.
- CSV import sent one request per row plus a full reload after each (about 216 requests for the 108-row sample); it now sends one request.
- Validation errors showed as "[object Object]" or a generic message in the UI; the server's reason is now shown.
- Chart text and grid colours were ignored, because Chart.js cannot read CSS variables; charts now also re-colour when switching dark mode.

### Removed
- `main.py` (the app is started with `uvicorn app.server:app`).
- `makefile`: it only wrapped `docker compose` commands, which are just as short to type.
- Database files, compiled Python files and `ui/node_modules` (906 files) from version control; all are now ignored.
- Unused code: custom date-range statistics, a CSV export call the UI never used, no-op `AbortController`s, and a duplicate Chart.js registration.
- Unused packages: `naive-ui` and `@types/chart.js` (outdated Chart.js 2 types).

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
