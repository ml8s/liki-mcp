"""Deterministic projection from canonical facts to public product facts.

MingliGo remains the source of truth for domain facts. This module removes
internal provenance and derivation detail at the MCP product boundary; it never
adds, renames, recomputes, or interprets a domain fact.
"""

from __future__ import annotations

import copy
from typing import Any

# Fields that explain how MingliGo derived a fact, but are not part of the
# public product fact surface. Domain fields are never removed by name class.
PRODUCT_DROP_FIELDS = frozenset(
    {
        "evidence",
        "basis",
        "rule_basis",
        "self_he_basis",
        "root_refs",
    }
)


def project_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Remove internal provenance fields from a canonical JSON Schema."""
    projected = copy.deepcopy(schema)
    _project_schema_node(projected)
    return projected


def _project_schema_node(node: Any) -> None:
    if isinstance(node, dict):
        properties = node.get("properties")
        if isinstance(properties, dict):
            for key in list(properties):
                if key in PRODUCT_DROP_FIELDS:
                    properties.pop(key)
            required = node.get("required")
            if isinstance(required, list):
                node["required"] = [
                    key for key in required if key not in PRODUCT_DROP_FIELDS
                ]
                if not node["required"]:
                    node.pop("required")
        for value in node.values():
            _project_schema_node(value)
    elif isinstance(node, list):
        for value in node:
            _project_schema_node(value)


def project_value(value: Any) -> Any:
    """Remove the same internal fields from a canonical runtime value."""
    projected = copy.deepcopy(value)
    return _project_value_node(projected)


def _project_value_node(node: Any) -> Any:
    if isinstance(node, dict):
        for key in list(node):
            if key in PRODUCT_DROP_FIELDS:
                node.pop(key)
        for value in node.values():
            _project_value_node(value)
    elif isinstance(node, list):
        for value in node:
            _project_value_node(value)
    return node


__all__ = ["PRODUCT_DROP_FIELDS", "project_schema", "project_value"]
