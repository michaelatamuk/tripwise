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
