"""TripWise accessibility audit with axe-core (WCAG 2.1 A/AA).

Usage:
    python scripts/a11y_audit.py [--url http://localhost:3025] [--json report.json]
Requires a running TripWise server and Playwright + Chromium. axe-core is vendored
under scripts/vendor/axe.min.js so the audit works offline.
Exit code 0 when no critical/serious violations are found, 1 otherwise.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
AXE = ROOT / "scripts" / "vendor" / "axe.min.js"


def _server_trip_ids(base: str):
    try:
        with urllib.request.urlopen(base + "/api/trips", timeout=3) as r:
            return {t["id"] for t in json.loads(r.read().decode("utf-8")).get("trips", [])}
    except Exception:
        return set()


def _run_axe(pg):
    pg.add_script_tag(path=str(AXE))
    return pg.evaluate("""async () => {
      if (!window.axe) return {error: 'axe not loaded', violations: []};
      const res = await axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa'] } });
      return {
        violations: res.violations.map(v => ({
          id: v.id, impact: v.impact, help: v.help,
          nodes: v.nodes.slice(0, 8).map(n => ({ target: n.target, summary: (n.failureSummary || '').slice(0, 220) }))
        }))
      };
    }""")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=os.environ.get("TRIPWISE_URL", "http://localhost:3025"))
    ap.add_argument("--json", dest="json_out", default="")
    ap.add_argument("--max-impact", default="serious", choices=["critical", "serious", "moderate", "minor"],
                    help="lowest impact level that fails the audit (default serious)")
    args = ap.parse_args(argv)
    base = args.url.rstrip("/")
    if not AXE.exists():
        print(f"axe-core not found at {AXE}", file=sys.stderr)
        return 2
    before_ids = _server_trip_ids(base)
    screens = []
    page_errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: page_errors.append(str(e)))
        pg.goto(base + "/?a11y_audit=1", wait_until="domcontentloaded")
        pg.wait_for_timeout(900)

        def audit(name):
            res = _run_axe(pg)
            if res.get("error"):
                page_errors.append(f"{name}: {res['error']}")
            screens.append({"screen": name, "violations": res.get("violations", [])})

        audit("welcome")
        # Open the rich demo from My Trips (the wizard stays focused on planning).
        pg.locator("button.header-btn", has_text="My Trips").click()
        pg.wait_for_selector("#richDemoLoadBtn", timeout=6000)
        pg.locator("#richDemoLoadBtn").click()
        pg.wait_for_function("S._richDemo === true && S.phase === 9", timeout=20000)
        pg.wait_for_timeout(900)
        audit("demo-overview")
        # TW 4.0 Agent sheet surfaces (when the agent is enabled on this server).
        if pg.locator("#agentOpenBtn").count():
            pg.locator("#agentOpenBtn").click()
            pg.wait_for_selector("#agentSheetOverlay:not([hidden])", timeout=6000)
            pg.wait_for_timeout(500)
            audit("agent-sheet-proposals")
            pg.locator("#agentMoreBtn").click()
            pg.wait_for_timeout(200)
            pg.locator('[data-agent-open-tab="missions"]').click()
            pg.wait_for_timeout(350)
            audit("agent-sheet-checks")
            pg.locator("#agentSheetClose").click()
            pg.wait_for_timeout(250)
            pg.evaluate("showSettingsModal()")
            pg.wait_for_timeout(400)
            pg.locator('[data-settings-nav="assistant"]').click()
            pg.wait_for_selector("#agentBriefGoal", timeout=8000)
            pg.wait_for_timeout(350)
            audit("settings-assistant")
            pg.evaluate("closeSettingsModal()")
            pg.wait_for_timeout(250)
            if pg.locator("#agentOpenBtn").count():
                pg.locator("#agentOpenBtn").click()
                pg.wait_for_selector("#agentSheetOverlay:not([hidden])", timeout=6000)
                pg.wait_for_timeout(500)
                pg.locator("#agentMoreBtn").click()
                pg.wait_for_timeout(200)
                pg.locator('[data-agent-open-tab="activity"]').click()
                pg.wait_for_timeout(350)
                audit("agent-sheet-history")
                pg.keyboard.press("Escape")
                pg.wait_for_timeout(300)
            pg.evaluate("openOfflineQueueModal()")
            pg.wait_for_timeout(350)
            audit("offline-queue-modal")
            pg.evaluate("closeOfflineQueueModal()")
            pg.wait_for_timeout(250)
        # Plan stage with side rail of 6 section tabs
        pg.evaluate("setPhase(3)")
        pg.wait_for_timeout(500)
        audit("plan-destinations")
        pg.evaluate("setPhase(9)")
        pg.wait_for_timeout(500)
        pg.locator("#tripModeWork").click()
        pg.wait_for_timeout(700)
        audit("demo-manage")
        # Today & alerts inline panel + Test a day tab
        pg.locator(".summary-tool-btn", has_text="Today & alerts").click()
        pg.wait_for_selector("#todayInlineContent [data-testid=today-legs]", timeout=12000)
        pg.wait_for_timeout(300)
        audit("today-panel")
        pg.locator('[data-today-tab="testday"]').click()
        pg.wait_for_selector("#testDayInlineContent [data-testid=trip-simulator]", timeout=12000)
        pg.wait_for_timeout(300)
        audit("test-day-panel")
        # Plan styles inline panel
        pg.locator(".summary-tool-btn", has_text="Trip style").click()
        pg.wait_for_selector("#planStylesInlineContent [data-testid=scenario-compare]", timeout=12000)
        pg.wait_for_timeout(300)
        audit("plan-styles-panel")
        # Check trip -> Facts & sources tab
        pg.locator(".summary-tool-btn", has_text="Trip check").click()
        pg.wait_for_selector("#reviewRunBtn", timeout=8000)
        pg.locator('[data-check-tab="facts"]').click()
        pg.wait_for_selector("#factsInlineContent [data-testid=claim-ledger]", timeout=12000)
        pg.wait_for_timeout(300)
        audit("check-facts-panel")
        # Spending inline panel
        pg.locator(".summary-tool-btn", has_text="Spending").click()
        pg.wait_for_selector("#spendInlineContent [data-testid=spend-summary]", timeout=10000)
        pg.wait_for_timeout(300)
        audit("spending-panel")
        # Calendar sync inline panel (no popup)
        pg.locator(".summary-tool-btn", has_text="Calendar sync").click()
        pg.wait_for_selector("#calendarSyncContent #calPaste", timeout=8000)
        pg.wait_for_timeout(300)
        audit("calendar-sync-panel")
        # Change trip + Optimizer modal
        pg.locator(".summary-tool-btn", has_text="Make changes").click()
        pg.wait_for_timeout(350)
        pg.locator("#optimizerOpenBtn").click()
        pg.wait_for_selector("#optimizerDaySelect", timeout=6000)
        pg.wait_for_timeout(250)
        audit("optimizer-modal")
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(250)
        # Multi-city inline panel
        pg.locator(".summary-tool-btn", has_text="Multi-city").click()
        pg.wait_for_selector("#multicityInlineContent #mcCheckBtn", timeout=8000)
        pg.wait_for_timeout(300)
        audit("multicity-panel")
        # Settings modal + utilities
        pg.locator("button.header-btn", has_text="Settings").click()
        pg.wait_for_selector("#settingsModal", state="visible", timeout=6000)
        if pg.locator('[data-settings-nav="planning"]').count():
            pg.locator('[data-settings-nav="planning"]').click()
        pg.wait_for_selector(".engine-card", timeout=6000)
        pg.wait_for_timeout(300)
        audit("settings-modal")
        pg.locator('[data-settings-nav="notifications"]').click()
        pg.wait_for_timeout(250)
        audit("settings-notifications")
        pg.locator('[data-settings-nav="privacy"]').click()
        pg.wait_for_timeout(250)
        audit("settings-privacy")
        pg.locator('[data-settings-nav="memory"]').click()
        pg.wait_for_timeout(250)
        pg.wait_for_function("document.querySelectorAll('[data-settings-pane=\"memory\"] #memoryContent .memory-row').length >= 1", timeout=8000)
        audit("settings-memory")
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(250)
        # Help center modal + feedback from Help
        pg.locator("#helpOpenBtn").click()
        pg.wait_for_selector("[data-testid=help-sections]", timeout=6000)
        pg.wait_for_timeout(250)
        audit("help-modal")
        pg.locator("#helpFeedbackBtn").click()
        pg.wait_for_selector("#feedbackMessage", timeout=6000)
        pg.wait_for_timeout(250)
        audit("feedback-modal")
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(250)
        # Mobile 390 manage screen
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.wait_for_timeout(500)
        audit("mobile-390-manage")
        if pg.locator("#agentOpenBtn").count():
            pg.locator("#agentOpenBtn").click()
            pg.wait_for_selector("#agentSheetOverlay:not([hidden])", timeout=6000)
            pg.wait_for_timeout(450)
            audit("mobile-390-agent-sheet")
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(250)
        browser.close()
    # Cleanup any server trips created by the audit itself.
    after = _server_trip_ids(base)
    for tid in sorted(after - before_ids):
        try:
            req = urllib.request.Request(base + "/api/trips/" + tid, method="DELETE")
            urllib.request.urlopen(req, timeout=5).read()
        except Exception:
            pass
    rank = {"minor": 1, "moderate": 2, "serious": 3, "critical": 4}
    threshold = rank[args.max_impact]
    failing = []
    total = 0
    for s in screens:
        for v in s["violations"]:
            total += 1
            if rank.get(v.get("impact") or "minor", 1) >= threshold:
                failing.append((s["screen"], v))
    report = {"url": base, "screens": screens, "pageErrors": page_errors,
              "failingCount": len(failing), "totalViolationTypes": total, "maxImpact": args.max_impact}
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"TripWise accessibility audit: {len(screens)} screens, {len(failing)} failing violation type(s) at {args.max_impact}+")
    for screen, v in failing:
        print(f"  [{v.get('impact')}] {screen}: {v.get('id')} — {v.get('help')}")
        for n in v.get("nodes", [])[:4]:
            print(f"      {' '.join(map(str, n.get('target', [])))[:100]}")
    if page_errors:
        print("Page errors:", page_errors[:5])
    return 0 if not failing and not page_errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
