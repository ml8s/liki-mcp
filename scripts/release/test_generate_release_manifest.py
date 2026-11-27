#!/usr/bin/env python3
import json
import pathlib
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/release/generate_release_manifest.py"


class ReleaseManifestTests(unittest.TestCase):
    def setUp(self):
        self.artifact = pathlib.Path(self.id() + ".artifact.json")
        self.artifact.write_text(json.dumps({
            "kind": "mingligo-artifact",
            "source_commit": "a" * 40,
            "api_image": f"registry/mingligo-api@sha256:{'d' * 64}",
        }))
        self.path = pathlib.Path(self.id() + ".json")

    def tearDown(self):
        self.artifact.unlink(missing_ok=True)
        self.path.unlink(missing_ok=True)

    def args(self):
        return [
            "python3", str(SCRIPT),
            "--mingligo-artifact", str(self.artifact),
            "--mingligo-commit", "a" * 40,
            "--counsel-mcp-commit", "b" * 40,
            "--liki-skill-commit", "c" * 40,
            "--liki-web-commit", "e" * 40,
            "--agentgo-commit", "7" * 40,
            "--agentgo-image", f"r/agentgo@sha256:{'1' * 64}",
            "--counsel-mcp-image", f"r/counsel-mcp@sha256:{'f' * 64}",
            "--liki-expert-image", f"r/liki-expert@sha256:{'0' * 64}",
            "--liki-web-image", f"r/liki-web@sha256:{'8' * 64}",
        ]

    def test_generates_frozen_counsel_manifest(self):
        result = subprocess.run(self.args(), check=True, capture_output=True, text=True)
        document = json.loads(result.stdout)
        self.assertEqual(set(document), {"kind", "source_commits", "artifacts", "images", "services"})
        self.assertEqual(set(document["services"]), {"counsel"})
        self.assertEqual(document["services"]["counsel"], {
            "public_identity": "hk.liki/counsel",
            "route": "/free/mcp",
        })
        self.assertEqual(document["artifacts"], {
            "agentgo": f"r/agentgo@sha256:{'1' * 64}",
            "mingligo_api": f"registry/mingligo-api@sha256:{'d' * 64}",
        })
        self.assertNotIn("hk.liki", json.dumps(document["artifacts"]))

    def test_rejects_mingligo_commit_mismatch(self):
        args = self.args()
        args[args.index("--mingligo-commit") + 1] = "f" * 40
        result = subprocess.run(args, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)

    def test_rejects_legacy_mingligo_mcp_artifact(self):
        self.artifact.write_text(json.dumps({
            "kind": "mingligo-artifact",
            "source_commit": "a" * 40,
            "image": f"r/mingligo-mcp@sha256:{'d' * 64}",
        }))
        result = subprocess.run(self.args(), capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("mingligo API artifact image must be digest pinned", result.stderr)


if __name__ == "__main__":
    unittest.main()
