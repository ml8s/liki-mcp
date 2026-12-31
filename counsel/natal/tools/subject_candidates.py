"""MingliGo-aligned subject_candidates adapter."""

from __future__ import annotations

from counsel import mingligo_client


def _normalize_recorded_shichen(arguments: dict) -> dict:
    """Normalize documented Chinese shichen aliases to MingliGo branches."""
    value = arguments.get("recorded_shichen")
    if not isinstance(value, str):
        return arguments

    normalized = value.strip()
    if normalized in {"早子时", "晚子时", "早子時", "晚子時"}:
        normalized = "子"
    else:
        normalized = normalized.removesuffix("时").removesuffix("時")

    if normalized == value:
        return arguments
    return {**arguments, "recorded_shichen": normalized}


def subject_candidates(**arguments) -> dict:
    """Proxy the MingliGo ``subject_candidates`` API after normalizing aliases.

    The returned candidates remain canonical MingliGo facts, including reasons.
    Counsel only normalizes documented user-facing aliases before proxying.
    """
    arguments = _normalize_recorded_shichen(arguments)
    return mingligo_client.call("subject_candidates", arguments)["data"]
