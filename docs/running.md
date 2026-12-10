# Running TankIQ

Running the app with Docker: by hand, accounts and the demo, on a phone, and backups. The quickest way is the start script in the [README](../README.md#try-it).

## Starting it by hand

Requires Docker with Compose. The start scripts do everything below in one step (see [Try it](../README.md#try-it)); by hand:

```bash
cp .env.example .env             # then set POSTGRES_PASSWORD, e.g. to the output of: openssl rand -hex 32
docker compose up -d --build --remove-orphans
```

`--remove-orphans` removes containers of services the project no longer has, such as the old `daily-jobs` (its jobs now run inside the backend).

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

Or press **Try the demo** on the sign-in page: the backend creates a shared demo account when it starts with two cars, a petrol one with about three years of fill-ups and an electric one with a year of charges (mostly at home, now and then at a fast charger), and visitors can change anything: the next visitor after 30 quiet minutes starts with the original data again (and the backend puts it back once a day in any case). Scanning is turned off for the demo, since anyone can open it. The demo account cannot change its password or be deleted, and nobody knows its (random) password. For a private installation, set `TANKIQ_DEMO_LOGIN=off` in `.env`.

## Install it on a phone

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

To fill your own account with data, open the Log page and import [sample_data/fuel_log_sample.csv](../sample_data/fuel_log_sample.csv) (108 sample fill-ups). Your entries are stored in PostgreSQL, in the `pgdata` volume.

## Backups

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
