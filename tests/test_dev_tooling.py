"""Developer tooling invariants: fast/full test commands + atomic asset versions."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_bump_assets_check_reports_versions_in_sync():
    r = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "bump_assets.py"), "--check"],
        cwd=str(ROOT), capture_output=True, text=True, timeout=30,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "assets OK" in r.stdout


def test_bump_assets_dry_run_plans_atomic_updates_without_writing():
    index_before = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    sw_before = (ROOT / "static" / "sw.js").read_text(encoding="utf-8")
    r = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "bump_assets.py"), "--dry-run"],
        cwd=str(ROOT), capture_output=True, text=True, timeout=30,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "would update static/index.html" in r.stdout
    assert "would update static/sw.js" in r.stdout
    assert "dry run:" in r.stdout
    # Dry run must not mutate anything.
    assert (ROOT / "static" / "index.html").read_text(encoding="utf-8") == index_before
    assert (ROOT / "static" / "sw.js").read_text(encoding="utf-8") == sw_before


def test_fast_test_tooling_and_marker_config_present():
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    for marker in ("unit:", "api:", "ui:", "slow:", "[tool.pytest.ini_options]"):
        assert marker in pyproject, f"pyproject missing pytest marker {marker}"
    conftest = (ROOT / "tests" / "conftest.py").read_text(encoding="utf-8")
    assert "pytest_collection_modifyitems" in conftest
    for marker in ("pytest.mark.ui", "pytest.mark.unit", "pytest.mark.api", "pytest.mark.slow"):
        assert marker in conftest
    assert (ROOT / "scripts" / "test_fast.py").exists()
    assert (ROOT / "scripts" / "test_all.py").exists()
    r = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "test_fast.py"), "--list", "--smoke-only"],
        cwd=str(ROOT), capture_output=True, text=True, timeout=30,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "tests/test_tw4_leftovers.py::test_trip_draft_rail_assets_phase_aware_and_mobile" in r.stdout
    assert "tests/test_dev_tooling.py::test_bump_assets_check_reports_versions_in_sync" in r.stdout
