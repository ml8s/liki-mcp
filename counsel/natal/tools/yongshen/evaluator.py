"""Public façade and composition root for the yongshen resolver."""

from .context import YongShenEvaluationError, load_policy
from .context import enrich_facts as _enrich_facts
from .context import normalize_bazi_view as _normalize_bazi_view
from .scoring import apply_derived as _apply_derived
from .selection import apply_then as _apply_then
from .selection import finalize as _finalize
from .selection import select_rule as _select_rule
from .support_items import ge_ju_context as _ge_ju_context
from .support_items import published_yongshen
from .support_items import support_items as _support_items

__all__ = [
    "YongShenEvaluationError",
    "load_policy",
    "published_yongshen",
    "resolve_yongshen",
]


def resolve_yongshen(bazi_chart: dict) -> dict:
    """从 canonical bazi.chart 事实裁决唯一 selected_yongshen。"""
    policy = load_policy()
    facts = _enrich_facts(_normalize_bazi_view(bazi_chart or {}), policy)
    derived = _apply_derived(policy, facts)
    rule = _select_rule(policy, facts, derived)
    result = _apply_then(rule, facts, derived)
    _finalize(result, policy)
    result["ge_ju_context"] = _ge_ju_context(facts, derived, policy)
    result["support_items"] = _support_items(facts, derived, policy)
    result["policy_id"] = policy["policy_id"]
    return result
