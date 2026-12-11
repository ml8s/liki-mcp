"""Current Pydantic tool-contract checks.

The Pydantic models are the only counsel contract source. These tests inspect
the schemas they publish and validate the same values consumed by MCP.
"""


import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import ValidationError

from counsel.contracts import COUNSEL_TOOLS, NATAL_TOOLS

REPO_ROOT = Path(__file__).resolve().parents[2]

CONTRACTS = {contract.name: contract for contract in COUNSEL_TOOLS}
NATAL_FUNCTIONS = {c.name: c.input_schema for c in NATAL_TOOLS}
OPAQUE_CONDITIONALS = ("if", "then", "else", "not")
LEGACY_INPUT_FIELDS = {
    "birth_time": "subject.standard_time",
    "birth_longitude": "subject.longitude",
    "qi_gua_time": "standard_time",
    "qi_gua_longitude": "longitude",
    "qi_ju_time": "standard_time",
    "qi_ju_longitude": "longitude",
    "location": "longitude",
    "place_longitude": "longitude",
    "start_time": "standard_time",
    "casting": "qi_gua.qi_gua_ji_lu",
    "casting_context": "qi_gua.qi_gua_qing_jing",
        "coin_convention": "qi_gua_ji_lu.tong_qian_yue_ding",
    "rounds": "qi_gua_ji_lu.tong_qian_ji_lu",
}


# ── published schema fidelity ────────────────────────────────────────────────

def test_qimen_ask_input_uses_method_branches():
    method = CONTRACTS["qimen_ask"].input_schema["properties"]["method"]
    forms = method["anyOf"]
    assert len(forms) == 10
    assert all(form["additionalProperties"] is False for form in forms)
    scopes: dict[str, int] = {}
    for form in forms:
        scope = form["properties"]["scope"]["const"]
        scopes[scope] = scopes.get(scope, 0) + 1
    assert scopes == {"hour": 3, "day": 3, "quarter": 2, "month": 1, "year": 1}


def test_subject_candidates_input_uses_exact_branches():
    schema = CONTRACTS["subject_candidates"].input_schema
    assert schema["type"] == "object"
    assert "additionalProperties" not in schema
    branches = schema["oneOf"]
    assert len(branches) == 4
    assert all(branch["additionalProperties"] is False for branch in branches)
    assert all(len(branch["required"]) >= 6 for branch in branches)
    assert {
        tuple(sorted(branch["required"]))
        for branch in branches
    } == {
        tuple(sorted([
            "calendar_kind", "recorded_date", "recorded_time",
            "record_timezone", "longitude", "subject_gender",
        ])),
        tuple(sorted([
            "calendar_kind", "recorded_lunar", "recorded_time",
            "record_timezone", "longitude", "subject_gender",
        ])),
        tuple(sorted([
            "calendar_kind", "recorded_date", "recorded_shichen",
            "record_timezone", "longitude", "subject_gender",
        ])),
        tuple(sorted([
            "calendar_kind", "recorded_date", "recorded_time_range",
            "record_timezone", "longitude", "subject_gender",
        ])),
    }


def test_fengshui_input_uses_one_discriminated_branch():
    schema = CONTRACTS["fengshui_ask"].input_schema
    assert schema["type"] == "object"
    assert "additionalProperties" not in schema
    assert len(schema["oneOf"]) == 4
    assert "anyOf" not in schema
    assert {
        branch["properties"]["mode"]["const"]
        for branch in schema["oneOf"]
    } == {"bazhai_chart", "bazhai_layout", "xuankong_chart", "xuankong_liunian"}


