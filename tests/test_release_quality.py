"""P5-4 CI/release-gate wiring and P4-9 e2e/load scripts invariants."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_quality_gate_workflow_and_release_check_wire_tests_benchmark_a11y_e2e_load():
    wf = _read(".github/workflows/quality-gate.yml")
    for marker in ("uv run pytest -q", "scripts/eval_benchmark.py", "docs/EVAL-BASELINE.json",
                   "scripts/a11y_audit.py", "--max-impact moderate", "scripts/e2e_two_users.py",
                   "scripts/load_sanity.py", "playwright install", "uvicorn main:app"):
        assert marker in wf, f"workflow missing {marker}"
    rc = _read("scripts/release_check.py")
    for marker in ("pytest", "eval_benchmark.py", "a11y_audit.py", "e2e_two_users.py", "load_sanity.py", "--browser"):
        assert marker in rc
    docs = _read("docs/ACCESSIBILITY.md")
    assert "Manual screen-reader checklist" in docs and "a11y_audit.py" in docs and "13." not in docs
    assert "Skip link" in docs and "Modal dialogs" in docs and "Reduced motion" in docs
    # screen-reader live announcement on locale switch
    i18n = _read("static/js/i18n.js")
    assert "srLive" in i18n and "aria-live" in i18n
    assert ".sr-only" in _read("static/css/style.css")


def test_two_user_e2e_and_load_scripts_cover_required_flow():
    e2e = _read("scripts/e2e_two_users.py")
    for marker in ("magic-link", "invites", "invites/accept", "/sync", "/comments", "/votes",
                   "/expenses", "/expenses/split", "/auth/account", "delete trip", "Settings"):
        assert marker in e2e, f"e2e missing {marker}"
    load = _read("scripts/load_sanity.py")
    for marker in ("ThreadPoolExecutor", "p95", "/health", "/api/trips", "/api/multicity/plan", "Load sanity"):
        assert marker in load
    rc = _read("scripts/release_check.py")
    assert "RELEASE CHECK" in rc
