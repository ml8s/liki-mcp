#!/usr/bin/env python3
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/expert/generate_deployment.py"


class GenerateDeploymentTests(unittest.TestCase):
    def test_generates_agentgo_artifact(self):
        output = pathlib.Path(self.id() + ".out")
        shutil.rmtree(output, ignore_errors=True)
        with tempfile.TemporaryDirectory() as temp:
            skill_root = pathlib.Path(temp) / "skills"
            skill = skill_root / "liki" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text(
                "---\n"
                "name: liki\n"
                "description_en: Liki product expert used by the deployment test.\n"
                "---\n"
                "# Liki\n"
                "Use deterministic tools for every domain answer.\n",
                encoding="utf-8",
            )
            subprocess.run([
                sys.executable, str(SCRIPT),
                "--config", str(ROOT / "expert/deployment/liki-expert"),
                "--skill-file", str(skill),
                "--tool-catalog", str(ROOT / "tools/mcp-tool-catalog.json"),
                "--output", str(output),
                "--git-sha", "a" * 12,
            ], check=True, capture_output=True, text=True)
        document = json.loads((output / "deployment.json").read_text(encoding="utf-8"))
        self.assertEqual(document["metadata"], {"name": "liki-expert", "version": "a" * 12})
        self.assertEqual(document["spec"]["agents"][0]["name"], "liki")
        self.assertEqual(document["spec"]["agents"][0]["skills"]["root"], "/skills")
        shared_state = document["spec"]["agents"][0]["sharedState"]
        self.assertEqual(shared_state["initialState"], {"charts": {}, "forms": {"birthTime": {"status": "idle"}}})
        self.assertIn({
            "tool": "counsel_subject_candidates",
            "target": "/forms/birthTime/candidates",
            "valuePointer": "/output/candidates",
        }, shared_state["toolProjections"])
        self.assertTrue((output / "agents/liki/instruction.md").is_file())
        instruction = (output / "agents/liki/instruction.md").read_text(encoding="utf-8")
        self.assertNotIn("propose_birth_time", instruction)
        self.assertNotIn("sync_ui", instruction)
        shutil.rmtree(output, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