def test_top_level_union_inputs_accept_their_documented_branches():
    """A root union has no root properties; branches own exact-field checks."""
    subject = {
        "standard_time": "1990-05-20T11:49:00+08:00",
        "longitude": 116.4,
        "gender": "male",
    }
    cases = {
        "subject_candidates": {
            "calendar_kind": "solar",
            "recorded_date": "1990-05-20",
            "recorded_time": "11:49",
            "record_timezone": "Asia/Shanghai",
            "longitude": 116.4,
            "subject_gender": "male",
        },
        "fengshui_ask": {"mode": "bazhai_chart", "subject": subject},
    }
    for name, arguments in cases.items():
        errors = list(
            Draft202012Validator(
                CONTRACTS[name].input_schema,
                format_checker=FormatChecker(),
            ).iter_errors(arguments)
        )
        assert errors == []


    unknown = dict(cases["subject_candidates"])
    unknown["unexpected"] = True
    errors = list(
        Draft202012Validator(
            CONTRACTS["subject_candidates"].input_schema
        ).iter_errors(unknown)
    )
    assert errors and "unexpected" in errors[0].message


def test_ask_outputs_are_self_contained_readings():
    for name in ("liuyao_ask", "qimen_ask"):
        output = CONTRACTS[name].output_schema["properties"]
        assert {"evidence", "interpretation"} <= set(output)
        if name == "liuyao_ask":
            assert set(output) == {
                "technique", "evidence", "timing_candidates",
                "condition_candidates", "interpretation", "safety_advisory",
            }
            assert "selected_yongshen_context" not in output
            assert "chart_view" not in output
        else:
            assert "scope" in output
        assert "reading_digest" not in output
        assert "case_digest" not in output and "snapshot_digest" not in output
        assert "factors" not in output


def test_liuyao_evidence_facts_are_closed_typed_variants():
    evidence = CONTRACTS["liuyao_ask"].output_schema["properties"]["evidence"]["items"]
    assert evidence["properties"]["source_kind"]["enum"] == ["chart", "analysis"]
    assert evidence["properties"]["layer"]["enum"] == [
        "primary", "secondary", "reference",
    ]
    fact = evidence["properties"]["fact"]
    assert len(fact["anyOf"]) == 13
    assert all(branch["additionalProperties"] is False for branch in fact["anyOf"])
    assert {
        tuple(sorted(branch["properties"]))
        for branch in fact["anyOf"]
    } == {
        ("id", "liu_qin", "yao_wei", "zhi"),
        ("chang_sheng", "liu_qin", "mu_ku", "position", "wang_shuai", "xun_kong", "yue_po"),
        ("entries", "id", "yong_wuxing"),
        ("id", "position", "relations"),
        (
            "advance_retreat", "basis", "changed_break", "changed_void",
            "from_zhi", "id", "position", "return_relation", "to_zhi",
        ),
        ("basis", "ge_ju_kind", "id", "shi_zhen_ge", "yao_wei", "zi_lei"),
        (
            "activated", "basis", "break_count", "complete", "conclusion_scope",
            "day_present", "id", "line_complete", "missing", "month_present",
            "moving_count", "positions", "qualification", "static_count",
            "targets", "void_count", "wuxing", "zhi",
        ),
        ("basis", "id", "left_position", "relations", "right_position", "targets"),
        ("basis", "condition", "id", "kind", "position"),
        (
            "exit_condition", "fei_fu_relation", "flying_gan", "flying_liu_qin",
            "flying_position", "flying_wuxing", "flying_zhi", "gan", "id",
            "liu_qin", "mu_ku", "position", "wuxing", "xun_kong", "yue_po", "zhi",
        ),
        ("gua_name",),
        ("gua_ci", "gua_ming", "yao_ci"),
        ("liu_shou", "position"),
    }


def test_nullable_enum_output_schemas_allow_null_branch():
    """JSON Schema `type` and `enum` combine; constrained null unions stay anyOf."""
    rule = CONTRACTS["qimen_ask"].output_schema["properties"]["scope"]["properties"]["rule"]
    branches = rule["anyOf"]
    enum_branch = next(branch for branch in branches if "enum" in branch)
    null_branch = next(branch for branch in branches if branch.get("type") == "null")
    assert enum_branch["type"] == "string"
    assert enum_branch["enum"]
    assert null_branch == {"type": "null"}
    assert Draft202012Validator(rule).is_valid(None)
    assert Draft202012Validator(rule).is_valid(enum_branch["enum"][0])
    assert not Draft202012Validator(rule).is_valid("not-a-rule")


