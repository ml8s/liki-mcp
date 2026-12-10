"""Lock free/pro HTTP surface composition and access policy."""

import asyncio
import json

from starlette.routing import Mount

from main import create_app


async def _post_discover(path: str, authorization: str | None = None) -> tuple[int, dict]:
    application = create_app()
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "server/discover",
        "params": {
            "_meta": {
                "io.modelcontextprotocol/protocolVersion": "2026-07-28",
                "io.modelcontextprotocol/clientInfo": {"name": "test", "version": "1"},
                "io.modelcontextprotocol/clientCapabilities": {},
            }
        },
    }
    body = json.dumps(payload).encode("utf-8")
    headers = [
        (b"content-type", b"application/json"),
        (b"accept", b"application/json, text/event-stream"),
        (b"mcp-protocol-version", b"2026-07-28"),
        (b"mcp-method", b"server/discover"),
    ]
    if authorization:
        headers.append((b"authorization", authorization.encode("utf-8")))
    messages: list[dict] = []

    async def receive() -> dict:
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message: dict) -> None:
        messages.append(message)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "path": path,
        "raw_path": path.encode("utf-8"),
        "headers": headers,
        "query_string": b"",
        "client": ("test-client", 1),
        "server": ("test-server", 80),
    }
    async with application.router.lifespan_context(application):
        await application(scope, receive, send)
    status = next(
        message["status"]
        for message in messages
        if message["type"] == "http.response.start"
    )
    raw = b"".join(
        message.get("body", b"")
        for message in messages
        if message["type"] == "http.response.body"
    )
    try:
        document = json.loads(raw)
    except json.JSONDecodeError:
        document = {}
    return status, document


def _discover(path: str, key: str | None = None) -> tuple[int, dict]:
    authorization = f"Bearer {key}" if key else None
    return asyncio.run(_post_discover(path, authorization))


def test_free_surface_is_public(monkeypatch):
    monkeypatch.setenv("MINGLIGO_API_URL", "http://mingligo-api.test/mingligo/api")
    status, _document = _discover("/free/mcp")
    assert status == 200


def test_pro_surface_requires_configured_key(monkeypatch):
    monkeypatch.setenv("MINGLIGO_API_URL", "http://mingligo-api.test/mingligo/api")
    status, document = _discover("/pro/mcp")
    assert status == 503
    assert document["error"]["code"] == "pro_surface_not_configured"


def test_pro_surface_authorizes_bearer_key(monkeypatch):
    monkeypatch.setenv("MINGLIGO_API_URL", "http://mingligo-api.test/mingligo/api")
    monkeypatch.setenv("COUNSEL_MCP_PRO_API_KEY", "test-pro-key")
    status, _document = _discover("/pro/mcp", key="wrong")
    assert status == 401
    status, _document = _discover("/pro/mcp", key="test-pro-key")
    assert status == 200


def test_public_app_mounts_only_the_single_mcp_product(monkeypatch):
    monkeypatch.setenv("MINGLIGO_API_URL", "http://mingligo-api.test/mingligo/api")
    application = create_app()
    mounts = {route.path for route in application.routes if isinstance(route, Mount)}
    assert mounts == {"/free", "/pro"}


def test_retired_public_surfaces_are_not_mounted(monkeypatch):
    monkeypatch.setenv("MINGLIGO_API_URL", "http://mingligo-api.test/mingligo/api")
    for path in ("/mcp", "/counsel/mcp", "/engine/mcp"):
        status, _document = _discover(path)
        assert status == 404, path
