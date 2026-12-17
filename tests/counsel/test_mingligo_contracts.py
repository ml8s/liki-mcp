"""Lock the synced MingliGo domain contracts and their public projections."""

import asyncio
import hashlib
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from counsel.contracts import COUNSEL_TOOLS
from counsel.contracts.product_projection import (
    ARRAY,
    FENGSHUI_PROFILE,
    HUANGLI_DAYS_PROFILE,
    INTERNAL_FIELD_NAMES,
    NATAL_BOND_PROFILE,
    NATAL_CHART_PROFILE,
    NATAL_FLOW_PROFILE,
    ArrayItem,
)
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
SUBJECT = {
    "standard_time": "1990-05-20T11:49:00+08:00",
    "longitude": 116.4,
    "gender": "male",
}
SECOND_SUBJECT = {
    "standard_time": "1992-08-15T15:30:00+08:00",
    "longitude": 116.4,
    "gender": "female",
}

PROJECTED_TOOLS = {
    "huangli_ask",
    "fengshui_ask",
    "natal_chart",
    "natal_liupan",
    "natal_bond",
}


def path_exists(node, segments, root=None):
    if not segments:
        return True
    if root is None:
        root = node
    if isinstance(node, dict) and "$ref" in node and "properties" not in node:
        target = root
        for part in node["$ref"][2:].split("/"):
            target = target[part]
        return path_exists(target, segments, root)
    if isinstance(node, dict) and "oneOf" in node and "properties" not in node:
        return any(path_exists(branch, segments, root) for branch in node["oneOf"])
    segment, remaining = segments[0], segments[1:]
    if isinstance(segment, ArrayItem):
        return isinstance(node, list) and any(
            path_exists(item, remaining, root) for item in node
        )
    return isinstance(node, dict) and segment in node and path_exists(
        node[segment], remaining, root
    )


def assert_public_result(contract_name, result):
    assert result.is_error is False, (contract_name, result.content)
    errors = list(
        Draft202012Validator(CONTRACTS[contract_name].output_schema).iter_errors(
            result.structured_content
        )
    )
    assert errors == []
    assert len(result.content) == 1
    assert json.loads(result.content[0].text) == result.structured_content
    if contract_name in PROJECTED_TOOLS:
        assert_no_internal_fields(result.structured_content)


def assert_no_internal_fields(node):
    if isinstance(node, dict):
        properties = node.get("properties")
        if isinstance(properties, dict):
            assert not INTERNAL_FIELD_NAMES.intersection(properties)
        for value in node.values():
            assert_no_internal_fields(value)
    elif isinstance(node, list):
        for value in node:
            assert_no_internal_fields(value)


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