def test_rfc3339_fixed_offset_dates_are_validated_at_runtime():
    from counsel.contracts.natal import NatalSubjectInput

    schema = (
        CONTRACTS["bazi_yongshen"]
        .input_schema["properties"]["subject"]["properties"]["standard_time"]
    )
    assert schema["type"] == "string"
    assert schema["format"] == "date-time"
    assert schema["pattern"]

    valid = {
        "standard_time": "1990-05-20T11:49:00+08:00",
        "longitude": 116.4,
        "gender": "male",
    }
    assert NatalSubjectInput.model_validate(valid)
    for standard_time in (
        "not-a-date",
        "1990-05-20T11:49:00",
        "1990-05-20 11:49:00+08:00",
        "1990-05-20T11:49:00+0800",
    ):
        with pytest.raises(ValidationError):
            NatalSubjectInput.model_validate({**valid, "standard_time": standard_time})


@pytest.mark.parametrize("name", sorted(CONTRACTS))
def test_published_input_schemas_are_mcp_objects(name):
    """MCP SDK serializes tool arguments only for object input schemas."""
    assert CONTRACTS[name].input_schema.get("type") == "object"


@pytest.mark.parametrize("name", sorted(CONTRACTS))
def test_published_schemas_are_valid_json_schema(name):
    for schema in (CONTRACTS[name].input_schema, CONTRACTS[name].output_schema):
        Draft202012Validator.check_schema(schema)


@pytest.mark.parametrize("name", sorted(CONTRACTS))
def test_published_top_level_fields_have_descriptions(name):
    for schema in (CONTRACTS[name].input_schema, CONTRACTS[name].output_schema):
        for field, value in schema.get("properties", {}).items():
            assert value.get("description"), f"{name}.{field}"


@pytest.mark.parametrize("name", sorted(CONTRACTS))
def test_published_input_schemas_have_no_legacy_fields(name):
    """Schema bootstrapping itself must reject reintroduced wrappers/aliases."""
    violations: list[str] = []

    def walk(path: str, value: object) -> None:
        if not isinstance(value, dict):
            return
        for key, child in value.items():
            if key in LEGACY_INPUT_FIELDS and not (name == "huangli_ask" and key == "event"):
                canonical = LEGACY_INPUT_FIELDS[key]
                violations.append(f"{path}.{key}: use {canonical}")
            walk(f"{path}.{key}", child)

    walk("$", CONTRACTS[name].input_schema)
    assert violations == []


@pytest.mark.parametrize("name", sorted(CONTRACTS))
def test_published_schemas_do_not_ship_conditional_clauses(name):
    """Composition is exposed through anyOf branches, not opaque conditionals."""
    document = json.dumps(CONTRACTS[name].input_schema)
    assert not any(f'"{key}"' in document for key in OPAQUE_CONDITIONALS)


@pytest.mark.parametrize("name", sorted(CONTRACTS))
def test_published_schema_shared_refs_resolve_locally(name):
    for schema in (CONTRACTS[name].input_schema, CONTRACTS[name].output_schema):
        definitions = schema.get("$defs", {})
        refs = []

        def walk(node, refs):
            if isinstance(node, dict):
                if "$ref" in node:
                    refs.append(node["$ref"])
                for value in node.values():
                    walk(value, refs)
            elif isinstance(node, list):
                for value in node:
                    walk(value, refs)

        walk(schema, refs)
        for ref in refs:
            assert ref.startswith("#/$defs/")
            assert ref.rsplit("/", 1)[-1] in definitions


@pytest.mark.parametrize("name", ("natal_query", "natal_liunian_query"))
def test_repeated_natal_side_schemas_share_one_definition(name):
    """The bazi/ziwei projection is semantically one schema, not two inline copies."""
    output = CONTRACTS[name].output_schema
    if name == "natal_query":
        branches = [output["properties"]]
    else:
        branches = [
            branch["properties"]
            for branch in output["properties"]["years"]["items"]["anyOf"]
            if "bazi" in branch.get("properties", {})
        ]
    refs = set()
    for properties in branches:
        bazi = properties["bazi"]
        ziwei = properties["ziwei"]
        assert bazi["$ref"] == ziwei["$ref"]
        assert bazi["$ref"].startswith("#/$defs/")
        refs.add(bazi["$ref"])
    assert len(refs) == 1
    assert next(iter(refs)).rsplit("/", 1)[-1] in output["$defs"]


