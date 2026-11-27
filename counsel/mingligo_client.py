"""MingliGo upstream API client.

counsel calls MingliGo domain facts over the REST API (POST /{method}). This
module is pure transport: it decodes input, maps a small set of legacy call
argument shapes to the API wire shape, calls the API, maps responses back to
counsel's stable result shapes, and records metrics. It never produces or
defaults a 命理 fact.
"""

import http.client
import json
import os
import threading
import time
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError

from counsel.build import build_id
from counsel.metrics import observe_mingligo_request

API_TIMEOUT = int(os.environ.get("MINGLIGO_API_TIMEOUT_SECONDS", "30"))
MAX_RETRIES = int(os.environ.get("MINGLIGO_API_MAX_RETRIES", "2"))
RETRYABLE_HTTP_CODES = {408, 429, 500, 502, 503, 504}
HTTP_IDLE_TIMEOUT = float(os.environ.get("COUNSEL_MCP_HTTP_IDLE_TIMEOUT_SECONDS", "55"))
CLIENT_INFO = {"name": "liki-counsel", "version": build_id()}

_HTTP_TRANSPORT: Callable[[urllib.request.Request, int], Any] | None = None
_thread_local = threading.local()


@dataclass(frozen=True)
class _Endpoint:
    origin: tuple[str, str, int]
    path: str

    @property
    def base_url(self) -> str:
        scheme, host, port = self.origin
        default = 443 if scheme == "https" else 80
        authority = host if port == default else f"{host}:{port}"
        return f"{scheme}://{authority}"


class MingligoAPIError(Exception):
    """A terminal MingliGo domain API failure."""

    def __init__(self, message: str, *, kind: str = "", status: int = 0, detail: str = ""):
        super().__init__(message)
        self.kind = kind
        self.status = status
        self.detail = detail


def _endpoint_parts(url: str) -> _Endpoint:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise MingligoAPIError(f"MINGLIGO_API_URL must be an http(s) URL: {url}")
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    path = parsed.path.rstrip("/") or ""
    if parsed.query:
        path = f"{path}?{parsed.query}"
    return _Endpoint((parsed.scheme, parsed.hostname.lower(), port), path)


def _api_url() -> str:
    url = os.environ.get("MINGLIGO_API_URL", "").strip()
    if not url:
        raise MingligoAPIError("MINGLIGO_API_URL is required (e.g. http://127.0.0.1:18082)")
    return url.rstrip("/")


def _new_connection(endpoint: _Endpoint, timeout: float) -> http.client.HTTPConnection:
    scheme, host, port = endpoint.origin
    if scheme == "https":
        return http.client.HTTPSConnection(host, port, timeout=timeout)
    return http.client.HTTPConnection(host, port, timeout=timeout)


def _borrow_connection(endpoint: _Endpoint, timeout: float) -> http.client.HTTPConnection:
    connections = getattr(_thread_local, "connections", None)
    if connections is None:
        connections = {}
        _thread_local.connections = connections
    key = (endpoint.origin, timeout)
    connection = connections.get(key)
    stale = connection is None or getattr(connection, "sock", None) is None
    if not stale:
        last_used = getattr(connection, "last_used", 0.0)
        stale = HTTP_IDLE_TIMEOUT > 0 and time.monotonic() - last_used > HTTP_IDLE_TIMEOUT
    if stale:
        if connection is not None:
            connection.close()
        connection = _new_connection(endpoint, timeout)
        connection.last_used = time.monotonic()
        connections[key] = connection
    return connection


def _release_connection(
    endpoint: _Endpoint, connection: http.client.HTTPConnection,
    response: http.client.HTTPResponse, timeout: float,
) -> None:
    if response.will_close:
        connection.close()
        connections = getattr(_thread_local, "connections", None)
        if connections and connections.get((endpoint.origin, timeout)) is connection:
            del connections[(endpoint.origin, timeout)]
        return
    setattr(connection, "last_used", time.monotonic())


def _discard_connection(endpoint: _Endpoint, connection: http.client.HTTPConnection, timeout: float | None) -> None:
    connection.close()
    connections = getattr(_thread_local, "connections", None)
    if connections and connections.get((endpoint.origin, timeout)) is connection:
        del connections[(endpoint.origin, timeout)]


