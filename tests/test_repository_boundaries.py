#!/usr/bin/env python3
"""Keep product service source out of fact-library and skill-distribution repos."""

import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXCLUDED_PARTS = {"dependencies", ".venv", "__pycache__", ".pytest_cache", ".git"}


def repository_source_files():
    return (
        path
        for path in ROOT.rglob("*")
        if path.is_file() and not EXCLUDED_PARTS.intersection(path.parts)
    )


class RepositoryBoundaries(unittest.TestCase):
    def test_owns_product_boundaries(self):
        for name in ("counsel", "counsel/access", "counsel/runtime", "tools/mcp-tool-catalog.json"):
            self.assertTrue((ROOT / name).exists(), f"missing product boundary: {name}")

    def test_does_not_own_expert_assembly_or_system_release(self):
        for name in ("expert", "scripts/expert", "scripts/release"):
            self.assertFalse((ROOT / name).exists(), f"capability repo must not own: {name}")

    def test_does_not_import_mingligo_source(self):
        marker = "github.com/" + "ml8s/mingligo"
        for path in repository_source_files():
            if path.suffix != ".py":
                continue
            text = path.read_text(encoding="utf-8")
            self.assertNotIn(marker, text)
            self.assertNotRegex(text, r"\b(?:from|import)\s+mingligo\b")

    def test_does_not_embed_skill_distribution(self):
        matches = [
            path.relative_to(ROOT).as_posix()
            for path in repository_source_files()
            if path.is_file() and path.name == "SKILL.md"
        ]
        self.assertEqual(matches, [])

    def test_local_gate_uses_domain_api_only(self):
        text = (ROOT / "scripts" / "test-local.sh").read_text(encoding="utf-8")
        for marker in (
            "engine-mcp",
            "ENGINE_MCP",
            "mingligo-mcp",
            "MINGLIGO_MCP",
            "compare_api_mcp",
        ):
            self.assertNotIn(marker, text)
        self.assertIn("./examples/mingligo-api", text)
        self.assertIn("MINGLIGO_API_URL", text)

    def test_runtime_declares_one_mcp_product(self):
        paths = (
            ROOT / "counsel",
            ROOT / "main.py",
            ROOT / "Dockerfile",
            ROOT / "deploy" / "compose.yaml",
            ROOT / "tools" / "mcp-tool-catalog.json",
        )
        markers = ("engine-mcp", "ENGINE_MCP", "MINGLIGO_MCP", "/engine/mcp")
        for path in paths:
            files = path.rglob("*.py") if path.is_dir() else (path,)
            for file in files:
                text = file.read_text(encoding="utf-8")
                for marker in markers:
                    self.assertNotIn(marker, text, f"{file}: {marker}")


if __name__ == "__main__":
    unittest.main()
