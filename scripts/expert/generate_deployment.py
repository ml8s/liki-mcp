#!/usr/bin/env python3
"""Generate agentgo's immutable Liki expert deployment artifact."""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import subprocess

import yaml

SKILL_TOOLSET_TOOLS = ["list_skills", "load_skill", "load_skill_resource"]


def git_sha(configured: str | None) -> str:
    value = (configured or os.environ.get("LIKI_GIT_SHA", "")).strip()
    if value:
        return value
    return subprocess.check_output(
        ["git", "rev-parse", "--short=12", "HEAD"], text=True
    ).strip()


def load_identity(path: pathlib.Path, host_adapter: pathlib.Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise SystemExit(f"identity source must start with YAML frontmatter: {path}")
    end = text.find("\n---\n")
    if end < 0:
        raise SystemExit(f"identity source frontmatter is unterminated: {path}")
    metadata = yaml.safe_load(text[4:end])
    if not isinstance(metadata, dict):
        raise SystemExit(f"identity frontmatter must be an object: {path}")
    body = text[end + len("\n---\n"):].lstrip("\n")
    if not host_adapter.is_file():
        raise SystemExit(f"internal host adapter is required: {host_adapter}")
    body = body.rstrip() + "\n\n" + host_adapter.read_text(encoding="utf-8").rstrip() + "\n"
    return metadata, body


def validate_tools(profile: dict, definition: dict, catalog: dict) -> None:
    servers = catalog.get("servers", {})
    allowed_servers = {
        server.get("name")
        for server in profile.get("mcpServers", [])
        if isinstance(server, dict)
    }
    for server in profile.get("mcpServers", []):
        name = server.get("name")
        if name not in servers:
            raise SystemExit(f"profile MCP server is absent from catalog: {name}")
    for name, tools in (definition.get("tools", {}).get("allow", {}) or {}).items():
        if name == "skilltoolset":
            if sorted(tools) != sorted(SKILL_TOOLSET_TOOLS):
                raise SystemExit("skilltoolset allowlist must match agentgo's exact toolset")
            continue
        if name not in allowed_servers:
            raise SystemExit(f"definition references undeclared MCP server: {name}")
        known = servers.get(name, {}).get("tools", [])
        unknown = sorted(set(tools) - set(known))
        if unknown:
            raise SystemExit(f"{name} allowlist contains unknown tools: {unknown}")


def build_agent(
    name: str,
    profile_agent: dict,
    definition: dict,
    identity: tuple[dict, str],
    version: str,
    output: pathlib.Path,
) -> dict:
    frontmatter, instruction = identity
    instruction_path = output / "agents" / name / "instruction.md"
    instruction_path.parent.mkdir(parents=True, exist_ok=True)
    instruction_path.write_text(instruction, encoding="utf-8")
    skills = profile_agent.get("skills") or definition.get("skills")
    if not skills:
        raise SystemExit(f"agent has no skills binding: {name}")
    if skills.get("root") != "/skills":
        raise SystemExit(f"agent skills.root must be /skills: {name}")
    tools = profile_agent.get("tools") or definition.get("tools")
    if not isinstance(tools, dict):
        raise SystemExit(f"agent has no tool allowlist: {name}")
    agent = {
        "name": name,
        "version": version,
        "description": frontmatter.get("description_en") or frontmatter.get("description") or name,
        "mode": definition.get("mode", "chat"),
        "sub_agents": definition.get("sub_agents", []),
        "instruction": {"path": f"agents/{name}/instruction.md"},
        "tools": tools,
        "skills": skills,
        "sharedState": definition["sharedState"],
    }
    output_schema = definition.get("output_schema")
    if output_schema:
        agent["output"] = {"schema": output_schema}
    return agent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=pathlib.Path)
    parser.add_argument("--skill-file", required=True, type=pathlib.Path)
    parser.add_argument("--tool-catalog", required=True, type=pathlib.Path)
    parser.add_argument("--output", required=True, type=pathlib.Path)
    parser.add_argument("--git-sha", default=None)
    args = parser.parse_args()
    config = args.config.resolve()
    profile_path = config / "profile.json"
    definition_path = config / "deployment.yaml"
    host_adapter_path = config / "host-adapter.md"
    identity_path = config / "identity.json"
    for path in (profile_path, definition_path, host_adapter_path):
        if not path.is_file():
            raise SystemExit(f"required expert input is missing: {path}")
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    definition = yaml.safe_load(definition_path.read_text(encoding="utf-8"))
    if not isinstance(definition, dict):
        raise SystemExit(f"agent definition must be an object: {definition_path}")
    metadata_identity = json.loads(identity_path.read_text(encoding="utf-8")) if identity_path.is_file() else {}
    frontmatter, instruction = load_identity(args.skill_file.resolve(), host_adapter_path)
    frontmatter.setdefault("description_en", metadata_identity.get("description_en"))
    catalog = json.loads(args.tool_catalog.resolve().read_text(encoding="utf-8"))

    agents = profile.get("agents", [])
    if len(agents) != 1:
        raise SystemExit("Liki expert is intentionally a single-agent deployment")
    agent_profile = agents[0]
    name = agent_profile.get("name")
    if definition.get("name") != name:
        raise SystemExit(f"profile agent and definition name disagree: {name}")
    if not isinstance(definition.get("sharedState"), dict):
        raise SystemExit(f"agent has no shared-state projection contract: {name}")
    if profile.get("agents", [{}])[0].get("tools") and definition.get("tools"):
        # Prefer the profile's explicit override but require exact equality when both exist.
        if profile["agents"][0]["tools"] != definition.get("tools"):
            raise SystemExit("profile and definition tool allowlists disagree")
    validate_tools(profile, definition, catalog)
    version = git_sha(args.git_sha)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    agent = build_agent(
        name,
        agent_profile,
        definition,
        (frontmatter, instruction),
        version,
        output,
    )
    deployment = {
        "metadata": {
            "name": profile.get("metadata", {}).get("name", "liki-expert"),
            "version": version,
        },
        "spec": {
            "mcpServers": profile.get("mcpServers", []),
            "agents": [agent],
        },
    }
    manifest = output / "deployment.json"
    manifest.write_text(json.dumps(deployment, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"generated {manifest} ({manifest.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