def test_snapshot_has_a_unique_canonical_domain_registry():
    registry = DOCUMENT["domain_registry"]
    registry_wire = json.dumps(
        registry,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    assert (
        hashlib.sha256(registry_wire).hexdigest()
        == DOCUMENT["domain_registry_sha256"]
    )
    assert registry["kind"] == "mingligo-domain-registry"
    assert registry["owner"] == "mingligo"
    semantic_ids = [item["semantic_id"] for item in registry["definitions"]]
    assert len(semantic_ids) == len(set(semantic_ids))
    by_id = {item["semantic_id"]: item for item in registry["definitions"]}
    chart = by_id["liki.domain.liuyao.chart"]
    conflict = by_id["liki.domain.liuyao.conflict_signal.facts"]
    assert chart["canonical_key"] == "chart"
    assert "liuyao_chart" in chart["forbidden_aliases"]
    assert conflict["canonical_key"] == "facts"
    assert "guan_xi" in conflict["forbidden_aliases"]


def test_canonical_liuyao_conflict_signal_publishes_facts():
    schema = DOCUMENT["schemas"]["LiuyaoChartOutput"]["properties"]["chart"][
        "properties"
    ]["mao_dun_xin_hao"]["properties"]["signals"]["items"]["properties"]
    assert "facts" in schema
    assert "guan_xi" not in schema


def test_public_liuyao_reading_has_no_conflict_alias():
    assert "guan_xi" not in json.dumps(
        CONTRACTS["liuyao_ask"].output_schema,
        ensure_ascii=False,
    )


@pytest.mark.parametrize(
    ("tool", "component"),
    [
        ("time_now", "TimeNowOutput"),
        ("city_info", "CityInfoOutput"),
        ("subject_candidates", "SubjectCandidatesOutput"),
    ],
)
def test_proxy_outputs_publish_mingligo_components_unchanged(tool, component):
    published = dict(CONTRACTS[tool].output_schema)
    published.pop("description", None)
    assert published == DOCUMENT["schemas"][component]


def test_projection_profiles_are_path_scoped_and_explicit():
    assert HUANGLI_DAYS_PROFILE.drop_paths[0].segments == (
        "days",
        ARRAY,
        "evidence",
    )
    assert FENGSHUI_PROFILE.drop_paths[0].segments == ("data", "evidence")
    assert len(NATAL_CHART_PROFILE.drop_paths) == 17
    assert len(NATAL_BOND_PROFILE.drop_paths) == 3
    assert len(NATAL_FLOW_PROFILE.drop_paths) == 1
    assert NATAL_FLOW_PROFILE.drop_paths[0].optional is True
    assert NATAL_CHART_PROFILE.drop_paths[-1].optional is True


def test_public_fact_schemas_remove_declared_internal_paths_only():
    for tool in PROJECTED_TOOLS:
        assert_no_internal_fields(CONTRACTS[tool].output_schema)

    huangli = CONTRACTS["huangli_ask"].output_schema
    assert not path_exists(
        huangli,
        (
            "days",
            ARRAY,
            "evidence",
        ),
    )
    assert "evidence" not in huangli["properties"]["days"]["items"]["properties"]

    fengshui = CONTRACTS["fengshui_ask"].output_schema
    for drop in FENGSHUI_PROFILE.drop_paths:
        assert not path_exists(fengshui, drop.segments), drop.segments

    chart = CONTRACTS["natal_chart"].output_schema
    for drop in NATAL_CHART_PROFILE.drop_paths:
        assert not path_exists(chart, drop.segments), drop.segments
    assert "pillars" in chart["$defs"]["BaziChartOutput"]["properties"]
    assert "shi_er_gong" in chart["$defs"]["ZiweiChartOutput"]["properties"]

    bond = CONTRACTS["natal_bond"].output_schema
    for drop in NATAL_BOND_PROFILE.drop_paths:
        assert not path_exists(bond, drop.segments), drop.segments

    flow = CONTRACTS["natal_liupan"].output_schema
    for drop in NATAL_FLOW_PROFILE.drop_paths:
        assert not path_exists(flow, drop.segments), drop.segments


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
    assert set(expected.values()) <= set(schema["$defs"])
    assert all(
        len(name) == 12
        for name in set(schema["$defs"]) - set(expected.values())
    )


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


def test_natal_chart_shows_repeated_pillars_through_defs():
    schema = CONTRACTS["natal_chart"].output_schema
    assert "BaziPillar" in schema["$defs"]
    pillar_refs = {
        pillar: schema["$defs"]["BaziChartOutput"]["properties"]["pillars"][
            "properties"
        ][pillar]["$ref"]
        for pillar in ("nian", "yue", "ri", "shi")
    }
    assert pillar_refs == {
        pillar: "#/$defs/BaziPillar"
        for pillar in ("nian", "yue", "ri", "shi")
    }


def test_natal_bond_shows_repeated_palaces_through_defs():
    schema = CONTRACTS["natal_bond"].output_schema
    palace_keys = {
        "ming_gong", "fu_qi_gong", "zi_nv_gong",
        "cai_bo_gong", "fu_de_gong", "guan_lu_gong",
    }
    palace_refs = {
        key: schema["$defs"]["ZiweiBondOutput"]["properties"][key]["$ref"]
        for key in palace_keys
    }
    assert palace_refs == {
        key: "#/$defs/ZiweiBondPalace"
        for key in palace_keys
    }
    side_refs = {
        side: schema["$defs"]["ZiweiBondPalace"]["properties"][side]["$ref"]
        for side in ("a", "b")
    }
    assert side_refs == {
        side: "#/$defs/ZiweiBondPalaceSide"
        for side in ("a", "b")
    }


def test_natal_liupan_shows_repeated_flow_fields_through_defs():
    schema = CONTRACTS["natal_liupan"].output_schema
    shared = {
        "BaziFlowGuanXi",
        "BaziFlowJieXian",
        "BaziFlowLiuQi",
        "BaziFlowRiZhuZuoYong",
        "ZiweiFlowGongWei",
        "ZiweiFlowSiHua",
    }
    assert shared <= set(schema["$defs"])
    for name in ("BaziLiuNianItem", "BaziLiuYueItem", "BaziLiuRiItem", "BaziLiuShiItem"):
        item = schema["$defs"][name]
        assert item["properties"]["guan_xi"]["$ref"] == "#/$defs/BaziFlowGuanXi"
        assert item["properties"]["jie_xian"]["$ref"] == "#/$defs/BaziFlowJieXian"
    for name in ("ZiweiLiuNianItem", "ZiweiLiuYueItem", "ZiweiLiuRiItem", "ZiweiLiuShiItem"):
        item = schema["$defs"][name]
        assert item["properties"]["gong_wei"]["$ref"] == "#/$defs/ZiweiFlowGongWei"
        assert item["properties"]["si_hua"]["$ref"] == "#/$defs/ZiweiFlowSiHua"


def test_mingligo_backed_results_validate_published_contracts():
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
        "natal_chart": {"subject": SUBJECT},
        "natal_liupan": {
            "subject": SUBJECT,
            "window": {
                "scope": "liu_nian",
                "start": {"date": "2026-01-01", "timezone": "Asia/Shanghai"},
                "count": 1,
            },
        },
        "natal_bond": {"subjects": {"a": SUBJECT, "b": SECOND_SUBJECT}},
        "huangli_ask": {
            "event": "travel",
            "window": {
                "scope": "liu_ri",
                "start": {"date": "2026-10-01", "timezone": "Asia/Shanghai"},
                "count": 1,
            },
        },
        "fengshui_ask": {"mode": "bazhai_chart", "subject": SUBJECT},
    }
    server = create_counsel_root_mcp()

    async def call_all():
        return {
            name: await server.call_tool(name, arguments)
            for name, arguments in cases.items()
        }

    for name, result in asyncio.run(call_all()).items():
        assert_public_result(name, result)


