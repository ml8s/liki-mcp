"""Canonical MingliGo contracts and their public product projections."""

from __future__ import annotations

import copy
import json
from functools import cache, lru_cache
from pathlib import Path
from typing import Any

from counsel.contracts.product_projection import (
    FENGSHUI_PROFILE,
    NATAL_BOND_PROFILE,
    NATAL_CHART_PROFILE,
    NATAL_FLOW_PROFILE,
    ProjectionProfile,
)
from counsel.contracts.schema import (
    JSONSchemaContract,
    ProjectedJSONSchemaContract,
)

_SNAPSHOT_PATH = (
    Path(__file__).resolve().parents[2] / "tools" / "mingligo-contract-snapshot.json"
)


@lru_cache(maxsize=1)
def _snapshot() -> dict[str, Any]:
    document = json.loads(_SNAPSHOT_PATH.read_text(encoding="utf-8"))
    if document.get("kind") != "mingligo-contract-snapshot":
        raise RuntimeError(f"invalid MingliGo contract snapshot: {_SNAPSHOT_PATH}")
    if document.get("json_schema_dialect") != "https://json-schema.org/draft/2020-12/schema":
        raise RuntimeError("MingliGo contract snapshot must use JSON Schema 2020-12")
    schemas = document.get("schemas")
    if not isinstance(schemas, dict):
        raise RuntimeError("MingliGo contract snapshot has no schemas")
    return document


@lru_cache(maxsize=1)
def source_identity() -> dict[str, str]:
    document = _snapshot()
    return {
        "source_commit": document["source_commit"],
        "source_sha256": document["source_sha256"],
    }


@cache
def component_schema(component: str) -> dict[str, Any]:
    schemas = _snapshot()["schemas"]
    schema = schemas.get(component)
    if not isinstance(schema, dict):
        raise RuntimeError(f"MingliGo contract snapshot has no schema {component!r}")
    return copy.deepcopy(schema)


def upstream_view(component: str, *, description: str | None = None) -> JSONSchemaContract:
    """Use one canonical MingliGo output component unchanged."""
    return JSONSchemaContract(
        lambda: component_schema(component),
        schema_name=f"MingliGo.{component}",
        description=description,
    )


def projected_upstream_view(
    component: str,
    profile: ProjectionProfile,
    *,
    description: str | None = None,
) -> ProjectedJSONSchemaContract:
    """Publish a typed, path-scoped projection of one canonical component."""
    return ProjectedJSONSchemaContract(
        lambda: component_schema(component),
        profile,
        schema_name=f"Counsel.{component}",
        description=description,
    )


@lru_cache(maxsize=1)
def _fengshui_schema() -> dict[str, Any]:
    modes = (
        ("bazhai_chart", "BazhaiChartOutput"),
        ("bazhai_layout", "BazhaiLayoutOutput"),
        ("xuankong_chart", "XuankongChartOutput"),
        ("xuankong_liunian", "XuankongLiunianOutput"),
    )
    definitions = {
        definition: component_schema(definition) for _, definition in modes
    }
    branches = []
    for mode, definition in modes:
        branches.append(
            {
                "type": "object",
                "additionalProperties": False,
                "required": ["mode", "data"],
                "properties": {
                    "mode": {"const": mode},
                    "data": {"$ref": f"#/$defs/{definition}"},
                },
            }
        )
    return {
        "type": "object",
        "description": "风水确定性领域事实；data 由 mode 选择唯一 canonical View。",
        "oneOf": branches,
        "$defs": definitions,
    }


def fengshui_view() -> ProjectedJSONSchemaContract:
    return ProjectedJSONSchemaContract(
        _fengshui_schema,
        FENGSHUI_PROFILE,
        schema_name="Counsel.fengshui_ask",
        description="风水确定性产品事实；内部推导依据不发布。",
    )


def _definition_ref(definition: str, description: str | None = None) -> dict[str, Any]:
    reference = {"$ref": f"#/$defs/{definition}"}
    if description is not None:
        reference["description"] = description
    return reference



