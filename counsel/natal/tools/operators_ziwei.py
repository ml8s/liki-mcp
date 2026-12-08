"""Ziwei-domain factor operators (宫含/大限宫位).

These operators read from the ziwei chart section of the natal context.
They are distinct from bazi operators in operators_bazi.py — each 术数's
operators form a self-contained set with its own classical provenance.
"""

from counsel.natal.tools.errors import FactorEvaluateError
from counsel.natal.tools.factor_constants import load_constants
from counsel.natal.tools.factor_context import FactorContext
from counsel.natal.tools.factor_semantics import PredicateState
from counsel.natal.tools.factor_tokens import FACTOR_WILDCARD


def _zw_gong_op(base, chart, args):
    """紫微宫位查询：exact match counsel palace projection，Python 不复算星曜条件。"""
    const = load_constants()
    gong_name = args[0]
    star = args[1]
    cond = args[2] if len(args) > 2 else FACTOR_WILDCARD
    palaces = set(const["紫微宫位"]) | {FACTOR_WILDCARD}
    if gong_name not in palaces:
        raise FactorEvaluateError(
            f"宫含宫位无效: {gong_name}; 有效: {sorted(palaces)}"
        )

    if isinstance(chart, FactorContext):
        index = chart.palace_index
    else:
        from counsel.natal.tools.factor_context import PalaceIndex
        ziwei = chart.get("ziwei") or {}
        from counsel.natal.tools.palace_projection import build_palace_facts
        index = PalaceIndex(build_palace_facts(ziwei))

    def hit(kind: str, target: str, star_name: str = "") -> bool:
        return index.hit(gong_name, kind, target, star_name)

    if cond in {"禄", "权", "科", "忌"}:
        target_star = "" if star == FACTOR_WILDCARD else star
        return 1 if hit("si_hua", cond, target_star) else 0
    if star in const.get("紫微星曜特殊值", {}):
        return 1 if hit("special", star) else 0
    if cond in const.get("紫微宫位特殊条件", {}):
        return 1 if hit("special", cond, star) else 0
    if cond in {"庙旺", "落陷"}:
        if star == FACTOR_WILDCARD:
            return 1 if hit("brightness", cond) else 0
        if star == "紫微主星":
            main_stars = index.stars_for(gong_name, "brightness", "紫微主星")
            cond_stars = index.stars_for(gong_name, "brightness", cond)
            return 1 if (main_stars & cond_stars) else 0
        return 1 if hit("brightness", cond, star) else 0
    return 1 if hit("star", star) else 0


def _daxian_op(chart: dict, current_year: int, args) -> "int | str":
    """当前公历年所在的紫微大限宫位；年份缺失不可判定，窗口外不适用。"""
    when, palace = args[0], args[1]
    if when != "当前":
        return PredicateState.UNKNOWN

    if not current_year:
        return PredicateState.UNKNOWN
    steps = chart.get("ziwei_daxian") or []
    if not steps:
        return PredicateState.NOT_APPLICABLE

    selected = next((
        step for step in steps
        if step.get("start_year", 0) <= current_year <= step.get("end_year", 0)
    ), None)
    if selected is None:
        return PredicateState.NOT_APPLICABLE

    value = selected.get("gong", "")
    if palace == FACTOR_WILDCARD:
        return value
    return 1 if value == palace else 0


_ZIWEI_OP_NAMES = frozenset({"宫含", "大限宫位"})


def zw_op(op: str, args, chart: dict, current_year: int = 0):
    """执行紫微域因子算子（读 natal_chart 的 ziwei 段）。"""
    if op == "宫含":
        return _zw_gong_op({}, chart, args)
    if op == "大限宫位":
        return _daxian_op(chart, current_year, args)
    raise FactorEvaluateError(f"未知紫微算子: {op}")
