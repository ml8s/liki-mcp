#!/usr/bin/env python3
"""Probe a Counsel MCP surface and fail closed if discovery is unhealthy."""

from __future__ import annotations

import argparse
import asyncio
import json
import os

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

DEFAULT_REQUIRE_TOOLS = ("time_now", "natal_report_pack", "qimen_ask")


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)


async def _probe(
    *,
    url: str,
    api_key: str,
    require_tools: tuple[str, ...],
    timeout_seconds: float,
) -> tuple[bool, dict[str, object]]:
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else None
    failures: list[str] = []

    async with httpx2.AsyncClient(headers=headers, timeout=timeout_seconds) as http_client:
        async with streamable_http_client(url, http_client=http_client) as (read, write):
            async with ClientSession(read, write) as session:
                init = await asyncio.wait_for(session.initialize(), timeout_seconds)
                server_version = init.server_info.version
                if not server_version:
                    failures.append("serverInfo.version is empty")

                tools = await asyncio.wait_for(session.list_tools(), timeout_seconds)
                names = [tool.name for tool in tools.tools]
                missing = sorted(set(require_tools) - set(names))
                if missing:
                    failures.append(f"missing tools: {missing}")

                result = {
                    "ok": not failures,
                    "url": url,
                    "server_version": server_version,
                    "tool_count": len(names),
                    "tools": names,
                    "failures": failures,
                }
                return not failures, result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--url",
        default=os.environ.get(
            "COUNSEL_MCP_PROBE_URL",
            "http://127.0.0.1:18095/free/mcp",
        ),
    )
    parser.add_argument(
        "--api-key",
        default=os.environ.get("COUNSEL_MCP_PRO_API_KEY", ""),
    )
    parser.add_argument(
        "--require-tool",
        action="append",
        default=list(DEFAULT_REQUIRE_TOOLS),
    )
    parser.add_argument("--timeout-seconds", type=float, default=15)
    args = parser.parse_args()

    try:
        ok, result = asyncio.run(
            _probe(
                url=args.url,
                api_key=args.api_key,
                require_tools=tuple(args.require_tool),
                timeout_seconds=args.timeout_seconds,
            )
        )
    except Exception as exc:
        ok = False
        result = {
            "ok": False,
            "url": args.url,
            "failures": [f"{type(exc).__name__}: {exc}"],
        }

    print(_json(result))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
