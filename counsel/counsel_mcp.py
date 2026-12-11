"""Counsel aggregate MCP server.

The neutral judgment surface discovers every capability through this
aggregate surface. Bazi/ziwei/liuyao/qimen/naming are internal technique
groups, not separate products or experts.
"""

import json
import logging
import os
from contextlib import asynccontextmanager

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from counsel import mingligo_client  # noqa: E402
from counsel.counsel_servers import create_counsel_root_mcp  # noqa: E402
from counsel.http_middleware import (
    BodyLimitMiddleware,
    MetricsMiddleware,
)
from counsel.metrics import render_metrics  # noqa: E402
from counsel.runtime.policies import FREE_POLICY, SurfacePolicy  # noqa: E402

logger = logging.getLogger(__name__)


async def _jsonrpc_request_id(receive) -> str | int | None:
    """Read the request ID before rejecting a JSON-RPC request at the edge."""
    chunks: list[bytes] = []
    while True:
        message = await receive()
        if message["type"] == "http.request":
            chunks.append(message.get("body", b""))
            if not message.get("more_body", False):
                break
        elif message["type"] == "http.disconnect":
            return None

    try:
        request = json.loads(b"".join(chunks))
        request_id = request.get("id") if isinstance(request, dict) else None
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if isinstance(request_id, str):
        return request_id
    if isinstance(request_id, int) and not isinstance(request_id, bool):
        return request_id
    return None


def _prewarm_caches() -> None:
    """Eagerly load read-only data tables so the first request skips lazy init.

    Best-effort: a data table with a validation error logs a warning at startup
    instead of crashing the server for all domains. The lazy loader still
    raises at request time for the affected tool.
    """
    try:
        from counsel.divination.tools.divination_safety import _load_rules  # noqa: SLF001
        from counsel.divination.tools.liuyao_conditions import load_rules
        from counsel.divination.tools.qimen_interpretations import (
            load_interpretation_index,
            load_rule_table,
        )
        from counsel.divination.tools.qimen_matters import load_matter_table as _load_qimen_matters
        from counsel.natal.tools.factor_constants import load_constants
        from counsel.natal.tools.factor_tables import load_factor_rows, load_liunian_rows
        from counsel.natal.tools.natal_projection import load_contract
        from counsel.natal.tools.yongshen import load_policy

        load_constants()
        load_factor_rows()
        load_liunian_rows()
        load_policy()
        load_contract()
        load_rules()
        _load_qimen_matters()
        load_rule_table()
        load_interpretation_index()
        _load_rules()
    except Exception:
        logger.warning(
            "cache prewarm failed; affected tools will lazy-load on first request",
            exc_info=True,
        )


def make_counsel_app(policy: SurfacePolicy = FREE_POLICY):
    """Build one Counsel MCP HTTP surface."""
    root_app = create_counsel_root_mcp(policy).streamable_http_app(
        streamable_http_path="/mcp",
        json_response=True,
        stateless_http=True,
        host="0.0.0.0",
    )

    async def healthz(_request):
        return JSONResponse({"status": "ok"})

    async def readyz(_request):
        try:
            timeout = float(os.environ.get("COUNSEL_MCP_READYZ_TIMEOUT_SECONDS", "1"))

            def discover_mingligo():
                return mingligo_client.server_info(
                    retries=0,
                    timeout=timeout,
                )

            info = discover_mingligo()
        except (OSError, TimeoutError, ValueError, mingligo_client.MingligoAPIError):
            return JSONResponse(
                {
                    "status": "unavailable",
                    "reason": "mingligo_dependency_unreachable",
                },
                status_code=503,
            )
        if not info.get("ready", False):
            return JSONResponse(
                {
                    "status": "unavailable",
                    "reason": "mingligo_dependency_not_ready",
                },
                status_code=503,
            )
        return JSONResponse({"status": "ready"})

    async def metrics(_request):
        return Response(
            render_metrics(),
            media_type="text/plain; version=0.0.4; charset=utf-8",
        )

    class MCPRoute:
        """ASGI route that rejects unneeded listener streams at the boundary."""

        async def __call__(self, scope, receive, send):
            method = next(
                (
                    value.decode("latin-1")
                    for name, value in scope.get("headers") or []
                    if name == b"mcp-method"
                ),
                "",
            )
            if method == "subscriptions/listen":
                request_id = await _jsonrpc_request_id(receive)
                await JSONResponse(
                    {
                        "jsonrpc": "2.0",
                        "id": request_id,
                        "error": {
                            "code": -32601,
                            "message": "method not found: subscriptions/listen",
                        },
                    },
                    status_code=404,
                )(scope, receive, send)
                return
            await root_app(scope, receive, send)

    mcp_endpoint = MCPRoute()

    @asynccontextmanager
    async def lifespan(_app):
        if not os.environ.get("MINGLIGO_API_URL", "").strip():
            raise RuntimeError(
                "MINGLIGO_API_URL is required "
                "(MingliGo API endpoint, e.g. http://127.0.0.1:18082)"
            )
        _prewarm_caches()
        async with root_app.router.lifespan_context(root_app):
            yield

    return Starlette(
        routes=[
            Route("/healthz", healthz, methods=["GET"]),
            Route("/readyz", readyz, methods=["GET"]),
            Route("/metrics", metrics, methods=["GET"]),
            # MCP 2026 has no standalone GET stream. Keep the SDK's POST
            # endpoint from accepting legacy GET probes that would open an
            # unusable stateless SSE response.
            Route("/mcp", mcp_endpoint, methods=["POST"]),
        ],
        lifespan=lifespan,
        middleware=[
            Middleware(MetricsMiddleware),
            Middleware(
                BodyLimitMiddleware,
                max_body_bytes=int(
                    os.environ.get(
                        "COUNSEL_MCP_HTTP_MAX_BODY_BYTES",
                        str(1024 * 1024),
                    )
                ),
            ),
        ],
    )


app = make_counsel_app(FREE_POLICY)