def _is_auto_casting(params: dict) -> bool:
    """Guard against re-casting an auto (random) qigua on transport retry."""
    if params.get("_auto_cast"):
        return True
    origin = params.get("origin") or params.get("event", {}).get("casting") or {}
    if not isinstance(origin, dict):
        return False
    return origin.get("mode") == "auto" or origin.get("fang_shi") == "auto"


def _api_params(method: str, params: dict) -> dict:
    """Map counsel's stable call arguments to the API wire shape."""
    if method == "liuyao_chart" and "event" in params and "qi_gua" not in params:
        ev = params["event"]
        rec = ev.get("casting") or {}
        ctx = ev.get("casting_context") or {}
        api_rec: dict[str, Any] = {}
        if "mode" in rec: api_rec["fang_shi"] = rec["mode"]
        if "yaos" in rec: api_rec["yao_zhi"] = rec["yaos"]
        if "dong_yao" in rec: api_rec["dong_yao"] = rec["dong_yao"]
        if "coin_convention" in rec: api_rec["tong_qian_yue_ding"] = rec["coin_convention"]
        if "rounds" in rec: api_rec["tong_qian_ji_lu"] = rec["rounds"]
        api_rec.setdefault("yao_xu", rec.get("order", "bottom_up"))
        api_ctx: dict[str, Any] = {}
        if "standard_time" in ctx: api_ctx["shi_jian"] = ctx["standard_time"]
        if "longitude" in ctx: api_ctx["jing_du"] = ctx["longitude"]
        yong = ctx.get("yong_shen") or (ctx.get("focus") or {}).get("qu_yong") or (ctx.get("focus") or {}).get("yong_shen")
        if yong:
            api_ctx["qu_yong"] = yong
        return {"qi_gua": {"qi_gua_ji_lu": api_rec, "qi_gua_qing_jing": api_ctx}}
    if method == "liuyao_qigua" and "casting_context" in params:
        origin = dict(params.get("origin") or {})
        if "mode" in origin and "fang_shi" not in origin:
            origin["fang_shi"] = origin.pop("mode")
        if "yaos" in origin and "yao_zhi" not in origin:
            origin["yao_zhi"] = origin.pop("yaos")
        if "rounds" in origin and "tong_qian_ji_lu" not in origin:
            origin["tong_qian_ji_lu"] = origin.pop("rounds")
        if "coin_convention" in origin and "tong_qian_yue_ding" not in origin:
            origin["tong_qian_yue_ding"] = origin.pop("coin_convention")
        ctx_in = dict(params["casting_context"])
        ctx: dict[str, Any] = {}
        if "standard_time" in ctx_in:
            ctx["shi_jian"] = ctx_in["standard_time"]
        if "longitude" in ctx_in:
            ctx["jing_du"] = ctx_in["longitude"]
        focus = dict(ctx_in.get("focus") or {})
        if "yong_shen" in ctx_in and "qu_yong" not in focus:
            focus["qu_yong"] = ctx_in["yong_shen"]
        if "kind" in focus and focus["kind"] == "yong_shen":
            focus["kind"] = "qu_yong"
        ctx["focus"] = focus
        return {"origin": origin, "qi_gua_qing_jing": ctx}
    return params


def _api_result(method: str, doc: dict) -> dict:
    """Map API domain Views back to counsel's stable result shapes."""
    if method == "liuyao_chart" and "qi_gua" in doc:
        return {"chart": doc.get("chart", {})}
    if method == "liuyao_qigua" and "qi_gua" in doc:
        qg = doc["qi_gua"]
        rec = qg.get("qi_gua_ji_lu") or {}
        ctx = qg.get("qi_gua_qing_jing") or {}
        legacy_ctx = {"standard_time": ctx.get("shi_jian"), "longitude": ctx.get("jing_du")}
        # Transport must not invent a 命理 fact. If the upstream omits qu_yong,
        # omit yong_shen too and let the domain contract surface the omission.
        yong = ctx.get("qu_yong")
        if yong:
            legacy_ctx["yong_shen"] = yong
        return {"event": {"casting": {
            "mode": rec.get("fang_shi"), "order": rec.get("yao_xu"),
            "yaos": rec.get("yao_zhi"), "dong_yao": rec.get("dong_yao"),
            "coin_convention": rec.get("tong_qian_yue_ding"), "rounds": rec.get("tong_qian_ji_lu"),
        }, "casting_context": legacy_ctx}}
    return doc