@pytest.mark.parametrize(
    "arguments",
    [
        {"mode": "bazhai_chart", "subject": SUBJECT},
        {
            "mode": "bazhai_layout",
            "ming_gua": "坎",
            "men_gua": "坎",
            "master_gua": "坎",
            "stove_gua": "坎",
        },
        {
            "mode": "xuankong_chart",
            "zuo_shan": 0,
            "xiang_shan": 12,
            "start": {
                "date": "2026-10-01",
                "time": "10:00",
                "timezone": "Asia/Shanghai",
            },
        },
        {
            "mode": "xuankong_liunian",
            "zuo_shan": 0,
            "xiang_shan": 12,
            "start": {
                "date": "2026-10-01",
                "time": "10:00",
                "timezone": "Asia/Shanghai",
            },
            "count": 1,
        },
    ],
    ids=("bazhai_chart", "bazhai_layout", "xuankong_chart", "xuankong_liunian"),
)
def test_fengshui_projected_result_validates_every_mode(arguments):
    server = create_counsel_root_mcp()
    result = asyncio.run(server.call_tool("fengshui_ask", arguments))
    assert_public_result("fengshui_ask", result)
    assert not path_exists(result.structured_content, ("data", "evidence"))


@pytest.mark.parametrize(
    "scope",
    ["liu_nian", "liu_yue", "liu_ri", "liu_shi"],
)
def test_natal_liupan_projected_result_validates_every_scope(scope):
    arguments = {
        "subject": SUBJECT,
        "window": {
            "scope": scope,
            "start": {
                "date": "2026-10-01",
                "timezone": "Asia/Shanghai",
                **({"time": "10:00"} if scope == "liu_shi" else {}),
            },
            "count": 1,
            "longitude": 116.4,
        },
    }
    server = create_counsel_root_mcp()
    result = asyncio.run(server.call_tool("natal_liupan", arguments))
    assert_public_result("natal_liupan", result)
    for drop in NATAL_FLOW_PROFILE.drop_paths:
        assert not path_exists(result.structured_content, drop.segments)
