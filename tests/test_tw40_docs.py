"""TW 4.0 release notes / docs links invariants."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_tw40_release_notes_exist_and_readmes_link_them():
    notes = (ROOT / "docs" / "TW-4.0-RELEASE-NOTES.md").read_text(encoding="utf-8")
    for marker in (
        "4.0-alpha", "4.0-beta", "Not included yet / deferred",
        "TRIPWISE_AGENT_ENABLED", "TRIPWISE_AGENT_SCHEDULER",
        "TRIPWISE_AGENT_SHADOW_WATCHES", "Offline wallet", "Offline local queue",
        "previewHash", "No auto-apply", "scripts/eval_agent.py",
        "scripts/agent_ux_guardrail.py", "scripts/a11y_audit.py",
    ):
        assert marker in notes, f"release notes missing {marker}"
    for rel in ("README.md", "README-RU.md", "README-HE.md", "README-ZH.md"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "docs/TW-4.0-RELEASE-NOTES.md" in text, f"{rel} should link TW 4.0 release notes"
    plan = (ROOT / "docs" / "TW-4.0-PLAN.md").read_text(encoding="utf-8")
    assert "TW-4.0-RELEASE-NOTES.md" in plan and "Implementation status" in plan
    assert "TW-4.0-SECURITY.md" in notes
    security = (ROOT / "docs" / "TW-4.0-SECURITY.md").read_text(encoding="utf-8")
    low = security.lower()
    for marker in ("trust boundaries", "residual risks", "tw_csrf", "previewhash",
                   "read-only", "default-deny", "memory_proposal", "redact"):
        assert marker in low, f"security doc missing {marker}"


def test_tw40_agent_eval_and_guardrail_are_release_gates():
    rc = (ROOT / "scripts" / "release_check.py").read_text(encoding="utf-8")
    wf = (ROOT / ".github" / "workflows" / "quality-gate.yml").read_text(encoding="utf-8")
    for marker in ("eval_agent.py", "AGENT-EVAL-BASELINE.json", "agent_ux_guardrail.py", "TRIPWISE_URL"):
        assert marker in rc, f"release_check missing {marker}"
    for marker in ("scripts/eval_agent.py", "docs/AGENT-EVAL-BASELINE.json",
                   "scripts/agent_ux_guardrail.py", "agent-eval-report.json"):
        assert marker in wf, f"quality-gate missing {marker}"
