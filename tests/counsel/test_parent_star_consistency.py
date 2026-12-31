"""Parent-star assertion consistency regressions for #186."""

from counsel.natal.tools.assertion_store import load_rule_table
from counsel.natal.tools.factor_semantics import PredicateState
from counsel.natal.tools.factor_tables import load_factor_rows


def _assertion(rule: str, assertion_id: str) -> dict:
    rows = [
        row
        for row in load_rule_table(rule, required=False)
        if row["id"] == assertion_id
    ]
    assert len(rows) == 1
    return rows[0]


def _factor_groups(factor_id: str) -> list[dict[str, PredicateState]]:
    rows = [row for row in load_factor_rows() if row["因子"] == factor_id]
    assert rows
    return [rows[0]["conds"]]


def test_weak_star_requires_presence_without_root():
    for factor_id, star in (("偏财弱", "偏财"), ("印星弱", "印星")):
        groups = _factor_groups(factor_id)
        assert groups == [
            {
                f"得令[{star}]": PredicateState.MISS,
                f"有根[{star}]": PredicateState.MISS,
                f"现[{star}]": PredicateState.HIT,
            }
        ]


def test_father_state_assertions_are_mutually_exclusive():
    factors = {
        "偏财得地": PredicateState.HIT,
        "偏财旺": PredicateState.HIT,
        "偏财弱": PredicateState.MISS,
        "比劫夺财（财弱）": PredicateState.MISS,
    }
    rows = [
        _assertion("bazi_六亲", assertion_id)
        for assertion_id in ("liu_101", "liu_102", "liu_103")
    ]
    hits = [
        any(
            all(factors.get(factor) == expected for factor, expected in group.items())
            for group in row["约束组"]
        )
        for row in rows
    ]
    assert hits == [True, False, False]


def test_parent_relation_has_one_positive_assertion():
    rows = load_rule_table("bazi_六亲", required=False)
    positives = [
        row
        for row in rows
        if row["领域"] == "家庭"
        and row["事件"] == "父母关系"
        and "父母关系大体正常" in row["结论"]
    ]
    assert [row["id"] for row in positives] == ["liu_302"]
