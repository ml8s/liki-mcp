"""Lock the synced MingliGo domain contracts and their Counsel projections."""

import asyncio
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from counsel.contracts import COUNSEL_TOOLS
from counsel.contracts.product_projection import PRODUCT_DROP_FIELDS
from counsel.contracts.upstream import source_identity
from counsel.counsel_mcp import create_counsel_root_mcp

CONTRACTS = {contract.name: contract for contract in COUNSEL_TOOLS}
SNAPSHOT_PATH = (
    Path(__file__).resolve().parents[2]
    / "tools"
    / "mingligo-contract-snapshot.json"
)
SNAPSHOT = SNAPSHOT_PATH.read_text(encoding="utf-8")
DOCUMENT = json.loads(SNAPSHOT)


def test_snapshot_is_generated_from_json_schema_2020_12():
    assert DOCUMENT["kind"] == "mingligo-contract-snapshot"
    assert DOCUMENT["openapi_version"] == "3.1.0"
    assert (
        DOCUMENT["json_schema_dialect"]
        == "https://json-schema.org/draft/2020-12/schema"
    )
    assert set(source_identity()) == {"source_commit", "source_sha256"}
    assert len(DOCUMENT["schemas"]) >= 51


def test_snapshot_schemas_are_valid():
    for name, schema in DOCUMENT["schemas"].items():
        if name == "Problem":
            continue
        Draft202012Validator.check_schema(schema)
        branches = schema.get("oneOf")
        if isinstance(branches, list) and schema.get("type") == "object":
            assert all(
                branch.get("additionalProperties") is False for branch in branches
            ), name
        else:
            assert schema.get("additionalProperties") is False, name


@pytest.mark.parametrize(
    ("tool", "component"),
    [
        ("time_now", "TimeNowOutput"),
        ("city_info", "CityInfoOutput"),
        ("subject_candidates", "SubjectCandidatesOutput"),
    ],
)
def test_proxy_outputs_publish_mingligo_components_unchanged(tool, component):
    assert CONTRACTS[tool].output_schema == DOCUMENT["schemas"][component]


def test_public_fact_schemas_remove_internal_derivation_fields():
    from counsel.contracts.product_projection import PRODUCT_DROP_FIELDS, project_schema

    tools = (
        "huangli_ask",
        "fengshui_ask",
        "natal_chart",
        "natal_liupan",
        "natal_bond",
    )

    def walk(node):
        if isinstance(node, dict):
            properties = node.get("properties")
            if isinstance(properties, dict):
                assert not PRODUCT_DROP_FIELDS.intersection(properties)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    for tool in tools:
        walk(CONTRACTS[tool].output_schema)
    assert CONTRACTS["huangli_ask"].output_schema == project_schema(
        DOCUMENT["schemas"]["HuangliDaysOutput"]
    )


def test_city_output_describes_the_real_boundary_fact():
    candidates = CONTRACTS["city_info"].output_schema["properties"]["candidates"]
    candidate = candidates["items"]
    assert candidates["minItems"] == 1
    assert set(candidate["properties"]["level"]["enum"]) == {
        "city", "county", "world",
    }
    assert "longitude_range" in candidate["properties"]
    assert set(candidate["properties"]["longitude_range"]["required"]) == {
        "west", "east",
    }


def test_subject_output_uses_the_canonical_fixed_offset_subject():
    subject = (
        CONTRACTS["subject_candidates"]
        .output_schema["properties"]["candidates"]["items"]["properties"]["subject"]
    )
    assert subject["required"] == ["standard_time", "longitude", "gender"]
    assert subject["properties"]["standard_time"]["format"] == "date-time"
    assert "-00:00" not in subject["properties"]["standard_time"]["pattern"]


def test_fengshui_output_uses_one_typed_view_per_mode():
    schema = CONTRACTS["fengshui_ask"].output_schema
    expected = {
        "bazhai_chart": "BazhaiChartOutput",
        "bazhai_layout": "BazhaiLayoutOutput",
        "xuankong_chart": "XuankongChartOutput",
        "xuankong_liunian": "XuankongLiunianOutput",
    }
    assert {
        branch["properties"]["mode"]["const"]: branch["properties"]["data"]["$ref"]
        for branch in schema["oneOf"]
    } == {
        mode: f"#/$defs/{definition}" for mode, definition in expected.items()
    }
    assert set(schema["$defs"]) == set(expected.values())


