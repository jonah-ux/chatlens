"""End-to-end synthetic handoff demo contract."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest


class HandoffDemoTest(unittest.TestCase):
    def test_demo_redacts_and_rejects_tampering(self):
        root = Path(__file__).resolve().parents[1]
        env = dict(os.environ, PYTHONPATH=str(root / "src"))
        result = subprocess.run(
            [sys.executable, str(root / "demos" / "synthetic_handoff.py")],
            env=env, text=True, capture_output=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["scope"], "synthetic_fixture_only")
        self.assertEqual(set(report["checks"]), {
            "redaction", "receiver_match", "artifact_digest_matches",
            "tampering_rejected", "evidence_is_observed",
        })
        self.assertTrue(all(report["checks"].values()))
        self.assertEqual(report["trace_schema"], "chatlens-trace-envelope/v1")
        self.assertEqual(report["evidence_schema"], "ai-work-evidence/v1")
        self.assertNotIn("reviewer@example.invalid", result.stdout)
        self.assertNotIn("DEMO_ONLY_12345", result.stdout)


if __name__ == "__main__":
    unittest.main()
