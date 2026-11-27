"""Counsel MCP deployment process.

Exposes two policy surfaces backed by one Counsel implementation:

- `/free/mcp`: free, public Counsel product tools
- `/pro/mcp`: authenticated Counsel surface with future pro policy
"""

import json
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

from counsel.counsel_mcp import make_counsel_app
from counsel.runtime.policies import (
    FREE_POLICY,
    PRO_POLICY,
    authorize_pro_key,
    pro_api_key,
)


class ProKeyMiddleware:
    """Fail closed unless the pro surface is configured and authorized."""

    def __init__(self, app, policy):
        self.app = app
        self.policy = policy

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        if not self.policy.requires_api_key:
            await self.app(scope, receive, send)
            return
        key = pro_api_key()
        if not key:
            response = JSONResponse(
                {"error": {"code": "pro_surface_not_configured"}},
                status_code=503,
            )
            await response(scope, receive, send)
            return
        authorization = next(
            (
                value.decode("latin-1")
                for name, value in scope.get("headers") or []
                if name == b"authorization"
            ),
            "",
        )
        scheme, _, supplied = authorization.partition(" ")
        if scheme.lower() != "bearer" or not authorize_pro_key(supplied):
            response = JSONResponse(
                {"error": {"code": "pro_surface_unauthorized"}},
                status_code=401,
            )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)


async def healthz(_: object) -> JSONResponse:
    return JSONResponse({"status": "ok"})


async def readyz(_: object) -> JSONResponse:
    from counsel import mingligo_client

    try:
        timeout = float(os.environ.get("COUNSEL_MCP_READYZ_TIMEOUT_SECONDS", "1"))

        def discover_mingligo():
            return mingligo_client.server_info(retries=0, timeout=timeout)

        info = discover_mingligo()
    except (OSError, TimeoutError, ValueError, mingligo_client.MingligoAPIError):
        return JSONResponse(
            {"status": "unavailable", "reason": "mingligo_dependency_unreachable"},
            status_code=503,
        )
    if not info.get("ready", False):
        return JSONResponse(
            {"status": "unavailable", "reason": "mingligo_dependency_not_ready"},
            status_code=503,
        )
    return JSONResponse({"status": "ready"})


def create_app() -> Starlette:
    free_app = make_counsel_app(FREE_POLICY)
    pro_app = make_counsel_app(PRO_POLICY)

    @asynccontextmanager
    async def lifespan(_: Starlette) -> AsyncIterator[None]:
        async with free_app.router.lifespan_context(free_app):
            async with pro_app.router.lifespan_context(pro_app):
                yield

    return Starlette(
        lifespan=lifespan,
        routes=[
            Route("/healthz", healthz, methods=["GET"]),
            Route("/readyz", readyz, methods=["GET"]),
            Mount("/free", app=free_app),
            Mount("/pro", app=ProKeyMiddleware(pro_app, PRO_POLICY)),
        ],
    )


app = create_app()


if __name__ == "__main__":
    uvicorn.run(
        app,
        host=os.environ.get("COUNSEL_BIND_HOST", "127.0.0.1"),
        port=int(os.environ.get("COUNSEL_BIND_PORT", "8087")),
        lifespan="off",
    )