def test_natal_chart_projects_both_full_canonical_views():
    schema = CONTRACTS["natal_chart"].output_schema
    bazi = schema["$defs"]["BaziChartOutput"]
    ziwei = schema["$defs"]["ZiweiChartOutput"]
    assert {"pillars", "da_yun"} <= set(bazi["properties"])
    assert "shi_er_gong" in ziwei["properties"]
    assert schema["properties"]["subject"] == DOCUMENT["schemas"]["BaziChartInput"][
        "properties"
    ]["subject"]
    assert schema["properties"]["natal_chart_digest"]["pattern"] == "^[a-f0-9]{64}$"


def test_natal_bond_and_flow_outputs_have_no_domain_dicts():
    bond = CONTRACTS["natal_bond"].output_schema
    assert bond["properties"]["bazi"]["$ref"] == "#/$defs/BaziBondOutput"
    assert bond["properties"]["ziwei"]["$ref"] == "#/$defs/ZiweiBondOutput"

    flow = CONTRACTS["natal_liupan"].output_schema
    assert {branch["properties"]["scope"]["const"] for branch in flow["oneOf"]} == {
        "liu_nian", "liu_yue", "liu_ri", "liu_shi",
    }
    for branch in flow["oneOf"]:
        period = branch["properties"]["periods"]["items"]
        assert set(period["properties"]) == {"index", "bazi", "ziwei"}
        assert period["properties"]["bazi"]["$ref"].startswith("#/$defs/Bazi")
        assert period["properties"]["ziwei"]["$ref"].startswith("#/$defs/Ziwei")


def test_mingligo_backed_results_validate_published_contracts():
    subject = {
        "standard_time": "1990-05-20T11:49:00+08:00",
        "longitude": 116.4,
        "gender": "male",
    }
    cases = {
        "time_now": {"timezone": "Asia/Shanghai"},
        "city_info": {"city": "北京", "locale": "zh-Hans"},
        "subject_candidates": {
            "calendar_kind": "solar",
            "recorded_date": "1990-05-20",
            "recorded_time": "11:49",
            "record_timezone": "Asia/Shanghai",
            "longitude": 116.4,
            "subject_gender": "male",
        },
        "natal_chart": {"subject": subject},
        "natal_liupan": {
            "subject": subject,
            "window": {
                "scope": "liu_nian",
                "start": {"date": "2026-01-01", "timezone": "Asia/Shanghai"},
                "count": 1,
            },
        },
        "natal_bond": {
            "subjects": {
                "a": subject,
                "b": {
                    "standard_time": "1992-08-15T15:30:00+08:00",
                    "longitude": 116.4,
                    "gender": "female",
                },
            }
        },
        "huangli_ask": {
            "event": "travel",
            "window": {
                "scope": "liu_ri",
                "start": {"date": "2026-10-01", "timezone": "Asia/Shanghai"},
                "count": 1,
            },
        },
        "fengshui_ask": {"mode": "bazhai_chart", "subject": subject},
    }
    server = create_counsel_root_mcp()

    async def call_all():
        return {
            name: await server.call_tool(name, arguments)
            for name, arguments in cases.items()
        }

    results = asyncio.run(call_all())
    projected_tools = {"huangli_ask", "fengshui_ask", "natal_chart", "natal_liupan", "natal_bond"}

    def walk(node):
        if isinstance(node, dict):
            assert not PRODUCT_DROP_FIELDS.intersection(node)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    for name, result in results.items():
        assert result.is_error is False, (name, result.content)
        schema = CONTRACTS[name].output_schema
        errors = [
            f"{list(error.absolute_path)}: {error.message}"
            for error in Draft202012Validator(schema).iter_errors(
                result.structured_content
            )
        ]
        assert errors == [], name
        if name in projected_tools:
            walk(result.structured_content)
