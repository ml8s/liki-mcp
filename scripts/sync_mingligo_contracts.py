#!/usr/bin/env python3
"""Synchronize the generated MingliGo contract snapshot into this repository.

MingliGo owns canonical domain-fact schemas. This script copies its generated
OpenAPI components into a reviewable snapshot and records the source commit and
content digest. Consumers must never edit the snapshot by hand.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path


def git_commit(repository: Path) -> str:
    value = subprocess.check_output(
        ["git", "-C", str(repository), "rev-parse", "HEAD"], text=True
    ).strip()
    if len(value) != 40 or not all(char in "0123456789abcdef" for char in value):
        raise ValueError(f"invalid MingliGo source commit: {value}")
    return value


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mingligo",
        type=Path,
        default=root.parent / "mingligo",
        help="MingliGo checkout (default: ../mingligo)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=root / "tools" / "mingligo-contract-snapshot.json",
    )
    args = parser.parse_args()

    source = args.mingligo / "examples" / "mingligo-api" / "openapi.json"
    raw = source.read_bytes()
    document = json.loads(raw)
    if document.get("openapi") != "3.1.0":
        raise ValueError("MingliGo OpenAPI must use version 3.1.0")
    dialect = document.get("jsonSchemaDialect")
    if dialect != "https://json-schema.org/draft/2020-12/schema":
        raise ValueError("MingliGo OpenAPI must declare JSON Schema 2020-12")
    schemas = document.get("components", {}).get("schemas")
    if not isinstance(schemas, dict) or not schemas:
        raise ValueError("MingliGo OpenAPI has no component schemas")

    registry_path = args.mingligo / "docs" / "domain-registry.json"
    registry_raw = registry_path.read_bytes()
    registry = json.loads(registry_raw)
    if registry.get("kind") != "mingligo-domain-registry":
        raise ValueError("MingliGo domain registry is missing")
    registry_wire = json.dumps(
        registry,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")

    snapshot = {
        "kind": "mingligo-contract-snapshot",
        "source_commit": git_commit(args.mingligo),
        "openapi_version": document["openapi"],
        "json_schema_dialect": dialect,
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "domain_registry_sha256": hashlib.sha256(registry_wire).hexdigest(),
        "schemas": schemas,
        "domain_registry": registry,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"✓ {args.output} ({len(schemas)} schemas)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
