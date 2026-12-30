"""Static checks for the real-surface token and quality benchmark."""

from scripts.benchmark_mcp_surface import (
    SCENARIOS,
    TASK_QUALITY,
    estimate_tokens,
)


def test_scenario_names_are_unique_and_have_quality_checks():
    names = [scenario["name"] for scenario in SCENARIOS]
    assert len(names) == len(set(names))
    assert set(names) == set(TASK_QUALITY)


def test_scenarios_cover_representative_product_tasks():
    assert {
        "time_now",
        "city_resolution",
        "calibration",
        "bazi_yongshen",
        "bazi_unresolved",
        "bazi_career",
        "annual_career",
        "natal_report_pack",
        "chart_fact",
        "day_flow",
        "compatibility",
        "surname_discovery",
        "naming_workflow",
        "liuyao_reading",
        "qimen_decision",
        "huangli_date",
        "fengshui_bazhai",
        "fengshui_xuankong",
    } <= set(TASK_QUALITY)


def test_scenario_steps_cover_every_public_tool():
    used_tools = {
        step["tool"]
        for scenario in SCENARIOS
        for step in scenario["steps"]
    }
    assert used_tools == {
        "time_now", "city_info", "subject_candidates", "bazi_yongshen",
        "natal_query", "natal_liunian_query", "natal_chart", "natal_liupan",
        "natal_report_pack",
        "natal_bond", "naming_surname", "naming_pick", "naming_character",
        "naming_compose", "naming_check", "liuyao_qigua", "liuyao_ask",
        "qimen_ask", "huangli_ask", "fengshui_ask",
    }


def test_scenario_steps_use_known_tools_and_declared_markers():
    known_tools = {
        "time_now", "city_info", "subject_candidates", "bazi_yongshen",
        "natal_query", "natal_liunian_query", "natal_chart", "natal_liupan",
        "natal_report_pack",
        "natal_bond", "naming_surname", "naming_pick", "naming_character",
        "naming_compose", "naming_check", "liuyao_qigua", "liuyao_ask",
        "qimen_ask", "huangli_ask", "fengshui_ask",
    }
    for scenario in SCENARIOS:
        for step in scenario["steps"]:
            assert step["tool"] in known_tools


def test_token_estimator_is_deterministic_and_cjk_aware():
    value = {"text": "事业", "identifier": "natal_query"}
    assert estimate_tokens(value) == estimate_tokens(value)
    assert estimate_tokens({"text": "事业"}) > 2
    assert estimate_tokens({"text": "natal_query"}) > 1
