"""Unified Liki MCP deployment process.

This one service exposes the Liki-owned MCP surfaces:

- `/counsel/mcp`: judgment/counsel MCP
- `/mcp`: Liki product aggregate MCP

MingliGo domain facts are consumed internally from `mingligo-api`; the retired
MingliGo MCP example is not part of the Liki runtime.
"""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from starlette.applications import Starlette
from starlette.routing import Mount

from counsel.counsel_mcp import _make_app as make_counsel_app
from gateway.gateway import create_app as create_gateway_app


gateway_app = create_gateway_app()
counsel_app = make_counsel_app()


@asynccontextmanager
async def lifespan(_: Starlette) -> AsyncIterator[None]:
    """Run the mounted MCP session manager's own Starlette lifespan."""
    async with counsel_app.router.lifespan_context(counsel_app):
        yield


def create_app() -> Starlette:
    return Starlette(
        lifespan=lifespan,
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
