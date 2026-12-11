"""Canonical MingliGo contract projections used by Counsel MCP tools.

MingliGo owns these schemas. The checked-in snapshot is generated from
MingliGo's OpenAPI document; the same component schema is used for publication
and runtime validation. Product envelopes are explicit, closed compositions of
those canonical views.
"""

from __future__ import annotations

import copy
import json
from functools import cache, lru_cache
from pathlib import Path
from typing import Any

from counsel.contracts.schema import JSONSchemaContract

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


@lru_cache(maxsize=1)
def _fengshui_schema() -> dict[str, Any]:
    modes = (
        ("bazhai_chart", "BazhaiChartOutput"),
        ("bazhai_layout", "BazhaiLayoutOutput"),
        ("xuankong_chart", "XuankongChartOutput"),
        ("xuankong_liunian", "XuankongLiunianOutput"),
    )
    definitions = {definition: component_schema(definition) for _, definition in modes}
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


def fengshui_view() -> JSONSchemaContract:
    return JSONSchemaContract(_fengshui_schema, schema_name="Counsel.fengshui_ask")


def _evidence_optional(schema: dict[str, Any]) -> dict[str, Any]:
    """Accept both full and Counsel's compact evidence projection."""
    if isinstance(schema, dict):
        required = schema.get("required")
        if isinstance(required, list):
            schema["required"] = [
                key for key in required if key not in {"basis", "evidence"}
            ]
            if not schema["required"]:
                schema.pop("required")
        for key in ("properties",):
            if isinstance(schema.get(key), dict):
                for value in schema[key].values():
                    _evidence_optional(value)
        for key in ("items", "additionalProperties", "contains", "not", "if", "then", "else"):
            if key in schema:
                _evidence_optional(schema[key])
        for key in ("allOf", "anyOf", "oneOf", "prefixItems"):
            if isinstance(schema.get(key), list):
                for value in schema[key]:
                    _evidence_optional(value)
    elif isinstance(schema, list):
        for value in schema:
            _evidence_optional(value)
    return schema


@lru_cache(maxsize=1)
def _natal_chart_schema() -> dict[str, Any]:
    bazi = _evidence_optional(component_schema("BaziChartOutput"))
    ziwei = _evidence_optional(component_schema("ZiweiChartOutput"))
    subject = copy.deepcopy(component_schema("BaziChartInput"))["properties"]["subject"]
    daxian = copy.deepcopy(ziwei["properties"]["da_xian"])
    return {
        "type": "object",
        "additionalProperties": False,
        "description": "跨体系本命盘确定性事实；include_evidence=false 为同一事实的紧凑投影。",
        "required": [
            "subject", "bazi", "ziwei", "ziwei_daxian", "natal_chart_digest",
        ],
        "properties": {
            "subject": subject,
            "bazi": {
                "description": "八字完整盘面事实。",
                "$ref": "#/$defs/BaziChartOutput",
            },
            "ziwei": {
                "description": "紫微完整盘面事实。",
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
            "BaziChartOutput": bazi,
            "ZiweiChartOutput": ziwei,
        },
    }


def natal_chart_view() -> JSONSchemaContract:
    return JSONSchemaContract(_natal_chart_schema, schema_name="Counsel.natal_chart")


@lru_cache(maxsize=1)
def _natal_bond_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "description": "跨人合盘确定性事实；关系断语不包含在此事实层。",
        "required": ["bazi", "ziwei"],
        "properties": {
            "bazi": {
                "description": "八字合盘领域事实。",
                "$ref": "#/$defs/BaziBondOutput",
            },
            "ziwei": {
                "description": "紫微合盘领域事实。",
                "$ref": "#/$defs/ZiweiBondOutput",
            },
        },
        "$defs": {
            "BaziBondOutput": component_schema("BaziBondOutput"),
            "ZiweiBondOutput": component_schema("ZiweiBondOutput"),
        },
    }


def natal_bond_view() -> JSONSchemaContract:
    return JSONSchemaContract(_natal_bond_schema, schema_name="Counsel.natal_bond")


@lru_cache(maxsize=1)
def _flow_schema() -> dict[str, Any]:
    scopes = (
        ("liu_nian", "LiuNian", "BaziLiunianOutput", "ZiweiLiunianOutput"),
        ("liu_yue", "LiuYue", "BaziLiuyueOutput", "ZiweiLiuyueOutput"),
        ("liu_ri", "LiuRi", "BaziLiuriOutput", "ZiweiLiuriOutput"),
        ("liu_shi", "LiuShi", "BaziLiushiOutput", "ZiweiLiushiOutput"),
    )
    definitions: dict[str, Any] = {}
    branches: list[dict[str, Any]] = []
    standard_time = component_schema("BaziLiunianInput")["properties"]["standard_time"]
    for scope, label, bazi_component, ziwei_component in scopes:
        bazi_item = copy.deepcopy(component_schema(bazi_component)["properties"][scope]["items"])
        ziwei_item = copy.deepcopy(
            component_schema(ziwei_component)["properties"][scope]["items"]
        )
        bazi_name = f"Bazi{label}Item"
        ziwei_name = f"Ziwei{label}Item"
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
        "description": "八字 / 紫微成对流盘事实；scope 选择两条 canonical 序列。",
        "oneOf": branches,
        "$defs": definitions,
    }


def natal_liupan_view() -> JSONSchemaContract:
    return JSONSchemaContract(_flow_schema, schema_name="Counsel.natal_liupan")
