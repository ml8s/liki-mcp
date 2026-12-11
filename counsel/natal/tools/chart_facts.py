"""Fact-only projections over canonical natal charts and flow charts."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256

from counsel.mingligo_client import MingligoAPIError, call
from counsel.natal.tools.charts import _bazi_chart, _ziwei_chart
from counsel.natal.tools.natal_judgment import _build_natal_chart
from counsel.time_resolution import resolve_standard_time


def _stable_digest(value: object) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(payload.encode("utf-8")).hexdigest()


_EVIDENCE_KEYS = {"basis", "evidence"}


def _without_evidence(value: object) -> object:
    """Project a chart to compact facts while preserving the full-chart digest."""
    if isinstance(value, list):
        return [_without_evidence(item) for item in value]
    if isinstance(value, dict):
        return {
            key: _without_evidence(item)
            for key, item in value.items()
            if key not in _EVIDENCE_KEYS
        }
    return value


def natal_chart(subject: dict, include_evidence: bool = True) -> dict:
    """Subject -> canonical Bazi and Ziwei natal chart facts."""
    result = _build_natal_chart(subject)
    if not include_evidence:
        return _without_evidence(result)
    return result


_ATOMIC_METHODS = {
    "liu_nian": ("bazi_liunian", "ziwei_liunian"),
    "liu_yue": ("bazi_liuyue", "ziwei_liuyue"),
    "liu_ri": ("bazi_liuri", "ziwei_liuri"),
    "liu_shi": ("bazi_liushi", "ziwei_liushi"),
}


def _flow_side(technique: str, subject: dict, window, resolved_standard_time: str) -> list:
    """Prefer the aggregate liupan contract; fall back to current atomic API."""
    aggregate = f"{technique}_liupan"
    params = {
        "scope": window.scope,
        "subject": subject,
        "standard_time": resolved_standard_time,
        "count": window.count,
    }
    requires_longitude = (
        technique == "bazi" and window.scope in {"liu_ri", "liu_shi"}
    ) or (
        technique == "ziwei" and window.scope == "liu_shi"
    )
    if requires_longitude and window.longitude is not None:
        params["longitude"] = window.longitude

    try:
        data = call(aggregate, params)["data"]
    except MingligoAPIError as exc:
        if exc.status != 404:
            raise
        method = _ATOMIC_METHODS[window.scope][0 if technique == "bazi" else 1]
        atomic_params = {
            key: value for key, value in params.items() if key != "scope"
        }
        data = call(method, atomic_params)["data"]

    items = data.get(window.scope) if isinstance(data, dict) else None
    if not isinstance(items, list) or len(items) != window.count:
        actual = "non-list" if not isinstance(items, list) else str(len(items))
        raise ValueError(
            f"{technique}_{window.scope}: expected {window.count} periods, got {actual}"
        )
    return items


def natal_liupan(subject: dict, window) -> dict:
    """Subject + flow window -> paired Bazi and Ziwei flow-chart facts only."""
    resolved_standard_time = resolve_standard_time(window.start)

    with ThreadPoolExecutor(max_workers=2) as executor:
        bazi_future = executor.submit(
            _flow_side,
            "bazi",
            subject,
            window,
            resolved_standard_time,
        )
        ziwei_future = executor.submit(
            _flow_side,
            "ziwei",
            subject,
            window,
            resolved_standard_time,
        )
        bazi_periods = bazi_future.result()
        ziwei_periods = ziwei_future.result()

    periods = [
        {"index": index, "bazi": bazi, "ziwei": ziwei}
        for index, (bazi, ziwei) in enumerate(zip(bazi_periods, ziwei_periods, strict=True))
    ]
    return {
        "scope": window.scope,
        "count": window.count,
        "resolved_standard_time": resolved_standard_time,
        "periods": periods,
    }


def natal_bond(subjects) -> dict:
    """Two subjects -> Bazi and Ziwei cross-chart facts only."""
    with ThreadPoolExecutor(max_workers=2) as executor:
        bazi_future = executor.submit(
            call,
            "bazi_bond",
            {"a": {"subject": subjects.a.model_dump()}, "b": {"subject": subjects.b.model_dump()}},
        )
        ziwei_future = executor.submit(
            call,
            "ziwei_bond",
            {"a": {"subject": subjects.a.model_dump()}, "b": {"subject": subjects.b.model_dump()}},
        )
        bazi = bazi_future.result()["data"]
        ziwei = ziwei_future.result()["data"]

    return {"bazi": bazi, "ziwei": ziwei}


def stable_digest(value: object) -> str:
    """Canonical JSON digest used by fact/event envelopes."""
    return _stable_digest(value)


# Keep the direct chart helpers importable for fact adapters and tests.
__all__ = ["natal_bond", "natal_chart", "natal_liupan", "stable_digest", "_bazi_chart", "_ziwei_chart"]
