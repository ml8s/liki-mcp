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
    parser.add_argument("--mingligo-artifact", required=True, type=pathlib.Path)
    parser.add_argument("--mingligo-commit", required=True)
    parser.add_argument("--counsel-mcp-commit", required=True)
    parser.add_argument("--liki-skill-commit", required=True)
    parser.add_argument("--liki-web-commit", required=True)
    parser.add_argument("--agentgo-commit", required=True)
    parser.add_argument("--agentgo-image", required=True)
    parser.add_argument("--counsel-mcp-image", required=True)
    parser.add_argument("--liki-expert-image", required=True)
    parser.add_argument("--liki-web-image", required=True)
    args = parser.parse_args()

    artifact = json.loads(args.mingligo_artifact.read_text(encoding="utf-8"))
    if artifact.get("kind") != "mingligo-artifact":
        raise SystemExit("MingliGo artifact kind must be mingligo-artifact")
    mingligo_commit = check_sha(args.mingligo_commit, "mingligo commit")
    if artifact.get("source_commit") != mingligo_commit:
        raise SystemExit("mingligo commit does not match artifact source commit")
    api_image = check_image(artifact.get("api_image", ""), "mingligo API artifact image")

    document = {
        "kind": "hk-liki-release",
        "source_commits": {
            "mingligo": mingligo_commit,
            "counsel_mcp": check_sha(args.counsel_mcp_commit, "counsel mcp commit"),
            "liki_skill": check_sha(args.liki_skill_commit, "liki skill commit"),
            "liki_web": check_sha(args.liki_web_commit, "liki web commit"),
            "agentgo": check_sha(args.agentgo_commit, "agentgo commit"),
        },
        "artifacts": {
            "agentgo": check_image(args.agentgo_image, "agentgo image"),
            "mingligo_api": api_image,
        },
        "images": {
            "counsel_mcp": check_image(args.counsel_mcp_image, "counsel mcp image"),
            "liki_expert": check_image(args.liki_expert_image, "liki expert image"),
            "liki_web": check_image(args.liki_web_image, "liki web image"),
        },
        "services": {
            "counsel": {"public_identity": "hk.liki/counsel", "route": "/free/mcp"},
        },
    }
    if "hk.liki" in json.dumps(artifact):
        raise SystemExit("MingliGo artifact must be neutral")
    print(json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
