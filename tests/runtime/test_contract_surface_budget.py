"""CI-safe budget gate for the published MCP tool surface."""

import asyncio

from counsel.counsel_mcp import create_counsel_root_mcp

TOOL_WIRE_BUDGETS = {
    "time_now": 1_000,
    "city_info": 2_500,
    "subject_candidates": 9_000,
    "bazi_yongshen": 10_000,
    "natal_query": 6_000,
    "natal_liunian_query": 8_000,
    "natal_report_pack": 45_000,
    "natal_chart": 26_000,
    "natal_liupan": 26_000,
    "natal_bond": 16_000,
    "naming_surname": 2_200,
    "naming_pick": 11_000,
    "naming_character": 2_000,
    "naming_compose": 2_000,
    "naming_check": 12_500,
    "liuyao_qigua": 7_500,
    "liuyao_ask": 9_000,
    "qimen_ask": 23_000,
    "huangli_ask": 6_000,
    "fengshui_ask": 14_000,
}
TOTAL_WIRE_BUDGET = 225_000


def test_published_tool_surface_has_stable_count():
    tools = asyncio.run(create_counsel_root_mcp().list_tools())
    assert len(tools) == 20
    assert {tool.name for tool in tools} == set(TOOL_WIRE_BUDGETS)


def test_each_published_tool_has_a_budget_with_headroom():
    tools = asyncio.run(create_counsel_root_mcp().list_tools())
    actual = {
        tool.name: len(tool.model_dump_json(by_alias=True, exclude_none=True).encode())
        for tool in tools
    }
    for name, budget in TOOL_WIRE_BUDGETS.items():
        assert actual[name] <= budget, (name, actual[name], budget)


def test_total_published_tool_surface_has_a_budget_with_headroom():
    tools = asyncio.run(create_counsel_root_mcp().list_tools())
    total = sum(
        len(tool.model_dump_json(by_alias=True, exclude_none=True).encode())
        for tool in tools
    )
    assert total <= TOTAL_WIRE_BUDGET, (total, TOTAL_WIRE_BUDGET)
