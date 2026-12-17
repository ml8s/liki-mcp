"""Deterministic, path-scoped projections from canonical facts to product facts.

MingliGo remains the source of truth for domain facts. A projection profile
declares exactly which canonical fields are internal derivation or provenance.
The same profile projects both the JSON Schema and runtime value, so the public
wire contract and structured result cannot drift.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ArrayItem:
    """Marker for applying the remaining path to every array item."""


ARRAY = ArrayItem()
FieldSegment = str | ArrayItem
FieldPath = tuple[FieldSegment, ...]
INTERNAL_FIELD_NAMES = frozenset(
    {
        "evidence",
        "basis",
        "rule_basis",
        "self_he_basis",
        "root_refs",
    }
)


@dataclass(frozen=True)
class DropPath:
    """One exact field path removed from the public product surface.

    ``optional`` is explicit branch variance, not a silent fallback. It is used
    only when a canonical union has the field in some branches and not others.
    """

    segments: FieldPath
    optional: bool = False

    def __post_init__(self) -> None:
        if not self.segments:
            raise ValueError("drop path cannot be empty")
        if isinstance(self.segments[-1], ArrayItem):
            raise ValueError("drop path cannot end at an array item")
        if self.segments[-1] not in INTERNAL_FIELD_NAMES:
            raise ValueError(
                f"drop path must end in an internal field: {self.segments[-1]!r}"
            )


@dataclass(frozen=True)
class ProjectionProfile:
    """A named, closed set of paths removed from one canonical schema."""

    name: str
    drop_paths: tuple[DropPath, ...]

    def __post_init__(self) -> None:
        paths = [drop.segments for drop in self.drop_paths]
        if len(paths) != len(set(paths)):
            raise ValueError(f"{self.name}: duplicate drop path")
        for left in paths:
            for right in paths:
                if left != right and left == right[: len(left)]:
                    raise ValueError(
                        f"{self.name}: redundant drop paths {left} and {right}"
                    )

    def project_schema(self, schema: dict[str, Any]) -> dict[str, Any]:
        projected = copy.deepcopy(schema)
        for drop in self.drop_paths:
            _drop_schema_path(projected, drop, projected)
        return projected

    def project_value(self, value: Any) -> Any:
        projected = copy.deepcopy(value)
        for drop in self.drop_paths:
            _drop_value_path(projected, drop)
        return projected


def _resolve_schema_node(node: dict[str, Any], root: dict[str, Any]) -> dict[str, Any]:
    while "$ref" in node:
        reference = node["$ref"]
        if not isinstance(reference, str) or not reference.startswith("#/"):
            raise ValueError(f"unsupported schema reference: {reference!r}")
        target: Any = root
        for part in reference[2:].split("/"):
            if not isinstance(target, dict) or part not in target:
                raise ValueError(f"unresolvable schema reference: {reference}")
            target = target[part]
        if not isinstance(target, dict):
            raise ValueError(f"schema reference target is not an object: {reference}")
        node = target
    return node


def _drop_schema_path(
    node: dict[str, Any],
    drop: DropPath,
    root: dict[str, Any],
) -> None:
    node = _resolve_schema_node(node, root)
    branches = node.get("oneOf")
    if isinstance(branches, list) and "properties" not in node:
        for branch in branches:
            if not isinstance(branch, dict):
                raise ValueError("oneOf branch must be an object schema")
            _drop_schema_path(branch, drop, root)
        return

    path = drop.segments
    if not path:
        raise ValueError("drop path cannot be empty")
    if len(path) == 1:
        key = path[0]
        if not isinstance(key, str):
            raise ValueError("final drop segment must be a property name")
        properties = node.get("properties")
        if not isinstance(properties, dict) or key not in properties:
            if drop.optional:
                return
            raise ValueError(f"projection path not found: {drop.segments}")
        properties.pop(key)
        required = node.get("required")
        if isinstance(required, list):
            node["required"] = [item for item in required if item != key]
            if not node["required"]:
                node.pop("required")
        return

    segment, remaining = path[0], path[1:]
    child: dict[str, Any]
    if isinstance(segment, ArrayItem):
        items = node.get("items")
        if not isinstance(items, dict):
            if drop.optional:
                return
            raise ValueError(f"projection path has no array items: {drop.segments}")
        child = items
    else:
        properties = node.get("properties")
        if not isinstance(properties, dict) or segment not in properties:
            if drop.optional:
                return
            raise ValueError(f"projection path not found: {drop.segments}")
        child = properties[segment]
    _drop_schema_path(child, DropPath(remaining, drop.optional), root)


def _drop_value_path(node: Any, drop: DropPath) -> None:
    path = drop.segments

    def visit(current: Any, remaining: FieldPath) -> None:
        if len(remaining) == 1:
            key = remaining[0]
            if not isinstance(key, str):
                raise ValueError("final drop segment must be a property name")
            if not isinstance(current, dict) or key not in current:
                if drop.optional:
                    return
                raise ValueError(f"projection value path not found: {drop.segments}")
            current.pop(key)
            return

        segment, rest = remaining[0], remaining[1:]
        if isinstance(segment, ArrayItem):
            if not isinstance(current, list):
                if drop.optional:
                    return
                raise ValueError(f"projection value path is not an array: {drop.segments}")
            for item in current:
                visit(item, rest)
            return
        if not isinstance(current, dict) or segment not in current:
            if drop.optional:
                return
            raise ValueError(f"projection value path not found: {drop.segments}")
        visit(current[segment], rest)

    visit(node, path)


HUANGLI_DAYS_PROFILE = ProjectionProfile(
    name="huangli_days.product",
    drop_paths=(DropPath(("days", ARRAY, "evidence")),),
)

FENGSHUI_PROFILE = ProjectionProfile(
    name="fengshui.product",
    drop_paths=(
        DropPath(("data", "evidence"), optional=True),
        DropPath(("data", "liu_nian", ARRAY, "evidence"), optional=True),
    ),
)

NATAL_CHART_PROFILE = ProjectionProfile(
    name="natal_chart.product",
    drop_paths=(
        DropPath(("bazi", "da_yun", "steps", ARRAY, "root_refs"), optional=True),
        DropPath(("bazi", "pillars", "nian", "self_he_basis"), optional=True),
        DropPath(("bazi", "pillars", "yue", "self_he_basis"), optional=True),
        DropPath(("bazi", "pillars", "ri", "self_he_basis"), optional=True),
        DropPath(("bazi", "pillars", "shi", "self_he_basis"), optional=True),
        DropPath(
            ("bazi", "pillars", "nian", "shen_sha", ARRAY, "basis"), optional=True
        ),
        DropPath(
            ("bazi", "pillars", "yue", "shen_sha", ARRAY, "basis"), optional=True
        ),
        DropPath(
            ("bazi", "pillars", "ri", "shen_sha", ARRAY, "basis"), optional=True
        ),
        DropPath(
            ("bazi", "pillars", "shi", "shen_sha", ARRAY, "basis"), optional=True
        ),
        DropPath(("bazi", "wang_shuai", "shi_shen", ARRAY, "rule_basis")),
        DropPath(("bazi", "yong_shen_qu_fa", "fu_yi", "basis")),
        DropPath(("bazi", "yong_shen_qu_fa", "fu_yi", "rule_basis")),
        DropPath(("bazi", "yong_shen_qu_fa", "ge_ju", "basis")),
        DropPath(("bazi", "yong_shen_qu_fa", "tiao_hou", "basis")),
        DropPath(("bazi", "yong_shen_qu_fa", "tiao_hou", "conditions", ARRAY, "basis")),
        DropPath(("ziwei", "evidence")),
        DropPath(("ziwei", "ge_ju", ARRAY, "evidence"), optional=True),
    ),
)

NATAL_BOND_PROFILE = ProjectionProfile(
    name="natal_bond.product",
    drop_paths=(
        DropPath(("bazi", "shen_sha_cross", "kui_gang", "basis")),
        DropPath(("bazi", "shen_sha_cross", "ri_de", "basis")),
        DropPath(("bazi", "shen_sha_cross", "ri_gui", "basis")),
    ),
)

NATAL_FLOW_PROFILE = ProjectionProfile(
    name="natal_liupan.product",
    drop_paths=(
        DropPath(
            ("periods", ARRAY, "bazi", "shen_sha", ARRAY, "basis"),
            optional=True,
        ),
    ),
)


__all__ = [
    "ARRAY",
    "ArrayItem",
    "DropPath",
    "FieldPath",
    "FieldSegment",
    "FENGSHUI_PROFILE",
    "HUANGLI_DAYS_PROFILE",
    "INTERNAL_FIELD_NAMES",
    "NATAL_BOND_PROFILE",
    "NATAL_CHART_PROFILE",
    "NATAL_FLOW_PROFILE",
    "ProjectionProfile",
]
