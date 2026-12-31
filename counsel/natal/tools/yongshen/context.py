"""Shared facts, policy identity, and path helpers for yongshen resolution."""

import json
from pathlib import Path
from typing import Any

MISSING = object()
POLICY_PATH = Path(__file__).resolve().parent / "policy.json"
_POLICY_CACHE: dict | None = None
NO_CANDIDATE = "无候选"
NO_SECONDARY = "无辅调候"


class YongShenEvaluationError(ValueError):
    """policy 表达式无法求值。"""


def load_policy() -> dict:
    """Load and validate the table-driven policy once per process."""
    global _POLICY_CACHE
    if _POLICY_CACHE is None:
        policy = json.loads(POLICY_PATH.read_text(encoding="utf-8"))
        from .schema import validate_policy

        validate_policy(policy)
        _POLICY_CACHE = policy
    return _POLICY_CACHE


def get_path(path: str, facts: dict, derived: dict, root: Any = None) -> Any:
    """读取 dotted path。root 非空时用于 select 的 item 作用域。"""
    if not isinstance(path, str) or not path:
        return MISSING
    if root is not None:
        if path.startswith("global."):
            return get_path(path[len("global.") :], facts, derived)
        if path.startswith("item."):
            return walk(root, path[len("item.") :])
        return walk(root, path)
    scope = {**facts, **derived}
    return walk(scope, path)


def walk(value: Any, path: str) -> Any:
    current = value
    for part in path.split("."):
        if current is MISSING:
            return MISSING
        if isinstance(current, dict):
            current = current.get(part, MISSING)
        elif isinstance(current, list) and part.isdigit():
            index = int(part)
            current = current[index] if 0 <= index < len(current) else MISSING
        else:
            return MISSING
    return current


def is_empty(value: Any) -> bool:
    return (
        value is MISSING
        or value is None
        or value == ""
        or value == []
        or value == {}
        or value in (NO_CANDIDATE, NO_SECONDARY)
    )


def length(value: Any) -> int:
    if value is MISSING or value is None:
        return 0
    try:
        return len(value)
    except TypeError:
        return 0


def materialize(value: Any) -> Any:
    """把求值哨兵转成可序列化空值，避免内部对象进入输出。"""
    if value is MISSING:
        return ""
    if isinstance(value, dict):
        return {key: materialize(item) for key, item in value.items()}
    if isinstance(value, list):
        return [materialize(item) for item in value]
    return value


def candidate(value: Any) -> Any:
    """Treat a missing/legacy-empty candidate as an explicit closure value."""
    value = materialize(value)
    return NO_CANDIDATE if value in ("", None) else value


def set_path(target: dict, key: str, value: Any) -> None:
    parts = key.split(".")
    current = target
    for part in parts[:-1]:
        child = current.get(part)
        if not isinstance(child, dict):
            child = {}
            current[part] = child
        current = child
    resolved = materialize(value)
    if key == "selected.yong" and resolved == "":
        resolved = None
    current[parts[-1]] = resolved


def enrich_facts(chart: dict, policy: dict) -> dict:
    """把 MingliGo 事实合并成解释器可读的纯数据视图（不做命理判断）。"""
    fu_yi = chart.get("yong_shen_qu_fa",{}).get("fu_yi") or {}
    tiao_hou = chart.get("yong_shen_qu_fa",{}).get("tiao_hou") or {}
    ge_ju = chart.get("yong_shen_qu_fa",{}).get("ge_ju") or {}
    from counsel.natal.tools.bazi_projection import build_atomic_facts

    atomic = build_atomic_facts(chart)
    counts = fu_yi.get("wuxing_count") or {}
    relations = policy["tables"].get("wuxing_relations") or {}
    day_master_element = atomic.get("day_master_element", "")
    if not day_master_element:
        day_master_element = (chart.get("pillars",{}).get("ri") or {}).get("gan_wuxing", "")

    elements: list[dict] = []
    for item in chart.get("wang_shuai",{}).get("wuxing") or []:
        if not isinstance(item, dict):
            continue
        wuxing = item.get("wuxing", "")
        relation = relations.get(wuxing) or {}
        elements.append(
            {
                **item,
                "count": counts.get(wuxing, 0),
                "is_day_master": wuxing == day_master_element,
                **relation,
            }
        )

    pillars = chart.get("pillars", {}) or {}
    stems = [(pillars.get(pillar) or {}).get("gan", "") for pillar in ("nian", "yue", "ri", "shi")]
    stems = [stem for stem in stems if stem]
    month_zhi = (pillars.get("yue") or {}).get("zhi", "")
    day_master_stem = atomic.get("day_master_stem", "") or (pillars.get("ri") or {}).get("gan", "")
    fu_yi = {
        **fu_yi,
        "season": next((i.get("season", "") for i in chart.get("wang_shuai",{}).get("wuxing") or [] if isinstance(i, dict) and i.get("wuxing") == day_master_element), ""),
    }

    return {
        "fu_yi": fu_yi,
        "tiao_hou": tiao_hou,
        "ge_ju": ge_ju,
        "atomic_facts": atomic,
        "element_states": elements,
        "ten_god_states": [
            item
            for item in (
                chart.get("wang_shuai", {}).get("shi_shen")
                or chart.get("wang_shuai", {}).get("shi_shen_states")
                or []
            )
            if isinstance(item, dict)
        ],
        "wuxing_count": counts,
        "month_zhi": month_zhi,
        "day_master_stem": day_master_stem,
        "day_master_element": day_master_element,
        "stems": stems,
    }


def normalize_bazi_view(chart: dict) -> dict:
    """Normalize MingliGo REST aliases into yongshen policy field names.

    MingliGo's bazi view still publishes 调候 as ``zhu/fu`` and 格局 metadata as
    ``ge_ju_shen_*``. The table-driven policy consumes ``primary/secondary``
    and ``pattern_god_*``. This is a projection boundary, not a rule decision.
    """
    normalized = dict(chart)
    yongshen = dict(normalized.get("yong_shen_qu_fa") or {})

    raw_tiao_hou = dict(yongshen.get("tiao_hou") or {})
    raw_tiao_hou.setdefault("primary", raw_tiao_hou.get("zhu"))
    raw_tiao_hou.setdefault("secondary", raw_tiao_hou.get("fu"))
    raw_tiao_hou.setdefault("primary_wuxing", raw_tiao_hou.get("zhu_yong"))
    raw_tiao_hou.setdefault("secondary_wuxing", raw_tiao_hou.get("fu_yong"))
    yongshen["tiao_hou"] = raw_tiao_hou

    raw_ge_ju = dict(yongshen.get("ge_ju") or {})
    raw_ge_ju.setdefault(
        "pattern_god_ten_god",
        raw_ge_ju.get("ge_ju_shen_shi_shen"),
    )
    source = raw_ge_ju.get("ge_ju_shen_source")
    raw_ge_ju.setdefault(
        "pattern_god_source",
        "main_qi" if source in {"main_qi", "中气"} else source,
    )
    yongshen["ge_ju"] = raw_ge_ju
    normalized["yong_shen_qu_fa"] = yongshen
    return normalized
