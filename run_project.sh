#!/usr/bin/env sh
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
BACKEND_DIR="$ROOT_DIR/backend"
WEB_DIR="$ROOT_DIR/web"
RUNTIME_DIR="$ROOT_DIR/runtime"
LOGS_DIR="$ROOT_DIR/logs"
VENV_DIR="$BACKEND_DIR/.venv"

mkdir -p "$RUNTIME_DIR" "$LOGS_DIR" "$ROOT_DIR/data" "$ROOT_DIR/storage"

need_command() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "$1 is required. Install it and run this launcher again."
    exit 1
  fi
}

find_port() {
  START_PORT="$1" python - <<'PY'
import os
import socket

port = int(os.environ["START_PORT"])
while port < 65535:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", port))
        except OSError:
            port += 1
            continue
        print(port)
        break
PY
}

wait_for_url() {
  url="$1"
  timeout="$2"
  elapsed=0
  while [ "$elapsed" -lt "$timeout" ]; do
    if python - "$url" <<'PY' >/dev/null 2>&1
import sys
from urllib.request import urlopen

with urlopen(sys.argv[1], timeout=2) as response:
    if response.status < 500:
        sys.exit(0)
sys.exit(1)
PY
    then
      return 0
    fi
    elapsed=$((elapsed + 1))
    sleep 1
  done
  return 1
}

cleanup() {
  [ "${BACKEND_PID:-}" ] && kill "$BACKEND_PID" >/dev/null 2>&1 || true
  [ "${WEB_PID:-}" ] && kill "$WEB_PID" >/dev/null 2>&1 || true
}
trap cleanup INT TERM EXIT

need_command python
need_command node
need_command npm

if [ ! -f "$ROOT_DIR/.env" ] && [ -f "$ROOT_DIR/.env.example" ]; then
  cp "$ROOT_DIR/.env.example" "$ROOT_DIR/.env"
fi

if [ ! -d "$VENV_DIR" ]; then
  python -m venv "$VENV_DIR"
fi

PYTHON="$VENV_DIR/bin/python"
PIP="$VENV_DIR/bin/pip"
REQ_HASH=$(python - "$BACKEND_DIR/requirements.txt" <<'PY'
import hashlib
import sys
print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())
PY
)
REQ_STAMP="$VENV_DIR/.requirements.stamp"
OLD_REQ_HASH=""
[ -f "$REQ_STAMP" ] && OLD_REQ_HASH=$(cat "$REQ_STAMP")
if [ "$REQ_HASH" != "$OLD_REQ_HASH" ]; then
  "$PIP" install -r "$BACKEND_DIR/requirements.txt"
  printf "%s" "$REQ_HASH" > "$REQ_STAMP"
fi

if [ ! -d "$WEB_DIR/node_modules" ]; then
  (cd "$WEB_DIR" && { [ -f package-lock.json ] && npm ci || npm install; })
fi

BACKEND_PORT=$(find_port 8000)
WEB_PORT=$(find_port 3000)
printf "%s" "$BACKEND_PORT" > "$RUNTIME_DIR/backend.port"
printf "%s" "$WEB_PORT" > "$RUNTIME_DIR/web.port"

(cd "$BACKEND_DIR" && "$PYTHON" -m uvicorn app.main:app --host 127.0.0.1 --port "$BACKEND_PORT" > "$LOGS_DIR/backend.log" 2>&1) &
BACKEND_PID=$!
printf "%s" "$BACKEND_PID" > "$RUNTIME_DIR/backend.pid"

if ! wait_for_url "http://127.0.0.1:$BACKEND_PORT/health" 40; then
  echo "Backend failed to start. See logs/backend.log"
  exit 1
fi

(cd "$WEB_DIR" && npm run dev -- --hostname 127.0.0.1 --port "$WEB_PORT" > "$LOGS_DIR/web.log" 2>&1) &
WEB_PID=$!
printf "%s" "$WEB_PID" > "$RUNTIME_DIR/web.pid"

if ! wait_for_url "http://127.0.0.1:$WEB_PORT" 60; then
  echo "Web failed to start. See logs/web.log"
  exit 1
fi

echo ""
echo "LIFEflow AI is ready."
echo "Frontend: http://127.0.0.1:$WEB_PORT"
echo "Backend:  http://127.0.0.1:$BACKEND_PORT"
echo "Docs:     http://127.0.0.1:$BACKEND_PORT/docs"
echo ""
echo "Press Ctrl+C to stop."

wait "$BACKEND_PID" "$WEB_PID"