def test_unique_items_is_projected_and_enforced():
    focus_branches = CONTRACTS["qimen_ask"].input_schema["properties"]["focus"]["anyOf"]
    qimen_yongshen = next(
        branch["properties"]["yong_shen"]
        for branch in focus_branches
        if branch.get("properties", {}).get("yong_shen")
    )
    assert qimen_yongshen["uniqueItems"] is True
    with pytest.raises(ValidationError):
        CONTRACTS["qimen_ask"].input.model_validate(
            {
                "question": "该往哪里推进？",
                "context": {
                    "start": {
                        "date": "2026-10-01", "time": "10:00", "timezone": "Asia/Shanghai"
                    },
                    "longitude": 121.47,
                },
                "focus": {"kind": "yong_shen", "yong_shen": ["生门", "生门"]},
            }
        )


def test_yongshen_contracts_publish_the_typed_core():
    from counsel.contracts.yongshen import SelectedYongShen

    selected_schema = CONTRACTS["bazi_yongshen"].output_schema
    definitions = selected_schema.get("$defs", {})
    assert set(selected_schema["required"]) == set(SelectedYongShen.model_fields)
    choice = selected_schema["properties"]["selected_yongshen"]
    yong_schema = choice["properties"]["yong"]
    yong_definition = definitions[yong_schema["$ref"].rsplit("/", 1)[-1]]
    assert yong_definition["type"] == "string"
    assert set(yong_definition["enum"]) == {"木", "火", "土", "金", "水", "无候选"}
    assert set(choice["required"]) == {"yong", "xi", "ji"}


    naming_schema = CONTRACTS["naming_check"].input_schema
    assert set(naming_schema["properties"]) == {
        "given_names",
        "selected_yongshen",
        "forbidden_chars",
        "required_chars",
    }
    naming_selected_schema = naming_schema["properties"]["selected_yongshen"]
    assert set(naming_selected_schema["required"]) == set(SelectedYongShen.model_fields)

    assert "factors" not in naming_selected_schema["properties"]
    assert "alternatives" not in naming_selected_schema["properties"]
    support_item_sources = selected_schema["properties"]["support_items"]["items"]
    assert {branch["properties"]["source"]["const"] for branch in support_item_sources["anyOf"]} == {
        "facts", "fu_yi", "tiao_hou", "ge_ju", "cong_ge",
    }
    assert "$defs" in selected_schema


def test_naming_contracts_constrain_external_input_and_pool_size():
    character = CONTRACTS["naming_character"].input_schema["properties"]["char"]
    assert character["minLength"] == 1
    assert character["maxLength"] == 1

    pick = CONTRACTS["naming_pick"].input_schema["properties"]
    assert pick["max_chars"]["minimum"] == 1
    assert pick["max_chars"]["maximum"] == 500
    assert pick["max_chars"]["default"] == 100
    pool = CONTRACTS["naming_pick"].output_schema["properties"]["pools"]["items"]
    assert set(pool["required"]) == {
        "wuxing", "char_position", "role", "total_chars", "truncated", "chars"
    }

    compose = CONTRACTS["naming_compose"].input_schema["properties"]
    assert compose["first_chars"]["items"]["minLength"] == 1
    assert compose["first_chars"]["items"]["maxLength"] == 1
    assert compose["second_chars"]["items"]["minLength"] == 1
    assert compose["second_chars"]["items"]["maxLength"] == 1


def test_event_tools_are_not_marked_idempotent():
    expected = {contract.name: contract.annotations for contract in COUNSEL_TOOLS}
    assert expected["liuyao_qigua"] == {
        "readOnlyHint": False,
        "idempotentHint": False,
    }
    assert expected["qimen_ask"] == {
        "readOnlyHint": True,
        "idempotentHint": True,
    }
    assert expected["liuyao_ask"] == {
        "readOnlyHint": True,
        "idempotentHint": True,
    }
    for name, annotations in expected.items():
        if name == "liuyao_qigua":
            continue
        assert annotations == {
            "readOnlyHint": True,
            "idempotentHint": True,
        }, name


