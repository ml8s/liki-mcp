"""Regression: MingliGo ten-god states must reach assertion factor evaluation."""

from counsel.natal.tools.factor_semantics import PredicateState
from counsel.natal.tools.factors import evaluate_factors, evaluate_operator
from counsel.natal.tools.operators_natal import (
    _ten_god_states_from_natal_chart,
)


def _chart():
    return {
        "subject": {"gender": "male"},
        "bazi": {
            "pillars": {
                "nian": {"gan": "庚", "zhi": "午"},
                "yue": {"gan": "庚", "zhi": "巳"},
                "ri": {"gan": "乙", "zhi": "酉"},
                "shi": {"gan": "丁", "zhi": "午"},
            },
            "wang_shuai": {
                "shi_shen": [
                    {
                        "shi_shen": "七杀",
                        "wuxing": "金",
                        "transparent": True,
                        "hidden": True,
                        "rooted": True,
                        "timely": False,
                        "count": 2,
                        "strength": "strong",
                    },
                    {
                        "shi_shen": "正官",
                        "wuxing": "金",
                        "transparent": True,
                        "hidden": True,
                        "rooted": True,
                        "timely": False,
                        "count": 2,
                        "strength": "strong",
                    },
                ],
                "wuxing": [
                    {"wuxing": "金", "strength": "strong"},
                ],
            },
        },
        "guan_xi": {"pei_ou_gong": "test"},
        "shen_sha": {"ri_zhi_xiang": "test"},
    }


def test_mingligo_shi_shen_alias_is_indexed_for_factors():
    states = _ten_god_states_from_natal_chart(_chart())
    assert states["七杀"]["transparent"] is True
    assert states["正官"]["rooted"] is True


def test_officer_killing_transparent_and_rooted_factors_hit():
    chart = _chart()
    got = evaluate_factors(
        "male",
        chart,
        factor_names={"官杀透", "官杀得令或有根"},
    )
    assert got["官杀透"] is PredicateState.HIT
    assert got["官杀得令或有根"] is PredicateState.HIT


def test_officer_killing_operator_reads_mingligo_shi_shen_alias():
    got = evaluate_operator(
        "透",
        ["官杀"],
        "male",
        chart=_chart(),
    )
    assert got is PredicateState.HIT
