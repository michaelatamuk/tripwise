"""P5-4 accessibility invariants (static checks on shipped UI assets)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_skip_link_focus_outline_reduced_motion_and_touch_targets():
    html = _read("static/index.html")
    assert 'class="skip-link"' in html and 'href="#mainContent"' in html
    assert 'id="mainContent"' in html and 'tabindex="-1"' in html
    css = _read("static/css/style.css")
    assert ".skip-link:focus" in css
    assert "focus-visible" in css and "prefers-reduced-motion" in css
    assert "min-height: 44px" in css
    assert "prefers-reduced-motion" in _read("static/js/confetti.js")


def test_modal_focus_trap_and_keyboard_escape_helpers_present():
    ui = _read("static/js/ui.js")
    assert "aria-modal" in ui and "data-autofocus" in ui
    assert "e.key==='Escape'" in ui and "e.key==='Tab'" in ui
    assert "trigger.focus" in ui  # focus returns to the opener after close


def test_form_and_image_accessible_names():
    live = _read("static/js/live_trip.js")
    assert 'id="todayTransitNote" aria-label="Transit note for this day"' in live
    summary = _read("static/js/phase_renderer_summary.js")
    # summary card thumbnails must have descriptive alt text, not empty alt=""
    assert 'alt="${esc(fl.airline' in summary
    assert 'alt="${esc(ht.name' in summary
    assert 'alt="${esc(a.name' in summary
    i18n = _read("static/js/i18n.js")
    for phrase in ("Перейти к основному содержимому", "דלג לתוכן הראשי", "跳到主要内容"):
        assert phrase in i18n
