#!/usr/bin/env bash
# Starts the server image and checks it behaves like a hosted server. Used by CI; run it locally with:
#   docker build -t uptime-server . && .scripts/smoke_server_image.sh uptime-server
set -euo pipefail

IMAGE="${1:-uptime-server}"
NAME="uptime-smoke-$$"
PORT="${SMOKE_PORT:-47391}"

cleanup() { docker rm -f "$NAME" >/dev/null 2>&1 || true; }
trap cleanup EXIT

docker run -d --name "$NAME" -p "127.0.0.1:${PORT}:47291" \
  -e UPTIME_SECRET_KEY="smoke-test-secret-key-smoke-test-secret-key" \
  -e UPTIME_ALLOWED_HOSTS="localhost,127.0.0.1" \
  -e UPTIME_COOKIE_SECURE=false \
  "$IMAGE" >/dev/null

for _ in $(seq 1 40); do
  if curl -fsS "http://127.0.0.1:${PORT}/health" >/dev/null 2>&1; then break; fi
  sleep 1
done
curl -fsS "http://127.0.0.1:${PORT}/health" >/dev/null || { docker logs "$NAME"; echo "server did not become healthy"; exit 1; }

base="http://127.0.0.1:${PORT}/api/v1"
csrf='X-Requested-With: Uptime'

caps=$(curl -fsS "$base/capabilities")
echo "capabilities: $caps"
echo "$caps" | grep -q '"mode":"server"' || { echo "not running in server mode"; exit 1; }
echo "$caps" | grep -q '"loginRequired":true' || { echo "login is not required"; exit 1; }
echo "$caps" | grep -q '"setupRequired":true' || { echo "a new server should ask for first-run setup"; exit 1; }

code=$(curl -s -o /dev/null -w '%{http_code}' -H "$csrf" -H 'Content-Type: application/json' \
  -d '{"username":"a","password":"b"}' "$base/session")
[ "$code" = "409" ] || { echo "sign-in before setup should be 409, got $code"; exit 1; }

setup_code=$(docker logs "$NAME" 2>&1 | grep -o 'setup code: [A-Za-z0-9_-]*' | head -1 | sed 's/setup code: //')
[ -n "$setup_code" ] || { docker logs "$NAME"; echo "no setup code in the log"; exit 1; }

code=$(curl -s -o /dev/null -w '%{http_code}' "$base/vault/status")
[ "$code" = "401" ] || { echo "expected 401 without a session, got $code"; exit 1; }

jar=$(mktemp)
code=$(curl -s -o /dev/null -w '%{http_code}' -c "$jar" -H "$csrf" -H 'Content-Type: application/json' \
  -d "{\"setupCode\":\"$setup_code\",\"database\":{\"kind\":\"sqlite\"},\"username\":\"admin@example.com\",\"password\":\"smoke-test-password\"}" \
  "$base/server-setup")
[ "$code" = "201" ] || { docker logs "$NAME"; echo "first-run setup failed with $code"; exit 1; }

code=$(curl -s -o /dev/null -w '%{http_code}' -H "$csrf" -H 'Content-Type: application/json' \
  -d "{\"setupCode\":\"$setup_code\",\"database\":{\"kind\":\"sqlite\"},\"username\":\"x@example.com\",\"password\":\"another-password\"}" "$base/server-setup")
[ "$code" = "409" ] || { echo "setup must not be repeatable, got $code"; exit 1; }

rm -f "$jar"; jar=$(mktemp)
code=$(curl -s -o /dev/null -w '%{http_code}' -c "$jar" -H "$csrf" -H 'Content-Type: application/json' \
  -d '{"username":"admin@example.com","password":"smoke-test-password"}' "$base/session")
[ "$code" = "201" ] || { docker logs "$NAME"; echo "sign-in failed with $code"; exit 1; }

code=$(curl -s -o /dev/null -w '%{http_code}' -b "$jar" "$base/projects")
[ "$code" = "200" ] || { docker logs "$NAME"; echo "expected 200 once signed in, got $code"; exit 1; }

for path in autostart vault/windows-lock; do
  code=$(curl -s -o /dev/null -w '%{http_code}' -b "$jar" "$base/$path")
  [ "$code" = "404" ] || { echo "desktop-only route /$path answered $code on a server"; exit 1; }
done

echo "server image OK"
