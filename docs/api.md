# API

The REST API the app uses. The running backend also describes itself at `/docs` (see [Running TankIQ](running.md)). Back to the [README](../README.md).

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
| `POST` | `/scan/{kind}` | Read a photo of a `receipt`, a `pump` screen or a `trip` meter, sent as the body (`image/jpeg`, `png` or `webp`, up to 4 MB). Signed-in users only. Answers each number with `sure` (see [Scanning](architecture.md#scanning)) |

`distance` may be left out when `odometer` is given: the server then works it out from the latest earlier reading. Readings are per car and must go up with the date; a reading that does not, a first reading without a distance, or a gap of more than 5,000 km returns `422` with an explanation. A worked-out distance is stored like a typed one: editing or deleting another fill-up later does not change it. Bulk import stores readings as given and needs a distance in every row.

Example entry:

```json
{ "date": "2025-11-28", "amount": 42.5, "price_per_unit": 7.2, "distance": 610, "notes": "Highway trip" }
```

Rate limits (both off with `TANKIQ_RATE_LIMIT=off`): nginx allows 10 requests/second per IP; the backend adds per-route limits (reads 60/min, writes 30/min, bulk import 5/min, export 10/min, delete-all 3/hour, sign-in 5/min, scanning 10/min and 30 per user per hour). Over the limit, the API returns `429` with a `Retry-After` header.

Input limits: `amount` 0–200 L on a fuel car and 0–250 kWh on an electric one, `price_per_unit` 0–1000, distance 0–5000 km (since the previous fill-up), odometer 0–2,000,000 km (optional), notes up to 500 characters, date in `YYYY-MM-DD` format and not in the future. Invalid input returns `422` with a message per field.

**Units.** An entry's `amount` is in its car's base unit: litres for a fuel car, kWh for an electric one; `price_per_unit` is per that unit and `km_per_unit` is km/L or km/kWh. The API always speaks kilometres and the base unit (and CSV files use them too), whatever units the user has chosen: each car (`/vehicles`) only says how the app shows and takes numbers, and the frontend converts ([ui/src/utils/units.ts](../ui/src/utils/units.ts)). Vehicle settings: `name` (1–60 characters), `energy` `fuel` or `electric` (default `fuel`), `distance_unit` `km` or `mi`, `amount_unit` `L`, `gal_us` or `gal_uk` (fuel) or `kWh` (electric), `efficiency_unit` `km_per_l`, `l_per_100km`, `mpg_us` or `mpg_uk` (fuel) or `kwh_per_100km`, `km_per_kwh` or `mi_per_kwh` (electric), and `currency` as an ISO 4217 code (`ILS`, `USD`...). An electric car sent without units gets kWh and kWh/100 km; units that do not suit the car's energy return `422`. The currency is a label: amounts are never converted.

Efficiency is calculated as `distance / amount` (km/L or km/kWh), where `distance` is the distance driven since the previous fill-up.
