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
        if caps.get("shadowWatches"):
            check(await page.locator("#agentShadowBadge").is_visible(), f"{label}: shadow watch badge visible")
        else:
            check(not await page.locator("#agentShadowBadge").is_visible(), f"{label}: shadow badge hidden when off")
        # Keyboard tab navigation.
        await page.locator('[data-agent-tab="proposals"]').focus()
        await page.keyboard.press("ArrowRight")
        await _wait(200)
        active_tab = await page.locator("#agentSheetOverlay .agent-tab.active").get_attribute("data-agent-tab")
        check(active_tab == "missions", f"{label}: ArrowRight switches to Missions tab", active_tab)
        await page.keyboard.press("ArrowLeft")
        await _wait(200)
        active_tab2 = await page.locator("#agentSheetOverlay .agent-tab.active").get_attribute("data-agent-tab")
        check(active_tab2 == "proposals", f"{label}: ArrowLeft returns to Proposals tab", active_tab2)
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

        # Ask -> proposal -> Apply -> Undo.
        await page.fill("#agentCommandInput", "Swap hotel to a boutique under $420/night")
        await page.locator("#agentAskBtn").click()
        await page.wait_for_selector("[data-prop-apply]", timeout=18000)
        await _wait(300)
        await page.locator("[data-prop-apply]").first.click()
        await page.wait_for_function("""() => {
          const s = TripStore.getSelections();
          const h = s && typeof s.hotel === 'number' ? S.hotels[s.hotel] : s && s.hotel;
          return !!(h && h.name && h.name.indexOf('Casa Fuster') >= 0);
        }""", timeout=15000)
        await page.wait_for_selector("[data-prop-undo]", timeout=8000)
        check(True, f"{label}: proposal apply changed hotel")
        await page.locator("[data-prop-undo]").first.click()
        await page.wait_for_function("""() => {
          const s = TripStore.getSelections();
          const h = s && typeof s.hotel === 'number' ? S.hotels[s.hotel] : s && s.hotel;
          return !!(h && h.name && h.name.indexOf('Hotel Arts') >= 0);
        }""", timeout=15000)
        check(True, f"{label}: proposal undo restored hotel")

        # Today briefing card.
        await page.locator("#agentTodayBtn").click()
        await page.wait_for_selector('[data-testid="agent-today-card"]', timeout=15000)
        txt = await page.locator('[data-testid="agent-today-card"]').inner_text()
        check(any(k in txt for k in ("Next stop", "First stop", "Следующая", "Первый пункт")),
              f"{label}: Day briefing card shows stop", txt[:160])
        if "Day preview" in txt or "Предпросмотр дня" in txt:
            check("not today" in txt or "не сегодняшнего" in txt,
                  f"{label}: upcoming-trip briefing is labelled as a preview, not today", txt[:200])
        await _wait(300)

        # Missions tab last/next check + Check now cooldown.
        await page.locator('[data-agent-tab="missions"]').click()
        await _wait(400)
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

        # Brief editor saves via API and updates the sheet.
        await page.locator('[data-agent-tab="brief"]').click()
        await _wait(350)
        brief_txt = await page.locator("#agentSheetBody").inner_text()
        check("maxSteps" not in brief_txt and "maxToolCalls" not in brief_txt,
              f"{label}: Preferences hides technical limits", brief_txt[:200])
        check("Preferences" in brief_txt or "Настройки" in brief_txt or "Save preferences" in brief_txt or "Сохранить настройки" in brief_txt,
              f"{label}: Preferences explains itself in plain language", brief_txt[:200])
        await page.fill("#agentBriefGoal", "Guardrail relaxed pace")
        await page.select_option("#agentBriefPace", "relaxed")
        await page.locator("#agentBriefSave").click()
        await _wait(700)
        saved_goal = await page.evaluate("""async () => {
          const r = await fetch('/api/trips/' + encodeURIComponent(S._serverTripId) + '/agent/brief');
          const j = await r.json();
          return j && j.brief ? j.brief.goal : null;
        }""")
        check(saved_goal == "Guardrail relaxed pace", f"{label}: brief editor saves goal", saved_goal)
        await page.locator("#agentBriefReset").click()
        await _wait(600)
        reset_goal = await page.evaluate("""async () => {
          const r = await fetch('/api/trips/' + encodeURIComponent(S._serverTripId) + '/agent/brief');
          const j = await r.json();
          return j && j.brief ? j.brief.goal : null;
        }""")
        check(reset_goal != "Guardrail relaxed pace", f"{label}: brief reset restores defaults", reset_goal)

        await page.locator('[data-agent-tab="activity"]').click()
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
        check(any(ch in geo["text"] for ch in ("הצעות", "סוכן", "צריך", "שליחה", "תדריך", "מעקב")),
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
    """M2.1a: Assistant planning composer from step 0, <=3 questions, no hidden save, review/pick/accept."""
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
            await _wait(800)
            await page.evaluate("S.serverMode='sample'; S.phase=3; S.maxPhase=Math.max(S.maxPhase||0,3); if(typeof updateModeBadge==='function') updateModeBadge(); render();")
            await _wait(350)
            if not mobile:
                await page.locator("#railAssistantChip").click()
                await _wait(350)
            await page.wait_for_selector('[data-testid="planning-assistant"]', state="visible", timeout=9000)
            summary = page.locator('[data-testid="planning-assistant"] summary.pa-summary')
            check(await summary.is_visible(), f"{label}: compact Plan with Assistant trigger visible at step 0")
            check(not await page.locator("#paDisclosure").evaluate("d => d.open"),
                  f"{label}: composer starts collapsed so Next stays the single primary action")
            await summary.click()
            await _wait(250)
            check(await page.locator("#paPlanBtn").is_visible(), f"{label}: expanding the trigger shows the composer")
            trips_before = await page.evaluate("fetch('/api/trips').then(r=>r.json()).then(j=>(j.trips||[]).length)")
            await page.locator("#paPlanBtn").click()
            await _wait(350)
            qcount = await page.locator('[data-testid="pa-questions"] .pa-q').count()
            check(1 <= qcount <= 3, f"{label}: at most 3 clarifying questions", qcount)
            await page.locator("#paContinueBtn").click()
            await page.wait_for_selector('[data-testid="pa-result"]', timeout=45000)
            rt = await page.locator('[data-testid="pa-result"]').inner_text()
            check(("Barcelona" in rt) and any(k in rt for k in ("Accept plan", "Принять план", "אישור התוכנית", "接受计划")),
                  f"{label}: draft result summary rendered", rt[:180])
            trips_after = await page.evaluate("fetch('/api/trips').then(r=>r.json()).then(j=>(j.trips||[]).length)")
            check(trips_after == trips_before, f"{label}: no hidden server save before accept", (trips_before, trips_after))
            await page.locator("#paReviewBtn").click()
            await _wait(600)
            check(await page.evaluate("S.phase") == 3, f"{label}: Review steps keeps wizard editable")
            if await page.locator("#paPickBtn").count():
                await page.locator("#paPickBtn").click()
                await _wait(1300)
                note = await page.locator(".pa-note").inner_text() if await page.locator(".pa-note").count() else ""
                check(len(note.strip()) > 0, f"{label}: per-step Assistant pick gives a note", note[:120])
            await page.locator("#paAcceptBtn").click()
            await _wait(700)
            check(await page.evaluate("S.phase") == 9, f"{label}: Accept plan opens Your trip")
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