def _problem_from_body(raw: bytes, status: int, reason: str) -> tuple[str, str]:
    """Extract stable Problem Details fields; never trust detail for control flow."""
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return "", reason
    if not isinstance(doc, dict) or not isinstance(doc.get("type"), str):
        return "", reason
    detail = doc.get("detail")
    return doc["type"], detail if isinstance(detail, str) else ""


def _post_once(method: str, params: dict, retries: int, timeout: float) -> dict:
    body = json.dumps(_api_params(method, params)).encode("utf-8")
    endpoint = _endpoint_parts(_api_url())
    path = f"{endpoint.path}/{method}" if endpoint.path else f"/{method}"
    request = urllib.request.Request(
        endpoint.base_url + path, data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        connection: http.client.HTTPConnection | None = None
        raw = b""
        try:
            if _HTTP_TRANSPORT is not None:
                with _HTTP_TRANSPORT(request, timeout) as response:
                    raw = response.read()
                    status, reason = response.status, response.reason
            else:
                connection = _borrow_connection(endpoint, timeout)
                connection.request(
                    "POST", path, body=body,
                    headers={
                        "Content-Type": "application/json",
                        "Accept": "application/json",
                        "Connection": "keep-alive",
                    },
                )
                response = connection.getresponse()
                raw = response.read()
                status, reason = response.status, response.reason
                _release_connection(endpoint, connection, response, timeout)

            if not 200 <= status < 300:
                kind, detail = _problem_from_body(raw, status, reason)
                error = MingligoAPIError(
                    f"{method}: HTTP {status}: {detail or reason}",
                    kind=kind,
                    status=status,
                    detail=detail,
                )
                if status not in RETRYABLE_HTTP_CODES:
                    raise error
                last_err = error
                continue

            doc = json.loads(raw.decode("utf-8"))
            if not isinstance(doc, dict):
                raise MingligoAPIError(f"{method}: response is not a JSON object")
            return _api_result(method, doc)
        except HTTPError as e:
            kind, detail = _problem_from_body(e.read(), e.code, e.reason)
            error = MingligoAPIError(
                f"{method}: HTTP {e.code}: {detail or e.reason}",
                kind=kind,
                status=e.code,
                detail=detail,
            )
            last_err = error
            if connection is not None:
                _discard_connection(endpoint, connection, None)
            if e.code not in RETRYABLE_HTTP_CODES:
                raise error
        except (http.client.HTTPException, ConnectionError, TimeoutError, OSError) as e:
            last_err = e
            if connection is not None:
                _discard_connection(endpoint, connection, None)
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise MingligoAPIError(f"{method}: invalid JSON response") from e
        if attempt < retries:
            time.sleep(min(0.25 * (2**attempt), 2.0))
    raise MingligoAPIError(f"{method} failed: {last_err}")


def _post(method: str, params: dict, retries: int = 0, timeout: float | None = None) -> dict:
    started = time.monotonic()
    status = "success"
    try:
        return _post_once(method, params, retries, API_TIMEOUT if timeout is None else timeout)
    except MingligoAPIError as error:
        message = str(error)
        if "HTTP 408" in message or "HTTP 429" in message or "HTTP 5" in message or "HTTP Error 5" in message:
            status = "server_error"
        elif "HTTP 4" in message or "HTTP Error 4" in message:
            status = "client_error"
        else:
            status = "transport_or_protocol_error"
        raise
    finally:
        observe_mingligo_request(method, status, time.monotonic() - started)


def call(method: str, params: dict, retries: int = MAX_RETRIES) -> dict:
    """调用 MingliGo 领域事实；返回 {"data": <domain View>}。"""
    if _is_auto_casting(params):
        retries = 0
    return {"data": _post(method, params, retries)}


def server_info(retries: int = 0, timeout: float | None = None) -> dict:
    """Readiness probe: a trivial domain call proves the engine is live."""
    data = _post("time_now", {"timezone": "Asia/Shanghai"}, retries, timeout)
    return {"name": "mingligo-api", "ready": bool(data.get("local_standard_time"))}
