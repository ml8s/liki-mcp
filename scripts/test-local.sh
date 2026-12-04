#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MINGLIGO_DIR="${MINGLIGO_DIR:-$(cd "$ROOT/.." && pwd)/mingligo}"
HOST="${MINGLIGO_BIND_HOST:-127.0.0.1}"
API_PORT="${MINGLIGO_API_PORT:-18094}"
API_ROOT="http://127.0.0.1:${API_PORT}"
API_URL="${API_ROOT}/mingligo/api"
PYTHON="$ROOT/.venv/bin/python"

if [[ ! -x "$PYTHON" ]]; then
  PYTHON="$(command -v python3)"
fi

if [[ ! -f "$MINGLIGO_DIR/go.mod" ]]; then
  echo "MingliGo checkout is required: $MINGLIGO_DIR" >&2
  exit 2
fi

if ! command -v go >/dev/null 2>&1; then
  echo "Go is required to start the local MingliGo API" >&2
  exit 2
fi

api_binary="$(mktemp -t liki-mingligo-api.XXXXXX)"
api_log="$(mktemp -t liki-mingligo-api-log.XXXXXX)"
api_pid=""
cleanup() {
  if [[ -n "$api_pid" ]] && kill -0 "$api_pid" 2>/dev/null; then
    kill "$api_pid" 2>/dev/null || true
    wait "$api_pid" 2>/dev/null || true
  fi
  rm -f "$api_binary" "$api_log"
}
trap cleanup EXIT INT TERM

echo "Building the local MingliGo API..."
go build -C "$MINGLIGO_DIR" -o "$api_binary" ./examples/mingligo-api

echo "Starting the local MingliGo API..."
BASE_PATH=/mingligo/api ADDR="$HOST:$API_PORT" \
  MINGLIGO_OPENAPI_PATH="$MINGLIGO_DIR/examples/mingligo-api/openapi.json" \
  "$api_binary" >"$api_log" 2>&1 &
api_pid="$!"

for _ in $(seq 1 30); do
  if curl -fsS "$API_ROOT/healthz" >/dev/null 2>&1; then
    export MINGLIGO_API_URL="$API_URL"
    echo "MingliGo API is ready: $API_URL"
    make -C "$ROOT" PYTHON="$PYTHON" gate
    exit 0
  fi
  if ! kill -0 "$api_pid" 2>/dev/null; then
    echo "MingliGo API exited early" >&2
    cat "$api_log" >&2
    exit 1
  fi
  sleep 1
done

echo "Timed out waiting for the MingliGo API" >&2
cat "$api_log" >&2
exit 1
