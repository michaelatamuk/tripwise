"""TW 4.0 M5.5 deterministic agent eval baseline gate."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_agent_eval_baseline_script_green(tmp_path):
    report_path = tmp_path / "agent-report.json"
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "eval_agent.py"),
         "--baseline", str(ROOT / "docs" / "AGENT-EVAL-BASELINE.json"),
         "--json", str(report_path)],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    report = json.loads(report_path.read_text(encoding="utf-8"))
    baseline = json.loads((ROOT / "docs" / "AGENT-EVAL-BASELINE.json").read_text(encoding="utf-8"))
    assert report["benchmark"] == "tripwise-agent" and report["version"] == 1
    assert report["passed"] == report["total"] == 9 and report["score"] == 100.0
    assert {c["id"] for c in report["cases"]} >= {c["id"] for c in baseline["cases"]}
    assert all(c["passed"] for c in report["cases"])
    assert "All baseline agent scenarios still pass" in proc.stdout
