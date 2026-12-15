"""P5-1 PWA polish static invariants: update prompt, install flow, offline shell, safe areas."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_pwa_update_prompt_install_flow_and_offline_restore():
    pwa = _read("static/js/pwa.js")
    assert "beforeinstallprompt" in pwa and "installTripWiseApp" in pwa
    assert "pwaUpdateBanner" in pwa and "reloadToUpdate" in pwa and "SKIP_WAITING" in pwa
    assert "offlineBanner" in pwa and "controllerchange" in pwa
    html = _read("static/index.html")
    assert 'id="pwaInstallBtn"' in html and "hidden" in html.split('id="pwaInstallBtn"', 1)[1].split(">", 1)[0]
    restore = _read("static/js/save_load_trips.js")
    assert "restoreActiveTripOffline" in restore and "saveActiveTripSnapshot" in restore


def test_service_worker_shell_completeness_and_safe_areas():
    sw = _read("static/sw.js")
    assert "tripwise-shell-v48" in sw
    assert "SKIP_WAITING" in sw and "self.skipWaiting()" in sw
    # new feature scripts are in the offline shell list
    for asset in ("/static/js/i18n.js", "/static/js/feedback.js", "/static/js/booking_links.js",
                  "/static/js/price_quotes.js", "/static/js/before_you_go.js"):
        assert asset in sw, f"missing from SW shell: {asset}"
    css = _read("static/css/components.css")
    assert "update-banner" in css and "env(safe-area-inset-top)" in css and "env(safe-area-inset-bottom)" in css
    css_main = _read("static/css/style.css")
    assert "env(safe-area-inset-left)" in css_main or "env(safe-area-inset-bottom)" in css_main
    manifest = json.loads(_read("static/manifest.webmanifest"))
    assert manifest["display"] == "standalone" and manifest["start_url"] == "/"
    assert any(i["sizes"] == "192x192" for i in manifest["icons"])
