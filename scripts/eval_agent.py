"""Run the deterministic TripWise 4.0 agent evaluation baseline (zero network).

Usage:
  python scripts/eval_agent.py --json report.json
  python scripts/eval_agent.py --baseline docs/AGENT-EVAL-BASELINE.json
Exit code 0 = all scenarios pass and baseline intact, 2 = regression/failure.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.agent import evals  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="TripWise 4.0 deterministic agent evaluation")
    ap.add_argument("--json", dest="json_out", default="", help="write JSON report to this path")
    ap.add_argument("--baseline", default="", help="baseline JSON report; regression fails the gate")
    ap.add_argument("--update-baseline", action="store_true", help="write current report as baseline")
    args = ap.parse_args(argv)

    report = evals.run_agent_benchmark()
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"TripWise agent eval: {report['passed']}/{report['total']} passed, score {report['score']}")
    for c in report["cases"]:
        print(f"  [{'PASS' if c['passed'] else 'FAIL'}] {c['id']}: {c['detail']}")

    if args.update_baseline:
        if not args.baseline:
            print("--update-baseline requires --baseline PATH", file=sys.stderr)
            return 1
        Path(args.baseline).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Baseline updated: {args.baseline}")
        return 0 if report["score"] == 100.0 else 2

    gate_ok = report["score"] == 100.0
    if args.baseline:
        baseline_path = Path(args.baseline)
        if not baseline_path.exists():
            print(f"Baseline not found: {args.baseline}", file=sys.stderr)
            return 1
        baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
        gate = evals.compare_to_baseline(report, baseline)
        print(f"Baseline gate: {gate['message']}")
        gate_ok = gate_ok and bool(gate["passed"])
    return 0 if gate_ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
