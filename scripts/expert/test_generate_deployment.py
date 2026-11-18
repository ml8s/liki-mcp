#!/usr/bin/env python3
import json
import pathlib
import subprocess
import sys
import shutil
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/expert/generate_deployment.py"
SKILL = ROOT.parent / "liki" / "skills" / "liki" / "SKILL.md"


class GenerateDeploymentTests(unittest.TestCase):
    def test_generates_agentgo_artifact(self):
        output = pathlib.Path(self.id() + ".out")
        shutil.rmtree(output, ignore_errors=True)
        result = subprocess.run([
            sys.executable, str(SCRIPT),
            "--config", str(ROOT / "expert/deployment/liki-expert"),
            "--skill-file", str(SKILL),
            "--tool-catalog", str(ROOT / "tools/mcp-tool-catalog.json"),
            "--output", str(output),
            "--git-sha", "a" * 12,
        ], check=True, capture_output=True, text=True)
        document = json.loads((output / "deployment.json").read_text(encoding="utf-8"))
        self.assertEqual(document["metadata"], {"name": "liki-expert", "version": "a" * 12})
        self.assertEqual(document["spec"]["agents"][0]["name"], "liki")
        self.assertEqual(document["spec"]["agents"][0]["skills"]["root"], "/skills")
        self.assertTrue((output / "agents/liki/instruction.md").is_file())
        self.assertIn("sync_ui", (output / "agents/liki/instruction.md").read_text(encoding="utf-8"))
        shutil.rmtree(output, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
