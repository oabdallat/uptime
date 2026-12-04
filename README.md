<div align="center">
    <img alt="Uptime logo: a green ring with a dot" src="frontend/public/favicon.svg" width="96" height="96">

<h1>Uptime</h1>

<p><strong>A personal control panel for your projects. It checks your APIs on a schedule and tells you when one breaks.</strong></p>

[![CI](https://github.com/oabdallat/uptime/actions/workflows/ci.yml/badge.svg)](https://github.com/oabdallat/uptime/actions/workflows/ci.yml)
[![MIT License](https://img.shields.io/badge/license-MIT-blue.svg?style=flat-square)](LICENSE)
![Platforms](https://img.shields.io/badge/platforms-Windows%20%7C%20Linux%20%7C%20Docker-555?style=flat-square)

<p>
  <a href="#features">Features</a> ·
  <a href="#getting-started">Getting started</a> ·
  <a href="#hosted-server">Hosted server</a> ·
  <a href="#development">Development</a> ·
  <a href="#documentation">Documentation</a>
</p>

<img alt="Uptime dashboard showing healthy and failing endpoints with uptime and latency" src="docs/screenshots/dashboard.png" width="900">

</div>

Uptime is a single-user app. Run it as a **Windows or Linux desktop app**, or as a **server you host** (one Docker image, one admin account), from the same codebase. Group your APIs into projects, describe what each endpoint should return, and schedule the checks. Your data, credentials and schedules stay on your machine or your server.

## Features

- **Projects and environments:** group related endpoints, with named base URLs per project.
- **Response validation:** check the status code, a JSON shape or a full JSON Schema. Each check is _healthy_, _corrupted_ or _unreachable_.
- **Token-based auth:** define a token request and an optional refresh request. Tokens are cached encrypted and reused.
- **Flexible scheduling:** run once, on an interval, daily, weekly or from a cron expression, across all projects or selected ones.
- **Notifications:** desktop notifications, a daily email report over any SMTP server, and Discord, Matrix, ntfy, Slack or Telegram.
- **Secrets and certificates:** keep them per project environment and see which are about to expire.
- **Encrypted vault:** an optional master password protects stored credentials (Argon2id and Fernet envelope encryption).
- **Backup, export and import:** snapshot and restore the database, or move your data, optionally password-encrypted.
- **English and Arabic:** fully translated, including right-to-left layout.

<div align="center">
<img alt="Endpoints list with the status of each endpoint" src="docs/screenshots/endpoints.png" width="900">
</div>

## Getting started

### Requirements

- [Python](https://www.python.org/) 3.12+ and [uv](https://docs.astral.sh/uv/)
- [Node.js](https://nodejs.org/) with npm
- Windows or Linux for the desktop app. The server runs anywhere Docker does.

```bash
git clone https://github.com/oabdallat/uptime.git
cd uptime
uv sync
(cd frontend && npm ci)
```

### Linux (Flatpak)

```bash
flatpak install --user flathub org.flatpak.Builder org.kde.Platform//6.11 org.kde.Sdk//6.11 io.qt.PySide.BaseApp//6.11
uv run python .scripts/build_flatpak.py --install
flatpak run io.github.oabdallat.Uptime
```

The build also writes a shareable bundle to `.build/dist/Uptime.flatpak`. See the [Linux notes](docs/linux.md) for how Linux differs from Windows.

### Windows

```bash
uv run python .scripts/build_desktop.py
```

The packaged app and installers land in `.build/dist/`. Installers are produced when [Inno Setup](https://jrsoftware.org/isinfo.php) (`ISCC.exe`) or [NSIS](https://nsis.sourceforge.io/) (`makensis.exe`) is on `PATH`.

## Hosted server

The same code runs as a server when `UPTIME_MODE=server`, which the Docker image sets. On first run you choose the database (SQLite or PostgreSQL) and create the admin account.

```bash
cp .env.example .env     # set UPTIME_SECRET_KEY and UPTIME_ALLOWED_HOSTS
docker compose up -d --build
docker compose logs uptime   # the setup code is printed here
```

See [Deployment](docs/deployment.md) for reverse proxy examples and the differences between the two modes.

## Configuration

Runtime settings live in [`backend/configurations.json`](backend/configurations.json). The API listens on `127.0.0.1:47291` by default. Email, notification channels and the master password are set inside the app under **Settings**.

Desktop data (database, vault key material and logs) is stored outside the repository. Set `UPTIME_DATA_DIR` to move it.

| Platform            | Default location                                  |
| ------------------- | ------------------------------------------------- |
| Windows             | `Documents\Uptime`                                |
| Linux (Flatpak)     | `~/.var/app/io.github.oabdallat.Uptime/data/Uptime` |
| Linux (from source) | `~/.local/share/Uptime`                           |

## Development

Run the backend and the frontend dev server in two terminals:

```bash
cd backend
LAUNCH_TOKEN=dev-launch-token uv run python main.py
```

```bash
cd frontend
npm start
```

Then open <http://localhost:47292>. In PowerShell, set the token first with `$env:LAUNCH_TOKEN="dev-launch-token"`.

Checks:

```bash
uv run pytest
uv run ty check backend
(cd frontend && npm test)
```

To release a version, edit [`version.json`](version.json) and run `uv run python .scripts/sync_version.py`.

### Tech stack

| Layer    | Technology                                                      |
| -------- | --------------------------------------------------------------- |
| Backend  | FastAPI, SQLAlchemy 2 (async), SQLite, Alembic, APScheduler     |
| Frontend | Angular 21, PrimeNG 21, ngx-translate                           |
| Desktop  | PyWebView (Qt on Linux); PyInstaller on Windows, Flatpak on Linux |
| Server   | Docker, with username and password sign-in                      |
| Security | `cryptography` (Fernet), Argon2id                               |

The backend follows Clean Architecture with DDD and CQRS. [`CLAUDE.md`](CLAUDE.md) describes the layering rules and conventions.

## Documentation

- [Deployment: desktop or server](docs/deployment.md)
- [Linux desktop app](docs/linux.md)
- [Credentials](docs/credentials.md)
- [Backend setup](backend/README.md)
- [Database migrations](docs/database-migrations.md)
- [Entity relationships](docs/entity-relationships.md)
- [Backup format](docs/backup-format.md)
- [Data export format](docs/data-export-format.md)

## License

Uptime is open source under the [MIT License](LICENSE).