def test_yongshen_candidate_state_is_valid_and_empty_is_rejected():
    from counsel.contracts.yongshen import YongShenFuYiSupportItem, YongShenTiaoHouSupportItem

    fu_yi = {
        "source": "fu_yi", "qiang_ruo": "身强", "pattern": "",
        "ri_gan_gen": "month_main", "season": "旺", "yin_bi_shu_liang": 1,
        "yong": "无候选", "xi": "无候选", "ji": "无候选",
    }
    tiao_hou = {
        "source": "tiao_hou", "primary_wuxing": "火", "secondary_wuxing": "无辅调候",
        "secondary_condition": "", "condition_ok": False, "secondary_usable": False,
        "primary_present": False, "primary_visible": False,
        "secondary_present": False, "secondary_visible": False,
        "yong": "无候选",
        "yong_source": "none", "yong_present": False, "yong_visible": False,
        "control_wuxing": "无候选",
    }
    assert YongShenFuYiSupportItem.model_validate(fu_yi).yong == "无候选"
    assert YongShenTiaoHouSupportItem.model_validate(tiao_hou).secondary_wuxing == "无辅调候"

    with pytest.raises(ValidationError):
        YongShenFuYiSupportItem.model_validate({**fu_yi, "yong": ""})
    with pytest.raises(ValidationError):
        YongShenTiaoHouSupportItem.model_validate({**tiao_hou, "secondary_wuxing": ""})




def test_bazi_yongshen_input_uses_resolved_subject():
    subject = CONTRACTS["bazi_yongshen"].input_schema["properties"]["subject"]
    assert set(subject["required"]) == {"standard_time", "longitude", "gender"}
    assert set(subject["properties"]) == {"standard_time", "longitude", "gender"}
    assert subject["properties"]["gender"]["enum"] == ["male", "female"]
    assert subject["properties"]["longitude"]["minimum"] == -180
    assert subject["properties"]["longitude"]["maximum"] == 180


def _resolved_yongshen():
    from counsel.natal.tools.yongshen import resolve_yongshen

    input_path = (
        Path(__file__).resolve().parents[2] / "tests" / "counsel_mingligo_wire_inputs"
        / "wire_inputs" / "bazi_chart_1990.json"
    )
    subject = json.loads(input_path.read_text(encoding="utf-8"))["input"]["subject"]
    from counsel.natal.tools.charts import _bazi_chart

    return resolve_yongshen(_bazi_chart(subject))


def test_real_yongshen_output_conforms_to_the_shared_contract():
    from counsel.contracts.yongshen import SelectedYongShen
    from counsel.natal.tools.yongshen import published_yongshen

    result = _resolved_yongshen()
    published = published_yongshen(result)
    typed = SelectedYongShen.model_validate(published)
    assert typed.selected_yongshen.yong == published["selected_yongshen"]["yong"]
    assert typed.status == published["status"]
    assert "bazi_chart_digest" not in published
    assert "yongshen_digest" not in published
    assert "source" not in published
    assert "confidence" not in published
    assert "known_fields" not in published
    assert "factors" not in published
    assert "alternatives" not in published


@pytest.mark.parametrize(
    "mutation",
    [
        lambda result: result.update(status="maybe"),
        lambda result: result["selected_yongshen"].update(yong="风"),
    ],
)
def test_yongshen_contract_rejects_invalid_core_values(mutation):
    from counsel.contracts.yongshen import SelectedYongShen
    from counsel.natal.tools.yongshen import published_yongshen

    result = published_yongshen(_resolved_yongshen())
    mutation(result)
    with pytest.raises(ValidationError):
        SelectedYongShen.model_validate(result)


