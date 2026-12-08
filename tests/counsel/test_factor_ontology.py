import csv

from counsel.natal.tools.factor_ontology import (
    FACTOR_ONTOLOGY_PATH,
    load_factor_ontology,
    validate_factor_ontology_closure,
)
from counsel.natal.tools.factor_sources import load_factor_sources


def test_factor_ontology_is_verified_and_has_no_pending_basis():
    rows = load_factor_ontology()
    assert rows
    assert all(row["review_status"] == "verified" for row in rows)
    assert all(row["basis_kind"] in {"classic", "engine_fact", "school_disclosed"} for row in rows)
    assert all("pending" not in row["basis_kind"] for row in rows)


def test_planned_rows_are_engine_facts_without_factor_side_effects():
    planned = [row for row in load_factor_ontology() if row["coverage_status"] == "planned"]
    assert planned
    assert all(row["basis_kind"] == "engine_fact" for row in planned)
    assert all(row["engine_ref"] and row["basis_quote"] for row in planned)
    assert all(not row["factor_id"] for row in planned)
    assert all("尚未定义因子" in row["review_note"] for row in planned)


def test_implemented_factors_have_bidirectional_closure():
    sources = load_factor_sources()
    ontology = load_factor_ontology()
    validate_factor_ontology_closure(sources, ontology)


def test_classic_liu_po_pairs_match_tonghui_and_exclude_four_pillars():
    rows = {
        row["symbol"]: row
        for row in load_factor_ontology()
        if row["shushi"] == "bazi" and row["family"] == "八字关系"
    }
    classic_pairs = {"子酉", "辰丑", "午卯", "戌未"}
    excluded_pairs = {"寅亥", "申巳"}
    quote = (
        "破煞此煞卯与午，丑与辰，子与酉，未与戌，皆相破。"
        "惟寅申巳亥原破，却三合，故不取。"
        "犯者主少年灾滞，财产耗散，兼身有折伤之灾。"
    )

    for pair in classic_pairs:
        symbol = f"地支相破{pair}"
        row = rows[symbol]
        assert row["coverage_status"] == "implemented"
        assert row["basis_kind"] == "classic"
        assert row["engine_ref"] == "factor_sources:natal"
        assert row["factor_id"] == symbol
        assert row["basis_quote"] == quote

    for pair in excluded_pairs:
        row = rows[f"地支相破{pair}"]
        assert row["coverage_status"] == "planned"
        assert row["basis_kind"] == "engine_fact"
        assert not row["factor_id"]

    sources = load_factor_sources()
    assert {(scope, factor_id) for scope, factor_id in sources if factor_id.startswith("地支相破")} == {
        ("natal", f"地支相破{pair}") for pair in classic_pairs
    }


def test_classic_liu_po_assertions_have_no_excluded_pair_side_effects():
    with open(
        "counsel/natal/tools/assertions/assertion_conditions.csv", encoding="utf-8-sig", newline=""
    ) as fh:
        conditions = list(csv.DictReader(fh))
    classic_factors = {f"地支相破{pair}" for pair in ("子酉", "辰丑", "午卯", "戌未")}
    actual = {row["factor"] for row in conditions if row["factor"].startswith("地支相破")}
    assert actual == classic_factors


def test_known_bazi_relation_and_shensha_gaps_are_registered():
    rows = load_factor_ontology()
    planned = {row["symbol"] for row in rows if row["coverage_status"] == "planned"}
    expected = {
        "天干相冲甲庚", "天干相冲乙辛", "天干相冲丙壬", "天干相冲丁癸",
        "地支暗合寅丑", "地支暗合卯申", "地支暗合午亥", "地支暗合子戌",
        "丧门", "亡神", "吊客", "国印", "大耗", "天厨贵人", "天德合",
        "太极贵人", "德秀贵人", "病符", "福星贵人", "童子煞", "阴差阳错", "飞刃",
    }
    assert expected <= planned


def test_ziwei_zayao_closed_set_is_registered_without_bazi_alias_reuse():
    rows = load_factor_ontology()
    zayao = {
        row["symbol"] for row in rows
        if row["shushi"] == "ziwei" and row["family"] == "紫微杂曜"
    }
    expected = {
        "华盖", "咸池", "孤辰", "寡宿", "破碎", "蜚廉", "龙池", "凤阁",
        "天哭", "天虚", "天空", "天德", "月德", "天姚", "天刑", "阴煞",
        "解神", "天月", "天巫", "台辅", "封诰", "天厨", "天官", "天福",
        "截路", "空亡", "红鸾", "天喜", "三台", "八座", "恩光", "天贵",
        "旬空", "年解", "天才", "天寿", "天伤", "天使",
    }
    assert zayao == expected
    assert all(row["coverage_status"] == "planned" for row in rows if row["family"] == "紫微杂曜")


def test_ziwei_major_star_palace_matrix_is_complete():
    palaces = ["命宫", "兄弟", "夫妻", "子女", "财帛", "疾厄", "迁移", "仆役", "官禄", "田宅", "福德", "父母"]
    stars = ["紫微", "天机", "太阳", "武曲", "天同", "廉贞", "天府", "太阴", "贪狼", "巨门", "天相", "天梁", "七杀", "破军"]
    rows = load_factor_ontology()
    actual = {
        row["symbol"] for row in rows
        if row["shushi"] == "ziwei" and row["family"] == "紫微主星矩阵"
    }
    expected = {
        palace + ("宫" if palace != "命宫" else "") + star
        for palace in palaces
        for star in stars
    }
    assert actual == expected


def test_ontology_csv_has_no_carriage_returns():
    data = open(FACTOR_ONTOLOGY_PATH, "rb").read()
    assert b"\r\n" not in data
