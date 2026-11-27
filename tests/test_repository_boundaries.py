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
        for name in ("counsel", "counsel/access", "counsel/runtime", "expert", "scripts/release"):
            self.assertTrue((ROOT / name).exists(), f"missing product boundary: {name}")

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


if __name__ == "__main__":
    unittest.main()