def test_registration_publishes_a_copy_of_the_contract_schema():
    """A registered tool must never hand clients (or itself) the cached schema."""
    from mcp.server import MCPServer

    from counsel.mcp_tool_adapter import add_contract_tool

    contract = CONTRACTS["qimen_ask"]
    server = MCPServer(name="probe", version="test")
    add_contract_tool(server, contract, lambda arguments: {})
    registered = server._tool_manager.get_tool("qimen_ask")  # noqa: SLF001 - SDK has no getter
    assert registered is not None
    assert registered.parameters == contract.input_schema
    assert registered.parameters is not contract.input_schema
    registered.parameters["type"] = "mutated"
    assert contract.input_schema["type"] == "object"


# ── natal tool closed-args & topic routing ──────────────────────────────────

def test_product_projection_removes_internal_evidence_only():
    from counsel.contracts.product_projection import DropPath, ProjectionProfile

    full = {
        "subject": {
            "standard_time": "1990-05-20T12:00:00+08:00",
            "longitude": 116.4,
            "gender": "male",
        },
        "bazi": {
            "pillars": {"nian": {"gan": "庚", "zhi": "午", "basis": {"quote": "..."}}},
            "evidence": [{"id": "bazi"}],
        },
        "ziwei": {"evidence": [{"id": "ziwei"}], "shi_er_gong": []},
        "natal_chart_digest": "a" * 64,
    }

    profile = ProjectionProfile(
        name="test.natal-chart",
        drop_paths=(
            DropPath(("bazi", "pillars", "nian", "basis")),
            DropPath(("bazi", "evidence")),
            DropPath(("ziwei", "evidence")),
        ),
    )
    projected = profile.project_value(full)
    assert projected["subject"] == full["subject"]
    assert projected["bazi"]["pillars"]["nian"] == {"gan": "庚", "zhi": "午"}
    assert "evidence" not in projected["bazi"]
    assert "evidence" not in projected["ziwei"]
    assert projected["natal_chart_digest"] == full["natal_chart_digest"]


def test_natal_chart_input_has_one_public_surface():
    properties = CONTRACTS["natal_chart"].input_schema["properties"]
    assert set(properties) == {"subject"}
    assert CONTRACTS["natal_chart"].input_schema["required"] == ["subject"]



def test_natal_tools_have_closed_args():
    required = {
        "bazi_yongshen": ["subject"],
        "natal_query": ["subject", "life_topics"],
        "natal_liunian_query": ["subject", "window", "life_topics"],
    }
    assert set(NATAL_FUNCTIONS) == set(required)
    for name, schema in NATAL_FUNCTIONS.items():
        assert schema["additionalProperties"] is False, name
        assert schema["required"] == required[name], name
        assert schema["type"] == "object", name


def test_natal_topic_enum_is_generated_from_topic_routes():
    routes = json.loads(
        (Path(__file__).resolve().parents[2] / "counsel" / "natal" / "tools" / "topic_routes.json").read_text(encoding="utf-8")
    )
    expected = list(routes["life_topics"])
    for name in ("natal_query", "natal_liunian_query"):
        schema = NATAL_FUNCTIONS[name]["properties"]["life_topics"]
        assert schema["items"]["enum"] == expected, name


def test_natal_topic_routes_are_valid_and_unambiguous():
    from counsel.natal.tools.factor_constants import load_constants

    routes_doc = json.loads(
        (Path(__file__).resolve().parents[2] / "counsel" / "natal" / "tools" / "topic_routes.json").read_text(encoding="utf-8")
    )
    routes = routes_doc["life_topics"]
    domain_config = load_constants()["命理域"]
    natal = set(domain_config["本命规则"])
    annual = set(domain_config["流年规则"]) | set(domain_config["场景别名"])
    decades = {"大运", "大限"}

    domains_by_topic: dict[str, str] = {}
    for topic, route in routes.items():
        assert route["label"]
        assert route["domains"]
        assert all(rule in natal for rule in route["natal_rules"]), topic
        assert all(rule in annual for rule in route["annual_rules"]), topic
        assert all(rule in decades for rule in route["decade_rules"]), topic
        for domain in route["domains"]:
            if topic == "chart_structure":
                continue  # chart_structure 跨域（含旺衰/用神断语领域），不参与唯一性检查
            assert domain not in domains_by_topic, (domain, topic, domains_by_topic[domain])
            domains_by_topic[domain] = topic
