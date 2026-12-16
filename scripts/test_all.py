"""Full verification runner (before commit/push or release).

Usage:
    python scripts/test_all.py                       # full pytest suite
    python scripts/test_all.py -- -x -q              # extra args passed to pytest
    python scripts/test_all.py --browser --url http://127.0.0.1:3025
        # delegates to scripts/release_check.py --browser: full pytest + evals +
        # agent UX guardrail + accessibility audit + 2-user e2e + load sanity

Heavy browser checks live in release_check.py; run them once per completed slice
(or when UI/server flows changed), not after every line edit.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main(argv=None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    extra: list[str] = []
    if "--" in raw:
        idx = raw.index("--")
        raw, extra = raw[:idx], raw[idx + 1:]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--browser", action="store_true", help="run release_check.py --browser (full pytest + eval gates + Playwright checks)")
    ap.add_argument("--url", default=os.environ.get("TRIPWISE_URL", "http://127.0.0.1:3025"))
    args = ap.parse_args(raw)

    if args.browser:
        cmd = [sys.executable, str(ROOT / "scripts" / "release_check.py"), "--browser", "--url", args.url, *extra]
        print("test_all: full suite + eval gates + browser guardrails via release_check.py")
        return subprocess.run(cmd, cwd=str(ROOT)).returncode

    cmd = [sys.executable, "-m", "pytest", "-q", *extra]
    print("test_all: full pytest suite")
    return subprocess.run(cmd, cwd=str(ROOT)).returncode


if __name__ == "__main__":
    raise SystemExit(main())
