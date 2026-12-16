"""Local pre-release quality check: tests + offline benchmark gate (+ optional browser checks).

Usage:
    python scripts/release_check.py                 # pytest + eval benchmark gate
    python scripts/release_check.py --browser       # + axe accessibility, 2-user e2e, load sanity (server on :3025)
    python scripts/release_check.py --browser --url http://localhost:3025
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _run(label: str, cmd: list[str], env: dict | None = None) -> bool:
    print(f"\n== {label} ==")
    print(" ".join(cmd))
    proc = subprocess.run(cmd, cwd=str(ROOT), env=env)
    ok = proc.returncode == 0
    print(f"-- {label}: {'PASS' if ok else 'FAIL'} (exit {proc.returncode})")
    return ok


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", action="store_true", help="also run Playwright axe / 2-user e2e / load checks")
    ap.add_argument("--url", default=os.environ.get("TRIPWISE_URL", "http://localhost:3025"))
    ap.add_argument("--max-impact", default="moderate", choices=["critical", "serious", "moderate", "minor"])
    args = ap.parse_args(argv)
    py = sys.executable
    # Browser scripts need Playwright + Chromium; allow a separate interpreter locally.
    browser_py = os.environ.get("TRIPWISE_BROWSER_PYTHON", "").strip() or py
    results = []
    results.append(_run("Tests", [py, "-m", "pytest", "-q"]))
    results.append(_run("Offline benchmark gate",
                        [py, str(ROOT / "scripts" / "eval_benchmark.py"),
                         "--baseline", str(ROOT / "docs" / "EVAL-BASELINE.json")]))
    results.append(_run("TW 4.0 agent eval baseline gate",
                        [py, str(ROOT / "scripts" / "eval_agent.py"),
                         "--baseline", str(ROOT / "docs" / "AGENT-EVAL-BASELINE.json")]))
    if args.browser:
        browser_env = dict(os.environ)
        browser_env["TRIPWISE_URL"] = args.url
        results.append(_run("Agent UX guardrail (desktop + mobile)",
                            [browser_py, str(ROOT / "scripts" / "agent_ux_guardrail.py")], env=browser_env))
        results.append(_run("Accessibility audit (axe-core)",
                            [browser_py, str(ROOT / "scripts" / "a11y_audit.py"), "--url", args.url,
                             "--max-impact", args.max_impact]))
        results.append(_run("Two-user end-to-end", [browser_py, str(ROOT / "scripts" / "e2e_two_users.py"), "--url", args.url]))
        results.append(_run("Load sanity", [browser_py, str(ROOT / "scripts" / "load_sanity.py"), "--url", args.url]))
    ok = all(results)
    print("\nRELEASE CHECK:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
