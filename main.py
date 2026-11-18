"""Unified Liki MCP deployment process.

This one service exposes the Liki-owned MCP surfaces:

- `/counsel/mcp`: judgment/counsel MCP
- `/mcp`: Liki product aggregate MCP

The deterministic engine MCP remains the independently deployable MingliGo
service and is routed at the edge to `hk.liki/engine`.
"""

import os

import uvicorn
from starlette.applications import Starlette
from starlette.routing import Mount

from counsel.counsel_mcp import _make_app as make_counsel_app
from gateway.gateway import create_app as create_gateway_app


def create_app() -> Starlette:
    gateway_app = create_gateway_app()
    counsel_app = make_counsel_app()
    return Starlette(
        routes=[
            Mount("/counsel", app=counsel_app),
            Mount("/", app=gateway_app),
        ]
    )


app = create_app()


if __name__ == "__main__":
    uvicorn.run(
        app,
        host=os.environ.get("LIKI_BIND_HOST", "127.0.0.1"),
        port=int(os.environ.get("LIKI_BIND_PORT", "8087")),
        lifespan="off",
    )
