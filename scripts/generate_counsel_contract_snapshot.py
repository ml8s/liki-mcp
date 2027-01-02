#!/usr/bin/env python3
"""Publish Counsel tool contracts as a reviewable, machine-readable snapshot.

Web consumers generate runtime validators from this artifact instead of
re-declaring tool output shapes by hand.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "tools" / "counsel-contract-snapshot.json"


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def source_commit() -> str:
    value = subprocess.check_output(["git", "-C", ROOT, "rev-parse", "HEAD"], text=True)
    commit = value.strip()
    if len(commit) != 40 or any(ch not in "0123456789abcdef" for ch in commit):
        raise ValueError(f"invalid source commit: {commit}")
    return commit


def build_snapshot() -> dict[str, Any]:
    from counsel.contracts import COUNSEL_TOOLS


    tools: dict[str, Any] = {}
    for contract in sorted(COUNSEL_TOOLS, key=lambda item: item.name):
        if contract.name in tools:
            raise ValueError(f"duplicate tool contract: {contract.name}")
        tools[contract.name] = {
            "input_schema": contract.input_schema,
            "output_schema": contract.output_schema,
        }
    if not tools:
        raise ValueError("Counsel published no tool contracts")
    return {
        "kind": "counsel-contract-snapshot",
        "json_schema_dialect": "https://json-schema.org/draft/2020-12/schema",
        "source_commit": source_commit(),
        "tools_sha256": hashlib.sha256(canonical_json(tools)).hexdigest(),
        "tools": tools,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if the checked-in schema snapshot is stale")
    arguments = parser.parse_args()
    expected = build_snapshot()
    if arguments.check:
        try:
            existing = json.loads(OUTPUT.read_text(encoding="utf-8"))
        except FileNotFoundError:
            existing = {}
        comparable = ("kind", "json_schema_dialect", "tools", "tools_sha256")
        if any(existing.get(key) != expected[key] for key in comparable):
            raise SystemExit(f"stale contract snapshot: {OUTPUT.relative_to(ROOT)}; regenerate it")
        return 0
    OUTPUT.write_text(
        json.dumps(expected, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"generated {OUTPUT.relative_to(ROOT)} ({len(expected['tools'])} tools)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
