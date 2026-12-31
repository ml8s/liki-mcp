"""六爻事件链 / 奇门 ask MCP wiring tests."""

import asyncio
import json

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import ValidationError

from counsel.contracts import COUNSEL_TOOLS  # noqa: E402
from counsel.contracts.divination.liuyao import (
    LiuyaoChartEvidence,
)
from counsel.counsel_mcp import create_counsel_root_mcp  # noqa: E402
from counsel.divination.tools.divination_rpc import mingligo_data  # noqa: E402
from counsel.divination.tools.liuyao_factors import project_factors  # noqa: E402

LIUYAO_ARGS = {
    "event": {
        "qi_gua_ji_lu": {
            "fang_shi": "yaos", "yao_xu": "bottom_up",
            "yao_zhi": [7, 8, 7, 8, 7, 8], "dong_yao": [],
        },
        "qi_gua_qing_jing": {
            "shi_jian": "2026-10-01T10:00:00+08:00",
            "jing_du": 116.4,
            "qu_yong": "世爻",
        },
    },
}

LIUYAO_COINS_ROUNDS = [
            ["正", "正", "反"],
            ["正", "反", "反"],
            ["反", "反", "反"],
            ["正", "正", "正"],
            ["正", "反", "反"],
            ["正", "正", "反"],
]

QIMEN_ARGS = {
    "question": "测试谈判时机",
    "context": {
        "start": {
            "date": "2026-10-01", "time": "10:00", "timezone": "Asia/Shanghai"
        },
        "longitude": 116.4,
    },
    "method": {"scope": "hour", "school": "zhuanpan", "dingju_method": "chaibu"},
    "focus": {"kind": "matter", "matter": "career"},
}

QIMEN_MISSING_PERSON_ARGS = {
    **QIMEN_ARGS,
    "question": "测试走失方向线索",
    "focus": {"kind": "matter", "matter": "missing_person"},
    "rule": "missing_person",
}


def test_liuyao_ask_returns_self_contained_reading():
    srv = create_counsel_root_mcp()
    got = asyncio.run(srv.call_tool("liuyao_ask", dict(LIUYAO_ARGS))).structured_content
    assert got["technique"] == "liuyao"
    assert set(got) == {
        "technique", "evidence", "timing_candidates", "condition_candidates",
        "interpretation", "safety_advisory",
    }
    assert "reading_digest" not in got
    assert "event" not in got and "chart" not in got and "scope" not in got
    assert got["interpretation"]["headline"]
    assert any(item["layer"] == "primary" for item in got["evidence"])
    assert isinstance(got["timing_candidates"], list)
    assert all(item["source_kind"] for item in got["evidence"])
    assert "used_evidence_ids" not in got["interpretation"]
    assert all("applies" not in item for item in got["condition_candidates"])


def test_liuyao_ask_uses_canonical_mingligo_coins_view():
    """Guard the canonical counsel -> MingliGo coins contract without adapters."""
    srv = create_counsel_root_mcp()
    qigua = mingligo_data("liuyao_qigua", {
        "origin": {
            "fang_shi": "coins",
            "tong_qian_ji_lu": LIUYAO_COINS_ROUNDS,
        },
        "qi_gua_qing_jing": {
            "shi_jian": "2026-10-01T10:00:00+08:00",
            "jing_du": 116.4,
            "focus": {"kind": "matter", "matter": "career"},
        },
    })["qi_gua"]
    got = asyncio.run(
        srv.call_tool("liuyao_ask", {"event": qigua})
    ).structured_content

    assert qigua["qi_gua_ji_lu"]["fang_shi"] == "coins"
    assert qigua["qi_gua_ji_lu"]["tong_qian_yue_ding"] == {"正": 3, "反": 2}
    assert qigua["qi_gua_ji_lu"]["yao_zhi"] == [8, 7, 6, 9, 7, 8]
    assert qigua["qi_gua_ji_lu"]["dong_yao"] == [3, 4]
    for position, round_value in enumerate(qigua["qi_gua_ji_lu"]["tong_qian_ji_lu"], 1):
        assert round_value["position"] == position
        assert round_value["yao_value"] in {6, 7, 8, 9}
        assert round_value["is_dong_yao"] == (round_value["yao_value"] in {6, 9})
    conditions = [item for item in got["condition_candidates"] if item["requires"]]
    assert conditions
    assert all(item["state"] in {"strong", "weak", "conditional"} for item in conditions)
    assert got["interpretation"]["headline"]


