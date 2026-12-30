"""Product closure and fact/assertion boundary checks."""

import json
import pathlib

import pytest
from pydantic import ValidationError

from counsel.contracts import COUNSEL_TOOLS
from counsel.contracts.common import CivilDateTime, FlowWindow
from counsel.contracts.schema import ToolContract
from counsel.time_resolution import resolve_standard_time

CONTRACTS = {contract.name: contract for contract in COUNSEL_TOOLS}
EXPECTED_TOOLS = {
    "time_now",
    "city_info",
    "subject_candidates",
    "bazi_yongshen",
    "natal_query",
    "natal_liunian_query",
    "natal_report_pack",
    "natal_chart",
    "natal_liupan",
    "natal_bond",
    "naming_surname",
    "naming_pick",
    "naming_character",
    "naming_compose",
    "naming_check",
    "liuyao_qigua",
    "liuyao_ask",
    "qimen_ask",
    "huangli_ask",
    "fengshui_ask",
}
FACT_METHODS = ("natal_chart", "natal_liupan", "natal_bond")
ASSERTION_METHODS = ("natal_query", "natal_liunian_query")


def test_public_surface_is_the_closed_business_set():
    assert {contract.name for contract in COUNSEL_TOOLS} == EXPECTED_TOOLS


def test_tool_catalog_declares_one_mcp_product():
    catalog = json.loads(
        (pathlib.Path(__file__).resolve().parents[2] / "tools" / "mcp-tool-catalog.json").read_text(
            encoding="utf-8"
        )
    )
    assert set(catalog["servers"]) == {"counsel"}
    assert set(catalog["servers"]["counsel"]) == {"tools"}
    assert set(catalog["servers"]["counsel"]["tools"]) == EXPECTED_TOOLS


@pytest.mark.parametrize("name", FACT_METHODS)
def test_fact_methods_do_not_publish_assertions(name):
    output = CONTRACTS[name].output_schema
    roots = output.get("oneOf", [output])
    assert roots
    for root in roots:
        properties = root.get("properties", {})
        assert "assertions" not in properties
        assert "counts" not in properties
        assert "gated_assertion_ids" not in properties
        assert "classic_basis" not in properties


@pytest.mark.parametrize("name", ASSERTION_METHODS)
def test_assertion_methods_have_query_semantics(name):
    assert name.endswith("_query")
    text = json.dumps(CONTRACTS[name].output_schema)
    assert "assertion" in text


def test_liuyao_qigua_is_the_only_event_creating_tool():
    assert CONTRACTS["liuyao_qigua"].annotations == {
        "readOnlyHint": False,
        "idempotentHint": False,
    }
    assert CONTRACTS["liuyao_ask"].annotations["idempotentHint"] is True


def test_flow_window_unifies_period_scopes():
    schema = CONTRACTS["natal_liupan"].input_schema["properties"]["window"]
    assert set(schema["properties"]["scope"]["enum"]) == {
        "liu_nian", "liu_yue", "liu_ri", "liu_shi"
    }
    with pytest.raises(ValidationError, match="query-site longitude"):
        FlowWindow.model_validate({
            "scope": "liu_ri",
            "start": {"date": "2026-10-01", "timezone": "Asia/Shanghai"},
            "count": 1,
        })
    with pytest.raises(ValidationError, match="start.time"):
        FlowWindow.model_validate({
            "scope": "liu_shi",
            "start": {"date": "2026-10-01", "timezone": "Asia/Shanghai"},
            "count": 1,
            "longitude": 116.4,
        })


def test_event_context_requires_an_instant():
    from counsel.contracts.common import EventContext

    with pytest.raises(ValidationError, match="start.time"):
        EventContext.model_validate({
            "start": {"date": "2026-10-01", "timezone": "Asia/Shanghai"},
            "longitude": 116.4,
        })
    value = EventContext.model_validate({
        "start": {"date": "2026-10-01", "time": "10:00", "timezone": "Asia/Shanghai"},
        "longitude": 116.4,
    })
    assert value.start.time == "10:00"