@lru_cache(maxsize=1)
def _natal_chart_schema() -> dict[str, Any]:
    subject = copy.deepcopy(component_schema("BaziChartInput"))["properties"]["subject"]
    ziwei = component_schema("ZiweiChartOutput")
    daxian = copy.deepcopy(ziwei["properties"]["da_xian"])
    bazi = component_schema("BaziChartOutput")
    pillars = copy.deepcopy(bazi["properties"]["pillars"])
    pillar_source = copy.deepcopy(pillars["properties"]["nian"])
    pillar_descriptions = {
        key: value.get("description")
        for key, value in pillars["properties"].items()
    }
    pillars["properties"] = {
        key: _definition_ref("BaziPillar", pillar_descriptions[key])
        for key in ("nian", "yue", "ri", "shi")
    }
    bazi["properties"]["pillars"] = pillars
    return {
        "type": "object",
        "additionalProperties": False,
        "description": "跨体系本命盘 canonical 事实。",
        "required": [
            "subject", "bazi", "ziwei", "ziwei_daxian", "natal_chart_digest",
        ],
        "properties": {
            "subject": subject,
            "bazi": {
                "description": "八字盘面 canonical 事实。",
                "$ref": "#/$defs/BaziChartOutput",
            },
            "ziwei": {
                "description": "紫微盘面 canonical 事实。",
                "$ref": "#/$defs/ZiweiChartOutput",
            },
            "ziwei_daxian": daxian,
            "natal_chart_digest": {
                "type": "string",
                "pattern": "^[a-f0-9]{64}$",
                "description": "完整本命盘事实摘要。",
            },
        },
        "$defs": {
            "BaziPillar": pillar_source,
            "BaziChartOutput": bazi,
            "ZiweiChartOutput": ziwei,
        },
    }


def natal_chart_view() -> ProjectedJSONSchemaContract:
    return ProjectedJSONSchemaContract(
        _natal_chart_schema,
        NATAL_CHART_PROFILE,
        schema_name="Counsel.natal_chart",
        description="跨体系本命盘产品事实；内部推导依据不发布。",
    )


def natal_bond_view() -> ProjectedJSONSchemaContract:
    return ProjectedJSONSchemaContract(
        _natal_bond_schema,
        NATAL_BOND_PROFILE,
        schema_name="Counsel.natal_bond",
        description="跨人合盘产品事实；内部推导依据不发布。",
    )


@lru_cache(maxsize=1)
def _natal_bond_schema() -> dict[str, Any]:
    ziwei = component_schema("ZiweiBondOutput")
    palace_source = copy.deepcopy(ziwei["properties"]["cai_bo_gong"])
    palace_side = copy.deepcopy(palace_source["properties"]["a"])
    palace_descriptions = {
        key: value.get("description")
        for key, value in copy.deepcopy(ziwei["properties"]).items()
    }
    palace_source["properties"] = {
        key: _definition_ref(
            "ZiweiBondPalaceSide",
            value.get("description"),
        )
        for key, value in palace_source["properties"].items()
        if key in {"a", "b"}
    } | {
        key: copy.deepcopy(value)
        for key, value in palace_source["properties"].items()
        if key not in {"a", "b"}
    }
    ziwei["properties"] = {
        key: (
            value
            if key == "jiao_hu_si_hua"
            else _definition_ref("ZiweiBondPalace", palace_descriptions[key])
        )
        for key, value in ziwei["properties"].items()
    }
    return {
        "type": "object",
        "additionalProperties": False,
        "description": "跨人合盘 canonical 事实；关系断语不包含在此事实层。",
        "required": ["bazi", "ziwei"],
        "properties": {
            "bazi": {
                "description": "八字合盘 canonical 事实。",
                "$ref": "#/$defs/BaziBondOutput",
            },
            "ziwei": {
                "description": "紫微合盘 canonical 事实。",
                "$ref": "#/$defs/ZiweiBondOutput",
            },
        },
        "$defs": {
            "BaziBondOutput": component_schema("BaziBondOutput"),
            "ZiweiBondOutput": ziwei,
            "ZiweiBondPalace": palace_source,
            "ZiweiBondPalaceSide": palace_side,
        },
    }


