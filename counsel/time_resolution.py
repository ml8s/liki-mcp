"""Counsel-owned civil-to-standard-time resolution.

This is the first backend boundary for time ownership. It deliberately uses the
timezone's standard offset (DST excluded); a complete historical candidate
resolver can replace this implementation without changing the public contract.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from datetime import timezone as utc_timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from counsel.contracts.common import CivilDateTime


def _format_offset(offset: timedelta) -> str:
    total_seconds = int(offset.total_seconds())
    sign = "+" if total_seconds >= 0 else "-"
    total_seconds = abs(total_seconds)
    hours, remainder = divmod(total_seconds, 3600)
    minutes = remainder // 60
    return f"{sign}{hours:02d}:{minutes:02d}"


def resolve_standard_time(value: CivilDateTime) -> str:
    """Resolve civil input to fixed-offset local standard time (no DST)."""
    wall_time = value.time or "12:00"
    if len(wall_time) == 5:
        wall_time += ":00"
    try:
        naive = datetime.strptime(f"{value.date}T{wall_time}", "%Y-%m-%dT%H:%M:%S")
    except ValueError as exc:
        raise ValueError(f"invalid civil date/time: {exc}") from exc
    try:
        zone = ZoneInfo(value.timezone)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(f"unknown IANA timezone: {value.timezone}") from exc

    aware = naive.replace(tzinfo=zone)
    utcoffset = aware.utcoffset() or timedelta()
    dst = aware.dst() or timedelta()
    standard_offset = utcoffset - dst
    if not isinstance(standard_offset, timedelta):
        raise ValueError(f"timezone has no standard offset: {value.timezone}")
    resolved = naive.replace(tzinfo=utc_timezone(standard_offset))
    return resolved.isoformat().replace("+00:00", "Z")
