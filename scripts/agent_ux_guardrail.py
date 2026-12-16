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
        await page.wait_for_selector("#agentOpenBtn", timeout=8000)
        await page.locator("#agentOpenBtn").click()
        await page.wait_for_selector("#agentSheetOverlay:not([hidden])", timeout=6000)
        await _wait(700)
        geo = await page.evaluate("""() => {
          const o = document.getElementById('agentSheetOverlay');
          const s = o && o.querySelector('.agent-sheet');
          const r = s ? s.getBoundingClientRect() : null;
          return {w: r ? Math.round(r.width) : 0, h: r ? Math.round(r.height) : 0,
                  left: r ? Math.round(r.left) : 0, top: r ? Math.round(r.top) : 0,
                  vw: innerWidth, vh: innerHeight,
                  sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
                  focus: document.activeElement && document.activeElement.id};
        }""")
        check(geo["w"] <= geo["vw"] and geo["left"] >= 0, f"{label}: sheet fits viewport", geo)
        check(geo["sw"] <= geo["cw"], f"{label}: no horizontal page overflow with sheet open", geo)
        check(geo["focus"] in ("agentSheetClose", "agentRefreshBtn"), f"{label}: focus moved into sheet", geo)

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
        check("Next stop" in txt or "Следующая" in txt, f"{label}: Today briefing card shows next stop", txt[:160])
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
            check(disabled > 0 or "Check again" in body_txt or "Proposal" in body_txt or "Today" in body_txt,
                  f"{label}: manual Check now enters cooldown or result state")

        overflow = await page.evaluate("({sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth})")
        check(overflow["sw"] <= overflow["cw"], f"{label}: no horizontal overflow after flows", overflow)
        await page.keyboard.press("Escape")
        await _wait(350)
        hidden = await page.locator("#agentSheetOverlay").is_hidden()
        focus = await page.evaluate("document.activeElement && document.activeElement.id")
        check(hidden, f"{label}: Escape closes sheet")
        check(focus == "agentOpenBtn", f"{label}: focus returns to Agent button", focus)
        check(not errors, f"{label}: no page errors", errors[:3])
        real_bad = [(s, u) for s, u in bad if "favicon" not in u]
        check(not real_bad, f"{label}: no 4xx/5xx responses", real_bad[:3])
    except Exception as exc:  # noqa: BLE001
        FAILURES.append(f"{label}: flow crashed: {type(exc).__name__}: {exc}")
        print(f"FAIL: {label} flow crashed: {exc}")
    finally:
        await ctx.close()


async def main() -> int:
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        try:
            await _flow(browser, mobile=False)
            await _flow(browser, mobile=True)
        finally:
            await browser.close()
    print(f"Agent UX guardrail: {len(NOTES)} checks passed, {len(FAILURES)} failure(s)")
    if FAILURES:
        print(json.dumps({"failures": FAILURES}, ensure_ascii=False, indent=2))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
