#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MINGLIGO_DIR="${MINGLIGO_DIR:-$(cd "$ROOT/.." && pwd)/mingligo}"
HOST="${MINGLIGO_BIND_HOST:-127.0.0.1}"
PORT="${MINGLIGO_MCP_PORT:-18081}"
URL="http://127.0.0.1:${PORT}/mcp"
PYTHON="$ROOT/.venv/bin/python"

if [[ ! -x "$PYTHON" ]]; then
  PYTHON="$(command -v python3)"
fi

if [[ ! -f "$MINGLIGO_DIR/go.mod" ]]; then
  echo "MingliGo checkout is required: $MINGLIGO_DIR" >&2
  exit 2
fi

if ! command -v go >/dev/null 2>&1; then
  echo "Go is required to start the local MingliGo reference MCP" >&2
  exit 2
fi

binary="$(mktemp -t liki-mingligo-mcp.XXXXXX)"
log="$(mktemp -t liki-mingligo-mcp-log.XXXXXX)"
pid=""
cleanup() {
  if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
    kill "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
  fi
  rm -f "$binary" "$log"
}
trap cleanup EXIT INT TERM

echo "Building local MingliGo reference MCP..."
go build -C "$MINGLIGO_DIR" -o "$binary" ./examples/mingligo-mcp

echo "Starting local MingliGo reference MCP..."
"$binary" --addr "$HOST:$PORT" >"$log" 2>&1 &
pid="$!"

for _ in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then
    export MINGLIGO_MCP_URL="$URL"
    echo "MingliGo reference MCP is ready: $URL"
    make -C "$ROOT" PYTHON="$PYTHON" gate
    exit 0
  fi
  if ! kill -0 "$pid" 2>/dev/null; then
    echo "MingliGo reference MCP exited early" >&2
    cat "$log" >&2
    exit 1
  fi
  sleep 1
done

echo "Timed out waiting for MingliGo reference MCP" >&2
cat "$log" >&2
exit 1
