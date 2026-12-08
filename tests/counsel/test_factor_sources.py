import csv

import pytest

from counsel.domain.natal.duanyu.factor_closure import required_natal_factors
from counsel.domain.natal.duanyu.rule_loader import load_rule_tables
from counsel.natal.tools.errors import FactorTableError
from counsel.natal.tools.factor_sources import (
    FACTOR_SOURCES_PATH,
    load_factor_sources,
    reject_heuristic_defaults,
)
from counsel.natal.tools.factor_tables import load_factor_rows, load_liunian_rows


def test_factor_sources_cover_both_tables():
    natal_rows = load_factor_rows()
    liunian_rows = load_liunian_rows()
    sources = load_factor_sources()

    assert {row["因子"] for row in natal_rows} == {
        factor_id for scope, factor_id in sources if scope == "natal"
    }
    assert {row["因子"] for row in liunian_rows} == {
        factor_id for scope, factor_id in sources if scope == "liunian"
    }
    assert all("basis_kind" in row for row in natal_rows + liunian_rows)


def test_cleaned_factors_use_factual_or_verified_names():
    rows = {row["因子"]: row for row in load_factor_rows()}
    assert "官杀有力" not in rows
    assert "官杀得令或有根" in rows
    assert rows["官杀得令或有根"]["basis_kind"] == "engine_fact"

    assert "夫妻宫破" not in rows
    palace = rows["夫妻宫冲刑"]
    assert palace["basis_kind"] == "classic"
    assert palace["basis_source"] == "《子平真诠·论妻子》"
    assert "妻宫有用而坐下刑冲" in palace["basis_quote"]
    assert "夫妻宫被害" not in palace["conds"]


def test_classic_source_has_section_and_quote():
    with open(FACTOR_SOURCES_PATH, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    classics = [row for row in rows if row["basis_kind"] == "classic"]
    assert classics
    assert all("·" in row["basis_source"] and row["basis_quote"] for row in classics)


def test_default_natal_assertions_pass_source_gate():
    tables = list(load_rule_tables("官禄").values())
    assert required_natal_factors(tables)


def test_heuristic_pending_is_rejected_from_default_assertions(monkeypatch):
    factor_id = "待考证因子"
    sources = load_factor_sources()
    monkeypatch.setitem(sources, ("natal", factor_id), {
        "scope": "natal",
        "factor_id": factor_id,
        "shushi": "bazi",
        "basis_kind": "heuristic_pending",
        "basis_source": "pending",
        "basis_quote": "",
        "review_status": "pending",
        "review_note": "测试专用",
    })
    with pytest.raises(FactorTableError, match="heuristic_pending"):
        reject_heuristic_defaults("natal", {factor_id})


def test_no_classic_pending_remaining():
    rows = load_factor_sources().values()
    assert [row for row in rows if row["basis_kind"] == "classic_pending"] == []


def test_half_he_marriage_motion_does_not_claim_unverified_classic():
    with open(
        "counsel/natal/tools/assertions/assertions.csv", encoding="utf-8-sig", newline=""
    ) as fh:
        rows = {row["assertion_id"]: row for row in csv.DictReader(fh)}
    row = rows["ymar_120"]
    assert row["依据"].startswith("引擎结构事实：")
    assert row["经典依据"].startswith("引擎事实：")
    assert "暂不挂接经典断语" in row["经典依据"]
    assert "三命通会" not in row["经典依据"]
    assert "半合有情" not in row["结论"]


def test_folk_shensha_assertions_do_not_claim_sanming():
    with open(
        "counsel/natal/tools/assertions/assertions.csv", encoding="utf-8-sig", newline=""
    ) as fh:
        rows = {row["assertion_id"]: row for row in csv.DictReader(fh)}
    for assertion_id in ("ymar_115", "ymar_116", "sh_312", "sh_313"):
        basis = rows[assertion_id]["经典依据"]
        assert basis.startswith("《果老星宗·神煞总论》驾后神煞")
        assert "《三命通会》" not in basis
        assert "《协纪辨方书》" not in basis
    blood = rows["sh_314"]["经典依据"]
    assert blood.startswith("非经典：")
    assert "民间通书" in blood
    assert "非《三命通会》正篇" in blood


def test_generalized_shensha_assertions_have_exact_sources():
    with open(
        "counsel/natal/tools/assertions/assertions.csv", encoding="utf-8", newline=""
    ) as fh:
        rows = {row["assertion_id"]: row for row in csv.DictReader(fh)}
    exact = {
        "sh_317": ("《三命通会·卷三·论学堂词馆》", "长生乃学堂之正位"),
        "sh_318": ("《三命通会·卷三·论十干禄》", "甲禄寅"),
        "sh_319": ("《三命通会·卷三·论学堂词馆》", "学业精专"),
        "sh_320": ("《三命通会·卷三·论金舆》", "禄前二辰"),
        "sh_321": ("《钦定协纪辨方书·卷五·义例三·月恩》", "阳建所生之干"),
        "sh_322": ("《三命通会·卷三·论劫煞亡神》", "劫在五行绝处"),
        "sh_323": ("《三命通会·卷三·论灾煞》", "冲破将星"),
        "sh_324": ("《三命通会·卷三·论勾绞》", "牵连之义"),
        "sh_325": ("《三命通会·卷三·论勾绞》", "羁绊之名"),
        "sh_326": ("《钦定协纪辨方书·卷五·义例三·四废》", "四时衰谢之辰"),
        "sh_327": ("《三命通会·卷三·论十恶大败》", "吉神相扶"),
    }
    for assertion_id, (source, quote) in exact.items():
        basis = rows[assertion_id]["经典依据"]
        assert source in basis, assertion_id
        assert quote in basis, assertion_id
        assert "神煞取象" not in basis, assertion_id
        assert "《三命通会》/《协纪辨方书》" not in basis, assertion_id


def test_source_csv_has_no_carriage_returns():
    data = open(FACTOR_SOURCES_PATH, "rb").read()
    assert b"\r\n" not in data
