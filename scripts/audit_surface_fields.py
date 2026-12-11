#!/usr/bin/env python3
"""Inventory public MCP output fields against real benchmark observations.

This tool does not decide that a field should be removed. It creates a
machine-readable necessity matrix and a compact Markdown review report so that
field removal requires an explicit product decision.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from scripts.benchmark_mcp_surface import canonical_json, estimate_tokens

_CJK = re.compile(r"[\u3000-\u9fff\uf900-\ufaff\uff00-\uffef]")
MISSING = object()


def path_string(path: tuple[Any, ...]) -> str:
    result = "$"
    for segment in path:
        if segment == "*":
            result += "[*]"
        else:
            result += f".{segment}"
    return result


def values_at(value: Any, path: tuple[Any, ...]) -> list[Any]:
    if value is MISSING:
        return []
    if not path:
        return [value]
    segment, remaining = path[0], path[1:]
    if segment == "*":
        if not isinstance(value, list):
            return []
        found: list[Any] = []
        for item in value:
            found.extend(values_at(item, remaining))
        return found
    if not isinstance(value, dict) or segment not in value:
        return []
    return values_at(value[segment], remaining)


def is_empty(value: Any) -> bool:
    return value is None or value == [] or value == {} or value == ""


def resolve_schema(
    schema: dict[str, Any],
    root: dict[str, Any],
    seen: set[int],
) -> dict[str, Any]:
    token = id(schema)
    if token in seen:
        return schema
    seen.add(token)
    current = schema
    while isinstance(current, dict) and "$ref" in current:
        reference = current["$ref"]
        if not isinstance(reference, str) or not reference.startswith("#/"):
            break
        target: Any = root
        valid = True
        for part in reference[2:].split("/"):
            if not isinstance(target, dict) or part not in target:
                valid = False
                break
            target = target[part]
        if not valid or not isinstance(target, dict):
            break
        current = target
    return current


def schema_variants(
    schema: dict[str, Any],
    root: dict[str, Any],
    seen: set[int] | None = None,
) -> list[dict[str, Any]]:
    seen = set() if seen is None else seen
    current = resolve_schema(schema, root, seen)
    variants = [current]
    token = id(current)
    if token in seen:
        return variants
    seen.add(token)
    for key in ("allOf", "anyOf", "oneOf"):
        branches = current.get(key)
        if not isinstance(branches, list):
            continue
        for branch in branches:
            if isinstance(branch, dict):
                variants.extend(schema_variants(branch, root, seen))
    return variants


def merge_descriptions(
    schema: dict[str, Any],
    variants: list[dict[str, Any]],
) -> str | None:
    values = [
        schema.get("description"),
        *(variant.get("description") for variant in variants),
    ]
    values = [value for value in values if isinstance(value, str) and value]
    return " / ".join(dict.fromkeys(values)) or None


def field_kind(
    schema: dict[str, Any],
    variants: list[dict[str, Any]],
) -> str:
    all_variants = [schema, *variants]
    if any("items" in variant for variant in all_variants):
        return "array"
    if any(isinstance(variant.get("properties"), dict) for variant in all_variants):
        return "object"
    declared: list[str] = []
    for variant in all_variants:
        kind = variant.get("type")
        if isinstance(kind, str):
            declared.append(kind)
        elif isinstance(kind, list):
            declared.extend(str(item) for item in kind if item != "null")
    if any("enum" in variant for variant in all_variants):
        declared.append("enum")
    return "/".join(dict.fromkeys(declared)) or "unknown"


def is_required(parent: dict[str, Any], key: str) -> bool:
    required = parent.get("required")
    return isinstance(required, list) and key in required


def wire_bytes(values: list[Any]) -> int:
    return sum(len(canonical_json(value).encode("utf-8")) for value in values)


def walk(
    *,
    tool: str,
    schema: dict[str, Any],
    root: dict[str, Any],
    value: Any,
    path: tuple[Any, ...],
    parent: dict[str, Any] | None,
    parent_key: str | None,
    calls: list[dict[str, Any]],
    depth: int,
    seen: set[tuple[int, str]],
    records: list[dict[str, Any]],
) -> None:
    if depth > 24:
        return
    schema_token = id(schema)
    schema_key = f"{schema_token}:{path_string(path)}"
    if schema_key in seen:
        return
    seen.add(schema_key)
    variants = schema_variants(schema, root, {schema_token})
    all_variants = [schema, *variants]
    kind = field_kind(schema, variants)
    description = merge_descriptions(schema, variants)
    observed = values_at(value, path)
    present_scenarios = {
        call["scenario"] for call in calls if values_at(call["structured_content"], path)
    }
    empty_scenarios = {
        call["scenario"]
        for call in calls
        if call["scenario"] in present_scenarios
        and all(is_empty(item) for item in values_at(call["structured_content"], path))
    }
    bytes = wire_bytes(observed)
    required = parent is not None and is_required(parent, parent_key)
    nullable = any(
        isinstance(variant.get("type"), list) and "null" in variant["type"]
        for variant in all_variants
    )
    enums: list[Any] = []
    for variant in all_variants:
        enum = variant.get("enum")
        if isinstance(enum, list):
            enums.extend(item for item in enum if item is not None)
    enums = sorted(set(enums), key=canonical_json)
    recommendation_parts: list[str] = []
    if not path:
        recommendation = "keep: root product envelope"
    else:
        if not present_scenarios:
            recommendation_parts.append("not observed")
        if empty_scenarios:
            recommendation_parts.append("sometimes empty")
        if bytes >= 512:
            recommendation_parts.append("large wire contribution")
        recommendation = (
            "review: " + "; ".join(recommendation_parts)
            if recommendation_parts
            else "keep: observed and product-relevant"
        )
    records.append(
        {
            "tool": tool,
            "path": path_string(path),
            "segments": list(path),
            "kind": kind,
            "description": description,
            "required": required,
            "nullable": nullable,
            "enum": enums or None,
            "scenario_count": len(calls),
            "present_scenario_count": len(present_scenarios),
            "empty_scenario_count": len(empty_scenarios),
            "present_scenarios": sorted(present_scenarios),
            "empty_scenarios": sorted(empty_scenarios),
            "observed_values": len(observed),
            "wire_bytes": bytes,
            "estimated_tokens": estimate_tokens(observed),
            "recommendation": recommendation,
        }
    )

    property_schemas: dict[str, list[dict[str, Any]]] = defaultdict(list)
    item_schemas: list[dict[str, Any]] = []
    for variant in all_variants:
        properties = variant.get("properties")
        if isinstance(properties, dict):
            for key, property_schema in properties.items():
                property_schemas[key].append(property_schema)
        items = variant.get("items")
        if isinstance(items, dict):
            item_schemas.append(items)

    for key, child_schemas in property_schemas.items():
        child_path = path + (key,)
        child_value = value.get(key) if isinstance(value, dict) else MISSING
        for child_schema in child_schemas:
            walk(
                tool=tool,
                schema=child_schema,
                root=root,
                value=child_value,
                path=child_path,
                parent=schema,
                parent_key=key,
                calls=calls,
                depth=depth + 1,
                seen=seen,
                records=records,
            )
    for child_schema in item_schemas:
        child_path = path + ("*",)
        child_value = value if isinstance(value, list) else MISSING
        walk(
            tool=tool,
            schema=child_schema,
            root=root,
            value=child_value,
            path=child_path,
            parent=schema,
            parent_key="*",
            calls=calls,
            depth=depth + 1,
            seen=seen,
            records=records,
        )


def audit_fields(
    *,
    contracts: list[Any],
    benchmark: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    calls_by_tool: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for scenario in benchmark["scenarios"]:
        for call in scenario["calls"]:
            if "structured_content" not in call:
                raise ValueError(
                    "benchmark lacks structured_content; "
                    "run benchmark_mcp_surface.py with --include-results"
                )
            calls_by_tool[call["tool"]].append(call)

    records: list[dict[str, Any]] = []
    for contract in contracts:
        schema = contract.output_schema
        if not schema:
            continue
        calls = calls_by_tool.get(contract.name, [])
        walk(
            tool=contract.name,
            schema=schema,
            root=schema,
            value=calls[0]["structured_content"] if calls else MISSING,
            path=(),
            parent=None,
            parent_key=None,
            calls=calls,
            depth=0,
            seen=set(),
            records=records,
        )
    records.sort(key=lambda item: (item["tool"], -item["wire_bytes"], item["path"]))
    return records


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    review = [record for record in records if record["recommendation"].startswith("review:")]
    return {
        "tool_count": len({record["tool"] for record in records}),
        "field_count": len(records),
        "wire_bytes": sum(record["wire_bytes"] for record in records),
        "review_count": len(review),
        "not_observed_count": sum(
            record["present_scenario_count"] == 0 for record in records
        ),
        "sometimes_empty_count": sum(
            record["empty_scenario_count"] > 0 for record in records
        ),
        "large_count": sum(record["wire_bytes"] >= 512 for record in records),
    }


def markdown(records: list[dict[str, Any]], summary: dict[str, Any]) -> str:
    review = [
        record for record in records
        if record["recommendation"].startswith("review:")
    ]
    review.sort(key=lambda item: (-item["wire_bytes"], item["tool"], item["path"]))
    largest = sorted(records, key=lambda item: (-item["wire_bytes"], item["path"]))[:40]
    lines = [
        "# Public surface field audit",
        "",
        f"- tools: `{summary['tool_count']}`",
        f"- public fields: `{summary['field_count']}`",
        f"- observed wire bytes: `{summary['wire_bytes']}`",
        f"- review candidates: `{summary['review_count']}`",
        "",
        "This matrix is observational. It does not authorize deletion by itself.",
        "",
        "## Review candidates",
        "",
        "| Tool | Path | Kind | Bytes | Recommendation |",
        "|---|---|---|---:|---|",
    ]
    for record in review:
        lines.append(
            f"| `{record['tool']}` | `{record['path']}` | `{record['kind']}` "
            f"| {record['wire_bytes']} "
            f"| {record['recommendation']} |"
        )
    lines.extend(
        [
            "",
            "## Largest observed fields",
            "",
            "| Tool | Path | Bytes | Tokens |",
            "|---|---|---:|---:|",
        ]
    )
    for record in largest:
        lines.append(
            f"| `{record['tool']}` | `{record['path']}` "
            f"| {record['wire_bytes']} | {record['estimated_tokens']} |"
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--benchmark",
        default="/tmp/liki-mcp-surface-benchmark.json",
        help="benchmark report containing structured_content",
    )
    parser.add_argument("--json", default="/tmp/liki-surface-field-audit.json")
    parser.add_argument("--markdown", default="/tmp/liki-surface-field-audit.md")
    args = parser.parse_args()
    benchmark = json.loads(Path(args.benchmark).read_text(encoding="utf-8"))
    from counsel.contracts import COUNSEL_TOOLS

    records = audit_fields(contracts=COUNSEL_TOOLS, benchmark=benchmark)
    summary = summarize(records)
    document = {
        "kind": "liki-surface-field-audit",
        "benchmark": args.benchmark,
        "summary": summary,
        "fields": records,
    }
    Path(args.json).write_text(
        json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    Path(args.markdown).write_text(markdown(records, summary), encoding="utf-8")
    print(
        json.dumps(
            {
                "ok": True,
                "json": args.json,
                "markdown": args.markdown,
                **summary,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
