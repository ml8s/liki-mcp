"""Natal report pack contract and deterministic aggregation tests."""

import asyncio

import pytest
from pydantic import ValidationError

from counsel.contracts.natal import (
    TOOL_NATAL_REPORT_PACK,
    NatalReportPackInput,
)
from counsel.counsel_mcp import create_counsel_root_mcp
from counsel.natal.tools.natal_judgment import (
    _report_degradations,
    _report_topic_evidence,
)


def _window() -> dict:
    return {
        "scope": "liu_nian",
        "start": {"date": "2026-01-01", "timezone": "Asia/Shanghai"},
        "count": 2,
    }


def test_report_pack_contract_is_a_deterministic_aggregate():
    input_schema = TOOL_NATAL_REPORT_PACK.input_schema
    output_schema = TOOL_NATAL_REPORT_PACK.output_schema
    assert set(input_schema["properties"]) == {"subject", "window", "life_topics"}
    assert set(output_schema["required"]) == {
        "natal_chart_digest",
        "chart",
        "yongshen",
        "natal",
        "years",
        "evidence_index",
        "degradations",
    }
    assert output_schema["properties"]["chart"]["$ref"] == "#/$defs/NatalChartOutput"
    assert output_schema["properties"]["yongshen"]["$ref"] == "#/$defs/SelectedYongShen"
    assert output_schema["properties"]["natal"]["$ref"] == "#/$defs/NatalQueryOutput"
    assert "AnalysisAgeScope" in output_schema["$defs"]
    assert (
        output_schema["$defs"]["NatalQueryOutput"]["required"]
        == ["natal_chart_digest", "bazi", "ziwei", "age_scope"]
    )
    assert "只聚合确定性结果，不生成综合结论" in TOOL_NATAL_REPORT_PACK.description


def test_report_pack_requires_annual_scope():
    arguments = {
        "subject": {
            "standard_time": "1990-05-20T11:49:00+08:00",
            "longitude": 116.4,
            "gender": "male",
        },
        "window": {
            "scope": "liu_yue",
            "start": {"date": "2026-01-01", "time": "12:00", "timezone": "Asia/Shanghai"},
            "count": 1,
        },
        "life_topics": ["career"],
    }
    with pytest.raises(ValidationError, match="liu_nian"):
        NatalReportPackInput.model_validate(arguments)


def test_report_pack_is_registered_on_free_surface():
    tools = asyncio.run(create_counsel_root_mcp().list_tools())
    assert "natal_report_pack" in {tool.name for tool in tools}


def test_evidence_index_groups_ids_without_semantic_merging():
    natal = {
        "bazi": {
            "assertions": [
                {"assertion_id": "career-b1", "life_topics": ["career"]},
                {"assertion_id": "wealth-b1", "life_topics": ["wealth"]},
            ]
        },
        "ziwei": {
            "assertions": [
                {"assertion_id": "career-z1", "life_topics": ["career", "wealth"]}
            ]
        },
    }
    years = [
        {
            "year": 2026,
            "bazi": {"assertions": [{"assertion_id": "career-yb", "life_topics": ["career"]}]},
            "ziwei": {"assertions": []},
        },
        {
            "year": 2027,
            "error": {"code": "ENGINE_UNAVAILABLE", "message": "unavailable"},
        },
    ]
    index = _report_topic_evidence(["career", "wealth"], natal, years)
    assert index == [
        {
            "topic": "career",
            "natal_bazi_assertion_ids": ["career-b1"],
            "natal_ziwei_assertion_ids": ["career-z1"],
            "annual": [
                {
                    "year": 2026,
                    "bazi_assertion_ids": ["career-yb"],
                    "ziwei_assertion_ids": [],
                },
                {
                    "year": 2027,
                    "bazi_assertion_ids": [],
                    "ziwei_assertion_ids": [],
                    "error_code": "ENGINE_UNAVAILABLE",
                },
            ],
        },
        {
            "topic": "wealth",
            "natal_bazi_assertion_ids": ["wealth-b1"],
            "natal_ziwei_assertion_ids": ["career-z1"],
            "annual": [
                {"year": 2026, "bazi_assertion_ids": [], "ziwei_assertion_ids": []},
                {
                    "year": 2027,
                    "bazi_assertion_ids": [],
                    "ziwei_assertion_ids": [],
                    "error_code": "ENGINE_UNAVAILABLE",
                },
            ],
        },
    ]


def test_degradations_only_report_coverage_failures():
    evidence = [
        {
            "topic": "career",
            "natal_bazi_assertion_ids": ["career-b1"],
            "natal_ziwei_assertion_ids": [],
            "annual": [
                {"year": 2026, "bazi_assertion_ids": ["career-yb"], "ziwei_assertion_ids": []}
            ],
        },
        {
            "topic": "wealth",
            "natal_bazi_assertion_ids": [],
            "natal_ziwei_assertion_ids": [],
            "annual": [{"year": 2026, "bazi_assertion_ids": [], "ziwei_assertion_ids": []}],
        },
    ]
    degradations = _report_degradations(
        {"status": "partial"},
        ["career", "wealth"],
        evidence,
        [
            {
                "year": 2027,
                "error": {"code": "ENGINE_UNAVAILABLE", "message": "unavailable"},
            }
        ],
    )
    assert degradations == [
        {
            "code": "YONGSHEN_NOT_RESOLVED",
            "detail": "用神状态为 partial；相关喜忌结论须降级表述。",
        },
        {
            "code": "ANNUAL_YEAR_FAILED",
            "detail": "2027 年流年计算失败，该年应期不可用。",
        },
        {
            "code": "TOPIC_NO_ASSERTIONS",
            "detail": "主题 wealth 在当前请求范围内没有命中断语。",
        },
    ]


def test_minor_report_degrades_adult_topics_without_coverage_noise():
    evidence = [
        {
            "topic": "career",
            "natal_bazi_assertion_ids": [],
            "natal_ziwei_assertion_ids": [],
            "annual": [{"year": 2026, "bazi_assertion_ids": [], "ziwei_assertion_ids": []}],
        },
        {
            "topic": "health",
            "natal_bazi_assertion_ids": ["health-b1"],
            "natal_ziwei_assertion_ids": [],
            "annual": [{"year": 2026, "bazi_assertion_ids": [], "ziwei_assertion_ids": []}],
        },
    ]
    degradations = _report_degradations(
        {"status": "resolved"},
        ["career", "health"],
        evidence,
        [],
        {"withheld_topics": ["career"]},
    )
    assert degradations == [
        {
            "code": "AGE_SCOPE_FILTERED",
            "detail": "主题 career 属成人域；未满 18 岁不输出断语。",
        }
    ]
