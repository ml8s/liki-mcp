#!/usr/bin/env python3
import hashlib
import json
import pathlib
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/release/generate_release_manifest.py"


class ReleaseManifestTests(unittest.TestCase):
    def setUp(self):
        self.capability = pathlib.Path(self.id() + ".capability.json")
        self.capability.write_text(json.dumps({
            "schema": "mingligo-capability.v1",
            "project": "mingligo",
            "source_commit": "a" * 40,
            "contract_revision": "r1",
            "images": {"engine": f"r/mingligo-mcp@sha256:{'d'*64}"},
            "tools": {"engine": []},
            "digests": {"contracts": f"sha256:{'2'*64}", "tool_catalog": f"sha256:{'3'*64}"},
            "default_server_identity": {"engine": "local/mingligo-mcp"},
        }))
        self.path = pathlib.Path(self.id() + ".json")

    def tearDown(self):
        self.capability.unlink(missing_ok=True)
        self.path.unlink(missing_ok=True)

    def test_generates_frozen_three_surface_manifest(self):
        result = subprocess.run([
            "python3", str(SCRIPT),
            "--source-commit", "b"*40,
            "--mingligo-capability", str(self.capability),
            "--mingligo-commit", "a"*40,
            "--liki-skill-commit", "c"*40,
            "--liki-web-commit", "e"*40,
            "--agentgo-commit", "7"*40,
            "--agentgo-image", f"r/agentgo@sha256:{'1'*64}",
            "--liki-mcp-image", f"r/liki-mcp@sha256:{'f'*64}",
            "--liki-expert-image", f"r/liki-expert@sha256:{'0'*64}",
            "--liki-web-image", f"r/liki-web@sha256:{'8'*64}",
        ], check=True, capture_output=True, text=True)
        document = json.loads(result.stdout)
        self.assertEqual(set(document["services"]), {"engine", "counsel", "product"})
        self.assertEqual(document["services"]["product"]["public_identity"], "hk.liki/liki")
        self.assertNotIn("mingli_counsel", document["artifacts"])
        self.assertEqual(
            document["compatibility"]["mingligo_capability_digest"],
            f"sha256:{hashlib.sha256(self.capability.read_bytes()).hexdigest()}",
        )

    def test_rejects_mingligo_commit_mismatch(self):
        result = subprocess.run([
            "python3", str(SCRIPT),
            "--source-commit", "b"*40,
            "--mingligo-capability", str(self.capability),
            "--mingligo-commit", "f"*40,
            "--liki-skill-commit", "c"*40,
            "--liki-web-commit", "e"*40,
            "--agentgo-commit", "7"*40,
            "--agentgo-image", f"r/agentgo@sha256:{'1'*64}",
            "--liki-mcp-image", f"r/liki-mcp@sha256:{'f'*64}",
            "--liki-expert-image", f"r/liki-expert@sha256:{'0'*64}",
            "--liki-web-image", f"r/liki-web@sha256:{'8'*64}",
        ], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
