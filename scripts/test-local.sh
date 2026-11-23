#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MINGLIGO_DIR="${MINGLIGO_DIR:-$(cd "$ROOT/.." && pwd)/mingligo}"
HOST="${MINGLIGO_BIND_HOST:-127.0.0.1}"
MCP_PORT="${MINGLIGO_MCP_PORT:-18081}"
API_PORT="${MINGLIGO_API_PORT:-18094}"
MCP_URL="http://127.0.0.1:${MCP_PORT}/mcp"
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
  echo "Go is required to start local MingliGo reference services" >&2
  exit 2
fi

mcp_binary="$(mktemp -t liki-mingligo-mcp.XXXXXX)"
api_binary="$(mktemp -t liki-mingligo-api.XXXXXX)"
mcp_log="$(mktemp -t liki-mingligo-mcp-log.XXXXXX)"
api_log="$(mktemp -t liki-mingligo-api-log.XXXXXX)"
mcp_pid=""
api_pid=""
cleanup() {
  if [[ -n "$mcp_pid" ]] && kill -0 "$mcp_pid" 2>/dev/null; then
    kill "$mcp_pid" 2>/dev/null || true
    wait "$mcp_pid" 2>/dev/null || true
  fi
  if [[ -n "$api_pid" ]] && kill -0 "$api_pid" 2>/dev/null; then
    kill "$api_pid" 2>/dev/null || true
    wait "$api_pid" 2>/dev/null || true
  fi
  rm -f "$mcp_binary" "$api_binary" "$mcp_log" "$api_log"
}
trap cleanup EXIT INT TERM

echo "Building local MingliGo reference services..."
go build -C "$MINGLIGO_DIR" -o "$mcp_binary" ./examples/mingligo-mcp
go build -C "$MINGLIGO_DIR" -o "$api_binary" ./examples/mingligo-api

echo "Starting local MingliGo reference MCP..."
"$mcp_binary" --addr "$HOST:$MCP_PORT" >"$mcp_log" 2>&1 &
mcp_pid="$!"
echo "Starting local MingliGo reference API..."
ADDR="$HOST:$API_PORT" MINGLIGO_OPENAPI_PATH="$MINGLIGO_DIR/examples/mingligo-api/openapi.json" \
  "$api_binary" >"$api_log" 2>&1 &
api_pid="$!"

for _ in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:$MCP_PORT/health" >/dev/null 2>&1 \
     && curl -fsS "$API_ROOT/healthz" >/dev/null 2>&1; then
    export MINGLIGO_MCP_URL="$MCP_URL"
    export MINGLIGO_API_URL="$API_URL"
    echo "MingliGo MCP is ready: $MCP_URL"
    echo "MingliGo API is ready: $API_URL"
    "$MINGLIGO_DIR/examples/mingligo-api/scripts/compare_api_mcp.py" \
      --api-url "$API_ROOT" --mcp-url "http://127.0.0.1:$MCP_PORT"
    make -C "$ROOT" PYTHON="$PYTHON" gate
    exit 0
  fi
  if ! kill -0 "$mcp_pid" 2>/dev/null; then
    echo "MingliGo reference MCP exited early" >&2
    cat "$mcp_log" >&2
    exit 1
  fi
  if ! kill -0 "$api_pid" 2>/dev/null; then
    echo "MingliGo reference API exited early" >&2
    cat "$api_log" >&2
    exit 1
  fi
  sleep 1
done

echo "Timed out waiting for MingliGo reference services" >&2
cat "$mcp_log" >&2
cat "$api_log" >&2
exit 1