def test_natal_chart_output_is_typed_and_digest_locked():
    output = CONTRACTS["natal_chart"].output_schema
    bazi = output["$defs"]["BaziChartOutput"]
    ziwei = output["$defs"]["ZiweiChartOutput"]
    assert "pillars" in bazi["properties"]
    assert "da_yun" in bazi["properties"]
    assert "shi_er_gong" in ziwei["properties"]
    assert "da_xian" in ziwei["properties"]
    assert output["properties"]["subject"]["properties"]["standard_time"]["format"] == "date-time"
    assert output["properties"]["natal_chart_digest"]["pattern"] == "^[a-f0-9]{64}$"


def test_natal_liupan_normalizes_paired_periods(monkeypatch):
    from counsel.contracts.common import FlowWindow
    from counsel.natal.tools.chart_facts import natal_liupan

    def fake_call(method, params, *args, **kwargs):
        assert params["count"] == 2
        assert params["subject"]["gender"] == "male"
        if method == "bazi_liuri":
            return {"data": {"liu_ri": [{"bazi": 0}, {"bazi": 1}]}}
        if method == "ziwei_liuri":
            return {"data": {"liu_ri": [{"ziwei": 0}, {"ziwei": 1}]}}
        raise AssertionError(f"unexpected method: {method}")

    monkeypatch.setattr("counsel.natal.tools.chart_facts.call", fake_call)
    result = natal_liupan(
        {"standard_time": "1990-05-20T11:49:00+08:00", "longitude": 116.4, "gender": "male"},
        FlowWindow.model_validate({
            "scope": "liu_ri",
            "start": {"date": "2026-10-01", "timezone": "Asia/Shanghai"},
            "count": 2,
            "longitude": 116.4,
        }),
    )
    assert result["periods"] == [
        {"index": 0, "bazi": {"bazi": 0}, "ziwei": {"ziwei": 0}},
        {"index": 1, "bazi": {"bazi": 1}, "ziwei": {"ziwei": 1}},
    ]


def test_civil_time_backend_resolution_uses_standard_offset():
    value = CivilDateTime(date="2026-10-01", timezone="Asia/Shanghai")
    assert resolve_standard_time(value) == "2026-10-01T12:00:00+08:00"
    value = CivilDateTime(date="2026-10-01", time="10:00", timezone="Asia/Shanghai")
    assert resolve_standard_time(value) == "2026-10-01T10:00:00+08:00"


def test_unified_tool_contracts_are_all_objects():
    for name, contract in CONTRACTS.items():
        assert isinstance(contract, ToolContract)
        assert contract.input_schema.get("type") == "object", name


def test_liunian_query_requires_unified_window():
    from counsel.contracts.natal import LiunianQueryInput

    subject = {
        "standard_time": "1990-05-20T11:49:00+08:00",
        "longitude": 116.4,
        "gender": "male",
    }
    query = LiunianQueryInput.model_validate({
        "subject": subject,
        "window": {
            "scope": "liu_nian",
            "start": {"date": "2026-01-01", "timezone": "Asia/Shanghai"},
            "count": 10,
        },
        "life_topics": ["career"],
    })
    assert query.window.scope == "liu_nian"
    assert query.window.count == 10
def test_qimen_supports_unified_event_context():
    from counsel.contracts.divination.qimen import QimenAskInput

    value = QimenAskInput.model_validate({
        "question": "测试谈判时机",
        "context": {
            "start": {
                "date": "2026-10-01",
                "time": "10:00",
                "timezone": "Asia/Shanghai",
            },
            "longitude": 116.4,
        },
        "method": {"scope": "hour", "school": "zhuanpan", "dingju_method": "chaibu"},
        "focus": {"kind": "matter", "matter": "career"},
    })
    assert value.context.start.time == "10:00"
    assert value.context.longitude == 116.4
