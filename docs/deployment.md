# Deployment: desktop app or hosted server

Uptime is one codebase that runs in two modes. The mode is chosen by **how you deploy it**, not by a
setting the user flips on first run: the desktop installer ships the Windows shell and runs in
`desktop` mode, and the Docker image runs in `server` mode (`UPTIME_MODE=server`).

| | Desktop (`UPTIME_MODE=desktop`, the default) | Server (`UPTIME_MODE=server`) |
| --- | --- | --- |
| Who it is for | One person, one Windows PC | One person (or team sharing one login), reachable over the network |
| Sign-in | None: the app window proves itself with a per-launch token | Username (or email) and password, set up on first run; signed session cookie, CSRF check |
| Vault, no master password | Sealed to the Windows account (DPAPI) | Sealed with `UPTIME_SECRET_KEY` |
| Windows Hello unlock, start with Windows, tray notification, auto-lock on window close | Yes | No (not registered, hidden in the UI) |
| Backups | Written to and read from a folder | Downloaded to / uploaded from the browser |
| Database | SQLite | SQLite or PostgreSQL, chosen on first run |
| Data lives in | `Documents/Uptime` | `UPTIME_DATA_DIR` (`/data` in the image) |
| Packaged as | PyInstaller + Inno Setup / NSIS (`.scripts/build_desktop.py`) | `Dockerfile` |

The frontend is the same build in both. On start it asks the backend `GET /api/v1/capabilities`
(public) and shows or hides what does not apply.

## Server

The image runs FastAPI, which serves the API and the built Angular app on port `47291`. It must run
as **one process** (the scheduler and the unlocked vault key live in memory).

### 1. Configure

```bash
cp .env.example .env
```

| Variable | Required | Purpose |
| --- | --- | --- |
| `UPTIME_SECRET_KEY` | recommended | 32+ characters. Wraps the vault key and signs sessions. If unset, one is generated into `<data>/Data/server.secret`. **Keep it stable**: changing it makes stored credentials unreadable. |
| `UPTIME_ALLOWED_HOSTS` | yes in production | Comma-separated hostnames the app answers to. |
| `UPTIME_COOKIE_SECURE` | default `true` | Set `false` only for plain-HTTP trials. |
| `UPTIME_TRUST_PROXY` | behind a proxy | Honour `X-Forwarded-*`. |
| `UPTIME_SESSION_HOURS` | default `12` | Sign-in lifetime. |
| `UPTIME_DATA_DIR` | image sets `/data` | Database, scheduler store, logs. |

The image already sets `UPTIME_MODE=server`, `UPTIME_ENVIRONMENT=production`, `UPTIME_HOST=0.0.0.0`,
`UPTIME_RELOAD=false` and `UPTIME_LOG_TO_CONSOLE=true`. Any of these (and `UPTIME_PORT`,
`UPTIME_LOG_LEVEL`) can be overridden, and they work for the desktop app too.

Generate an Argon2 hash:

```bash
uv run python -c "from argon2 import PasswordHasher; print(PasswordHasher().hash(input('Password: ')))"
```

In `.env` for docker compose, wrap the hash in single quotes.

### 2. First-run setup

A new server has no database choice and no account yet. On start it logs a one-time setup code:

```bash
docker compose up -d --build
docker compose logs uptime        # FIRST-RUN SETUP REQUIRED. Open the site and enter this setup code: ...
```

Open the site, enter the code, choose the database and create the admin account (a username or an
email, and a password of at least 8 characters). Until this is done every other endpoint refuses
requests, and the code stops working afterwards. Another setup attempt cannot overwrite a finished one.

- **SQLite** (default): one file in the data volume. Backups from *Settings -> Data* work.
- **PostgreSQL**: host, port, database, user, password (and *Require SSL*). Use *Test connection*
  first. `docker compose --profile postgres up -d` starts a PostgreSQL next to the app (host
  `postgres`, database and user `uptime`, password from `POSTGRES_PASSWORD`). The in-app backup is
  SQLite only, so back PostgreSQL up with `pg_dump`.

Your choice is saved, encrypted with `UPTIME_SECRET_KEY`, in `<data>/Data/server.config`. Accounts
live in the database (`app_users`), so more people can be added later without a schema change.
Lost the password? Delete the `app_users` row (or the database and `server.config`) and run setup again.

### 3. Run

```bash
docker compose up -d --build
docker compose logs -f uptime
```

The port is published on `127.0.0.1` only. Expose it through a reverse proxy that terminates TLS.

#### Caddy

```
uptime.example.com {
    reverse_proxy 127.0.0.1:47291
}
```

#### nginx

```nginx
server {
    listen 443 ssl;
    server_name uptime.example.com;
    client_max_body_size 1100m;   # backup restore uploads

    location / {
        proxy_pass http://127.0.0.1:47291;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Set `UPTIME_ALLOWED_HOSTS=uptime.example.com` and `UPTIME_TRUST_PROXY=true`.

### 4. Back up and upgrade

- **Back up** from *Settings → Data → Backup* (downloads an encrypted `.uptimebackup`), or copy the `uptime-data` volume.
- **Upgrade**: `git pull && docker compose up -d --build`. Database migrations run at startup.
- **Move servers**: restore a backup. Keep the same `UPTIME_SECRET_KEY`, or use an encrypted backup (it carries the vault key and re-wraps it).

### Moving from the old standalone web build

The hosted service used to be a separate project with its own migration history. Point the new image
at the same data volume and start it: on first start the database is recognised, brought up to the
current schema (the unused `windows_lock` column is restored) and carries on. Keep the same
`UPTIME_SECRET_KEY` (or `server.secret`). That build had one password and no accounts, so the new
server shows the first-run setup: choose SQLite and create your admin account, and your data is
kept. This is a one-way step, so copy the volume first if you want to be able to go back.

### Notes

- Sessions end when the process restarts or when you sign out.
- Failed sign-ins are throttled with a growing delay.
- Monitored endpoints are called from the server, so they must be reachable from it.
- Importing a backup or export between the desktop app and a server works; settings that do not
  exist on the other side (the OS-notification toggle) are carried along but have no effect.

## Desktop

```bash
uv sync                          # includes the `desktop` dependency group
uv run python .scripts/build_desktop.py
```

See the README for the dev loop. In development the backend runs in desktop mode by default, and
`ng serve` proxies `/api` to it (`frontend/proxy.conf.json`), so there is no CORS to configure.
Start the backend with `LAUNCH_TOKEN=dev-launch-token` so the dev page's token matches.

## Developing the server mode locally

```bash
UPTIME_MODE=server UPTIME_COOKIE_SECURE=false \
  UPTIME_SECRET_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(48))") \
  uv run python backend/main.py
```

The setup code is printed to the terminal. In VS Code, the *Web: front + back (server mode, first-run setup)* launch does this for you.

`npm start` in `frontend/` then serves the UI on `http://localhost:47292` against it. Tests run both
modes in one suite: desktop is the default, and the `server_mode` / `server_client` / `auth_headers`
fixtures in `backend/tests/conftest.py` run a test as a hosted server.
