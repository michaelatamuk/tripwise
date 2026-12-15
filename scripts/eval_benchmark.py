"""Run the deterministic TripWise offline benchmark and release gate.

Usage:
  python scripts/eval_benchmark.py --json report.json --csv report.csv
  python scripts/eval_benchmark.py --baseline docs/EVAL-BASELINE.json --min-score 100
Exit code 0 = gate passed, 2 = regression below baseline / min-score.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services import benchmark_service as eval_service  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="TripWise offline evaluation benchmark")
    ap.add_argument("--json", dest="json_out", default="", help="write JSON report to this path")
    ap.add_argument("--csv", dest="csv_out", default="", help="write CSV report to this path")
    ap.add_argument("--baseline", default="", help="baseline JSON report; regression fails the gate")
    ap.add_argument("--min-score", type=float, default=None, help="minimum score required (0-100)")
    ap.add_argument("--update-baseline", action="store_true", help="write current report as baseline to --baseline")
    args = ap.parse_args(argv)

    report = eval_service.run_benchmark()
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.csv_out:
        Path(args.csv_out).write_text(eval_service.to_csv(report), encoding="utf-8")

    print(f"TripWise benchmark: {report['passed']}/{report['total']} passed, score {report['score']}")
    for c in report["cases"]:
        print(f"  [{'PASS' if c['passed'] else 'FAIL'}] {c['id']}: {c['detail']}")

    if args.update_baseline:
        if not args.baseline:
            print("--update-baseline requires --baseline PATH", file=sys.stderr)
            return 1
        Path(args.baseline).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Baseline updated: {args.baseline}")
        return 0

    gate_ok = True
    if args.baseline:
        baseline_path = Path(args.baseline)
        if not baseline_path.exists():
            print(f"Baseline not found: {args.baseline}", file=sys.stderr)
            return 1
        baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
        gate = eval_service.compare_to_baseline(report, baseline)
        print(f"Baseline gate: {gate['message']}")
        gate_ok = bool(gate["passed"])
    min_score = args.min_score if args.min_score is not None else float(report["score"])
    if report["score"] < min_score:
        print(f"Score {report['score']} is below required minimum {min_score}")
        gate_ok = False
    return 0 if gate_ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
