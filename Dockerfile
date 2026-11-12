# syntax=docker/dockerfile:1

# The hosted-server build of Uptime (UPTIME_MODE=server). The desktop app is built by
# .scripts/build_desktop.py instead; both come from this one codebase.

# ---- Frontend: Angular production build ----
FROM node:22-alpine AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npx ng build

# ---- Runtime: FastAPI serves the API and the built frontend ----
FROM python:3.12-slim AS runtime
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    UPTIME_MODE=server \
    UPTIME_ENVIRONMENT=production \
    UPTIME_DATA_DIR=/data \
    UPTIME_HOST=0.0.0.0 \
    UPTIME_RELOAD=false \
    UPTIME_LOG_TO_CONSOLE=true

WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
# No dev tools, and none of the desktop shell's packages (PyWebView, tray icon, Windows APIs).
RUN uv sync --frozen --no-dev --no-group desktop --no-install-project

COPY backend/ ./backend/
COPY --from=frontend /frontend/dist/frontend/browser ./backend/frontend_dist

RUN useradd --system --uid 10001 --home-dir /app uptime \
    && mkdir -p /data \
    && chown uptime /data
USER uptime
VOLUME /data
EXPOSE 47291

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["/app/.venv/bin/python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:47291/health', timeout=4)"]

WORKDIR /app/backend
CMD ["/app/.venv/bin/python", "main.py"]
