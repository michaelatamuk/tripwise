"""TW 4.0 M5.3 Agent sheet UX guardrail (desktop + phone, no overflow/errors).

Usage:
  TRIPWISE_URL=http://127.0.0.1:3027 python scripts/agent_ux_guardrail.py
Exit code 0 = all checks pass, 1 = failures.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

from playwright.async_api import async_playwright

BASE = os.environ.get("TRIPWISE_URL", "http://127.0.0.1:3027").rstrip("/")
FAILURES: list[str] = []
NOTES: list[str] = []


def check(cond: bool, msg: str, detail=None) -> None:
    if cond:
        NOTES.append(f"ok: {msg}")
    else:
        FAILURES.append(msg + (f" :: {detail}" if detail is not None else ""))
        print(f"FAIL: {msg} {detail if detail is not None else ''}")


async def _wait(ms: int) -> None:
    await asyncio.sleep(ms / 1000)


async def _open_rich_demo(page) -> None:
    await page.goto(BASE + "/?advisor=agent-ux", wait_until="domcontentloaded")
    await _wait(800)
    await page.locator("button.header-btn", has_text="My Trips").click()
    await page.wait_for_selector("#savedTripsModal", state="visible", timeout=8000)
    await _wait(250)
    await page.locator("#richDemoLoadBtn").click()
    await page.wait_for_function("S._richDemo===true && S.phase===9", timeout=30000)
    await _wait(1500)


async def _flow(browser, mobile: bool) -> None:
    label = "mobile" if mobile else "desktop"
    errors: list[str] = []
    bad: list[tuple[int, str]] = []
    if mobile:
        ctx = await browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True,
                                        has_touch=True, device_scale_factor=2)
    else:
        ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
    page = await ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("response", lambda r: bad.append((r.status, r.url)) if r.status >= 400 else None)
    try:
        await _open_rich_demo(page)
        caps = await page.evaluate("fetch('/api/agent/capabilities').then(r => r.json()).catch(() => null)")
        agent_enabled = bool(caps and caps.get("agentEnabled"))
        if not agent_enabled:
            # Free-host/disabled state: no Agent entry, but the offline queue remains usable.
            check(await page.locator("#agentOpenBtn").count() == 0,
                  f"{label}: Agent button hidden when capabilities disabled")
            await page.evaluate("openOfflineQueueModal()")
            await page.wait_for_selector("#offlineQueueContent", timeout=5000)
            qtx = await page.locator("#offlineQueueContent").inner_text()
            check("Offline queue" in qtx or "No offline items" in qtx or len(qtx.strip()) > 0,
                  f"{label}: offline queue modal opens when agent disabled", qtx[:120])
            await page.evaluate("closeOfflineQueueModal()")
            check(not errors, f"{label}: no page errors", errors[:3])
            real_bad = [(s, u) for s, u in bad if "favicon" not in u]
            check(not real_bad, f"{label}: no 4xx/5xx responses", real_bad[:3])
            return
        await page.wait_for_selector("#agentOpenBtn", timeout=8000)
        await page.locator("#agentOpenBtn").click()
        await page.wait_for_selector("#agentSheetOverlay:not([hidden])", timeout=6000)
        await _wait(700)
        check(await page.locator("#agentMoreBtn").count() == 1, f"{label}: More menu button present")
        await page.locator("#agentMoreBtn").click()
        await _wait(250)
        check(await page.locator("#agentMoreMenu").is_visible(), f"{label}: More menu opens")
        check(await page.locator("#agentMoreMenu [role=menuitem]").count() == 2, f"{label}: More menu has Checks and History")
        await page.keyboard.press("Escape")
        await _wait(200)
        check(await page.locator("#agentMoreMenu").is_hidden(), f"{label}: Escape closes More menu first")
        geo = await page.evaluate("""() => {
          const o = document.getElementById('agentSheetOverlay');
          const s = o && o.querySelector('.agent-sheet');
          const r = s ? s.getBoundingClientRect() : null;
          return {w: r ? Math.round(r.width) : 0, h: r ? Math.round(r.height) : 0,
                  left: r ? Math.round(r.left) : 0, top: r ? Math.round(r.top) : 0,
                  vw: innerWidth, vh: innerHeight,
                  sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
                  focus: document.activeElement && document.activeElement.id,
                  inSheet: !!(document.activeElement && document.activeElement.closest && document.activeElement.closest('.agent-sheet'))};
        }""")
        check(geo["w"] <= geo["vw"] and geo["left"] >= 0, f"{label}: sheet fits viewport", geo)
        check(geo["sw"] <= geo["cw"], f"{label}: no horizontal page overflow with sheet open", geo)
        check(geo["focus"] in ("agentSheetClose", "agentRefreshBtn") or geo["inSheet"], f"{label}: focus moved into sheet", geo)

        # Ask -> proposal -> Apply -> Undo (clean sample: budget trim is an applicable change).
        await page.fill("#agentCommandInput", "Cut budget by 15%")
        await page.locator("#agentAskBtn").click()
        await page.wait_for_selector("[data-prop-apply]", timeout=18000)
        await _wait(300)
        check(await page.locator(".agent-bubble-user", has_text="Cut budget by 15%").count() >= 1,
              f"{label}: chat shows the request that was sent")
        await page.locator("[data-prop-apply]").first.click()
        await page.wait_for_selector("[data-prop-undo]", timeout=15000)
        await _wait(300)
        check(True, f"{label}: proposal apply leaves Undo available")
        await page.locator("[data-prop-undo]").first.click()
        await page.wait_for_function(
            "() => /Undone\\./.test((document.getElementById('agentSheetBody') || {}).innerText || '')",
            timeout=15000,
        )
        await _wait(300)
        check(True, f"{label}: proposal undo confirms in chat")

        # Today briefing card (quick check fills the composer first).
        await page.locator("#agentTodayBtn").click()
        await _wait(150)
        await page.locator("#agentAskBtn").click()
        await page.wait_for_selector('[data-testid="agent-today-card"]', timeout=15000)
        txt = await page.locator('[data-testid="agent-today-card"]').inner_text()
        check(any(k in txt for k in ("Next stop", "First stop", "Следующая", "Первый пункт")),
              f"{label}: Day briefing card shows stop", txt[:160])
        if "Day preview" in txt or "Предпросмотр дня" in txt:
            check("not today" in txt or "не сегодняшнего" in txt,
                  f"{label}: upcoming-trip briefing is labelled as a preview, not today", txt[:200])
        await _wait(300)

        # Checks sub-view: last/next check + preview-only alerts note + Check now cooldown.
        await page.locator("#agentMoreBtn").click()
        await _wait(200)
        await page.locator('[data-agent-open-tab="missions"]').click()
        await _wait(400)
        if caps.get("shadowWatches"):
            check(await page.locator('[data-testid="agent-alerts-preview-note"]').is_visible(), f"{label}: Checks explains preview-only alerts")
        mbody = await page.locator("#agentSheetBody").inner_text()
        check("Last checked" in mbody or "Последняя" in mbody, f"{label}: missions show last checked", mbody[:200])
        run_btn = page.locator("[data-mission-run]").first
        if await run_btn.count():
            await run_btn.click()
            await _wait(900)
            # Button either disabled/cooldown text or sheet switched to proposals/briefing.
            disabled = await page.locator("[data-mission-run]:disabled").count()
            body_txt = await page.locator("#agentSheetBody").inner_text()
            msg_txt = await page.locator("#agentSheetMsg").inner_text() if await page.locator("#agentSheetMsg").is_visible() else ""
            combined = body_txt + "\n" + msg_txt
            check(disabled > 0 or any(k in combined for k in ("Check again", "Proposal", "Day briefing", "Day preview", "Today")),
                  f"{label}: manual Check now enters cooldown or result state", combined[:200])

        # Assistant preferences are global and live in Settings -> Assistant preferences.
        await page.locator("#agentSheetClose").click()
        await _wait(300)
        await page.evaluate("showSettingsModal()")
        await page.wait_for_selector("#settingsModal", state="visible", timeout=5000)
        await page.locator('[data-settings-nav="assistant"]').click()
        await page.wait_for_selector("#agentBriefGoal", timeout=8000)
        await _wait(350)
        brief_txt = await page.locator("#settingsAssistantHost").inner_text()
        check("maxSteps" not in brief_txt and "maxToolCalls" not in brief_txt,
              f"{label}: Preferences hides technical limits", brief_txt[:200])
        check("Preferences" in brief_txt or "Save preferences" in brief_txt or "saved automatically" in brief_txt,
              f"{label}: Preferences explains itself in plain language", brief_txt[:200])
        await page.fill("#agentBriefGoal", "Guardrail relaxed pace")
        await page.select_option("#agentBriefPace", "relaxed")
        await page.locator("#agentBriefWalking").focus()
        await _wait(800)
        saved_goal = await page.evaluate("""async () => {
          const r = await fetch('/api/agent/preferences');
          const j = await r.json();
          return j && j.preferences ? j.preferences.goal : null;
        }""")
        check(saved_goal == "Guardrail relaxed pace", f"{label}: preferences auto-save goal", saved_goal)
        await page.locator("#agentBriefReset").click()
        await _wait(800)
        reset_goal = await page.evaluate("""async () => {
          const r = await fetch('/api/agent/preferences');
          const j = await r.json();
          return j && j.preferences ? j.preferences.goal : null;
        }""")
        check(reset_goal != "Guardrail relaxed pace", f"{label}: preferences reset restores defaults", reset_goal)
        await page.evaluate("closeSettingsModal()")
        await _wait(300)
        await page.wait_for_selector("#agentOpenBtn", timeout=8000)
        await page.locator("#agentOpenBtn").click()
        await page.wait_for_selector("#agentSheetOverlay:not([hidden])", timeout=6000)
        await _wait(700)
        await page.locator("#agentMoreBtn").click()
        await _wait(200)
        await page.locator('[data-agent-open-tab="activity"]').click()
        await _wait(350)
        atxt = await page.locator("#agentSheetBody").inner_text()
        check(len(atxt.strip()) > 0 and "data-event-type" not in atxt,
              f"{label}: Activity tab renders recent events", atxt[:140])
        check(await page.locator("#agentSheetBody [data-event-type]").count() >= 1,
              f"{label}: Activity tab shows event rows")

        overflow = await page.evaluate("({sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth})")
        check(overflow["sw"] <= overflow["cw"], f"{label}: no horizontal overflow after flows", overflow)
        await page.keyboard.press("Escape")
        await _wait(350)
        hidden = await page.locator("#agentSheetOverlay").is_hidden()
        focus = await page.evaluate("document.activeElement && document.activeElement.id")
        check(hidden, f"{label}: Escape closes sheet")
        check(focus == "agentOpenBtn", f"{label}: focus returns to Agent button", focus)

        # Offline queue modal captures pending items locally and allows removal while offline.
        await ctx.set_offline(True)
        await page.evaluate("OfflineQueue.enqueue(S._serverTripId, 'transit_note', {dayIndex: 0, note: 'Offline guardrail note'})")
        await page.evaluate("openOfflineQueueModal()")
        await page.wait_for_selector("#offlineQueueContent .offline-queue-row", timeout=5000)
        qtext = await page.locator("#offlineQueueContent").inner_text()
        check("Offline guardrail note" in qtext, f"{label}: offline queue modal shows pending capture", qtext[:160])
        await page.evaluate("removeOfflineQueueItem(OfflineQueue.list(S._serverTripId).slice(-1)[0].id)")
        await _wait(250)
        check(await page.evaluate("OfflineQueue.list(S._serverTripId).length") == 0,
              f"{label}: offline queue item removable")
        await page.evaluate("OfflineQueue.enqueue(S._serverTripId, 'transit_note', {dayIndex: 1, note: 'Offline sync guardrail'})")
        await ctx.set_offline(False)
        try:
            await page.wait_for_function(
                "() => { const l = OfflineQueue.list(S._serverTripId); return l.length === 1 && l[0].status === 'synced'; }",
                timeout=12000,
            )
            synced_ok = True
        except Exception:
            synced_ok = False
        check(synced_ok, f"{label}: offline queue auto-syncs when back online")
        await page.evaluate("clearSyncedOfflineQueue()")
        await _wait(200)
        check(await page.evaluate("OfflineQueue.list(S._serverTripId).length") == 0,
              f"{label}: synced offline item clearable")
        await page.evaluate("closeOfflineQueueModal()")
        await _wait(250)
        check(not errors, f"{label}: no page errors", errors[:3])
        real_bad = [(s, u) for s, u in bad if "favicon" not in u]
        check(not real_bad, f"{label}: no 4xx/5xx responses", real_bad[:3])
    except Exception as exc:  # noqa: BLE001
        FAILURES.append(f"{label}: flow crashed: {type(exc).__name__}: {exc}")
        print(f"FAIL: {label} flow crashed: {exc}")
    finally:
        await ctx.close()


async def _rtl_flow(browser, mobile: bool) -> None:
    label = "he-rtl-mobile" if mobile else "he-rtl-desktop"
    errors: list[str] = []
    if mobile:
        ctx = await browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True,
                                        has_touch=True, device_scale_factor=2)
    else:
        ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
    await ctx.add_init_script("try{localStorage.setItem('tw_locale','he')}catch(e){}")
    page = await ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    try:
        await page.goto(BASE + "/?advisor=agent-ux-rtl", wait_until="domcontentloaded")
        await _wait(900)
        await page.locator("button.header-btn[onclick='showSavedTripsModal()']").click()
        await page.wait_for_selector("#savedTripsModal", state="visible", timeout=8000)
        await _wait(250)
        await page.locator("#richDemoLoadBtn").click()
        await page.wait_for_function("S._richDemo===true && S.phase===9", timeout=30000)
        await _wait(1400)
        await page.wait_for_selector("#agentOpenBtn", timeout=8000)
        await page.locator("#agentOpenBtn").click()
        await page.wait_for_selector("#agentSheetOverlay:not([hidden])", timeout=6000)
        await _wait(600)
        geo = await page.evaluate("""() => {
          const s = document.querySelector('.agent-sheet');
          const r = s ? s.getBoundingClientRect() : null;
          return {w: r ? Math.round(r.width) : 0, left: r ? Math.round(r.left) : 0,
                  right: r ? Math.round(r.right) : 0, vw: innerWidth,
                  sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
                  dir: document.documentElement.dir || document.body.dir || getComputedStyle(document.body).direction,
                  text: (document.getElementById('agentSheetBody') || {}).innerText || ''};
        }""")
        check(geo["dir"].lower() == "rtl", f"{label}: document direction is RTL", geo["dir"])
        check(geo["w"] <= geo["vw"] and geo["left"] >= 0 and geo["right"] <= geo["vw"] + 1,
              f"{label}: sheet fits viewport in RTL", geo)
        check(geo["sw"] <= geo["cw"], f"{label}: no horizontal overflow in RTL", geo)
        check(any(ch in geo["text"] for ch in ("הצעות", "סוכן", "צריך", "שליחה", "תדריך", "מעקב", "מה להחליט", "בדיקה")),
              f"{label}: Agent UI text is Hebrew", geo["text"][:120])
        await page.keyboard.press("Escape")
        await _wait(250)
        check(await page.locator("#agentSheetOverlay").is_hidden(), f"{label}: Escape closes sheet")
        await page.evaluate("openOfflineQueueModal()")
        await _wait(350)
        mgeo = await page.evaluate("""() => {
          const box = document.querySelector('#offlineQueueModal .modal-box');
          const r = box ? box.getBoundingClientRect() : null;
          return {w: r ? Math.round(r.width) : 0, left: r ? Math.round(r.left) : 0,
                  right: r ? Math.round(r.right) : 0, vw: innerWidth,
                  sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
                  text: (document.getElementById('offlineQueueContent') || {}).innerText || ''};
        }""")
        check(mgeo["w"] <= mgeo["vw"] and mgeo["left"] >= 0 and mgeo["right"] <= mgeo["vw"] + 1,
              f"{label}: offline queue modal fits RTL viewport", mgeo)
        check(mgeo["sw"] <= mgeo["cw"], f"{label}: no horizontal overflow in RTL queue modal", mgeo)
        check(any(ch in mgeo["text"] for ch in ("תור", "לא מקוון", "פריטים", "הערות")),
              f"{label}: offline queue modal text is Hebrew", mgeo["text"][:120])
        await page.evaluate("closeOfflineQueueModal()")
        await _wait(200)
        check(not errors, f"{label}: no page errors", errors[:3])
    except Exception as exc:  # noqa: BLE001
        FAILURES.append(f"{label}: flow crashed: {type(exc).__name__}: {exc}")
        print(f"FAIL: {label} flow crashed: {exc}")
    finally:
        await ctx.close()


async def _offline_pack_flow(browser) -> None:
    label = "offline-pack"
    ctx = await browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page = await ctx.new_page()
    try:
        await _open_rich_demo(page)
        html = await page.evaluate("""async () => {
          const r = await fetch('/api/trips/' + encodeURIComponent(S._serverTripId) + '/offline-pack',
            {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'});
          return await r.text();
        }""")
        check("Trip wallet" in html and "Privacy:" in html and "<script src=" not in html.lower(),
              f"{label}: generated self-contained pack with wallet")
    except Exception as exc:  # noqa: BLE001
        FAILURES.append(f"{label}: generation failed: {type(exc).__name__}: {exc}")
        await ctx.close()
        return
    await ctx.close()
    path = Path(tempfile.mktemp(prefix="tripwise-offline-", suffix=".html"))
    path.write_text(html, encoding="utf-8")
    reqs: list[str] = []
    errors: list[str] = []
    octx = await browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    await octx.set_offline(True)
    opage = await octx.new_page()
    opage.on("request", lambda r: reqs.append(r.url))
    opage.on("pageerror", lambda e: errors.append(str(e)))
    try:
        await opage.goto(path.as_uri(), wait_until="domcontentloaded")
        await _wait(500)
        body = await opage.locator("body").inner_text()
        check("Trip wallet" in body and "Privacy:" in body, f"{label}: opens offline with wallet/privacy")
        ext = [u for u in reqs if u.startswith("http://") or u.startswith("https://")]
        check(not ext, f"{label}: no external requests while offline", ext[:3])
        geo = await opage.evaluate("({sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth})")
        check(geo["sw"] <= geo["cw"], f"{label}: no horizontal overflow on 390px", geo)
        check(not errors, f"{label}: no page errors", errors[:3])
    except Exception as exc:  # noqa: BLE001
        FAILURES.append(f"{label}: offline open failed: {type(exc).__name__}: {exc}")
    finally:
        await octx.close()
        try:
            path.unlink()
        except OSError:
            pass


async def _planning_assistant_flow(browser) -> None:
    """Entry composer: prompt -> Build my trip -> progress card -> Your trip."""
    for label, mobile in (("planning-composer-desktop", False), ("planning-composer-mobile", True)):
        if mobile:
            ctx = await browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True,
                                            has_touch=True, device_scale_factor=2)
        else:
            ctx = await browser.new_context(viewport={"width": 1280, "height": 900})
        page = await ctx.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        try:
            await page.goto(BASE + "/?advisor=planning-assistant" + ("-m" if mobile else ""), wait_until="domcontentloaded")
            await _wait(900)
            await page.wait_for_selector('[data-testid="planning-assistant"]', state="visible", timeout=9000)
            check(await page.locator("#paGoalInput").is_visible(), f"{label}: trip prompt is visible on entry")
            check(await page.locator("#paPlanBtn").is_disabled(), f"{label}: Build my trip starts disabled until prompt has text")
            await page.fill("#paGoalInput", "5 slow days in Lisbon")
            check(await page.locator("#paPlanBtn").is_enabled(), f"{label}: Build my trip enables with a prompt")
            await page.evaluate("S.serverMode='sample'; if(typeof updateModeBadge==='function') updateModeBadge();")
            await page.locator("#paPlanBtn").click()
            await page.wait_for_selector(".pa-steps", state="visible", timeout=6000)
            check(await page.locator("#paStopBtn").is_visible(), f"{label}: build progress shows Stop")
            check(await page.locator(".pa-steps-meta .pa-mode-chip").count() >= 1, f"{label}: build progress shows mode metadata")
            await page.wait_for_function(
                "() => S.phase === 9 && !!document.querySelector('[data-testid=\"trip-masthead\"]')",
                timeout=60000,
            )
            check(True, f"{label}: Build my trip lands on Your trip")
            overflow = await page.evaluate("({sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth})")
            check(overflow["sw"] <= overflow["cw"], f"{label}: no horizontal overflow", overflow)
            check(not errors, f"{label}: no page errors", errors[:3])
        except Exception as exc:  # noqa: BLE001
            FAILURES.append(f"{label}: flow crashed: {type(exc).__name__}: {exc}")
            print(f"FAIL: {label} flow crashed: {exc}")
        finally:
            await ctx.close()


async def main() -> int:
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        try:
            await _planning_assistant_flow(browser)
            await _flow(browser, mobile=False)
            await _flow(browser, mobile=True)
            await _rtl_flow(browser, mobile=False)
            await _rtl_flow(browser, mobile=True)
            await _offline_pack_flow(browser)
        finally:
            await browser.close()
    print(f"Agent UX guardrail: {len(NOTES)} checks passed, {len(FAILURES)} failure(s)")
    if FAILURES:
        print(json.dumps({"failures": FAILURES}, ensure_ascii=False, indent=2))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
