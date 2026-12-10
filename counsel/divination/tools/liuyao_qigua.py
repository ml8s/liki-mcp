"""Create or normalize one immutable LiuYao event."""

from __future__ import annotations

import hashlib
import json

from counsel.contracts.common import CivilDateTime
from counsel.mingligo_client import call
from counsel.time_resolution import resolve_standard_time


def _canonical_digest(value: object) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def qigua(**arguments) -> dict:
    """Build the upstream origin/context payload and return the canonical event."""
    origin = arguments["origin"]
    context = arguments["context"]
    focus = arguments["focus"]
    start = CivilDateTime.model_validate(context["start"])
    upstream_payload = {
        "origin": origin,
        "qi_gua_qing_jing": {
            "shi_jian": resolve_standard_time(start),
            "jing_du": context["longitude"],
            "focus": focus,
        },
    }
    data = call("liuyao_qigua", upstream_payload)["data"]
    qi_gua = data["qi_gua"]
    return {
        "event": qi_gua,
        "event_digest": _canonical_digest(qi_gua),
    }
