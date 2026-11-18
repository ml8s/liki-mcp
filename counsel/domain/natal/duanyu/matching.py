"""断语匹配领域 — 真值表匹配 + 因子契约校验。

输入：断语表 + 因子快照。输出：命中的断语条目列表。
本模块只做匹配和 fail-closed 因子校验，不生成因子。
"""

from collections.abc import Mapping
from typing import NamedTuple, TypeAlias

from counsel.domain.natal.models import Assertion, AssertionSnapshot, Rule
from counsel.natal.tools.errors import AssertionRuleError
from counsel.natal.tools.factor_constants import load_constants
from counsel.natal.tools.factor_semantics import PredicateState, validate_published_factor_value

__all__ = ["TableMatchResult", "assert_snapshot_factors", "match_rule", "match_table", "match_table_with_gates"]

RuleTable: TypeAlias = list[Rule]
TableRow: TypeAlias = Mapping | Rule
RuleInput: TypeAlias = list[TableRow]
GATED_RESULT_KEY = "_gated"


class TableMatchResult(NamedTuple):
    """Complete mechanical result: hits plus every assertion blocked by factors."""

    hits: list[dict]
    gated: list[dict[str, str]]


def _value_matches(cond, actual):
    """单约束匹配：不适用/不可判定不命中；命中/没命中使用四态语义。"""
    if actual in (PredicateState.NOT_APPLICABLE, PredicateState.UNKNOWN):
        return False
    if isinstance(actual, PredicateState):
        return actual == cond
    return actual == cond


def _assert_factor_value(assertion_id: str, factor: str, value) -> None:
    """断语因子必须是稳定 FactorValue；null / boolean / 空串 fail closed。"""
    if isinstance(value, PredicateState):
        return
    try:
        validate_published_factor_value(value, where=f"[{assertion_id}/{factor}]")
    except ValueError as exc:
        raise AssertionRuleError(str(exc)) from exc


def _rules(table: list | RuleInput) -> list[Rule]:
    return [row if isinstance(row, Rule) else Rule.from_row(row) for row in table]


def _snapshot(snapshot: Mapping | AssertionSnapshot) -> AssertionSnapshot:
    if isinstance(snapshot, AssertionSnapshot):
        return snapshot
    factors = {key: value for key, value in snapshot.items() if key != "context"}
    return AssertionSnapshot(factors=factors, context=snapshot.get("context") or {})


_EXPECTED_FACTOR_VALIDATED: set = set()


def _validate_expected(rule: Rule, group_number: int, factor: str, expected) -> None:
    # Assertion IDs are the stable domain identity; do not key caches by object identity.
    ekey = (rule.id, group_number, factor)
    if ekey in _EXPECTED_FACTOR_VALIDATED:
        return
    _assert_factor_value(rule.id, factor, expected)
    _EXPECTED_FACTOR_VALIDATED.add(ekey)


def assert_snapshot_factors(assertion_id: str, table: list | RuleInput, snapshot: dict | AssertionSnapshot) -> None:
    """公共 query/yearly 边界：参与断语的因子必须在 snapshot 中存在。

    expected 是表静态数据，首验后跳过；snapshot 值每年变化，每次校验。
    """
    factor_snapshot = _snapshot(snapshot)
    for rule in _rules(table):
        for group_number, group in enumerate(rule.condition_groups, 1):
            for condition in group.conditions:
                if condition.factor not in factor_snapshot.factors:
                    raise AssertionRuleError(f"[{assertion_id}/{group_number}] 断语因子缺失: {condition.factor}")
                _validate_expected(rule, group_number, condition.factor, condition.expected)
                _assert_factor_value(assertion_id, condition.factor, factor_snapshot.factors[condition.factor])


def match_table_with_gates(
    table: list | RuleInput,
    snapshot: dict | AssertionSnapshot,
    exclusive: bool = False,
) -> TableMatchResult:
    """真值表匹配：因子快照 × 断语条件组 → 命中条目（按表序）。

    同一 condition_group 内的条件为 AND，不同 condition_group 为 OR。
    公共入口 match_rule 会先校验所需因子完整；本低层函数只做机械匹配。
    """
    factor_snapshot = _snapshot(snapshot)
    rules = _rules(table)
    hits = []
    gated: list[dict[str, str]] = []
    for rule in rules:
        matched = tuple(
            (group, factor_snapshot.factors)
            for group_number, group in enumerate(rule.condition_groups, 1)
            if group.matches(factor_snapshot.factors)
        )
        if not matched:
            gated.append({"assertion_id": rule.id, "domain": rule.domain})
            continue
        hits.append(Assertion(rule=rule, matched=matched).to_row())
    return TableMatchResult(hits[:1] if exclusive and hits else hits, gated)


def match_table(
    table: list | RuleInput,
    snapshot: dict | AssertionSnapshot,
    exclusive: bool = False,
) -> list:
    """Match only published hits; use match_table_with_gates for audit."""
    return match_table_with_gates(table, snapshot, exclusive).hits


def _validate_rule_factors(rules: RuleTable, factor_snapshot: AssertionSnapshot) -> None:
    """公共断语边界的因子契约：参与条件必须存在且为 FactorValue。

    expected 是表静态数据（同一 rule 模型跨年复用），首验后跳过。
    """
    for rule in rules:
        for group_number, group in enumerate(rule.condition_groups, 1):
            for condition in group.conditions:
                if condition.factor not in factor_snapshot.factors:
                    continue
                _validate_expected(rule, group_number, condition.factor, condition.expected)
                _assert_factor_value(rule.id, condition.factor, factor_snapshot.factors[condition.factor])


def match_rule(rule: str, snapshots: dict, *, skip_validation: bool = False, include_gated: bool = False) -> dict:
    """加载断语表 + 匹配。排盘上下文只参与匹配，不计入因子数。

    bazi/ziwei 表分别匹配各自快照；common 条件在合并后的双盘快照上匹配。
    skip_validation=True 时跳过 _validate_rule_factors（调用方已通过
    assert_snapshot_factors 完成校验，如 yearly_range 年循环内）。
    """
    from .rule_loader import load_rule_models

    models = load_rule_models(rule)
    side_codes = load_constants()["命理侧"]["断言代码"]
    bz_e, zw_e = (models[side] for side in side_codes)
    side_labels = load_constants()["命理侧"]["标签"]
    side_snapshots = {
        side_labels[side]: _snapshot({**snapshots[side_labels[side]], **(snapshots.get("context", {}) or {})})
        for side in side_codes
    }
    bazi_rules = list(bz_e)
    ziwei_rules = list(zw_e)
    if not skip_validation:
        _validate_rule_factors(bazi_rules, side_snapshots[side_labels["bazi"]])
        _validate_rule_factors(ziwei_rules, side_snapshots[side_labels["ziwei"]])
    bazi_result = match_table_with_gates(bazi_rules, side_snapshots[side_labels["bazi"]])
    ziwei_result = match_table_with_gates(ziwei_rules, side_snapshots[side_labels["ziwei"]]) if zw_e else TableMatchResult([], [])
    result = {
        side_labels["bazi"]: bazi_result.hits,
        side_labels["ziwei"]: ziwei_result.hits,
    }
    if include_gated:
        result[GATED_RESULT_KEY] = {
            "bazi": bazi_result.gated,
            "ziwei": ziwei_result.gated,
        }
    return result
