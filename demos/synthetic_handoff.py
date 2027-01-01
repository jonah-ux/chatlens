#!/usr/bin/env python3
"""Exercise a portable, redacted handoff using only disposable synthetic stores."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from demo import create_fixtures

EMAIL = "reviewer@example.invalid"
TOKEN = "DEMO_ONLY_12345"


def invoke(env: dict[str, str], expected: int, *args: str) -> dict:
    result = subprocess.run(
        [sys.executable, "-m", "chatlens", *args],
        env=env, text=True, capture_output=True, check=False,
    )
    if result.returncode != expected:
        raise RuntimeError(f"chatlens {args[0]} returned {result.returncode}: {result.stderr}")
    return json.loads(result.stdout)


def run_demo(root: Path) -> dict:
    ids = create_fixtures(root)
    rollout = next((root / ".codex/sessions").rglob("*.jsonl"))
    original = rollout.read_text(encoding="utf-8")
    marker = "Find the parser and explain the release workflow."
    if marker not in original:
        raise RuntimeError("synthetic fixture changed")
    rollout.write_text(
        original.replace(marker, f"Review the parser. Contact {EMAIL} at "
                         f"https://example.invalid/report?token={TOKEN}"),
        encoding="utf-8",
    )
    env = dict(os.environ, HOME=str(root), USERPROFILE=str(root),
               CODEX_HOME=str(root / ".codex"), CHATLENS_HOME=str(root / "index"),
               CHATLENS_NODE="synthetic-demo")
    trace = root / "handoff.trace.jsonl"
    exported = invoke(env, 0, "trace-export", f"codex:{ids['codex']}",
                      "--out", str(trace), "--json")
    trace_bytes = trace.read_bytes()
    redacted = all(value.encode() not in trace_bytes for value in (EMAIL, TOKEN, ids["codex"]))
    if not redacted:
        raise RuntimeError("synthetic identifiers appeared in the exported trace")

    # The receiver has no access to the source store.
    receiver = dict(env, HOME=str(root / "receiver"), USERPROFILE=str(root / "receiver"),
                    CODEX_HOME=str(root / "receiver" / ".codex"))
    imported = invoke(receiver, 0, "trace-import", str(trace), "--json")
    evidence_path = root / "handoff.evidence.json"
    evidence = invoke(receiver, 0, "evidence-export", str(trace),
                      "--id", "synthetic-parser-handoff", "--subject", "Parser handoff",
                      "--summary", "Synthetic review context for the next owner.",
                      "--created-at", "2026-01-01T00:00:00Z", "--fixture-id", "parser-demo",
                      "--out", str(evidence_path), "--json")["evidence"]
    artifact_matches = evidence["artifacts"][0]["sha256"] == hashlib.sha256(trace_bytes).hexdigest()

    lines = trace.read_text(encoding="utf-8").splitlines()
    row = json.loads(lines[-1])
    row["message"] += " [changed]"
    lines[-1] = json.dumps(row)
    tampered = root / "tampered.trace.jsonl"
    tampered.write_text("\n".join(lines) + "\n", encoding="utf-8")
    rejected = invoke(receiver, 1, "trace-import", str(tampered), "--json")
    checks = {
        "redaction": redacted and exported["redactions"] > 0,
        "receiver_match": imported["ok"] and imported["trace_state"] == "matched",
        "artifact_digest_matches": artifact_matches,
        "tampering_rejected": not rejected["ok"] and rejected["envelope_state"] == "mismatch",
        "evidence_is_observed": evidence["status"] == "observed",
    }
    if not all(checks.values()):
        raise RuntimeError(f"synthetic handoff checks failed: {checks}")
    return {"scope": "synthetic_fixture_only", "checks": checks,
            "trace_schema": exported["trace_schema"], "evidence_schema": evidence["schema"]}


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="chatlens-handoff-") as tmp:
        print(json.dumps(run_demo(Path(tmp)), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
