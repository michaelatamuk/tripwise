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
    assert 'id="todayTransitNote" class="textarea"' in live and 'aria-label="${_esc(_u("Transit note for this day"))}"' in live
    summary = _read("static/js/phase_renderer_summary.js")
    # summary card thumbnails must have descriptive alt text, not empty alt=""
    assert 'alt="${esc(fl.airline' in summary
    assert 'alt="${esc(ht.name' in summary
    assert 'alt="${esc(a.name' in summary
    i18n = _read("static/js/i18n.js")
    for phrase in ("Перейти к основному содержимому", "דלג לתוכן הראשי", "跳到主要内容"):
        assert phrase in i18n


def test_axe_audit_script_vendored_and_serious_fixes_present():
    assert (ROOT / "scripts" / "a11y_audit.py").exists()
    axe = ROOT / "scripts" / "vendor" / "axe.min.js"
    assert axe.exists() and axe.stat().st_size > 100_000
    rail = _read("static/js/trip_rail.js")
    assert 'role="progressbar" aria-label=' in rail and "aria-valuetext" in rail
    itin = _read("static/js/phase_renderer_itinerary.js")
    # outer row is no longer a nested interactive role=button; map badge is a real button
    assert 'class="map-badge-btn"' in itin and 'aria-label="Show ${esc(item.activity)} on map"' in itin
    assert 'class="itinerary-item ${canLink?"map-link":""}${item.locked?" locked-item":""}" data-day="${di+1}" data-seq="${mySeq||""}" ${attrs}>' in itin
    assert 'role="button" tabindex="0" onclick="focusMapStop' not in itin.split("const attrs=canLink?")[1].split(";", 1)[0]
    trip_map = _read("static/js/trip_map.js")
    assert 'markerEl.setAttribute("aria-label",label)' in trip_map
    assert 'hotelEl.setAttribute("aria-label",label)' in trip_map
