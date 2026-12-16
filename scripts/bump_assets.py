"""Atomically bump TripWise static asset + service-worker cache versions.

Why: index.html, style.css, sw.js and a few contract tests assert the same
cache version. Bumping them by hand in separate edits leaves tests red in
between. This script computes every replacement first, then swaps each file
with os.replace() so a cache bump is one atomic step.

Usage:
    python scripts/bump_assets.py                 # bump both by +1
    python scripts/bump_assets.py --dry-run
    python scripts/bump_assets.py --check         # fail if references are stale
    python scripts/bump_assets.py --assets 211 --sw 184
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXT_EXTS = {".html", ".css", ".js"}

INDEX = ROOT / "static" / "index.html"
STYLE = ROOT / "static" / "css" / "style.css"
SW = ROOT / "static" / "sw.js"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _write_atomic(path: Path, text: str) -> None:
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def current_versions() -> tuple[int, int]:
    """Return (asset_version, sw_version) from the source of truth files."""
    index = _read(INDEX)
    asset_versions = [int(v) for v in re.findall(r"\?v=(\d+)", index)]
    if not asset_versions:
        raise SystemExit("bump_assets: no ?v=NNN asset versions found in static/index.html")
    asset_version = Counter(asset_versions).most_common(1)[0][0]

    sw = _read(SW)
    sw_versions = sorted({int(v) for v in re.findall(r"tripwise-shell-v(\d+)", sw)})
    if len(sw_versions) != 1:
        raise SystemExit(f"bump_assets: expected one tripwise-shell-vNNN in static/sw.js, got {sw_versions}")
    return asset_version, sw_versions[0]


def _candidate_files() -> list[Path]:
    files: list[Path] = []
    for base in (ROOT / "static", ROOT / "tests"):
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if path.is_file() and (path.suffix in TEXT_EXTS or path.suffix == ".py"):
                files.append(path)
    return sorted(files)


def _plan(old_assets: int, new_assets: int, old_sw: int, new_sw: int) -> list[tuple[Path, str, int]]:
    """Compute (path, new_text, replacements) for every file that needs a bump."""
    planned: list[tuple[Path, str, int]] = []
    for path in _candidate_files():
        try:
            text = _read(path)
        except UnicodeDecodeError:
            continue
        original = text
        count = 0
        if path.suffix in TEXT_EXTS:
            if "?v=" in text and old_assets != new_assets:
                # Static assets must all share one stamp: heal any stale ?v=
                # (e.g. old CSS @import versions) while bumping.
                pattern = r"\?v=\d+(?!\d)" if (ROOT / "static") in path.parents else rf"\?v={old_assets}(?!\d)"
                text, n = re.subn(pattern, f"?v={new_assets}", text)
                count += n
            if old_sw != new_sw and "tripwise-shell-v" in text:
                text, n = re.subn(rf"tripwise-shell-v{old_sw}(?!\d)", f"tripwise-shell-v{new_sw}", text)
                count += n
        elif path.suffix == ".py":
            # Tests only reference assets they explicitly assert on.
            if f"?v={old_assets}" in text and old_assets != new_assets:
                text, n = re.subn(rf"\?v={old_assets}(?!\d)", f"?v={new_assets}", text)
                count += n
            if f"tripwise-shell-v{old_sw}" in text and old_sw != new_sw:
                text, n = re.subn(rf"tripwise-shell-v{old_sw}(?!\d)", f"tripwise-shell-v{new_sw}", text)
                count += n
        if text != original:
            planned.append((path, text, count))
    return planned


def _version_issues(current_assets: int, current_sw: int) -> list[str]:
    issues: list[str] = []
    index = _read(INDEX)
    refs = sorted({int(v) for v in re.findall(r"\?v=(\d+)", index)})
    if refs != [current_assets]:
        issues.append(f"static/index.html has mixed ?v= values {refs}; expected only {current_assets}")
    style = _read(STYLE)
    if f"?v={current_assets}" not in style:
        issues.append(f"static/css/style.css has no imported asset at current ?v={current_assets}")
    sw = _read(SW)
    if f"tripwise-shell-v{current_sw}" not in sw:
        issues.append(f"static/sw.js missing tripwise-shell-v{current_sw}")
    for base in (ROOT / "tests", ROOT / "static"):
        for path in sorted(base.rglob("*")):
            if not path.is_file() or path.suffix not in (".py", ".js", ".css", ".html"):
                continue
            try:
                text = _read(path)
            except UnicodeDecodeError:
                continue
            if path == INDEX:
                continue
            if path.suffix in (".css", ".js", ".html", ".py"):
                for v in {int(x) for x in re.findall(r"\?v=(\d+)", text)}:
                    if v != current_assets:
                        issues.append(f"{path.relative_to(ROOT).as_posix()} references stale ?v={v} (current {current_assets})")
            for v in {int(x) for x in re.findall(r"tripwise-shell-v(\d+)", text)}:
                if v != current_sw:
                    issues.append(f"{path.relative_to(ROOT).as_posix()} references stale tripwise-shell-v{v} (current {current_sw})")
    return issues


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--assets", type=int, default=None, help="target static asset ?v= number (default +1)")
    ap.add_argument("--sw", type=int, default=None, help="target service-worker shell version (default +1)")
    ap.add_argument("--dry-run", action="store_true", help="show planned replacements without writing")
    ap.add_argument("--check", action="store_true", help="verify asset/SW versions and test assertions are in sync")
    args = ap.parse_args(argv)

    old_assets, old_sw = current_versions()
    if args.check:
        issues = _version_issues(old_assets, old_sw)
        if issues:
            for issue in issues:
                print("STALE:", issue)
            return 1
        print(f"assets OK: static assets v={old_assets}, service worker shell v={old_sw}, tests in sync")
        return 0

    new_assets = args.assets if args.assets is not None else old_assets + 1
    new_sw = args.sw if args.sw is not None else old_sw + 1
    if new_assets < old_assets or new_sw < old_sw:
        print(f"refusing to downgrade: assets {old_assets}->{new_assets}, sw {old_sw}->{new_sw}", file=sys.stderr)
        return 2
    if new_assets == old_assets and new_sw == old_sw:
        print("nothing to do: versions unchanged")
        return 0

    planned = _plan(old_assets, new_assets, old_sw, new_sw)
    if not planned:
        print("bump_assets: no matching references found", file=sys.stderr)
        return 1
    for path, text, count in planned:
        rel = path.relative_to(ROOT).as_posix()
        print(f"{'would update' if args.dry_run else 'update'} {rel} ({count} replacement(s))")
        if not args.dry_run:
            _write_atomic(path, text)
    if args.dry_run:
        print(f"dry run: assets v={old_assets} -> {new_assets}, sw v={old_sw} -> {new_sw}")
    else:
        print(f"bumped assets v={old_assets} -> {new_assets}, service worker shell v={old_sw} -> {new_sw}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
