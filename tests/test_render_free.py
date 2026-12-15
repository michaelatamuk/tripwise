"""Free Render demo config invariants: free plan, no disk, no payment requirement docs."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_free_render_config_has_no_disk_and_free_plan():
    free = _read("render-free.yaml")
    assert "plan: free" in free and "disk:" not in free and "sizeGB" not in free
    assert "healthCheckPath: /health" in free and "dockerfilePath: ./Dockerfile" in free
    assert "TRIPWISE_ACCESS_PASSWORD" in free and "sync: false" in free
    assert "TRIPWISE_DISABLE_WATCH_POLLER" in free
    assert "TRIPWISE_QUICK_LITE" in free
    # paid persistent blueprint remains separate and untouched
    paid = _read("render.yaml")
    assert "sizeGB: 1" in paid and "tripwise-data" in paid


def test_free_render_guide_explains_limits_and_manual_steps():
    doc = _read("docs/RENDER-FREE.md")
    for marker in ("no persistent disk", "sleep", "temporary", "New +", "Web Service",
                   "Instance Type", "Free", "no disk", "TRIPWISE_ACCESS_PASSWORD",
                   "do not enter a card", "render-free.yaml"):
        assert marker.lower() in doc.lower(), f"missing {marker}"
    assert "RENDER-FREE.md" in _read("docs/DEPLOYMENT.md")
    assert "RENDER-FREE.md" in _read("README.md") or "RENDER-FREE.md" in _read("README-RU.md")


def test_friendly_error_page_for_render_502_and_translations():
    js = _read("static/js/api_call.js")
    assert "_describeHttpError" in js and "_errForStatus" in js
    assert "Backend error:" not in js
    for key in ("err.serverRestarting", "err.network", "err.interrupted", "err.tooMany", "err.login", "err.server"):
        assert key in js, f"api_call.js missing {key}"
    helpers = _read("static/js/render_helpers.js")
    assert 'error.title' in helpers and 'common.tryAgain' in helpers
    i18n = _read("static/js/i18n.js")
    for key in ("error.title", "common.tryAgain", "err.serverRestarting", "err.network",
                "err.interrupted", "err.tooMany", "err.login", "err.server"):
        assert i18n.count(f'"{key}"') >= 3, f"missing translations for {key}"
    doc = _read("docs/RENDER-FREE.md")
    assert "502" in doc and "Instant Preview" in doc and "Try Again" in doc
