"""Lock free/pro HTTP surface composition and access policy."""

import json

from starlette.testclient import TestClient

from main import create_app


def _discover(path, key=None, monkeypatch=None):
    if monkeypatch:
        monkeypatch.setenv("MINGLIGO_API_URL", "http://mingligo-api.test/mingligo/api")
    headers = {
        "Accept": "application/json, text/event-stream",
        "MCP-Protocol-Version": "2026-07-28",
        "Mcp-Method": "server/discover",
    }
    if key:
        headers["Authorization"] = f"Bearer {key}"
    with TestClient(create_app()) as client:
        response = client.post(path, json={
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
        }, headers=headers)
    return response


def test_free_surface_is_public(monkeypatch):
    response = _discover("/free/mcp", monkeypatch=monkeypatch)
    assert response.status_code == 200


def test_pro_surface_requires_configured_key(monkeypatch):
    response = _discover("/pro/mcp", monkeypatch=monkeypatch)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "pro_surface_not_configured"


def test_pro_surface_authorizes_bearer_key(monkeypatch):
    monkeypatch.setenv("MINGLIGO_API_URL", "http://mingligo-api.test/mingligo/api")
    monkeypatch.setenv("COUNSEL_MCP_PRO_API_KEY", "test-pro-key")
    response = _discover("/pro/mcp", key="wrong")
    assert response.status_code == 401
    response = _discover("/pro/mcp", key="test-pro-key", monkeypatch=monkeypatch)
    assert response.status_code == 200


def test_legacy_public_surfaces_are_not_mounted(monkeypatch):
    monkeypatch.setenv("MINGLIGO_API_URL", "http://mingligo-api.test/mingligo/api")
    with TestClient(create_app()) as client:
        assert client.post("/mcp").status_code == 404
        assert client.post("/counsel/mcp").status_code == 404