def test_liuyao_chart_evidence_matches_mingligo_subject_shape():
    """MingliGo publishes subject/evidence, not legacy id/evidence."""
    item = LiuyaoChartEvidence.model_validate({
        "subject": "liuyao.casting_contract",
        "evidence": {
            "basis_kind": "classic_core",
            "basis_source": "《增删卜易》",
            "basis_quote": "固定卦例证据",
            "review_status": "verified",
        },
    })
    assert item.subject == "liuyao.casting_contract"
    assert item.evidence.review_status == "verified"

    with pytest.raises(ValidationError):
        LiuyaoChartEvidence.model_validate({
            "id": "legacy-id",
            "evidence": {
                "basis_kind": "classic_core",
                "basis_source": "legacy",
                "basis_quote": "legacy",
                "review_status": "verified",
            },
        })


def test_liuyao_projects_canonical_conflict_facts_directly():
    result = project_factors(
        chart={"yong_shen": {"yao_wei": 3}},
        analysis={
            "conflicts": [{
                "id": "relation-conflict",
                "reason": "同一动爻既有克用又有冲用",
                "facts": ["克用", "冲用"],
            }],
        },
    )
    assert result["evidence"]["conflicts"] == [{
        "id": "relation-conflict",
        "reason": "同一动爻既有克用又有冲用",
        "facts": ["克用", "冲用"],
    }]


def test_qimen_ask_returns_self_contained_reading():
    srv = create_counsel_root_mcp()
    result = asyncio.run(srv.call_tool("qimen_ask", dict(QIMEN_ARGS)))
    got = result.structured_content
    contract = next(c for c in COUNSEL_TOOLS if c.name == "qimen_ask")
    errors = list(
        Draft202012Validator(
            contract.output_schema,
            format_checker=FormatChecker(),
        ).iter_errors(got)
    )
    assert errors == []
    assert got["technique"] == "qimen"
    assert "reading_digest" not in got
    assert got["scope"]["focus_value"] == "career"
    assert got["interpretation"]["headline"]
    assert got["evidence"]
    assert isinstance(got["timing_candidates"], list)
    assert all(candidate.get("dates") is not None for candidate in got["timing_candidates"])
    assert all(
        date.get("trigger_date") and date.get("zhi") and date.get("match")
        for candidate in got["timing_candidates"]
        for date in candidate.get("dates", [])
    )
    assert all(item["source_kind"] for item in got["evidence"])
    assert all(item["source_ref"] for item in got["evidence"])
    assert all(item["source_kind"] == "factor" for item in got["evidence"] if item["layer"] != "assertion")
    assert all(item["source_ref"].startswith("factors.") for item in got["evidence"] if item["layer"] != "assertion")
    assert all("ying_qi_kind" in item for item in got["timing_candidates"])
    assert "used_evidence_ids" not in got["interpretation"]
    assert "used_timing_ids" not in got["interpretation"]
    assert all("applies" not in item for item in got["judgment_assertions"])
    assert len(result.content) == 1
    assert json.loads(result.content[0].text) == got


def test_qimen_special_assertion_keeps_evidence_source_and_unique_scope():
    """Exercise the specialized branch that is hidden by ordinary readings."""
    srv = create_counsel_root_mcp()
    result = asyncio.run(
        srv.call_tool("qimen_ask", dict(QIMEN_MISSING_PERSON_ARGS))
    )
    got = result.structured_content
    contract = next(c for c in COUNSEL_TOOLS if c.name == "qimen_ask")
    errors = list(
        Draft202012Validator(
            contract.output_schema,
            format_checker=FormatChecker(),
        ).iter_errors(got)
    )
    assert errors == []
    assert got["special_assertions"]
    assertion_ids = {item["id"] for item in got["special_assertions"]}
    assertions = [item for item in got["evidence"] if item["layer"] == "assertion"]
    assert assertions
    assert all(item["source_kind"] == "assertion" for item in assertions)
    assert {item["source_ref"] for item in assertions} == {
        f"assertion:{assertion_id}" for assertion_id in assertion_ids
    }
    included = got["scope"]["included_domains"]
    assert len(included) == len(set(included))


def test_qimen_ask_compacts_relation_evidence_without_dropping_pairs():
    srv = create_counsel_root_mcp()
    got = asyncio.run(srv.call_tool("qimen_ask", dict(QIMEN_ARGS))).structured_content
    relation = next(
        item for item in got["evidence"]
        if item["source_ref"] == "factors.spirit_star_relations"
    )

    assert isinstance(relation["fact"], list)
    assert relation["fact"]
    pair_count = 0
    for left in relation["fact"]:
        assert {"spirit", "spirit_name", "spirit_palace", "relations"} <= set(left)
        for targets in left["relations"].values():
            pair_count += len(targets)
            for target in targets:
                assert {"star", "palace", "same_palace"} <= set(target)
                assert "gong" not in target
    assert pair_count == 72
