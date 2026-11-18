#!/usr/bin/env python3
"""Generate the hk.liki release manifest from pinned product artifacts."""

from __future__ import annotations

import argparse
import json
import pathlib
import re


SHA_RE = re.compile(r"^[0-9a-f]{40}$")
IMAGE_RE = re.compile(r"^[^@]+@sha256:[0-9a-f]{64}$")


def check_sha(value: str, name: str) -> str:
    if not SHA_RE.fullmatch(value):
        raise SystemExit(f"{name} must be a 40-character Git commit")
    return value


def check_image(value: str, name: str) -> str:
    if not IMAGE_RE.fullmatch(value):
        raise SystemExit(f"{name} must be digest pinned")
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True, help="liki-mcp Git commit")
    parser.add_argument("--mingligo-capability", required=True, type=pathlib.Path)
    parser.add_argument("--mingligo-commit", required=True)
    parser.add_argument("--liki-mcp-commit", required=True)
    parser.add_argument("--liki-skill-commit", required=True)
    parser.add_argument("--liki-web-commit", required=True)
    parser.add_argument("--agentgo-commit", required=True)
    parser.add_argument("--agentgo-image", required=True)
    parser.add_argument("--liki-mcp-image", required=True)
    parser.add_argument("--liki-expert-image", required=True)
    parser.add_argument("--liki-web-image", required=True)
    args = parser.parse_args()
    capability = json.loads(args.mingligo_capability.read_text(encoding="utf-8"))
    if capability.get("kind") != "mingligo-capability":
        raise SystemExit("MingliGo artifact kind must be mingligo-capability")
    if capability.get("project") != "mingligo":
        raise SystemExit("MingliGo capability project must be mingligo")
    if set(capability.get("images", {})) != {"engine"}:
        raise SystemExit("MingliGo capability must contain only the engine image")
    engine_image = capability["images"]["engine"]
    document_source_commit = check_sha(args.source_commit, "source commit")
    document = {
        "kind": "hk-liki-release",
        "product": "liki",
        "source_commit": document_source_commit,
        "source_commits": {
            "mingligo": check_sha(args.mingligo_commit, "mingligo commit"),
            "liki_skill": check_sha(args.liki_skill_commit, "liki skill commit"),
            "liki_web": check_sha(args.liki_web_commit, "liki web commit"),
            "liki_mcp": check_sha(args.liki_mcp_commit, "liki mcp commit"),
            "agentgo": check_sha(args.agentgo_commit, "agentgo commit"),
        },
        "artifacts": {
            "agentgo": check_image(args.agentgo_image, "agentgo image"),
            "mingligo_mcp": check_image(engine_image, "mingligo capability image"),
        },
        "images": {
            "liki_mcp": check_image(args.liki_mcp_image, "liki mcp image"),
            "liki_expert": check_image(args.liki_expert_image, "liki expert image"),
            "liki_web": check_image(args.liki_web_image, "liki web image"),
        },
        "services": {
            "engine": {"public_identity": "hk.liki/engine", "route": "/engine/mcp"},
            "counsel": {"public_identity": "hk.liki/counsel", "route": "/counsel/mcp"},
            "product": {"public_identity": "hk.liki/liki", "route": "/mcp"},
        },
    }
    if check_sha(capability.get("source_commit", ""), "capability source commit") != document["source_commits"]["mingligo"]:
        raise SystemExit("mingligo commit does not match capability source commit")
    if "hk.liki" in json.dumps(capability):
        raise SystemExit("MingliGo capability must be neutral")
    print(json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
