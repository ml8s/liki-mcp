"""Lock the deployed one-process service composition and public identities."""

import json

from starlette.testclient import TestClient

from main import app


def test_unified_lifespan_serves_counsel_transport():
    with TestClient(app) as client:
        response = client.post(
            "/counsel/mcp",
            json={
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
            },
            headers={
                "Accept": "application/json, text/event-stream",
                "MCP-Protocol-Version": "2026-07-28",
                "Mcp-Method": "server/discover",
            },
        )
        assert response.status_code == 200
        assert response.json()["result"]["_meta"] is not None