@lru_cache(maxsize=1)
def _flow_schema() -> dict[str, Any]:
    scopes = (
        ("liu_nian", "LiuNian", "BaziLiunianOutput", "ZiweiLiunianOutput"),
        ("liu_yue", "LiuYue", "BaziLiuyueOutput", "ZiweiLiuyueOutput"),
        ("liu_ri", "LiuRi", "BaziLiuriOutput", "ZiweiLiuriOutput"),
        ("liu_shi", "LiuShi", "BaziLiushiOutput", "ZiweiLiushiOutput"),
    )
    bazi_reference = component_schema("BaziLiunianOutput")["properties"]["liu_nian"][
        "items"
    ]
    ziwei_reference = component_schema("ZiweiLiunianOutput")["properties"]["liu_nian"][
        "items"
    ]
    bazi_shared = {
        "gong_li": "BaziFlowGongLi",
        "guan_xi": "BaziFlowGuanXi",
        "jie_xian": "BaziFlowJieXian",
        "liu_qi": "BaziFlowLiuQi",
        "ri_zhu_zuo_yong": "BaziFlowRiZhuZuoYong",
        "shen_sha": "BaziFlowShenSha",
        "fu_yin_fan_yin": "BaziFlowFuYinFanYin",
    }
    ziwei_shared = {
        "gong_wei": "ZiweiFlowGongWei",
        "liu_ming_zhi": "ZiweiFlowLiuMingZhi",
        "liu_qi": "ZiweiFlowLiuQi",
        "ming_gong": "ZiweiFlowMingGong",
        "si_hua": "ZiweiFlowSiHua",
    }
    definitions: dict[str, Any] = {
        definition: copy.deepcopy(bazi_reference["properties"][field])
        for field, definition in bazi_shared.items()
    }
    definitions.update(
        {
            definition: copy.deepcopy(ziwei_reference["properties"][field])
            for field, definition in ziwei_shared.items()
        }
    )

    def shared_property(field: str, definition: str, source: dict[str, Any]):
        property_schema = {"$ref": f"#/$defs/{definition}"}
        description = source["properties"][field].get("description")
        if description is not None:
            property_schema["description"] = description
        return property_schema

    branches: list[dict[str, Any]] = []
    standard_time = component_schema("BaziLiunianInput")["properties"]["standard_time"]
    for scope, label, bazi_component, ziwei_component in scopes:
        bazi_item = copy.deepcopy(
            component_schema(bazi_component)["properties"][scope]["items"]
        )
        ziwei_item = copy.deepcopy(
            component_schema(ziwei_component)["properties"][scope]["items"]
        )
        bazi_name = f"Bazi{label}Item"
        ziwei_name = f"Ziwei{label}Item"
        for field, definition in bazi_shared.items():
            if field in bazi_item["properties"]:
                bazi_item["properties"][field] = shared_property(
                    field, definition, bazi_item
                )
        for field, definition in ziwei_shared.items():
            if field in ziwei_item["properties"]:
                ziwei_item["properties"][field] = shared_property(
                    field, definition, ziwei_item
                )
        definitions[bazi_name] = bazi_item
        definitions[ziwei_name] = ziwei_item
        branches.append(
            {
                "type": "object",
                "additionalProperties": False,
                "required": ["scope", "count", "resolved_standard_time", "periods"],
                "properties": {
                    "scope": {"const": scope},
                    "count": {"type": "integer", "minimum": 1, "maximum": 50},
                    "resolved_standard_time": copy.deepcopy(standard_time),
                    "periods": {
                        "type": "array",
                        "minItems": 1,
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["index", "bazi", "ziwei"],
                            "properties": {
                                "index": {"type": "integer", "minimum": 0},
                                "bazi": {"$ref": f"#/$defs/{bazi_name}"},
                                "ziwei": {"$ref": f"#/$defs/{ziwei_name}"},
                            },
                        },
                    },
                },
            }
        )
    return {
        "type": "object",
        "description": "八字 / 紫微成对流盘 canonical 事实；scope 选择两条序列。",
        "oneOf": branches,
        "$defs": definitions,
    }


def natal_liupan_view() -> ProjectedJSONSchemaContract:
    return ProjectedJSONSchemaContract(
        _flow_schema,
        NATAL_FLOW_PROFILE,
        schema_name="Counsel.natal_liupan",
        description="八字 / 紫微成对流盘产品事实；内部推导依据不发布。",
    )
