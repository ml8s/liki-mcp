"""Counsel MCP surface policies.

Policies decide which published Counsel tools are visible on a surface. They
never own or alter tool behavior.
"""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from functools import cache

FREE_TOOL_NAMES = frozenset({
    "time_now",
    "city_info",
    "subject_candidates",
    "bazi_yongshen",
    "natal_query",
    "natal_liunian_query",
    "natal_report_pack",
    "natal_chart",
    "natal_liupan",
    "natal_bond",
    "naming_surname",
    "naming_pick",
    "naming_character",
    "naming_compose",
    "naming_check",
    "liuyao_qigua",
    "liuyao_ask",
    "qimen_ask",
    "huangli_ask",
    "fengshui_ask",
})

PRO_TOOL_NAMES = FREE_TOOL_NAMES


@dataclass(frozen=True)
class SurfacePolicy:
    name: str
    allowed_tools: frozenset[str]
    requires_api_key: bool


FREE_POLICY = SurfacePolicy(
    name="free",
    allowed_tools=FREE_TOOL_NAMES,
    requires_api_key=False,
)

PRO_POLICY = SurfacePolicy(
    name="pro",
    allowed_tools=PRO_TOOL_NAMES,
    requires_api_key=True,
)


def pro_api_key() -> str:
    """Return the configured pro key; an empty value means fail-closed."""
    return os.environ.get("COUNSEL_MCP_PRO_API_KEY", "").strip()


def authorize_pro_key(supplied: str) -> bool:
    """Return whether the supplied bearer credential matches the pro key."""
    key = pro_api_key()
    if not key:
        return False
    return secrets.compare_digest(supplied.strip(), key)


@cache
def policies() -> dict[str, SurfacePolicy]:
    return {"free": FREE_POLICY, "pro": PRO_POLICY}


__all__ = [
    "FREE_POLICY",
    "FREE_TOOL_NAMES",
    "PRO_POLICY",
    "PRO_TOOL_NAMES",
    "SurfacePolicy",
    "policies",
    "pro_api_key",
    "authorize_pro_key",
]
