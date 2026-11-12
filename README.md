<div align="center">
    <img alt="Uptime logo: a green ring with a dot" src="frontend/public/favicon.svg" width="96" height="96">

<h1>Uptime</h1>

<p><strong>A personal control panel for your projects — scheduled API health checks, response validation, and a daily failure report, all running on your Windows desktop or on a server you host.</strong></p>

[![PolyForm Noncommercial 1.0.0](https://img.shields.io/badge/license-PolyForm--Noncommercial--1.0.0-blue.svg?style=flat-square)](LICENSE)

</div>

Uptime is a single-user app that runs as a Windows desktop app or as a hosted server (one Docker image, one admin account) from the same codebase. You group your APIs into **projects**, describe what each **endpoint** should return, and let **cron jobs** check them on a schedule. Anything that stops matching is flagged, and a morning email tells you what broke. Everything — data, credentials, schedules — stays on your machine or your server.

## Features

|                             |                                                                                                                                           |
| --------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| **Projects & environments** | Group related endpoints under a project, with named environments (base URLs) per project.                                                 |
| **Response validation**     | Check status code only, a JSON shape, or a full JSON Schema. Each check lands as _healthy_, _corrupted_, or _unreachable_.                |
| **Token-based auth**        | An environment can define a token request (and optional refresh request); tokens are fetched, cached encrypted, and reused.               |
| **Flexible scheduling**     | Cron jobs run once, on an interval, daily, weekly, or on a raw cron expression — across all projects, one project, or selected endpoints. |
| **Daily email report**      | Corrupted endpoints are summarised in a morning email, sent through any SMTP server.                                                      |
| **Encrypted vault**         | An optional master password protects stored credentials at rest (Argon2id + Fernet envelope encryption).                                  |
| **Backup, export & import** | Snapshot and restore the database, or export/import your data, optionally password-encrypted.                                             |
| **English & Arabic**        | Full UI translation, including right-to-left layout.                                                                                      |

## Requirements

- Windows to run or build the desktop app (the shell uses Win32 APIs). The hosted server runs anywhere Docker does
- [Python](https://www.python.org/) 3.12+ and [uv](https://docs.astral.sh/uv/)
- [Node.js](https://nodejs.org/) with npm (the frontend pins `npm@10.9.8`)
- Optional, for the installer: [Inno Setup](https://jrsoftware.org/isinfo.php) (`ISCC.exe`) and/or [NSIS](https://nsis.sourceforge.io/) (`makensis.exe`) on `PATH`

## Installation

```bash
git clone https://github.com/oabdallat/uptime.git
cd uptime
uv sync
cd frontend
npm install
```

## Configuration

Runtime settings live in [`backend/configurations.json`](backend/configurations.json), split into `app`, `network`, `database`, `logging`, and `scheduler` sections. By default the API listens on `127.0.0.1:47291`.

All runtime data is written outside the repository, under `Documents/Uptime`:

| Folder  | Contents                                                 |
| ------- | -------------------------------------------------------- |
| `Data/` | SQLite database, scheduler job store, vault key material |
| `Logs/` | Application logs                                         |

Set `UPTIME_DATA_DIR` to use a different root.

SMTP credentials, report recipients and timing, and the master password are configured inside the app under **Settings**.

## Quick start

Run the backend and the frontend dev server in two terminals:

```bash
cd backend
uv run python main.py
```

```bash
cd frontend
npm start
```

Then open <http://localhost:47292>. In development the dev server proxies `/api` to the backend; start the backend with `LAUNCH_TOKEN=dev-launch-token` so the page's token matches. Create a project, add an environment and an endpoint, and schedule a cron job under **Monitoring**.

## Building the desktop app

Bump the version in [`version.json`](version.json), then run:

```bash
uv run python .scripts/build_desktop.py
```

This syncs the version, builds the Angular frontend, packages the app with PyInstaller, and — when the tools are on `PATH` — produces Inno Setup and NSIS installers. Every artifact lands in the gitignored `.build/` directory; the packaged app (`Uptime/Uptime.exe` plus its `_internal` folder) and the installers are in `.build/dist/`.

## Hosted server

The same code runs as a server when `UPTIME_MODE=server` (the Docker image sets it). On first run it asks you to choose the database (SQLite or PostgreSQL) and create the admin account (username or email, and password). It has no Windows-specific features, and downloads and uploads backups through the browser.

```bash
cp .env.example .env     # set UPTIME_SECRET_KEY, UPTIME_ALLOWED_HOSTS
docker compose up -d --build
docker compose logs uptime   # the setup code is printed here; open the site and finish setup
```

See [Deployment](docs/deployment.md) for the differences between the two modes, reverse proxy examples, and moving from the old standalone web build.

## Tech stack

| Layer    | Technology                                                      |
| -------- | --------------------------------------------------------------- |
| Backend  | FastAPI, SQLAlchemy 2 (async) over SQLite, Alembic, APScheduler |
| Frontend | Angular 21, PrimeNG 21, ngx-translate                           |
| Desktop  | PyWebView with a system-tray icon, packaged via PyInstaller     |
| Server   | Docker image, username and password sign-in behind a reverse proxy     |
| Security | `cryptography` (Fernet), Argon2id                               |

The backend follows Clean Architecture with DDD and CQRS — see [`CLAUDE.md`](CLAUDE.md) for the layering rules and conventions.

## Documentation

- [Deployment: desktop or server](docs/deployment.md)
- [Backend setup](backend/README.md)
- [Database migrations](docs/database-migrations.md)
- [Entity relationships](docs/entity-relationships.md)
- [Backup format](docs/backup-format.md)
- [Data export format](docs/data-export-format.md)

## Testing

Backend:

```bash
cd backend
uv run pytest
uv run ty check .
```

Frontend:

```bash
cd frontend
npm test
```

## License

Uptime is source-available under the [PolyForm Noncommercial License 1.0.0](LICENSE).
