"""TripWise UX guardrail — automated desktop + mobile checks.

Usage:
    python scripts/ux_guardrail.py [screenshot_dir]

Requires a running TripWise server (default http://localhost:3025) and Playwright
with Chromium installed (`pip install playwright && playwright install chromium`).
"""
import json
import os
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

BASE = os.environ.get("TRIPWISE_URL", "http://localhost:3025")
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.environ.get("TEMP", "."), "tripwise_ux_shots"
)
os.makedirs(OUT, exist_ok=True)

FAILURES = []
NOTES = []


def _server_trip_ids():
    try:
        with urllib.request.urlopen(BASE + "/api/trips", timeout=3) as r:
            return {t["id"] for t in json.loads(r.read().decode("utf-8")).get("trips", [])}
    except Exception:
        return set()


def check(cond, msg, detail=None):
    if cond:
        print(f"  PASS  {msg}")
    else:
        line = f"  FAIL  {msg}" + (f" — {detail}" if detail is not None else "")
        print(line)
        FAILURES.append(line)


def note(msg):
    NOTES.append(msg)
    print(f"  NOTE  {msg}")


def shot(page, name, full=False):
    page.screenshot(path=os.path.join(OUT, name + ".png"), full_page=full)


def overflow(page):
    return page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")


def assert_no_overflow(page, label):
    sw, iw = overflow(page)
    check(sw <= iw + 1, f"{label}: no horizontal overflow ({sw} <= {iw})", f"scrollWidth={sw}, innerWidth={iw}")


def wait_task(page, phase=None, min_len=None):
    page.wait_for_function("!S.loading", timeout=25000)
    page.wait_for_timeout(120)
    if phase is not None:
        page.wait_for_function(f"S.phase === {phase}", timeout=5000)
    if min_len is not None:
        # caller passes a JS expression like "S.destinations.length > 0"
        page.wait_for_function(min_len, timeout=5000)


def new_page(browser, mobile=False, seed_saved_mode="jiuwenswarm", lang=None):
    ctx = browser.new_context(
        viewport={"width": 390, "height": 844} if mobile else {"width": 1440, "height": 920},
        is_mobile=mobile,
        has_touch=mobile,
        device_scale_factor=2 if mobile else 1,
        permissions=["clipboard-read", "clipboard-write"],
    )
    if seed_saved_mode:
        ctx.add_init_script(
            "try{localStorage.setItem('tw_settings_v1', JSON.stringify({serverMode:'%s'}));}catch(e){}"
            % seed_saved_mode
        )
    if lang:
        ctx.add_init_script("try{localStorage.setItem('tw_locale','%s');}catch(e){}" % lang)
    page = ctx.new_page()
    errors = []
    bad = []
    external = ("https://en.wikipedia.org/", "https://api.open-meteo.com/", "https://archive-api.open-meteo.com/")
    def _console(m):
        if m.type != "error":
            return
        t = m.text or ""
        # Third-party photo/weather hosts can rate-limit or block CORS in local runs;
        # app-level failures are still caught by pageerror and the response filter below.
        if "Failed to load resource" in t:
            return
        if "CORS policy" in t and any(h in t for h in ("open-meteo", "wikipedia")):
            return
        errors.append("CONSOLE: " + t)
    page.on("pageerror", lambda e: errors.append("PAGEERROR: " + str(e)))
    page.on("console", _console)
    page.on("response", lambda r: bad.append((r.status, r.url)) if r.status >= 400 and not r.url.startswith(external) else None)
    return ctx, page, errors, bad


def assert_card_price_visible(page, label):
    page.locator("#app .card.selectable").first.evaluate("el => el.scrollIntoView({block:'center', behavior:'instant'})")
    page.wait_for_timeout(180)
    res = page.evaluate("""() => {
      const card=document.querySelector('#app .card.selectable'); if(!card) return {ok:false, why:'no card'};
      const cr=card.getBoundingClientRect();
      const p=card.querySelector('.price-lg,.price-md,.card-meta'); if(!p) return {ok:false, why:'no price', top:Math.round(cr.top)};
      const pr=p.getBoundingClientRect();
      return {ok: pr.top >= 0 && pr.bottom <= innerHeight && pr.top <= cr.top + Math.min(cr.height, 420) && pr.left >= cr.left - 1 && pr.right <= cr.right + 1,
              cardTop:Math.round(cr.top), priceTop:Math.round(pr.top), priceBottom:Math.round(pr.bottom), vh:innerHeight, cardH:Math.round(cr.height)};
    }""")
    check(res["ok"], f"{label}: price is visible near the top of the first card (not below the fold)", res)


def select_first_card(page):
    page.locator("#app .card.selectable").first.click()
    page.wait_for_timeout(150)


def click_primary(page, text=None):
    """Advance via the single consistent wizard Next control."""
    page.locator("#wizardNextBtn").click()


def pick_manual(page):
    page.wait_for_selector("#entryManualBtn", timeout=8000)
    page.locator("#entryManualBtn").click()
    page.wait_for_timeout(320)


def run_desktop_flow(browser):
    print("\n=== Desktop flow (1440x920) ===")
    ctx, page, errors, bad = new_page(browser)
    page.goto(BASE + "/?guard=desktop", wait_until="domcontentloaded")
    page.wait_for_timeout(900)
    page.wait_for_selector("[data-testid=assistant-entry]", timeout=8000)
    assist_entry = page.evaluate("""() => {
      const pa=document.querySelector('#entryAssistantHost .pa-hero[data-testid=planning-assistant]');
      return {mode:S.planEntry, planner:!!pa,
              composer:!!document.querySelector('#entryAssistantHost #paGoalInput'),
              planBtn:!!document.querySelector('#entryAssistantHost #paPlanBtn'),
              heroImg:!!document.querySelector('.entry-hero-art img') && document.querySelector('.entry-hero-art img').naturalWidth > 0,
              lead:(document.querySelector('.entry-lead')?.innerText||'').trim(),
              heroW:Math.round(document.querySelector('.entry-hero-art')?.getBoundingClientRect().width||0),
              texts:document.querySelectorAll('#entryAssistantHost .pa-hero-lead, #entryAssistantHost .pa-chip, .entry-tagline').length,
              inputs:document.querySelectorAll('#app input').length, next:!!document.getElementById('wizardNextBtn'),
              manualSwitch:!!document.getElementById('entryManualBtn'),
              nav: !!(document.getElementById('navRail') && document.getElementById('navRail').offsetParent),
              side: !!(document.getElementById('sideCol') && document.getElementById('sideCol').offsetParent),
              scrollH:document.documentElement.scrollHeight, innerH:innerHeight,
              title:(document.querySelector('.entry-title')?.innerText||'').toLowerCase(), rect:(()=>{const col=document.querySelector('.entry-column'); if(!col) return null; const r=col.getBoundingClientRect(); return {top:Math.round(r.top), bottom:Math.round(r.bottom), vh:innerHeight};})()};
    }""")
    check(assist_entry["mode"] == "assistant" and assist_entry["planner"] and assist_entry["composer"] and
          assist_entry["planBtn"] and assist_entry["heroImg"] and assist_entry["heroW"] <= 380 and assist_entry["texts"] == 0 and
          assist_entry["lead"] and len(assist_entry["lead"]) < 130 and assist_entry["inputs"] == 0 and
          not assist_entry["next"] and assist_entry["manualSwitch"] and not assist_entry["nav"] and not assist_entry["side"] and
          assist_entry["title"] == "where to next?" and assist_entry["scrollH"] <= assist_entry["innerH"] + 1 and
          abs((assist_entry["rect"]["top"] + assist_entry["rect"]["bottom"]) / 2 - assist_entry["rect"]["vh"] / 2) <= 70,
          "first screen is a light centered entry: smaller restrained hero, one-line title, one short explanation, simple composer, no scrollbar", assist_entry)
    page.locator("#entryManualBtn").click()
    page.wait_for_timeout(320)
    check("tell us who's traveling" in page.locator(".title").inner_text().lower(), "choosing Plan it myself opens the manual Travelers step")
    check(page.locator("button:has-text('Preview a finished trip')").count() == 0 and page.locator("#wizardNextBtn").is_visible(), "landing stays focused on the trip form (demo lives in My Trips)")
    check(page.locator('[data-testid="welcome-note"]').count() == 0 and page.locator('[data-testid="welcome-sample-btn"]').count() == 0,
          "first screen stays focused: single title, short hint and fields (no welcome block or sample CTA)")
    check(page.locator("#helpOpenBtn").inner_text().strip() == "Help" and page.locator("#aboutOpenBtn").inner_text().strip() == "About",
          "desktop Help and About buttons show their labels (not only icon circles)")
    check(page.locator('[data-testid="profile-defaults-hint"]').is_visible(), "starting example values are labelled as editable defaults")
    plain_fmt = page.evaluate("""() => ({money: fmtMoney(190), date: fmtDate('2027-01-15')})""")
    check("$190" in plain_fmt["money"] and "\u2066" not in plain_fmt["money"] and "\u2069" not in plain_fmt["money"]
          and "\u2066" not in plain_fmt["date"], "English money/date formatting has no invisible bidi control characters", plain_fmt)
    check(not page.locator("#newTripHeaderBtn").is_visible(), "Header New trip button is hidden on a fresh untouched trip")
    page.locator("button.header-btn:has-text('My Trips')").click()
    page.wait_for_timeout(300)
    check(not page.locator("#newTripBtn").is_visible(), "My Trips New trip button is hidden on a fresh untouched trip")
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)
    zones = page.evaluate("""() => {
      const r = id => { const b = document.getElementById(id).getBoundingClientRect(); return {l:b.left, r:b.right, t:b.top, b:b.bottom}; };
      return {nav:r('navRail'), main:r('mainContent'), side:r('sideCol')};
    }""")
    check(zones["nav"]["r"] <= zones["main"]["l"] + 1 and zones["main"]["r"] <= zones["side"]["l"] + 1 and (zones["side"]["r"] - zones["side"]["l"]) >= 280,
          "balanced three-zone workspace: left menu, center workspace and right Trip draft rail", zones)
    check(not page.locator("#contextBar").is_visible(), "center column has no duplicate trip draft/context strip")
    frame0 = page.evaluate("""() => {
      const b=document.querySelector('#app .wizard-step-body'), h=document.querySelector('#app .step-head');
      if(!b||!h) return null;
      const cs=getComputedStyle(b), r=b.getBoundingClientRect(), hr=h.getBoundingClientRect();
      return {border:cs.borderTopWidth, bg:cs.backgroundColor, radius:cs.borderTopLeftRadius,
              gapAbove:Math.round(r.top-hr.bottom), top:Math.round(r.top), hTop:Math.round(hr.top)};
    }""")
    check(frame0 and frame0["border"] != "0px" and frame0["bg"] != "rgba(0, 0, 0, 0)" and
          frame0["gapAbove"] >= 10 and frame0["top"] > frame0["hTop"],
          "center content sits in its own framed panel with clear separation below the title row", frame0)
    unified = page.evaluate("""() => {
      const n=document.getElementById('navRailInner');
      const st=document.querySelector('.stepper-bar');
      const cs=st?getComputedStyle(st):null;
      return {text:n?n.innerText:'', stepperVisible: !!(st && st.getClientRects().length && cs && cs.display!=='none'),
              noNums: document.querySelectorAll('#navRailInner .nav-topic-num, #navRailInner .nav-trip-num').length === 0 && !/\d/.test(n?n.innerText:''),
              brief:!!document.getElementById('navTopicBrief'), plan:!!document.getElementById('navTopicPlan'), trip:!!document.getElementById('navYourTrip')};
    }""")
    ut = unified["text"].lower()
    check(unified["brief"] and unified["plan"] and unified["trip"] and not unified["stepperVisible"] and unified["noNums"] and
          all(k in ut for k in ("trip setup", "who & from where", "dates & budget", "preferences",
                                "trip options", "destinations", "flights", "hotels", "car rental",
                                "attractions", "itinerary", "your trip")),
          "desktop planning uses one clean unified left menu (no numbers) with topics and sub-options (no duplicate top stepper)", unified)
    rail0 = page.evaluate("""() => {
      const rail = document.getElementById('tripDraftRail');
      const r = rail ? rail.getBoundingClientRect() : null;
      return {
        draftVisible: !!rail && !rail.hidden && r.width > 250,
        text: rail ? rail.innerText : '',
        hasTrack: !!document.querySelector('#tripDraftRail .rail-budget-track'),
        hasChip: !!document.getElementById('railAssistantChip'),
        hasAssistantRail: !!document.getElementById('tripAssistantRail'),
        hasPlanner: !!document.querySelector('[data-testid=planning-assistant]'),
        openAssistantBtn: !!document.getElementById('paOpenAssistantBtn'),
        eventsVisible: getComputedStyle(document.getElementById('eventsPane')).display !== 'none'
      };
    }""")
    t0 = rail0["text"].lower()
    check(rail0["draftVisible"] and "builds here" in t0 and "budget math" not in t0 and "per person" not in t0 and "before options" not in t0,
          "right rail starts as a calm empty Trip draft (no budget math guessed from prefilled defaults)", rail0)
    check(not rail0["hasTrack"] and "Paris" not in rail0["text"] and "$2,000" not in rail0["text"],
          "empty Trip draft shows no dates, route or budget totals on step 0", rail0)
    check(not rail0["hasChip"] and not rail0["hasAssistantRail"] and not rail0["eventsVisible"],
          "right rail has no floating Assistant chip, no intermediate Assistant rail mode and no raw event panel", rail0)
    check(not rail0["hasPlanner"] and not rail0["openAssistantBtn"],
          "manual wizard shows no Assistant planner card anywhere in the steps", rail0)
    page.evaluate("S.phase=3; S.maxPhase=Math.max(S.maxPhase||0,3); render();")
    page.wait_for_timeout(300)
    check(page.locator("#tripDraftRail").is_visible() and page.locator("#railAssistantChip").count() == 0 and
          page.locator("#tripAssistantRail").count() == 0,
          "moving from Trip details to Choose options keeps the calm Trip draft rail only (no Assistant mode to open/close)")
    page.evaluate("S.phase=0; render();")
    page.wait_for_timeout(200)
    page.locator('[data-bind="profile.adults"]').fill("3")
    inp_check = page.evaluate("""() => ({inp: TripStore.getInput(), sAdults: S.profile.adults})""")
    check(str(inp_check["inp"]["travelers"]["adults"]) == "3" and str(inp_check["sAdults"]) == "3",
          "TripStore receives wizard Travelers input and mirrors legacy state", inp_check)
    page.locator('[data-bind="profile.adults"]').blur()
    page.wait_for_timeout(150)
    assert_no_overflow(page, "landing")
    shot(page, "desktop_01_landing")
    # Move to Dates & budget: right rail may only show facts from previous stages,
    # and the center step head must align with the left menu and right rail tops.
    click_primary(page, "Next")
    page.wait_for_timeout(350)
    rail1 = page.evaluate("""() => {
      const rail=document.getElementById('tripDraftRail');
      return {text: rail.innerText, math: !!rail.querySelector('[data-testid=rail-budget-target]'),
              facts: !!rail.querySelector('[data-testid=rail-trip-facts]')};
    }""")
    t1 = rail1["text"].lower()
    check(page.evaluate("S.phase") == 1 and "from" in t1 and "paris" in t1 and "3 travelers" in t1 and
          "dates" not in t1 and "budget" not in t1 and "budget math" not in t1 and not rail1["math"],
          "Dates & budget right rail shows only facts from the previous step (from + travelers), not current-step form values", rail1)
    align = page.evaluate("""() => {
      const r=s=>document.querySelector(s)?.getBoundingClientRect();
      const nav=r('.nav-rail-inner'), side=r('.side-col-inner'), title=r('.step-head .title');
      return {nav:Math.round(nav.top), side:Math.round(side.top), title:Math.round(title.top),
              dn:Math.abs(title.top-nav.top), ds:Math.abs(title.top-side.top)};
    }""")
    check(align["dn"] <= 4 and align["ds"] <= 4, "center step title top aligns with left menu and right Trip draft tops", align)

    # contrast check for primary button
    contrast = page.evaluate("""() => {
      function lum(c){const m=c.match(/\\d+(\\.\\d+)?/g).map(Number).slice(0,3).map(v=>{v/=255;return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4);});return 0.2126*m[0]+0.7152*m[1]+0.0722*m[2];}
      const el=document.querySelector('.btn.primary'); const cs=getComputedStyle(el);
      const a=lum(cs.color), b=lum(cs.backgroundColor); const r=Math.max(a,b), l=Math.min(a,b);
      return {ratio:(r+0.05)/(l+0.05), color:cs.color, bg:cs.backgroundColor};
    }""")
    check(contrast["ratio"] >= 4.5, f"primary button contrast >= 4.5 ({contrast['ratio']:.2f})", contrast)

    # wizard sample steps (Instant Preview engine; welcome CTA now opens the 5-day demo)
    page.evaluate("startInstantPreview()")
    page.wait_for_function("!S.loading && S.phase===3 && S.destinations.length>0", timeout=20000)
    page.wait_for_timeout(400)
    canon = page.evaluate("({mode:S.serverMode, adults:S.profile.adults, children:S.profile.children, nights:tripNights(S.budget.dateFrom,S.budget.dateTo), days:tripDays(S.budget.dateFrom,S.budget.dateTo)})")
    check(canon["mode"] == "sample" and canon["adults"] == "2" and canon["children"] == "0", "Instant Preview is one click with canonical sample profile", canon)
    check(canon["nights"] == 1 and canon["days"] == 2, "sample dates are 1 night / 2 days (matches 2-day itinerary)", canon)
    assert_no_overflow(page, "destinations")
    check(page.locator('[data-testid="planning-assistant"]').count() == 0 and
          page.locator('#railAssistantChip').count() == 0,
          "manual option steps never show the Assistant planner card or floating chip")
    dest_ui = page.evaluate("""() => {
      const btn=document.getElementById('wizardNextBtn');
      const sh=document.querySelector('#app .card.selectable .select-hint');
      return {disabled: !!(btn && btn.disabled), reason: btn ? (btn.title || '') : '',
              noHintLine: !document.getElementById('wizardNextHint'),
              selectHints: document.querySelectorAll('#app .card.selectable .select-hint').length,
              selectHintVisible: !!(sh && sh.getClientRects().length), selectText: sh ? sh.innerText.trim() : ''};
    }""")
    check(dest_ui["disabled"] and "destination" in dest_ui["reason"].lower() and dest_ui["noHintLine"],
          "disabled Next keeps its reason in the accessible title; no redundant helper row above content", dest_ui)
    check(dest_ui["selectHints"] >= 2 and dest_ui["selectHintVisible"] and "select" in dest_ui["selectText"].lower(),
          "unselected option cards show a clear Select affordance", dest_ui)
    page.wait_for_timeout(1800)
    shot(page, "desktop_02_destinations")

    # keyboard selection of destination card
    first_card = page.locator("#app .card.selectable").first
    first_card.focus()
    page.keyboard.press("Enter")
    page.wait_for_timeout(200)
    check(page.evaluate("S.selectedDest===0"), "selectable card is keyboard operable (Enter selects)")
    sel_check = page.evaluate("() => ({ts: TripStore.getSelections().destination, s: S.selectedDest})")
    check(sel_check.get("ts") == 0 and sel_check.get("s") == 0, "TripStore records destination selection and mirrors legacy state", sel_check)
    check(page.locator("#app .card.selectable.selected .badge").count() == 1, "selected destination shows Selected badge")
    rail_selected = page.locator("#tripDraftRail").inner_text()
    rsel = rail_selected.lower()
    check("your choices" in rsel and "budget & costs" in rsel and "total budget" in rsel and "$2,000" in rsel and
          all(x not in rsel for x in ("confirmed", "estimated flights", "estimated hotel", "unpriced", "press next", "budget math", "per person")) and
          "≈" not in rail_selected and "\u2066" not in rail_selected,
          "destination step shows only Total budget (no guessed prices, per-person math or extra explanations)", rail_selected)
    click_primary(page, "Find Flights")
    page.wait_for_function("!S.loading && S.phase===4 && S.flights.length>0", timeout=20000)
    page.wait_for_timeout(300)
    rail_flights = page.locator("#tripDraftRail").inner_text()
    rfl = rail_flights.lower()
    check("budget & costs" in rfl and "total budget" in rfl and "$2,000" in rfl and
          all(x not in rfl for x in ("confirmed", "pick a flight", "unpriced", "press next", "budget math", "per person")),
          "flight step before selection shows only Total budget — no guessed prices or extra explanations", rail_flights)
    check(page.locator("#tripDraftRail [data-testid=rail-assistant-log]").count() == 0 and
          page.locator("#tripLogTab").count() == 0 and page.locator("#tripLogRail").is_hidden(),
          "compact Assistant activity card is removed; debug Assistant log tab is hidden by default")
    page.locator("button.header-btn:has-text('Settings')").click()
    page.wait_for_timeout(300)
    page.locator('[data-settings-nav="privacy"]').click()
    page.wait_for_timeout(200)
    check(page.locator("#settingsDebug").is_visible() and page.locator("#setAssistantDebug").is_visible() and
          not page.locator("#setAssistantDebug").is_checked(),
          "Settings -> Privacy & data has an off-by-default Assistant logger toggle")
    page.locator("#setAssistantDebug").check()
    page.wait_for_timeout(180)
    check(page.evaluate("S.assistantDebugLog===true && JSON.parse(localStorage.getItem('tw_settings_v1')||'{}').assistantDebugLog===true"),
          "Assistant logger toggle persists in local settings")
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    check(page.locator("#tripLogTab").is_visible() and page.locator("#tripDraftTab").is_visible(),
          "enabling Assistant logger adds a second Assistant log tab in the right rail")
    page.locator("#tripLogTab").click()
    page.wait_for_timeout(250)
    page.evaluate("updateStatus('sparkles','Thinking about your trip…','chat.processing_status',''); updateStatus('search','Searching the web…','chat.tool_call','free_search\\n{\\\"query\\\":\\\"Paris flights\\\"}');")
    page.wait_for_function("document.querySelector('#tripLogRail').innerText.includes('chat.tool_call')", timeout=5000)
    log_state = page.evaluate("""() => {
      const root=document.querySelector('#tripLogRail [data-testid=rail-assistant-debug-log]');
      return {text:root?root.innerText:'', rows:root?root.querySelectorAll('[data-testid=rail-log-row]').length:0,
              details:root?root.querySelectorAll('details.rail-log-details').length:0,
              draftHidden:document.getElementById('tripDraftRail').hidden};
    }""")
    check(log_state["rows"] >= 2 and "searching the web" in log_state["text"].lower() and
          "chat.tool_call" in log_state["text"] and "thinking about your trip" in log_state["text"].lower() and
          log_state["details"] >= 1 and log_state["draftHidden"],
          "Assistant log tab shows the detailed running event stream (types and raw payload), without filtering chatter", log_state)
    shot(page, "desktop_03b_assistant_log")
    page.locator("#tripDraftTab").click()
    page.wait_for_timeout(250)
    check(page.locator("#tripDraftRail").is_visible() and page.locator("#tripLogRail").is_hidden(),
          "Trip draft tab returns to the normal draft rail")
    page.evaluate("settingsSetAssistantDebug(false); clearAssistantDebugLog(); S.agentEventLog=[]; S.agentStatus=''; if(typeof renderEvents==='function') renderEvents();")
    page.wait_for_timeout(200)
    check(page.locator("#tripLogTab").count() == 0 and page.evaluate("S.assistantDebugLog===false"),
          "turning Assistant logger off removes the Assistant log tab")
    progress_rail = page.evaluate("""() => {
      const card=document.querySelector('#tripDraftRail [data-testid=rail-trip-progress]');
      const nav=document.getElementById('unifiedNav');
      return {present: !!card, navActive: nav ? nav.querySelector('.plan-subtab.active .plan-subtab-label')?.innerText || '' : '',
              navDone: nav ? nav.querySelectorAll('.plan-subtab.done').length : 0};
    }""")
    check(not progress_rail["present"] and progress_rail["navDone"] >= 2 and progress_rail["navActive"].lower() == "flights",
          "desktop right rail does not repeat Trip draft progress already shown in the left menu", progress_rail)
    assert_no_overflow(page, "flights")
    shot(page, "desktop_03_flights")
    select_first_card(page)
    page.wait_for_timeout(300)
    rail_flight_picked = page.locator("#tripDraftRail").inner_text()
    rfp = rail_flight_picked.lower()
    pending_ui = page.evaluate("""() => {
      const p=document.querySelector('#tripDraftRail .rail-break-row.is-pending');
      return {text:p?p.innerText.replace(/\\n/g,' | '):'', color:p?getComputedStyle(p).borderColor:'',
              bars:document.querySelectorAll('#tripDraftRail [role=progressbar]').length};
    }""")
    check("flights" in pending_ui["text"].lower() and "$" in pending_ui["text"] and pending_ui["bars"] == 0 and
          all(x not in rfp for x in ("confirmed", "this step", "not confirmed", "press next", "unpriced", "compare hotels")),
          "selected flight is highlighted as a special-color pending row, without explanations or a filled bar", (rail_flight_picked, pending_ui))
    check(page.locator('[data-testid="planning-assistant"]').count() == 0 and
          page.locator('.pa-open-note').count() == 0,
          "manual flight step has no Assistant planner clutter")
    click_primary(page, "Find Hotels")
    page.wait_for_function("!S.loading && S.phase===5 && S.hotels.length>0", timeout=20000)
    page.wait_for_timeout(300)
    rail_hotels = page.locator("#tripDraftRail").inner_text()
    rh = rail_hotels.lower()
    bar_after = page.evaluate("document.querySelector('#tripDraftRail [role=progressbar]')?.getAttribute('aria-valuenow')")
    check("flights" in rh and "confirmed" not in rh and "this step" not in rh and bar_after not in (None, "0", ""),
          "after pressing Next the flight becomes a normal cost row and the budget bar reflects it", (rail_hotels, bar_after))
    page.wait_for_timeout(1300)
    assert_no_overflow(page, "hotels")
    shot(page, "desktop_04_hotels")
    select_first_card(page)
    page.wait_for_timeout(250)
    hotel_pending = page.evaluate("""() => {
      const p=document.querySelector('#tripDraftRail .rail-break-row.is-pending');
      return {text:p?p.innerText.replace(/\\n/g,' | '):'', normal:[...document.querySelectorAll('#tripDraftRail .rail-break-row:not(.is-pending)')].map(r=>r.innerText.replace(/\\n/g,' '))};
    }""")
    check("hotels" in hotel_pending["text"].lower() and any("flights" in x.lower() for x in hotel_pending["normal"]),
          "selected hotel is highlighted as pending while confirmed flight stays a normal row", hotel_pending)
    click_primary(page, "Find Car Rentals")
    page.wait_for_function("!S.loading && S.phase===6 && S.carRentals.length>0", timeout=20000)
    page.wait_for_timeout(1200)
    assert_no_overflow(page, "cars")
    shot(page, "desktop_05_cars")
    select_first_card(page)
    click_primary(page, "Discover Attractions")
    page.wait_for_function("!S.loading && S.phase===7 && S.attractions.length>0", timeout=20000)
    # force lazy images + wait for Wikipedia photos
    page.evaluate("document.querySelector('#app .card.selectable:last-child')?.scrollIntoView()")
    page.wait_for_timeout(600)
    try:
        page.wait_for_function("[...document.querySelectorAll('#app .card.selectable img')].length >= S.attractions.length && [...document.querySelectorAll('#app .card.selectable img')].every(i=>i.complete && i.naturalWidth>0)", timeout=15000)
    except Exception:
        pass
    imgs = page.evaluate("[...document.querySelectorAll('#app .card.selectable img')].map(i=>i.complete && i.naturalWidth>0)")
    check(len(imgs) >= 5 and all(imgs), "all 5 sample attractions show loaded photos", imgs)
    page.evaluate("window.scrollTo(0,0)")
    page.wait_for_timeout(200)
    assert_no_overflow(page, "attractions")
    shot(page, "desktop_06_attractions")
    page.locator("#app .card.selectable").nth(0).click()
    page.wait_for_timeout(200)
    page.locator("#app .card.selectable").nth(1).click()
    page.wait_for_timeout(200)
    check(page.locator("#app .card.selectable.selected").count() == 2, "two attractions selected")
    click_primary(page, "Generate Itinerary")
    page.wait_for_function("!S.loading && S.phase===8 && !!S.itinerary", timeout=20000)
    page.wait_for_timeout(400)
    assert_no_overflow(page, "itinerary")
    rail8 = page.evaluate("""() => {
      const rail = document.getElementById('tripDraftRail');
      const r = rail.getBoundingClientRect();
      return {
        text: rail.innerText,
        hasRoute: rail.innerText.includes('Paris →'),
        hasMeter: !!rail.querySelector('.rail-facts-track'),
        overflow: rail.scrollWidth > rail.clientWidth + 1,
        width: Math.round(r.width)
      };
    }""")
    t8 = rail8["text"].lower()
    check("your choices" in t8 and "budget & costs" in t8 and "day 1 preview" not in t8 and "first stop" not in t8 and "everything fits" not in t8,
          "itinerary right rail shows Your choices + Budget & costs only (no Day 1 preview duplicate, no fit-status pill)", rail8)
    pending8 = page.evaluate("""() => {
      const rail=document.getElementById('tripDraftRail');
      const p=rail.querySelector('.rail-break-row.is-pending');
      return {pending:p?p.innerText.replace(/\\n/g,' | '):'',
              normal:[...rail.querySelectorAll('.rail-break-row:not(.is-pending)')].map(r=>r.innerText.replace(/\\n/g,' ')),
              bar:rail.querySelector('[role=progressbar]')?.getAttribute('aria-valuenow')};
    }""")
    check("food & local" in pending8["pending"].lower() and "$" in pending8["pending"] and
          any("flights" in x.lower() for x in pending8["normal"]) and pending8["bar"] not in (None, "0", ""),
          "Food & local from the current Itinerary step is highlighted as pending (not yet approved), while confirmed picks stay normal", pending8)
    overcheck = page.evaluate("""() => {
      const old=TripStore.getInput().budget.total; TripStore.updateInput('budget.total', 100); render();
      const rail=document.getElementById('tripDraftRail');
      const row=rail.querySelector('.rail-break-row.is-over');
      const out={text:row?row.innerText.replace(/\\n/g,' | '):'',
                 open:[...rail.querySelectorAll('[data-testid=rail-checks] .rail-link')].map(b=>b.innerText),
                 checks:rail.querySelectorAll('.rail-check').length,
                 insideBudget:!!rail.querySelector('[data-testid=rail-budget] .rail-break-row.is-over')};
      TripStore.updateInput('budget.total', old); render(); return out;
    }""")
    check("over budget" in overcheck["text"].lower() and "$" in overcheck["text"] and
          overcheck["insideBudget"] and overcheck["checks"] == 0 and
          not any("over budget" in x.lower() for x in overcheck["open"]),
          "over-budget appears as a red row inside Budget & costs with no separate warning box or Open link", overcheck)
    check(rail8["hasRoute"] and rail8["hasMeter"] and not rail8["overflow"] and rail8["width"] >= 280,
          "itinerary rail owns route facts + budget meter and stays within the right column", rail8)
    itin_center = page.evaluate("""() => ({
      legend: document.querySelectorAll('#app .itin-legend').length,
      note: document.getElementById('app').innerText.includes('Numbers match the map pins'),
      mapColors: document.getElementById('app').innerText.includes('Map colors')
    })""")
    check(itin_center["legend"] == 0 and not itin_center["note"] and not itin_center["mapColors"],
          "Itinerary step does not show a map legend or 'Numbers match the map pins' (no map on this screen)", itin_center)
    toggle_loc = page.evaluate("""() => {
      const t=document.querySelector('#app .itinerary-card .view-toggle');
      const cta=document.getElementById('wizardNextBtn');
      const act=t?t.querySelector('.trip-btn.active'):null;
      return {inCard:!!t, inHead:!!document.querySelector('#app .step-head .view-toggle'),
              inBody:!!t && !!t.closest('.wizard-step-body'),
              activeBg:act?getComputedStyle(act).backgroundColor:'', ctaBg:cta?getComputedStyle(cta).backgroundColor:''};
    }""")
    check(toggle_loc["inCard"] and toggle_loc["inBody"] and not toggle_loc["inHead"] and
          toggle_loc["activeBg"] != toggle_loc["ctaBg"],
          "List/Timeline toggle lives inside the itinerary content, not the title row, and is styled as a quiet control (not competing with View your trip)", toggle_loc)
    check(page.locator('[data-testid="planning-assistant"]').count() == 0,
          "itinerary step removes the planning composer from the center so route + Next own the flow")
    check(page.locator(".pa-card .btn.primary, .pa-hero .btn.primary").count() == 0, "no orange primary button exists inside the Assistant card")
    final_cta = page.locator("#wizardNextBtn").inner_text().strip()
    check("View your trip" in final_cta and final_cta != "Next", "final wizard button uses a context label instead of Next", final_cta)
    shot(page, "desktop_07_itinerary")
    click_primary(page, "View Trip Overview")
    page.wait_for_function("S.phase===9", timeout=5000)
    page.wait_for_timeout(2600)

    # ---- Summary checks (desktop)
    assert_no_overflow(page, "summary")
    b = page.evaluate("computeBudget()")
    check(b["nights"] == 1 and b["days"] == 2, "summary trip length: 1 night / 2 days", b)
    check(b["flights"] == 196 and b["hotels"] == 280 and b["car"] == 90, "booked costs match selections", b)
    check(b["total"] == b["booked"] + b["onSite"] and b["remaining"] == b["budget"] - b["total"], "budget model is internally consistent", b)
    note(f"budget: booked={b['booked']} onSite={b['onSite']} total={b['total']} remaining={b['remaining']}")
    summary_text = page.locator(".summary-dash").inner_text()
    check("USD ($)" not in summary_text, "no raw 'USD ($)' currency label")
    check("1 nights" not in summary_text, "no '1 nights' pluralization bug")
    check("N/A" not in summary_text, "no 'N/A' placeholders in summary")
    check("Record range" not in summary_text and "last year" in summary_text.lower() and "Typical weather" in summary_text, "weather card shows typical weather based on last year")
    titles = page.evaluate("({hero:document.querySelector('.hero-title')?.innerText.trim(), mast:document.querySelector('.trip-masthead-title')?.innerText.trim()})")
    check(titles["hero"] and titles["hero"] == titles["mast"], "hero and masthead show the same trip title", titles)
    check(page.locator(".budget-card .donut-wrap").count() == 1 and page.locator(".budget-card").is_visible(), "budget donut lives in a proper card")
    check(page.locator(".health-card .health-num").count() == 1, "Trip Health Score is rendered")
    check(page.locator(".phrases-card .accordion-body[hidden]").count() == 0, "Useful phrases is open by default")
    check(page.locator(".summary-footer button").count() == 0, "sample summary has no mode-upsell CTA")
    check(page.locator(".hero-eyebrow").count() == 0, "sample summary hero has no prebuilt-mode badge")
    check(page.locator("#saveTripBtn").is_visible() and page.locator("#shareTripBtn").is_visible(), "Save / Share actions visible in hero")
    hero_actions = page.evaluate("""() => {
      const root=document.getElementById('tripActions');
      const visible=[...root.children].filter(e=>e.classList.contains('trip-btn')||e.classList.contains('trip-more-wrap')).filter(e=>e.getClientRects().length && getComputedStyle(e).display!=='none');
      return {count:visible.length, labels:visible.map(e=>e.innerText.trim().slice(0,24)), moreHidden: document.getElementById('tripMoreMenu').hidden};
    }""")
    check(hero_actions["count"] <= 4 and hero_actions["moreHidden"], "hero keeps a short action row (Save, Share, Plan together, More)", hero_actions)
    layout = page.evaluate("""() => {
      const grid=document.querySelector('.summary-grid').getBoundingClientRect();
      const extras=document.getElementById('sm-extras').getBoundingClientRect();
      const rail=document.querySelector('.summary-rail').getBoundingClientRect();
      return {gridW:Math.round(grid.width), extrasW:Math.round(extras.width), extrasTop:Math.round(extras.top), railBottom:Math.round(rail.bottom), gridParent: document.getElementById('sm-extras').parentElement.classList.contains('summary-grid')};
    }""")
    check(layout["gridParent"] and abs(layout["extrasW"] - layout["gridW"]) <= 2 and layout["extrasTop"] >= layout["railBottom"] - 2,
          "Good-to-know sections span the full trip width under both columns (no empty right column tail)", layout)
    sh = page.evaluate("document.documentElement.scrollHeight")
    note(f"desktop summary scrollHeight={sh}px")
    small = page.evaluate("""() => {
      const out=[]; const w=document.createTreeWalker(document.querySelector('.summary-dash'), NodeFilter.SHOW_TEXT);
      let n; while(n=w.nextNode()){ const t=n.textContent.trim(); if(!t) continue; const el=n.parentElement; const cs=getComputedStyle(el);
        if(parseFloat(cs.fontSize)<12 && cs.display!=='none' && cs.visibility!=='hidden' && el.getClientRects().length) out.push([el.tagName, el.className, cs.fontSize, t.slice(0,30)]); }
      return out;
    }""")
    check(len(small) == 0, "no visible summary text under 12px", small[:8])
    shot(page, "desktop_08_summary_top")
    shot(page, "desktop_08_summary_full", full=True)

    # budget card text consistency
    budget_text = page.locator(".budget-card").inner_text()
    check("All-in estimate" in budget_text and "On-site estimate" in budget_text and "$910" in budget_text, "budget card shows all-in estimate and on-site breakdown")
    health_text = page.locator(".health-card").inner_text()
    check("Trip health" in health_text and "/100" in health_text, "health card readable")
    health_sync = page.evaluate("""() => {
      const r=S._tripReview||null; const card=document.querySelector('.health-card'); const ring=document.querySelector('.health-ring').getBoundingClientRect(); const inner=document.querySelector('.health-ring-inner').getBoundingClientRect(); const num=document.querySelector('.health-num').getBoundingClientRect(); const out=document.querySelector('.health-outof').getBoundingClientRect();
      return {score: r ? r.scoreBefore : null, shown: document.querySelector('.health-num')?.innerText, ringOverflow: num.left < inner.left-1 || num.right > inner.right+1 || out.right > inner.right+1 || out.left < inner.left-1 || inner.width > ring.width+1, text: card ? card.innerText : ''};
    }""")
    if health_sync["score"] is None:
        check("draft estimate" in health_sync["text"].lower(), "unsaved draft health is clearly labelled as a draft estimate (no hidden save)", health_sync)
    else:
        check(health_sync["shown"] == str(health_sync["score"]), "Trip health uses the same score as Check trip", health_sync)
    check(not health_sync["ringOverflow"], "health gauge number stays inside the ring", health_sync)

    # phrases accordion — open by default, still collapsible
    ph = page.locator(".phrases-card").inner_text()
    check("Spanish" in ph and "Hola" in ph, "useful phrases are open by default with language name (Spanish)")
    page.locator(".phrases-card .accordion-head").click()
    page.wait_for_timeout(350)
    check(page.locator(".phrases-card .accordion-body[hidden]").count() == 1, "phrases section can still be collapsed")
    page.locator(".phrases-card .accordion-head").click()
    page.wait_for_timeout(350)

    # planned story drawer
    page.locator(".planned-card summary").click()
    page.wait_for_timeout(250)
    check(page.locator(".planned-row").count() >= 4, "How this trip was planned drawer shows activity log")

    # map day filter + linked itinerary
    page.wait_for_timeout(800)
    map_info = page.evaluate("({total:_mapMarkers.length, shown:_mapMarkers.filter(m=>_mapInstance.hasLayer(m.marker)).length})")
    check(map_info["total"] >= 10, f"map renders mapped stops ({map_info['total']})", map_info)
    day_chip = page.locator(".map-day-chip[data-day='2']")
    if day_chip.count():
        day_chip.click()
        page.wait_for_timeout(400)
        shown = page.evaluate("_mapMarkers.filter(m=>_mapInstance.hasLayer(m.marker)).length")
        check(0 < shown < map_info["total"], f"day filter narrows map pins ({shown}/{map_info['total']})", shown)
        check(page.locator(".itin-day.day-dim").count() >= 1, "day filter dims other itinerary day")
        page.locator(".map-day-chip[data-day='2']").click()
        page.wait_for_timeout(350)
        check(page.evaluate("_mapMarkers.filter(m=>_mapInstance.hasLayer(m.marker)).length") == map_info["total"], "clicking active day chip resets filter")
    # map row click -> focus + popup
    page.locator(".itinerary-item.map-link").first.click()
    page.wait_for_timeout(1100)
    focused = page.evaluate("({zoom:_mapInstance.getZoom(), open:!!document.querySelector('.leaflet-popup'), hl:document.querySelectorAll('.itinerary-item.map-focus').length})")
    check(focused["zoom"] >= 14 and focused["open"] and focused["hl"] >= 1, "clicking itinerary row flies to pin, opens popup and highlights row", focused)
    page.evaluate("window.scrollTo(0,0)")
    page.wait_for_timeout(300)

    # edit navigation from summary
    page.locator("#stagePlan").click()
    page.wait_for_timeout(600)
    check(page.evaluate("S.phase") == 3, "Plan stage navigates back to Destinations")
    check(page.locator(".edit-banner").is_visible() and "Back to your trip" in page.locator(".edit-banner").inner_text(), "editing banner with Back to your trip is shown")
    page.locator(".edit-banner button").click()
    page.wait_for_timeout(700)
    check(page.evaluate("S.phase") == 9, "Back to Summary returns in one click")
    check(page.locator(".summary-dash").is_visible(), "summary reachable after editing")

    # share link compact + round trip
    share = page.evaluate("""async () => {
      const json = JSON.stringify(_compactSnapshot());
      const comp = await _deflateBytes(json);
      const enc = await _b64encode(comp);
      const back = await _inflateBytes(_b64decode(enc));
      return {raw: json.length, encoded: enc.length, roundtrip: back === json};
    }""")
    check(share["encoded"] < 4000, f"share link payload is compact ({share['encoded']} chars)", share)
    check(share["roundtrip"], "share snapshot compresses and restores losslessly", share)
    page.locator("#shareTripBtn").click()
    page.wait_for_timeout(500)
    check("Link copied" in page.locator("#shareTripBtn").inner_text(), "Share trip link gives inline copied feedback")
    page.wait_for_timeout(200)

    # save trip + saved trips modal
    page.locator("button.header-btn:has-text('My Trips')").click()
    page.wait_for_timeout(350)
    check(page.locator("#savedTripsModal").is_visible(), "My Trips modal opens before saving")
    check(page.locator("#newTripBtn").is_visible(), "New trip button appears once the current trip has progress")
    check(page.locator("[data-testid=trips-draft-card]").is_visible() and "Not saved yet" in page.locator("[data-testid=trips-draft-card]").inner_text(), "My Trips shows the current unsaved trip as an explicit draft")
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)
    page.locator("#saveTripBtn").click()
    page.wait_for_function("!S._tripSaving", timeout=10000)
    check("Saved" in page.locator("#saveTripBtn").inner_text(), "Save Trip gives inline feedback")
    page.wait_for_timeout(2600)
    check("Saved" in page.locator("#saveTripBtn").inner_text() and page.locator("#saveTripBtn").get_attribute("data-save-state") in ("saved", "dirty"),
          "Save Trip keeps an honest saved state instead of reverting to an ambiguous button", page.locator("#saveTripBtn").inner_text())
    page.wait_for_timeout(450)
    saved_health = page.evaluate("""() => { const r=S._tripReview||null; return {score:r?r.scoreBefore:null, shown:document.querySelector('.health-num')?.innerText}; }""")
    check(saved_health["score"] is not None and saved_health["shown"] == str(saved_health["score"]),
          "after Save Trip, health refreshes to the Check trip score", saved_health)
    page.locator("button.header-btn:has-text('My Trips')").click()
    page.wait_for_timeout(350)
    check(page.locator("#savedTripsModal").is_visible(), "My Trips modal opens")
    check(page.locator("#savedTripsContent .saved-trip-item, #savedTripsContent .trips-hero").count() >= 1, "saved trip appears in My Trips")
    check(page.locator("#savedTripsContent [data-testid=trips-draft-card]").count() == 0, "saved trip is no longer shown as an unsaved draft")
    shot(page, "desktop_09_saved_trips_modal")
    # delete confirm two-step (then cancel)
    page.locator("#savedTripsContent .saved-trip-del").first.click()
    page.wait_for_timeout(200)
    check(page.locator("#savedTripsContent .saved-trip-del.confirm").count() == 1, "delete asks for confirmation")
    page.locator("#savedTripsContent .saved-trip-cancel").click()
    page.wait_for_timeout(150)
    in_modal = page.evaluate("document.getElementById('savedTripsModal').contains(document.activeElement)")
    check(in_modal, "focus stays inside open modal")
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)
    check(not page.locator("#savedTripsModal").is_visible(), "Escape closes My Trips modal")
    check(page.evaluate("document.activeElement.classList.contains('header-btn') && document.activeElement.innerText.includes('My Trips')"), "focus returns to My Trips trigger after close")
    dedupe = page.evaluate("""async () => {
      const before = getSavedTrips().length;
      await saveTrip();
      return {before, after: getSavedTrips().length};
    }""")
    check(dedupe["after"] == dedupe["before"], "saving the same trip again updates its My Trips entry instead of duplicating it", dedupe)

    # settings modal focus trap + escape
    page.locator("button.header-btn:has-text('Settings')").click()
    page.wait_for_timeout(350)
    check(page.locator("#settingsModal").is_visible() and page.locator(".engine-card").count() == 3, "Settings modal opens with 3 mode cards")
    check(page.locator("#settingsModal .settings-rail").is_visible() and page.locator(".settings-nav-item").count() == 6 and page.locator('[data-settings-nav="group"]').count() == 0 and page.locator('[data-settings-nav="memory"]').count() == 1, "Settings control room shows grouped navigation (Travel memory pane, no per-trip group)")
    page.locator('[data-settings-nav="account"]').click()
    page.wait_for_timeout(200)
    check(page.locator("#settingsAccount").is_visible() and page.locator("#settingsAccountEmail").is_visible(), "Settings shows optional email account sign-in")
    page.locator('[data-settings-nav="region"]').click()
    page.wait_for_timeout(200)
    lang_order = page.locator(".sc-choice[data-locale]").evaluate_all("els => els.map(e => e.dataset.locale)")
    check(lang_order == ["en", "zh", "ru", "he"], "Language picker order is English, Chinese, Russian, Hebrew", lang_order)
    check("Language & format" in page.locator("#settingsPaneTitle").inner_text(), "Region pane is named Language & format (no fake region selector)")
    page.locator('[data-settings-nav="planning"]').click()
    page.wait_for_timeout(200)
    names = page.locator(".engine-card .engine-name").all_inner_texts()
    check(names == ["Deep Planning", "Quick Planning", "Instant Preview"], "Settings mode order is Deep -> Quick -> Instant Preview", names)
    inside = page.evaluate("document.getElementById('settingsModal').contains(document.activeElement)")
    check(inside, "focus moves into Settings dialog on open")
    trapped = True
    for _ in range(22):
        page.keyboard.press("Tab")
        if not page.evaluate("document.getElementById('settingsModal').contains(document.activeElement)"):
            trapped = False
            break
    check(trapped, "Tab focus is trapped inside Settings modal")
    shot(page, "desktop_10_settings_modal")
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)
    check(not page.locator("#settingsModal").is_visible(), "Escape closes Settings modal")
    check(page.evaluate("document.activeElement.classList.contains('header-btn') && document.activeElement.innerText.includes('Settings')"), "focus returns to Settings trigger after close")

    # packing modal (quiet actions live in the hero More menu)
    page.locator("#tripActions .more-toggle").click()
    page.wait_for_timeout(250)
    page.locator("#tripMoreMenu .trip-btn:has-text('Packing List')").click()
    page.wait_for_timeout(350)
    check(page.locator("#packingModal").is_visible(), "Packing List modal opens from the More menu")
    shot(page, "desktop_11_packing_modal")
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)
    check(not page.locator("#packingModal").is_visible(), "Escape closes Packing List modal")
    page.evaluate("closeMoreActions()")
    page.wait_for_timeout(150)

    # expandable card clipping with many attractions
    clip = page.evaluate("""() => {
      S.attractions = S.attractions.concat(Array.from({length:6},(_,i)=>({name:'Extra Stop '+i,type:'Museum',description:'Extra stop for layout clipping test',estimatedCost:5,duration:'1h',rating:4,tips:'Bring water'})));
      S.selectedAttractions = S.attractions.map((_,i)=>i);
      if (window.TripStore) { TripStore.syncSelectionsFromLegacy(); TripStore.syncResultsFromLegacy(); }
      render();
      return S.selectedAttractions.length;
    }""")
    page.wait_for_timeout(400)
    attr_toggle = page.locator(".booking-card:has-text('Attractions') .expand-toggle")
    if attr_toggle.get_attribute("aria-expanded") != "true":
        attr_toggle.click()
        page.wait_for_timeout(500)
    clip_res = page.evaluate("""() => {
      const card=document.querySelectorAll('.booking-card')[3];
      const rows=card.querySelectorAll('.attr-detail-row');
      const body=card.querySelector('.expand-body');
      const last=rows[rows.length-1].getBoundingClientRect();
      const b=body.getBoundingClientRect();
      return {rows:rows.length, bodyH:body.offsetHeight, scrollH:body.scrollHeight, clientH:body.clientHeight, lastInside:last.bottom<=b.bottom+2};
    }""")
    check(clip_res["rows"] >= 10 and clip_res["scrollH"] <= clip_res["clientH"] + 2 and clip_res["lastInside"], "expanded card with 10+ attractions is not clipped", clip_res)

    check(len(errors) == 0, "desktop flow has zero console/page errors", errors[:5])
    check(len(bad) == 0, "desktop flow has zero 4xx/5xx responses", bad[:5])
    ctx.close()


def run_skip_flow(browser):
    print("\n=== Skip flow (desktop) ===")
    ctx, page, errors, bad = new_page(browser)
    page.goto(BASE + "/?guard=skip", wait_until="domcontentloaded")
    page.wait_for_timeout(700)
    page.evaluate("startInstantPreview()")
    page.wait_for_function("!S.loading && S.phase===3 && S.destinations.length>0", timeout=20000)
    select_first_card(page)
    click_primary(page, "Find Flights")
    page.wait_for_function("!S.loading && S.phase===4 && S.flights.length>0", timeout=20000)
    page.locator("#wizardSkipBtn").click()
    page.wait_for_function("!S.loading && S.phase===5 && S.hotels.length>0", timeout=20000)
    check(page.evaluate("S.flightsSkipped===true && S.phase===5"), "Skip flights advances to Hotels and marks flights skipped")
    skipped_nav = page.evaluate("""() => {
      const el=document.getElementById('planStep-flights');
      const path=el ? el.querySelector('.plan-subtab-icon svg path') : null;
      return {navCls: el?el.className:'', navText: el?el.innerText.replace(/\\n/g,' | '):'', navTitle: el?el.getAttribute('title')||'':'',
              hasCheck: !!(path && (path.getAttribute('d') || '').startsWith('m5 12.5'))};
    }""")
    check("skipped" in skipped_nav["navCls"] and "done" not in skipped_nav["navCls"] and
          "Skipped" in skipped_nav["navText"] and not skipped_nav["hasCheck"],
          "skipped step is shown as neutral Skipped (dash, not a green done check) in the left menu", skipped_nav)
    page.locator("#wizardSkipBtn").click()
    page.wait_for_function("!S.loading && S.phase===6 && S.carRentals.length>0", timeout=20000)
    check(page.evaluate("S.hotelsSkipped===true && S.phase===6"), "Skip hotels advances to Car Rental")
    page.locator("#wizardSkipBtn").click()
    page.wait_for_function("!S.loading && S.phase===7 && S.attractions.length>0", timeout=20000)
    check(page.evaluate("S.carSkipped===true && S.phase===7"), "Skip car rental advances to Attractions")
    page.locator("#wizardSkipBtn").click()
    page.wait_for_function("!S.loading && S.phase===8 && !!S.itinerary", timeout=20000)
    check(page.evaluate("S.attractionsSkipped===true"), "Skip attractions generates itinerary")
    click_primary(page, "View Trip Overview")
    page.wait_for_function("S.phase===9", timeout=5000)
    page.wait_for_timeout(1800)
    skip_cards = page.locator(".booking-card .booking-skip").count()
    check(skip_cards == 4, "summary shows 4 clean 'Not included' cards for skipped categories", skip_cards)
    txt = page.locator(".summary-dash").inner_text()
    check("N/A" not in txt, "skipped summary has no N/A placeholder")
    check(page.locator(".booking-skip:has-text('Add flights')").count() == 1, "skipped flight card offers Add flights")
    # no leftover half-selected states
    check(page.evaluate("S.selectedFlight===null && S.selectedHotel===null && S.selectedCar===null"), "skipped selections are cleared")
    b = page.evaluate("computeBudget()")
    check(b["flights"] == 0 and b["hotels"] == 0 and b["car"] == 0, "budget excludes skipped categories", b)
    shot(page, "desktop_12_skip_summary")
    page.locator(".booking-skip:has-text('Add flights') button").click()
    page.wait_for_timeout(600)
    check(page.evaluate("S.phase===4") and page.locator("#app .empty-state:has-text('Flights: on your own')").count() == 1 and page.locator("#app .empty-state button").count() >= 1,
          "Add flights jumps to Flights skipped state with retry option")
    check(len(errors) == 0, "skip flow has zero console/page errors", errors[:5])
    ctx.close()


def run_settings_flow(browser):
    print("\n=== Settings / mode switch (desktop) ===")
    ctx, page, errors, bad = new_page(browser)
    page.goto(BASE + "/?guard=settings", wait_until="domcontentloaded")
    page.wait_for_timeout(700)
    pick_manual(page)
    next_y0 = page.locator("#wizardNextBtn").bounding_box()["y"]
    click_primary(page, "Continue")
    page.wait_for_timeout(300)
    check(page.evaluate("S.phase") == 1, "Continue moves to Budget")
    check(page.locator('[data-testid="profile-defaults-hint"]').inner_text() == "Prefilled example — change any field.",
          "Dates & budget shows the same prefilled-example hint as step 1")
    next_y1 = page.locator("#wizardNextBtn").bounding_box()["y"]
    click_primary(page, "Continue")
    page.wait_for_timeout(300)
    check(page.evaluate("S.phase") == 2, "Continue moves to Preferences")
    check(page.locator('[data-testid="profile-defaults-hint"]').inner_text() == "Prefilled example — change any field.",
          "Preferences shows the same prefilled-example hint as step 1")
    next_y2 = page.locator("#wizardNextBtn").bounding_box()["y"]
    check(abs(next_y1 - next_y0) <= 2 and abs(next_y2 - next_y0) <= 2, "Next stays in the same position across Trip details steps (context bar height is stable)", (next_y0, next_y1, next_y2))
    check("Next" in page.locator("#wizardNextBtn").inner_text(), "AI mode Preferences uses the consistent Next CTA")

    page.locator("button.header-btn:has-text('Settings')").click()
    page.wait_for_timeout(350)
    page.locator(".engine-card:has-text('Instant Preview')").click()
    page.wait_for_timeout(500)
    check(page.evaluate("S.serverMode==='sample' && S.profile.adults==='2' && S.profile.children==='0'"), "switching to Instant Preview applies canonical sample state")
    page.keyboard.press("Escape")
    page.wait_for_timeout(350)
    cta = page.locator("#wizardNextBtn").inner_text()
    check("Next" in cta, "switching mode keeps the same Next dock on the current screen", cta)
    pills_disabled = page.evaluate("[...document.querySelectorAll('#app .pill')].every(p=>p.getAttribute('aria-disabled')==='true')")
    check(page.locator("#app .notice-info").count() == 0 and pills_disabled, "sample Preferences stay fixed without a mode-upsell banner")

    page.locator("button.header-btn:has-text('Settings')").click()
    page.wait_for_timeout(350)
    page.locator(".engine-card:has-text('Deep Planning')").click()
    page.wait_for_timeout(450)
    page.keyboard.press("Escape")
    page.wait_for_timeout(350)
    cta2 = page.locator("#wizardNextBtn").inner_text()
    check("Next" in cta2, "switching back to Deep Planning keeps the consistent Next CTA", cta2)
    check(page.locator("#app .notice-info").count() == 0, "no sample banner after leaving Instant Preview")

    # sample read-only landing; no mode-upsell banner or switch CTA
    page.locator("button.header-btn:has-text('Settings')").click()
    page.wait_for_timeout(300)
    page.locator(".engine-card:has-text('Instant Preview')").click()
    page.wait_for_timeout(350)
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    page.locator("#briefStep-profile").click()
    page.wait_for_timeout(500)
    ro = page.evaluate("[...document.querySelectorAll('#app input')].every(i=>i.readOnly||i.disabled)")
    check(ro and page.locator("#app .notice-info").count() == 0, "sample Travelers inputs are read-only without an upsell banner")
    check(page.locator(".events-sample-btn, .sample-note button").count() == 0, "sample note has no switch-mode CTA")
    # exit only via Settings
    page.locator("button.header-btn:has-text('Settings')").click()
    page.wait_for_timeout(300)
    page.locator(".engine-card:has-text('Deep Planning')").click()
    page.wait_for_timeout(350)
    page.keyboard.press("Escape")
    page.wait_for_timeout(400)
    check(page.evaluate("S.serverMode==='jiuwenswarm'"), "switching to Deep Planning in Settings exits Instant Preview")
    check(page.evaluate("[...document.querySelectorAll('#app input')].every(i=>!i.readOnly)"), "inputs become editable after exiting via Settings")
    assert_no_overflow(page, "settings flow landing")
    shot(page, "desktop_13_sample_readonly")
    check(len(errors) == 0, "settings flow has zero console/page errors", errors[:5])
    ctx.close()


def run_mobile_flow(browser):
    print("\n=== Mobile flow (390x844, touch, DSF 2) ===")
    ctx, page, errors, bad = new_page(browser, mobile=True)
    page.goto(BASE + "/?guard=mobile", wait_until="domcontentloaded")
    page.wait_for_timeout(800)
    check(page.locator('[data-testid="assistant-entry"]').is_visible() and page.locator("#entryManualBtn").is_visible(),
          "mobile starts on the Plan with Assistant screen with a switch to manual planning")
    assert_no_overflow(page, "mobile assistant entry")
    page.locator("#entryManualBtn").click()
    page.wait_for_timeout(320)
    assert_no_overflow(page, "mobile landing")
    mobile_first = page.evaluate("""() => {
      const vis = el => !!(el && el.getClientRects().length && getComputedStyle(el).display !== 'none' && getComputedStyle(el).visibility !== 'hidden');
      const pill=document.getElementById('eventsToggle'), chip=document.getElementById('railAssistantChip'), nav=document.getElementById('navRail'), side=document.getElementById('sideCol'), ctx=document.getElementById('contextBar');
      const head=document.querySelector('.step-head')?.getBoundingClientRect();
      return {pill: vis(pill), chip: vis(chip), nav: vis(nav), side: vis(side), ctx: vis(ctx), headTop: head ? Math.round(head.top) : null, vh: innerHeight, pa: !!document.querySelector('.pa-card')};
    }""")
    check(not mobile_first["pill"] and not mobile_first["chip"] and not mobile_first["nav"] and not mobile_first["side"] and not mobile_first["ctx"],
          "mobile first screen folds duplicate chrome/subtabs and hides floating Assistant entry", mobile_first)
    check(page.locator('[data-testid="planning-assistant"]').count() == 0,
          "mobile manual wizard has no Assistant planner card (choice already made on the preliminary screen)")
    check(mobile_first["headTop"] is not None and mobile_first["headTop"] < mobile_first["vh"] - 140 and page.locator('[data-testid="welcome-note"]').count() == 0,
          "mobile first screen shows a clean heading and fields above the fixed Next bar", mobile_first)
    stepper_fit = page.evaluate("""() => [...document.querySelectorAll('#stepper .step-stage .stage-title')].map(e=>({text:e.innerText.trim(), ok:e.scrollWidth<=e.clientWidth+1, full:getComputedStyle(e.querySelector('.stage-title-full')||e).display}))""")
    check(len(stepper_fit) == 3 and all(x["ok"] for x in stepper_fit) and any("Options" in x["text"] or "Опции" in x["text"] for x in stepper_fit),
          "mobile stepper uses short labels and none are truncated with an ellipsis", stepper_fit)
    check(page.locator("button.header-btn:has-text('My Trips')").is_visible() and page.locator("button.header-btn:has-text('Settings')").is_visible(), "mobile header buttons are on-screen")
    check(page.locator("button.header-btn:has-text('Help')").is_visible() and page.locator("button.header-btn:has-text('About')").is_visible(),
          "mobile Help and About are labeled buttons (not unlabeled icon circles)")
    hb = page.evaluate("() => [...document.querySelectorAll('.header-btn')].filter(b=>!b.hidden && b.getClientRects().length).map(b=>{const r=b.getBoundingClientRect();return {w:r.width,h:r.height,left:r.left,right:r.right,top:r.top,bottom:r.bottom}})")
    check(all(x["h"] >= 44 and x["left"] >= 0 and x["right"] <= 390 for x in hb), "mobile header buttons are >=44px and within viewport", hb)
    md = page.evaluate("""() => {
      const det = document.getElementById('tripDraftMobile');
      return {
        exists: !!det,
        open: !!det && det.open,
        summary: det ? det.querySelector('summary').innerText : '',
        eventsPill: !!document.getElementById('eventsToggle') && document.getElementById('eventsToggle').getClientRects().length > 0
      };
    }""")
    check(md["exists"] and "Trip draft" in md["summary"] and "Starts here" in md["summary"] and "Budget target" not in md["summary"] and not md["open"],
          "mobile shows a collapsed Trip draft strip that starts empty (no guessed budget on step 0)", md)
    page.locator("#tripDraftMobile > summary").click()
    page.wait_for_timeout(300)
    mbody = page.evaluate("""() => { const d=document.getElementById('tripDraftMobile'); const b=d.querySelector('.trip-draft-mobile-body'); return {open:d.open, text:b.innerText, sw:document.documentElement.scrollWidth, cw:document.documentElement.clientWidth}; }""")
    mb = mbody["text"].lower()
    check(mbody["open"] and "builds here" in mb and "budget math" not in mb and "before options" not in mb and "travelers & departure" not in mb and mbody["sw"] <= mbody["cw"] + 1,
          "mobile Trip draft expands as a calm empty draft hint without guessed budget math, duplicate checklist or overflow", mbody)
    page.locator("#tripDraftMobile > summary").click()
    page.wait_for_timeout(250)
    check(not page.locator("#tripDraftMobile").evaluate("d => d.open"), "mobile Trip draft collapses again from the summary strip")
    check(page.locator("#railAssistantChip").count() == 0, "mobile has no floating desktop Assistant chip")
    shot(page, "mobile_01_landing")
    wa = page.evaluate("""() => { const el=document.querySelector('.wizard-actions'); if(!el) return null; const r=el.getBoundingClientRect(); const cs=getComputedStyle(el); const nb=document.querySelector('#wizardNextBtn')?.getBoundingClientRect(); return {pos:cs.position, top:Math.round(r.top), bottom:Math.round(r.bottom), vh:innerHeight, nextBottom:nb?Math.round(nb.bottom):null}; }""")
    check(wa and wa["pos"] == "fixed" and wa["bottom"] <= 844 and wa["top"] > 700 and wa["nextBottom"] <= 844, "mobile wizard actions sit in a fixed bottom bar", wa)
    check(not page.evaluate("document.getElementById('eventsPane').classList.contains('open')"), "mobile Agent Activity starts collapsed")

    page.evaluate("startInstantPreview()")
    page.wait_for_function("!S.loading && S.phase===3 && S.destinations.length>0", timeout=20000)
    page.wait_for_timeout(700)
    assert_no_overflow(page, "mobile destinations")
    shot(page, "mobile_02_destinations")
    check(not page.evaluate("document.getElementById('eventsPane').classList.contains('open')"), "mobile Agent Activity stays collapsed after planning finishes")
    # One Assistant entry per stage on option steps: the inline composer; no floating pill over cards.
    m_assist = page.evaluate("""() => {
      const vis = el => !!(el && el.getClientRects().length && getComputedStyle(el).display !== 'none' && getComputedStyle(el).visibility !== 'hidden');
      const pill=document.getElementById('eventsToggle'), chip=document.getElementById('railAssistantChip'), pa=document.querySelector('[data-testid=planning-assistant]');
      const next=document.getElementById('wizardNextBtn');
      return {pa: vis(pa), pill: vis(pill), chip: vis(chip), openBtn: !!document.getElementById('paOpenAssistantBtn'),
              nextDisabled: !!(next && next.disabled), reason: next ? (next.title || '') : '',
              noHintLine: !document.getElementById('wizardNextHint'),
              selectVisible: vis(document.querySelector('#app .card.selectable .select-hint'))};
    }""")
    check(not m_assist["pa"] and not m_assist["openBtn"] and not m_assist["pill"] and not m_assist["chip"],
          "mobile manual option step has no Assistant planner card, Open Assistant link or floating pill", m_assist)
    check(m_assist["nextDisabled"] and "destination" in m_assist["reason"].lower() and m_assist["noHintLine"],
          "mobile disabled Next keeps its reason in the accessible title without a redundant helper row", m_assist)
    check(m_assist["selectVisible"], "mobile option cards show the Select affordance")
    select_first_card(page)
    page.wait_for_timeout(250)
    check(page.locator('[data-testid="planning-assistant"]').count() == 0,
          "manual option steps remain free of Assistant planner cards")
    click_primary(page, "Find Flights")
    page.wait_for_function("!S.loading && S.phase===4 && S.flights.length>0", timeout=20000)
    page.wait_for_timeout(300)
    assert_no_overflow(page, "mobile flights")
    shot(page, "mobile_03_flights")
    assert_card_price_visible(page, "mobile flights")
    select_first_card(page)
    click_primary(page, "Find Hotels")
    page.wait_for_function("!S.loading && S.phase===5 && S.hotels.length>0", timeout=20000)
    page.wait_for_timeout(1200)
    assert_no_overflow(page, "mobile hotels")
    shot(page, "mobile_04_hotels")
    assert_card_price_visible(page, "mobile hotels")
    select_first_card(page)
    click_primary(page, "Find Car Rentals")
    page.wait_for_function("!S.loading && S.phase===6 && S.carRentals.length>0", timeout=20000)
    page.wait_for_timeout(800)
    assert_no_overflow(page, "mobile cars")
    shot(page, "mobile_05_cars")
    assert_card_price_visible(page, "mobile cars")
    select_first_card(page)
    click_primary(page, "Discover Attractions")
    page.wait_for_function("!S.loading && S.phase===7 && S.attractions.length>0", timeout=20000)
    page.evaluate("document.querySelector('#app .card.selectable:last-child')?.scrollIntoView()")
    page.wait_for_timeout(500)
    try:
        page.wait_for_function("[...document.querySelectorAll('#app .card.selectable img')].length >= S.attractions.length && [...document.querySelectorAll('#app .card.selectable img')].every(i=>i.complete && i.naturalWidth>0)", timeout=15000)
    except Exception:
        pass
    page.evaluate("window.scrollTo(0,0)")
    page.wait_for_timeout(200)
    assert_no_overflow(page, "mobile attractions")
    shot(page, "mobile_06_attractions")
    assert_card_price_visible(page, "mobile attractions")
    page.locator("#app .card.selectable").nth(0).click()
    page.wait_for_timeout(200)
    page.locator("#app .card.selectable").nth(1).click()
    page.wait_for_timeout(200)
    click_primary(page, "Generate Itinerary")
    page.wait_for_function("!S.loading && S.phase===8 && !!S.itinerary", timeout=20000)
    page.wait_for_timeout(400)
    assert_no_overflow(page, "mobile itinerary")
    m_final = page.locator("#wizardNextBtn").inner_text().strip()
    check("View your trip" in m_final and m_final != "Next", "mobile final wizard button uses a context label instead of Next", m_final)
    shot(page, "mobile_07_itinerary")
    click_primary(page, "View Trip Overview")
    page.wait_for_function("S.phase===9", timeout=5000)
    page.wait_for_timeout(2600)
    assert_no_overflow(page, "mobile summary")
    check(page.locator("#tripModeWork").is_visible() and page.locator("#stepManage").count() == 0, "mobile clean overview has trip view/work switch")
    check(page.locator("#tripDraftMobile").count() == 0 and page.locator("#railAssistantChip").count() == 0,
          "mobile Trip draft strip and any floating Assistant chip are absent on the finished trip view")
    check(page.locator("#agentOpenBtn").is_visible(), "full Assistant is available on Your trip from the trip masthead")
    page.locator("#agentOpenBtn").click()
    page.wait_for_selector("#agentSheetOverlay:not([hidden])", timeout=8000)
    page.wait_for_timeout(500)
    sheet = page.evaluate("""() => { const s=document.querySelector('#agentSheetOverlay .agent-sheet'); const r=s?s.getBoundingClientRect():null;
      return {pos:s?getComputedStyle(s).position:'', l:r?Math.round(r.left):0, w:r?Math.round(r.width):0, vw:innerWidth, close:!!document.getElementById('agentSheetClose')&&document.getElementById('agentSheetClose').getClientRects().length>0, sw:document.documentElement.scrollWidth, cw:document.documentElement.clientWidth}; }""")
    check(sheet["close"] and sheet["w"] <= sheet["vw"] and sheet["l"] >= 0 and sheet["sw"] <= sheet["cw"],
          "full Assistant opens from Your trip masthead and fits the mobile viewport", sheet)
    page.locator("#agentSheetClose").click()
    page.wait_for_timeout(300)
    check(not page.locator("#agentSheetOverlay").is_visible(), "Assistant sheet closes from its close button")
    sw, iw, sh = page.evaluate("[document.documentElement.scrollWidth, innerWidth, document.documentElement.scrollHeight]")
    note(f"mobile summary scrollHeight={sh}px (compact booking summaries + fixed action bar in use)")
    check(sh <= 7600, f"mobile View trip stays compact after collapsing booking details ({sh}px <= 7600px)", sh)
    # active step visible in stepper
    step = page.evaluate("""() => { const el=document.querySelector('.stepper .step.active'); const r=el.getBoundingClientRect(); return {l:r.left,r:r.right,w:innerWidth}; }""")
    check(step["l"] >= -1 and step["r"] <= step["w"] + 1, "active stepper step is auto-centered in viewport", step)
    bar = page.evaluate("""() => { const el=document.getElementById('tripActions'); const r=el.getBoundingClientRect(); const cs=getComputedStyle(el);
      return {left:r.left,right:r.right,top:r.top,bottom:r.bottom,vh:innerHeight,pos:cs.position,save:!!document.getElementById('saveTripBtn'),share:!!document.getElementById('shareTripBtn')}; }""")
    check(bar["pos"] == "fixed" and bar["bottom"] <= bar["vh"] + 1 and bar["left"] >= 0 and bar["right"] <= 390, "mobile sticky action bar is fixed within viewport", bar)
    mob_actions = page.evaluate("""() => {
      const root=document.getElementById('tripActions');
      const vis=e=>!!(e && e.getClientRects().length && getComputedStyle(e).display!=='none');
      const buttons=[...root.querySelectorAll('.trip-btn')].filter(vis).map(e=>({id:e.id||e.textContent.trim().slice(0,16), bg:getComputedStyle(e).backgroundColor}));
      const orange=buttons.filter(b=>/rgb\\(231, 111, 81\\)|#e76f51/i.test(b.bg.replace(' ',' ')));
      const stickyFixed=[...document.querySelectorAll('.summary-dash *, .content *')].filter(e=>{const cs=getComputedStyle(e); return (cs.position==='fixed'||cs.position==='sticky') && cs.display!=='none' && e.getClientRects().length && !e.closest('.modal-overlay') && e.id!=='skip-link';}).map(e=>({id:e.id, cls:typeof e.className==='string'?e.className.split(' ')[0]:'', pos:getComputedStyle(e).position}));
      const navPos=getComputedStyle(document.querySelector('.summary-nav')).position;
      return {buttons, orange, stickyFixed, navPos, shareVisible: vis(document.getElementById('shareTripBtn'))};
    }""")
    check(len(mob_actions["orange"]) == 1 and mob_actions["orange"][0]["id"] == "saveTripBtn" and not mob_actions["shareVisible"],
          "mobile View trip has one orange primary (Save Trip) and moves Share into More", mob_actions)
    check(mob_actions["navPos"] == "static" and len(mob_actions["stickyFixed"]) == 1 and mob_actions["stickyFixed"][0]["id"] == "tripActions",
          "mobile View trip uses one fixed action bar (jump nav is not a second sticky bar)", mob_actions)
    page.evaluate("showToast('Layout check')")
    page.wait_for_timeout(260)
    toast_geo = page.evaluate("""() => { const t=document.querySelector('.tw-toast'); const b=document.getElementById('tripActions').getBoundingClientRect(); const tr=t.getBoundingClientRect(); return {toastBottom:Math.round(tr.bottom), barTop:Math.round(b.top), cssBottom:parseFloat(getComputedStyle(t).bottom)}; }""")
    check(toast_geo["cssBottom"] >= 80 and toast_geo["toastBottom"] <= toast_geo["barTop"] + 1,
          "mobile toast is raised above the fixed action bar", toast_geo)
    widths = page.evaluate("[...document.querySelectorAll('.summary-info-grid > *')].map(e=>Math.round(e.getBoundingClientRect().width))")
    check(len(set(widths)) == 1 and widths[0] <= 366, f"summary info cards stack in one column ({widths})", widths)
    map_w = page.evaluate("""() => { const card=document.querySelector('.map-card').getBoundingClientRect();
      const map=document.getElementById('tripMap').getBoundingClientRect(); const content=document.querySelector('.summary-body') || document.querySelector('.main-content');
      const cr=content.getBoundingClientRect(); const cs=getComputedStyle(content);
      return {card:Math.round(card.width), map:Math.round(map.width),
              content:Math.round(cr.width - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight))}; }""")
    check(map_w["card"] >= map_w["content"] - 2 and map_w["map"] >= map_w["card"] - 32,
          f"mobile map card and map span full content width ({map_w})", map_w)
    small_m = page.evaluate("""() => {
      const out=[]; const w=document.createTreeWalker(document.querySelector('.summary-dash'), NodeFilter.SHOW_TEXT);
      let n; while(n=w.nextNode()){ const t=n.textContent.trim(); if(!t) continue; const el=n.parentElement; const cs=getComputedStyle(el);
        if(parseFloat(cs.fontSize)<12 && cs.display!=='none' && el.getClientRects().length) out.push([el.tagName, el.className, cs.fontSize, t.slice(0,25)]); }
      return out;
    }""")
    check(len(small_m) == 0, "no visible mobile summary text under 12px", small_m[:6])
    shot(page, "mobile_08_summary_top")
    shot(page, "mobile_08_summary_full", full=True)
    # expand More actions sheet
    page.locator(".trip-actions .more-toggle").click()
    page.wait_for_timeout(350)
    extra_visible = page.locator(".trip-actions .action-extra:visible").count()
    check(extra_visible >= 4, f"mobile More expands extra actions ({extra_visible})", extra_visible)
    check(page.locator("#shareTripBtn").is_visible(), "Share trip link is available from More on mobile")
    assert_no_overflow(page, "mobile summary actions expanded")
    shot(page, "mobile_09_actions_expanded")
    page.locator(".trip-actions .more-toggle").click()
    page.wait_for_timeout(250)

    # mobile Work on trip tools: grouped accordion, no clipped scroll box
    page.locator("#tripModeWork").click()
    page.wait_for_selector("#summaryToolsStrip", timeout=5000)
    page.wait_for_timeout(450)
    work_m = page.evaluate("""() => {
      const list=document.getElementById('summaryToolsStrip'); const lr=list.getBoundingClientRect(); const cs=getComputedStyle(list);
      const groups=[...document.querySelectorAll('details.edit-tool-group')].map(e=>({id:e.dataset.toolGroup, open:e.open, h:Math.round(e.getBoundingClientRect().height)}));
      const active=document.querySelector('.edit-tool-btn.active'); const ar=active?active.getBoundingClientRect():null;
      const required=['Change trip','Plan styles','Check trip','Bookings & prices','Today & alerts','Spending','Calendar sync'];
      return {overflowY:cs.overflowY, maxH:cs.maxHeight, scrollH:list.scrollHeight, clientH:list.clientHeight, groups,
              activeVisible: !!(ar && ar.top >= lr.top-1 && ar.bottom <= lr.bottom+1), activeTool: active ? active.dataset.editTool : null,
              buttons:[...document.querySelectorAll('.edit-tool-btn')].map(b=>(b.querySelector('.edit-tool-label')?.textContent||'').trim())};
    }""")
    check(work_m["overflowY"] == "visible" and work_m["maxH"] == "none" and work_m["scrollH"] <= work_m["clientH"] + 2 and len(work_m["groups"]) == 3,
          "mobile Work on trip rail is a grouped accordion (not a clipped scroll box)", work_m)
    check(work_m["activeVisible"] and work_m["groups"][0]["open"], "mobile active tool group is open and the active tool is visible", work_m)
    check(all(any(req in b for b in work_m["buttons"]) for req in ["Change trip", "Plan styles", "Check trip", "Bookings & prices", "Today & alerts", "Spending", "Calendar sync"]),
          "mobile Work on trip exposes all grouped tools", work_m["buttons"])
    page.locator("details.edit-tool-group[data-tool-group=day] > summary").click()
    page.wait_for_timeout(200)
    page.locator(".edit-tool-btn[data-edit-tool=today]").click()
    page.wait_for_timeout(500)
    work_after = page.evaluate("""() => { const list=document.getElementById('summaryToolsStrip'); const lr=list.getBoundingClientRect(); const active=document.querySelector('.edit-tool-btn.active'); const ar=active.getBoundingClientRect(); const grp=active.closest('details.edit-tool-group'); return {open:grp&&grp.open, activeVisible: ar.top >= lr.top-1 && ar.bottom <= lr.bottom+1, panelVisible: !!document.querySelector('[data-edit-panel=today]:not([hidden])')}; }""")
    check(work_after["open"] and work_after["activeVisible"] and work_after["panelVisible"], "selecting a grouped tool opens its group, keeps it visible and shows its panel", work_after)
    page.locator("#tripModeView").click()
    page.wait_for_timeout(400)

    # mobile settings modal
    page.evaluate("window.scrollTo(0,0)")
    page.wait_for_timeout(250)
    page.locator("button.header-btn:has-text('Settings')").click()
    page.wait_for_timeout(450)
    assert_no_overflow(page, "mobile settings modal")
    mod = page.evaluate("() => { const m=document.querySelector('.settings-modal').getBoundingClientRect(); return {l:m.left,r:m.right,t:m.top,b:m.bottom,vw:innerWidth,vh:innerHeight}; }")
    check(mod["l"] >= 0 and mod["r"] <= mod["vw"] and mod["t"] >= 0 and mod["b"] <= mod["vh"] + 1, "mobile Settings modal fits viewport", mod)
    check(page.locator('[data-settings-nav="planning"]').is_visible(), "mobile Settings opens on section list")
    page.locator('[data-settings-nav="planning"]').click()
    page.wait_for_timeout(300)
    check(page.locator(".engine-card").count() == 3, "mobile Settings drills into Planning & AI pane")
    if not page.locator(".counts-strip").is_visible():
        page.locator(".engine-card:has-text('Quick Planning')").click()
        page.wait_for_timeout(350)
    check(page.locator(".counts-strip").is_visible(), "mobile Settings shows results per step when the mode needs them")
    counts = page.evaluate("""() => [...document.querySelectorAll('.count-cell')].map(e=>{const r=e.getBoundingClientRect(); const m=document.querySelector('.settings-modal').getBoundingClientRect(); return {label:e.querySelector('.count-label').innerText,l:Math.round(r.left),r:Math.round(r.right),t:Math.round(r.top),modalR:Math.round(m.right)};})""")
    rows = {}
    for c in counts:
        rows.setdefault(c["t"], []).append(c)
    row_sizes = sorted(len(v) for v in rows.values())
    check(row_sizes == [2, 3] and all(c["r"] <= c["modalR"] for c in counts), "mobile Settings counts wrap 3+2 without horizontal clipping", counts)
    shot(page, "mobile_10_settings")
    page.keyboard.press("Escape")
    page.wait_for_timeout(250)

    # mobile saved trips + packing modals fit & close
    page.locator("button.header-btn:has-text('My Trips')").click()
    page.wait_for_timeout(350)
    assert_no_overflow(page, "mobile saved trips modal")
    shot(page, "mobile_11_saved_trips")
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)
    page.evaluate("window.scrollTo(0,0)")
    page.wait_for_timeout(150)
    page.locator(".trip-actions .more-toggle").click()
    page.wait_for_timeout(250)
    page.locator(".trip-actions .trip-btn:has-text('Packing List')").click()
    page.wait_for_timeout(350)
    assert_no_overflow(page, "mobile packing modal")
    mod2 = page.evaluate("() => { const m=document.querySelector('#packingModal .modal-box').getBoundingClientRect(); return {l:m.left,r:m.right,t:m.top,b:m.bottom,vw:innerWidth,vh:innerHeight}; }")
    check(mod2["l"] >= 0 and mod2["r"] <= mod2["vw"] and mod2["b"] <= mod2["vh"] + 1, "mobile Packing modal fits viewport", mod2)
    shot(page, "mobile_12_packing")
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)
    check(not page.locator("#packingModal").is_visible(), "mobile Packing modal closes with Escape")
    check(len(errors) == 0, "mobile flow has zero console/page errors", errors[:5])
    check(len(bad) == 0, "mobile flow has zero 4xx/5xx responses", bad[:5])
    ctx.close()


def _fast_preview_to_summary(page):
    page.goto(BASE + "/?guardrail_v2=1", wait_until="domcontentloaded")
    page.wait_for_timeout(700)
    page.evaluate("startInstantPreview()")
    page.wait_for_function("!S.loading && S.phase===3 && S.destinations.length>0", timeout=20000)
    page.evaluate("selectDestination(0); findFlights()")
    page.wait_for_function("!S.loading && S.phase===4 && S.flights.length>0", timeout=20000)
    page.evaluate("S.selectedFlight=0; findHotels()")
    page.wait_for_function("!S.loading && S.phase===5 && S.hotels.length>0", timeout=20000)
    page.evaluate("S.selectedHotel=0; findCarRentals()")
    page.wait_for_function("!S.loading && S.phase===6 && S.carRentals.length>0", timeout=20000)
    page.evaluate("S.selectedCar=0; findAttractions()")
    page.wait_for_function("!S.loading && S.phase===7 && S.attractions.length>0", timeout=20000)
    page.evaluate("S.selectedAttractions=[0,1]; generateItinerary()")
    page.wait_for_function("!S.loading && S.phase===8 && !!S.itinerary", timeout=25000)
    page.evaluate("setPhase(9)")
    page.wait_for_function("S.phase===9", timeout=5000)
    page.wait_for_timeout(800)


def run_v2_tools_flow(browser):
    print("\n=== Trip tools / Spend / Memory / Tradeoffs / Insights / Offline (desktop) ===")
    ctx, page, errors, bad = new_page(browser)
    _fast_preview_to_summary(page)
    store_check = page.evaluate("""() => {
      if (typeof TripStore !== 'object') return {ok:false, why:'missing'};
      const captured = TripStore.capture();
      const valid = TripStore.validate(captured);
      const bad = JSON.parse(JSON.stringify(captured));
      bad.destination = 'Budapest'; bad.title = 'Budapest, Hungary';
      bad.selections = bad.selections || {}; bad.selections.hotel = {name:'Casa Fuster Hotel', pricePerNight:100, nights:1, total:100};
      const badCheck = TripStore.validate(bad);
      let notified = 0; const unsub = TripStore.subscribe(() => { notified += 1; });
      const setOk = (() => { try { TripStore.set(captured); return true; } catch (_) { return false; } })();
      unsub();
      return {ok: valid.ok === true && valid.errors.length === 0 && badCheck.ok === false && badCheck.errors.some(e => e.includes('Barcelona')) && setOk && notified === 1, valid, badCheck, setOk, notified};
    }""")
    check(store_check.get("ok") is True, "TripStore canonical API validates state and rejects cross-city hotel", store_check)
    itin_store = page.evaluate("() => { const r = TripStore.getResults(); return {days: ((r.itinerary && r.itinerary.days) || []).length, view: r.itineraryView}; }")
    check(itin_store.get("days", 0) >= 1, "TripStore holds itinerary results", itin_store)
    store_apply = page.evaluate("""async () => {
      const before = TripStore.capture();
      const onsiteBefore = Number(before.budget && before.budget.onsite);
      const res = await TripStore.applyPatch({label:'Guardrail TripStore edit', source:'manual', ops:[{op:'update_budget', fields:{onsite: onsiteBefore + 1}}]});
      const after = TripStore.get();
      const undo = await TripStore.undo();
      const restored = TripStore.get();
      return {rev: res.revisionSeq, onsite: Number(after.budget && after.budget.onsite), undoOk: !!undo && Number(restored.budget && restored.budget.onsite) === onsiteBefore};
    }""")
    check(store_apply.get("rev", 0) >= 2 and store_apply.get("undoOk") is True, "TripStore applyPatch/undo roundtrip works", store_apply)
    check(page.locator("#stepper .step-stage").count() == 3 and page.locator("#stepper .step-extra").count() == 0 and page.locator("#tripMasthead").is_visible() and page.locator("#tripModeWork").is_visible(), "stepper has 3 stages; trip masthead holds View/Work switch")
    done_stage_text = page.locator("#stepper .step-stage.done").all_inner_texts()
    check(len(done_stage_text) >= 1 and all("Edit" in t for t in done_stage_text) and not any("Done" in t for t in done_stage_text), "completed clickable stepper stages say Edit, not Done", done_stage_text)
    check(page.locator("#summaryTabManage").count() == 0 and page.locator("#summaryManageEntry").count() == 0 and page.evaluate("S._summaryView === 'overview'"), "no Manage tab/card inside Overview; Overview is the default view")
    check(page.locator("#summaryToolsStrip").count() == 0 and page.locator("#replanBar").count() == 0, "Overview is clean: no management tools or panels")
    check(page.locator("#sm-map").is_visible(), "map visible on clean Overview")
    check(not page.locator("#navRail").is_visible() and not page.locator(".summary-nav").is_visible() and not page.locator("#sideCol").is_visible(),
          "View trip stays airy and full-width on desktop: no sidebar menu, no desktop section bar and no Agent Activity column")
    check(not page.locator("#contextBar").is_visible(), "View trip does not repeat the trip context bar on top (route/dates/budget are in the trip view)")
    page.locator("#tripActions .more-toggle").click()
    page.wait_for_timeout(200)
    check(page.locator("#tripMoreMenu").is_visible() and page.locator("#tripMoreMenu #offlinePackBtn").is_visible() and page.locator("#tripMoreMenu #icsBtn").is_visible(), "View trip More menu holds offline pack and calendar export actions")
    more_clickable = page.evaluate("""() => {
      const menu = document.getElementById('tripMoreMenu');
      const items = [...menu.querySelectorAll('button')];
      return items.map(b => {
        const r = b.getBoundingClientRect();
        const el = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        return {id: b.id, inside: !!(el && el.closest && el.closest('#tripMoreMenu') === menu), top: Math.round(r.top), bottom: Math.round(r.bottom)};
      });
    }""")
    check(len(more_clickable) >= 5 and all(x["inside"] for x in more_clickable) and all(x["top"] >= 0 for x in more_clickable),
          "View trip More menu sits above the hero and every item is pointer-clickable", more_clickable)
    page.locator("#debriefOpenBtn").click()
    page.wait_for_timeout(800)
    check(page.locator("#debriefModal").is_visible() and len(page.locator("#debriefSummary").inner_text().strip()) > 10,
          "Trip debrief opens from More and shows the deterministic summary")
    debrief = page.evaluate("""() => { const s=document.getElementById('debriefSummary'); const txt=s?s.innerText:''; return {text:txt, directSave: !!document.getElementById('debriefText') || !!document.getElementById('debriefSaveBtn'), memoryBtn: !!document.getElementById('debriefOpenMemoryBtn'), previewNote: !!document.querySelector('[data-testid=debrief-preview-note]'), falseClaim: txt.includes('stayed within budget')}; }""")
    check(not debrief["directSave"] and debrief["memoryBtn"] and debrief["previewNote"] and not debrief["falseClaim"],
          "upcoming-trip debrief is a meaningful preview and memory changes stay approval-only (no direct-save second path)", debrief)
    page.keyboard.press("Escape")
    page.wait_for_timeout(250)
    page.locator("#tripActions .more-toggle").click()
    page.wait_for_timeout(200)
    with page.expect_download(timeout=15000) as dl:
        page.locator("#offlinePackBtn").click()
    fname = dl.value.suggested_filename
    check(fname.endswith("-offline.html"), "Offline Pack downloads self-contained HTML", fname)
    page.wait_for_timeout(250)
    if not page.locator("#tripMoreMenu").is_visible():
        page.locator("#tripActions .more-toggle").click()
        page.wait_for_timeout(200)
    with page.expect_download(timeout=15000) as dl2:
        page.locator("#icsBtn").click()
    check(dl2.value.suggested_filename.endswith(".ics"), "Calendar .ics downloads", dl2.value.suggested_filename)
    page.keyboard.press("Escape")
    page.wait_for_timeout(150)
    page.locator("#tripGroupOpenBtn").click()
    page.wait_for_selector("#tripGroupModal", state="visible", timeout=5000)
    page.wait_for_timeout(250)
    check(page.locator("#tripGroupModal").is_visible() and len(page.locator("#tripGroupContent").inner_text().strip()) > 20, "Plan together (per-trip group) opens from the trip hero, not from global Settings")
    sample_group = page.evaluate("""() => { const p=document.querySelector('#tripGroupModal [data-testid=tg-sample-preview]'); const g=document.querySelector('#tripGroupModal [data-gate=signed-out]'); return {preview: !!p && p.getClientRects().length>0, text: p ? p.innerText : '', accountBtn: !!(g && g.querySelector('button'))}; }""")
    check(sample_group["preview"] and "negotiation" in sample_group["text"].lower() and sample_group["accountBtn"],
          "anonymous sample trip shows a local group-negotiation preview (not just a dead-end sign-in gate)", sample_group)
    page.keyboard.press("Escape")
    page.wait_for_timeout(250)
    view_mast = page.locator("#tripMasthead").bounding_box()
    view_body = page.locator(".summary-body").bounding_box()
    page.locator("#tripModeWork").click()
    page.wait_for_selector("#summaryToolsStrip", timeout=5000)
    page.wait_for_timeout(300)
    check(page.locator("#summaryManage").is_visible() and page.locator("#replanBar").is_visible(), "Manage trip view shows management tools")
    check(page.locator("#summaryTools").is_visible(), "Trip tools panel visible in Manage trip")
    check(page.locator("#summaryToolsStrip").is_visible() and not page.locator("#navRail").is_visible() and not page.locator("#sideCol").is_visible(),
          "Work on trip uses its internal tools rail inside the shared trip sheet (no outer sidebar, no Agent Activity column)")
    check(not page.locator("#contextBar").is_visible() and page.locator(".stepper-bar").is_visible() and page.locator("#tripMasthead").is_visible(),
          "Work on trip keeps the shared stepper/masthead and does not repeat the trip context strip")
    work_mast = page.locator("#tripMasthead").bounding_box()
    work_body = page.locator(".summary-body").bounding_box()
    check(view_mast and work_mast and abs(view_mast["x"] - work_mast["x"]) <= 1 and abs(view_mast["y"] - work_mast["y"]) <= 2 and abs(view_mast["width"] - work_mast["width"]) <= 1
          and view_body and work_body and abs(view_body["x"] - work_body["x"]) <= 1 and abs(view_body["width"] - work_body["width"]) <= 1,
          "Work on trip is a sibling of View trip: identical trip sheet, masthead band position/width and body alignment", (view_mast, work_mast, view_body, work_body))
    stepper_state = page.evaluate("() => { const a=document.querySelector('#stepper .step.active'); const p=document.querySelector('#stagePlan'); return {active:a?a.dataset.stage:null, plan:p?p.className:''}; }")
    check(stepper_state["active"] == "trip" and "done" in stepper_state["plan"], "Work on trip highlights Your trip as the current stage (Choose options is Done, not current)", stepper_state)
    check(page.locator(".work-head").count() == 0 and page.locator("#summaryManageTitle.sr-only").count() == 1, "Work on trip has no duplicate visible heading/subline; masthead switch labels the screen")
    btns = page.locator(".summary-tool-btn").all_inner_texts()
    required_tools = ["Change trip", "Plan styles", "Check trip", "Quick vs Deep", "Multi-city plan", "Bookings & prices", "Today & alerts", "Spending", "Calendar sync"]
    check(all(any(label in b for b in btns) for label in required_tools), "all 9 work tools present in flat rail", btns)
    check(page.locator(".summary-tool-btn").count() == 9 and page.locator("#tripToolsBar").count() == 0, "Work rail has 9 peer jobs and no nested Trip Tools drawer")
    check(not any("Facts & what-ifs" in b or "Understand your trip" in b for b in btns) and page.locator(".edit-tool-group-title", has_text="Understand your trip").count() == 0, "Work rail no longer has the grab-bag Facts & what-ifs tool or Understand group")
    check(page.locator(".summary-tool-btn[data-edit-tool=tradeoffs]").count() == 0, "Tradeoffs demo card is not a separate work tool")
    page.locator(".summary-tool-btn", has_text="Change trip").click()
    page.wait_for_timeout(400)
    check(page.locator("#replanBar").is_visible(), "Change trip jumps to copilot in Manage trip")
    check(page.evaluate("document.activeElement && document.activeElement.id") == "replanInput", "copilot input focused")
    check(page.locator("#optimizerOpenBtn").is_visible(), "Optimize plan is an action inside Change trip")
    page.locator("#tripModeView").click()
    page.wait_for_timeout(350)
    check(page.locator("#summaryToolsStrip").count() == 0 and page.locator("#tripModeView").is_visible(), "View trip hides work tools again")
    page.locator("#tripModeWork").click()
    page.wait_for_selector("#summaryToolsStrip", timeout=5000)
    page.wait_for_timeout(300)

    # Bookings & prices: no extra orange primary buttons in the inline panel
    page.locator(".summary-tool-btn", has_text="Bookings & prices").click()
    page.wait_for_timeout(1100)
    bookings_ui = page.evaluate("""() => ({primary:[...document.querySelectorAll('#editPanelHost .btn.primary')].filter(e=>e.getClientRects().length).map(e=>e.innerText.trim()), inbox:!!document.getElementById('bookingInboxBar'), quotes:!!document.getElementById('quotePanel'), handoffs:!!document.getElementById('bookingHandoffPanel')})""")
    check(bookings_ui["inbox"] and bookings_ui["quotes"] and bookings_ui["handoffs"] and len(bookings_ui["primary"]) == 0,
          "Bookings & prices has no extra orange primary buttons (calm secondary actions)", bookings_ui)

    # Multi-city round trip locks Return city to the starting city; only Open-jaw edits it
    page.locator(".summary-tool-btn", has_text="Multi-city plan").click()
    page.wait_for_timeout(500)
    mc_rt = page.evaluate("""() => { const t=document.getElementById('mcTripType'), rc=document.getElementById('mcReturnCity'), hint=document.querySelector('.mc-field-hint'); return {type:t?.value, disabled:rc?.disabled, value:rc?.value, origin:document.getElementById('mcOrigin')?.value, hint:hint?hint.innerText:''}; }""")
    check(mc_rt["type"] == "round_trip" and mc_rt["disabled"] is True and mc_rt["value"] == mc_rt["origin"] and len(mc_rt["hint"]) > 4,
          "Multi-city round trip fixes Return city to the starting city (not an editable field)", mc_rt)
    page.locator("#mcTripType").select_option("open_jaw")
    page.wait_for_timeout(250)
    mc_oj = page.evaluate("""() => { const rc=document.getElementById('mcReturnCity'); return {disabled:rc?.disabled, value:rc?.value}; }""")
    check(mc_oj["disabled"] is False and not mc_oj["value"], "Multi-city Open-jaw enables the Return city field", mc_oj)
    page.locator("#mcTripType").select_option("round_trip")
    page.wait_for_timeout(200)

    # Spending inline panel
    page.locator(".summary-tool-btn", has_text="Spending").click()
    page.wait_for_function("document.querySelector('#spendInlineContent .spend-summary')", timeout=10000)
    check(page.locator("#spendInlineContent").is_visible() and not page.locator("#spendModal").is_visible(), "Spending is an inline work panel, not a popup")
    page.locator("#spendQuickInput").fill("Dinner €48 for two, taxi €14")
    page.locator("#spendQuickAdd").click()
    page.wait_for_selector("#spendInlineContent .spend-row", timeout=8000)
    check(page.locator("#spendInlineContent .spend-row").count() >= 2, "quick-add creates 2 categorized expenses")
    check(page.locator("#spendInlineContent [data-testid=spend-extra]").count() == 1, "Spend tracker shows forecast and daily allowance")
    check(page.locator("#spendInlineContent [data-testid=spend-categories] .spend-cat-row").count() >= 2, "Spend tracker shows category bars")

    # Calendar sync is inline in Work on trip (no popup)
    page.locator(".summary-tool-btn", has_text="Calendar sync").click()
    page.wait_for_selector("#calendarSyncContent #calPaste", timeout=8000)
    page.wait_for_timeout(250)
    check(page.locator("#calendarSyncPanel").is_visible() and page.locator("#calendarSyncModal").count() == 0 and page.locator("#offlineCalendarPanel").count() == 0, "Calendar sync opens inline in Work on trip, not as a popup")
    check(page.locator("#calendarSyncContent #calScanBtn").is_visible() and page.locator("#calendarSyncContent .cal-secondary").count() == 1, "Calendar sync shows the .ics check first and secondary calendar links/connections")

    # Travel memory lives in its own Settings pane (personalization, not privacy/data)
    page.locator("button.header-btn", has_text="Settings").click()
    page.wait_for_selector(".engine-card", timeout=6000)
    page.locator('[data-settings-nav="memory"]').click()
    page.wait_for_timeout(250)
    check(page.locator('[data-settings-pane="memory"] #memoryContent').count() == 1 and page.locator('#memoryOpenBtn').count() == 0 and page.locator('#memoryModal').count() == 0 and page.locator('#settingsUtilities').count() == 0, "Travel memory renders inline in its own Settings pane (no button, no popup, separate from Privacy & data)")
    page.wait_for_function("document.querySelectorAll('#settingsMemory #memoryContent .memory-row').length >= 4", timeout=10000)
    check(page.locator("#settingsMemory #memoryContent .memory-row").count() >= 4, "Travel Memory lists seed memories inline")
    check(page.locator("#settingsMemory #memoryContent [data-testid=memory-applied]").count() == 1, "Travel Memory shows applied-to-new-plans chips")
    page.locator("#settingsMemory #memoryContent .memory-toggle").first.click()
    try:
        page.wait_for_function("document.querySelectorAll('#settingsMemory #memoryContent .memory-row').length >= 4", timeout=10000)
    except Exception:
        pass
    check(page.locator("#settingsMemory #memoryContent .memory-row").count() >= 4, "memory toggle keeps list intact")
    page.locator("#settingsMemory #memoryContent .memory-toggle").first.click()
    try:
        page.wait_for_function("document.querySelectorAll('#settingsMemory #memoryContent .memory-row').length >= 4", timeout=10000)
    except Exception:
        pass
    check(page.locator("#memoryModal").count() == 0 and page.locator("#settingsMemory").is_visible(), "Memory toggles inline without opening a popup")
    page.keyboard.press("Escape")
    page.wait_for_timeout(250)
    check(not page.locator("#settingsModal").is_visible(), "Escape closes Settings after managing memory")

    # Tradeoffs was removed as a separate card; locked conflicts/choices stay contextual in Change trip.

    # Plan styles is its own tool (Compare plans moved out of Facts & what-ifs)
    page.locator(".summary-tool-btn", has_text="Plan styles").click()
    page.wait_for_selector("#planStylesInlineContent [data-testid=scenario-compare]", timeout=15000)
    check(page.locator("[data-edit-panel=styles]").is_visible() and page.locator(".scenario-card").count() == 3, "Plan styles is its own tool with 3 ready variants")
    check(page.locator("#insightsModal").count() == 0 and page.locator("#insightsInlineContent").count() == 0, "Facts & what-ifs grab-bag panel is gone")
    check(page.locator("#shareCreateBtn").count() == 0 and page.locator(".share-link-row").count() == 0, "No duplicate server share-link UI")
    shot(page, "desktop_12_plan_styles")

    # Check trip -> Issues + Facts & sources tabs
    page.locator(".summary-tool-btn", has_text="Check trip").click()
    page.wait_for_selector("#reviewRunBtn", timeout=8000)
    page.locator('[data-check-tab="facts"]').click()
    page.wait_for_selector("#factsInlineContent [data-testid=claim-ledger]", timeout=15000)
    check(page.locator('[data-check-pane="issues"]').is_hidden() and page.locator('[data-check-pane="facts"]').is_visible(), "Check trip has Issues and Facts & sources tabs")
    check(page.locator("#factsInlineContent .claim-row").count() >= 5, "Check trip Facts & sources lists claims")

    # Today & alerts -> Test a day tab
    page.locator(".summary-tool-btn", has_text="Today & alerts").click()
    page.wait_for_selector("#todayInlineContent [data-testid=today-legs]", timeout=12000)
    page.locator('[data-today-tab="testday"]').click()
    page.wait_for_selector("#testDayInlineContent [data-testid=trip-simulator]", timeout=15000)
    check(page.locator("#testDayInlineContent").is_visible() and page.locator("#todayInlineContent").is_hidden(), "Test a day lives as a tab in Today & alerts")
    check(page.locator("#testDayInlineContent .arena-badge").count() == 1 and page.locator("#testDayInlineContent .sim-conflict, #testDayInlineContent .booking-match").count() >= 1, "Test a day shows estimates/no-conflict state for the chosen day")
    page.locator('[data-today-tab="today"]').click()
    page.wait_for_timeout(150)
    check(page.locator("#todayInlineContent").is_visible(), "Today & alerts tab returns to day view")

    assert_no_overflow(page, "v2 tools desktop")
    check(len(errors) == 0, "v2 tools flow has zero console/page errors", errors[:5])
    ctx.close()


def run_rich_demo_flow(browser):
    print("\n=== Rich 5-day demo projection (desktop) ===")
    ctx, page, errors, bad = new_page(browser)
    page.goto(BASE + "/?guardrail_rich=1", wait_until="domcontentloaded")
    page.wait_for_timeout(700)
    page.locator("button.header-btn", has_text="My Trips").click()
    page.wait_for_selector("#savedTripsModal", state="visible", timeout=5000)
    check(page.locator("#richDemoCard").is_visible(), "My Trips shows the 5-day rich demo card")
    page.locator("#richDemoLoadBtn").click()
    page.wait_for_function("S._richDemo === true && S.phase === 9", timeout=15000)
    page.wait_for_timeout(2300)
    check(page.locator(".itin-day").count() == 5, "rich demo summary shows 5 itinerary days")
    check("Barcelona" in page.locator(".hero-title").inner_text(), "rich demo hero is Barcelona")
    rich_title = page.evaluate("({hero:document.querySelector('.hero-title')?.innerText.trim(), mast:document.querySelector('.trip-masthead-title')?.innerText.trim(), expected:S._tripTitle || S.itinerary?.title})")
    check(rich_title["hero"] and rich_title["hero"] == rich_title["mast"] and rich_title["hero"] == rich_title["expected"] and "Costa Brava" in rich_title["hero"],
          "rich demo hero, masthead and saved library use the same canonical trip title", rich_title)
    rich_health = page.evaluate("""() => { const r=S._tripReview||null; const card=document.querySelector('.health-card'); const w=document.querySelector('.weather-widget'); const wr=w?w.getBoundingClientRect():null; const days=[...document.querySelectorAll('.weather-day')].map(e=>{const r=e.getBoundingClientRect(); return {l:Math.round(r.left),r:Math.round(r.right),t:Math.round(r.top),b:Math.round(r.bottom)};}); const alerts=document.getElementById('summaryHealthAlerts')?.innerText||''; return {reviewScore:r?r.scoreBefore:null, shown:document.querySelector('.health-num')?.innerText, alerts, blockerDay2: alerts.includes('Day 2'), weatherDays: days.length, weatherInside: !!(wr && days.every(d=>d.l>=wr.left-1 && d.r<=wr.right+1)), widgetOverflow: w ? w.scrollWidth > w.clientWidth + 1 : null}; }""")
    check(rich_health["reviewScore"] is not None and rich_health["shown"] == str(rich_health["reviewScore"]),
          "rich demo health score matches Check trip (no contradictory 63 vs 13)", rich_health)
    check(rich_health["blockerDay2"] and "blocker" in rich_health["alerts"].lower(),
          "View trip surfaces the Day 2 blocker in the trip check alerts", rich_health["alerts"][:240])
    check(rich_health["weatherDays"] == 5 and rich_health["weatherInside"] and not rich_health["widgetOverflow"],
          "Good to know weather shows all 5 trip days without hidden horizontal overflow", rich_health)
    budget_text = page.locator(".budget-remaining").inner_text()
    check("$180" in budget_text and "over budget" in budget_text, "rich demo shows canonical $3,580 vs $3,400 ($180 over)", budget_text)
    check("Hotel Arts Barcelona" in page.locator(".booking-card .booking-title").nth(1).inner_text(), "rich demo hotel starts as Hotel Arts")
    check(page.evaluate("S._richBudget.total") == 3580 and page.evaluate("S._richBudget.booked") == 2820, "rich demo budget override matches canonical totals")
    check(page.locator("#summaryToolsStrip").count() == 0 and page.evaluate("S._summaryView === 'overview'"), "rich demo opens clean Overview")
    check(page.locator("#tripModeWork").is_visible(), "rich demo offers Work on trip switch")
    page.locator("#tripModeWork").click()
    page.wait_for_selector("#summaryToolsStrip", timeout=5000)
    page.wait_for_timeout(300)

    page.locator(".summary-tool-btn", has_text="Check trip").click()
    page.wait_for_selector("#reviewRunBtn", timeout=5000)
    page.locator("#reviewRunBtn").click()
    page.wait_for_selector("[data-testid=review-findings]", timeout=20000)
    check(page.locator(".review-lane").count() == 5, "rich Review Board shows all 5 lanes")
    check(page.locator(".review-finding").count() >= 5, "rich Review Board shows seeded findings", page.locator(".review-finding").count())
    check(not page.locator("#reviewApplySafe").is_disabled(), "rich Review Board has safe fixes to apply")
    page.locator("#reviewApplySafe").click()
    page.wait_for_selector("[data-testid=review-applied]", timeout=15000)
    page.wait_for_function("S._richBudget && S._richBudget.total === 3260", timeout=10000)
    page.wait_for_timeout(400)
    check("Casa Fuster" in page.evaluate("S.hotels[S.selectedHotel].name"), "applying safe fixes swaps hotel to Casa Fuster")
    page.locator("#tripModeView").click()
    page.wait_for_timeout(450)
    check("Casa Fuster" in page.locator(".booking-card .booking-title").nth(1).inner_text(), "Overview reflects the swapped hotel after fixes")
    check("$140" in page.locator(".budget-remaining").inner_text(), "after fix budget shows $140 remaining", page.locator(".budget-remaining").inner_text())
    page.locator("#tripModeWork").click()
    page.wait_for_selector("#reviewUndo", timeout=8000)
    page.locator("#reviewUndo").click()
    page.wait_for_function("S._richBudget && S._richBudget.total === 3580", timeout=12000)
    page.wait_for_timeout(400)
    check("Hotel Arts Barcelona" in page.evaluate("S.hotels[S.selectedHotel].name"), "undo restores Hotel Arts")
    page.locator("#tripModeView").click()
    page.wait_for_timeout(450)
    check("Hotel Arts Barcelona" in page.locator(".booking-card .booking-title").nth(1).inner_text(), "Overview reflects the undone hotel")
    check(page.locator("#summaryToolsStrip").count() == 0 and page.locator("#sm-map").is_visible(), "Back to your trip hides management tools and restores map")
    # New trip: visible with progress, confirms, resets to a clean step 1 and hides itself again
    check(page.locator("#newTripHeaderBtn").is_visible(), "Header New trip button is available in one click from the loaded demo trip")
    page.locator("#newTripHeaderBtn").click()
    page.wait_for_selector("[data-testid=new-trip-confirm]", timeout=5000)
    check(page.locator("#newTripConfirmBtn").is_visible() and page.locator("#newTripCancelBtn").is_visible(), "New trip asks for confirmation before discarding current trip state")
    page.locator("#newTripCancelBtn").click()
    page.wait_for_timeout(200)
    check(not page.locator("#newTripModal").is_visible() and page.locator("#newTripHeaderBtn").is_visible(), "Cancel keeps the current trip")
    page.locator("#newTripHeaderBtn").click()
    page.wait_for_selector("[data-testid=new-trip-confirm]", timeout=5000)
    page.locator("#newTripConfirmBtn").click()
    page.wait_for_function("S.phase === 0 && !S.itinerary && !S._richDemo && !S._serverTripId", timeout=8000)
    page.wait_for_timeout(300)
    check(not page.locator("#newTripModal").is_visible() and page.locator("#entryManualBtn").is_visible() and
          page.locator('[data-testid="assistant-entry"]').is_visible(),
          "Start new trip closes the confirmation and returns to the Plan with Assistant entry")
    page.locator("#entryManualBtn").click()
    page.wait_for_timeout(320)
    check("tell us who's traveling" in page.locator(".title").inner_text().lower() and page.evaluate("localStorage.getItem('tripwise_active_trip')") is None, "New trip starts clean and clears the previous offline snapshot")
    check(not page.locator("#newTripHeaderBtn").is_visible(), "Header New trip button is hidden again on the fresh trip")
    page.locator("button.header-btn", has_text="My Trips").click()
    page.wait_for_timeout(300)
    check(not page.locator("#newTripBtn").is_visible(), "My Trips New trip button is hidden again on the fresh trip")
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)
    assert_no_overflow(page, "rich demo summary")
    check(len(errors) == 0, "rich demo flow has zero console/page errors", errors[:5])
    page.evaluate("""async () => {
      try { await window.TripLibrary.api('/trips/sample_bca_5d', { method: 'DELETE' }); } catch (_) {}
      try { await window.TripLibrary.api('/trips/sample', { method: 'POST', body: '{}' }); } catch (_) {}
    }""")
    ctx.close()


def run_first_run_flow(browser):
    print("\n=== First-run onboarding / mode recovery ===")
    ctx, page, errors, bad = new_page(browser, seed_saved_mode=None)
    page.goto(BASE + "/?guard=firstrun", wait_until="domcontentloaded")
    page.wait_for_timeout(1300)
    check(page.locator('[data-testid="assistant-entry"]').is_visible() and page.locator("#entryManualBtn").is_visible(),
          "first run opens the Plan with Assistant entry before the wizard with a manual switch")
    page.locator("#entryManualBtn").click()
    page.wait_for_timeout(320)
    cfg = page.evaluate("fetch('/api/config').then(r=>r.json())")
    expected = cfg.get("default_server_mode") if isinstance(cfg, dict) else None
    mode = page.evaluate("S.serverMode")
    check(bool(expected) and mode == expected, "first visit picks an available planning mode instead of an unreachable default", (mode, expected))
    check(page.locator('[data-testid="welcome-note"]').count() == 0 and page.locator('[data-testid="welcome-sample-btn"]').count() == 0 and "tell us who's traveling" in page.locator(".title").inner_text().lower(),
          "first-run screen stays a simple one-step form (no duplicate welcome block or sample CTA)")
    assert_no_overflow(page, "first-run landing")
    page.evaluate("S.serverMode='jiuwenswarm'; S.error='Deep Planning needs a local JiuwenSwarm helper that is not running right now.'; render();")
    page.wait_for_timeout(250)
    check(page.locator('.notice-actions button:has-text("Continue with Instant Preview")').is_visible()
          and page.locator('.notice-actions button:has-text("Open Settings")').is_visible(),
          "unavailable-mode error gives inline recovery actions (not just Try Again)")
    page.locator('.notice-actions button:has-text("Open Settings")').click()
    page.wait_for_timeout(450)
    check(page.locator("#settingsModal").is_visible() and "Planning" in page.locator("#settingsPaneTitle").inner_text(),
          "Open Settings action lands on Settings → Planning & AI")
    page.keyboard.press("Escape")
    page.wait_for_timeout(250)
    page.evaluate("S.serverMode='jiuwenswarm'; S.error='Deep Planning needs a local JiuwenSwarm helper that is not running right now.'; render();")
    page.wait_for_timeout(200)
    page.locator('.notice-actions button:has-text("Continue with Instant Preview")').click()
    page.wait_for_timeout(450)
    check(page.evaluate("S.serverMode==='sample' && S.phase===0 && !S.error"), "Continue with Instant Preview recovers to a working mode")
    check(len(errors) == 0, "first-run flow has zero console/page errors", errors[:5])
    ctx.close()


def run_rtl_l10n_flow(browser):
    print("\n=== Hebrew RTL / l10n / formatting checks ===")
    ctx, page, errors, bad = new_page(browser, lang="he")
    page.goto(BASE + "/?guard=rtl", wait_until="domcontentloaded")
    page.wait_for_timeout(900)
    check(page.evaluate("document.documentElement.dir") == "rtl", "Hebrew switches the document to RTL")
    fmt = page.evaluate("""() => {
      const clean = s => String(s).replace(/[\\u2066-\\u2069]/g, '');
      const money = fmtMoney(-180), date = fmtDate('2027-01-15');
      return {moneyRaw: money, money: clean(money), dateRaw: date, date: clean(date), isolatedMoney: money.includes('\\u2066') && money.includes('\\u2069'), isolatedDate: date.includes('\\u2066') && date.includes('\\u2069')};
    }""")
    check(fmt["money"] == "−$180" and "$-" not in fmt["money"] and fmt["isolatedMoney"], "negative money uses a true minus sign before the currency and bidi isolation", fmt)
    check(fmt["isolatedDate"] and "2027" in fmt["date"], "dates are wrapped in bidi isolates", fmt)
    page.evaluate("startInstantPreview()")
    page.wait_for_function("!S.loading && S.phase===3 && S.destinations.length>0", timeout=20000)
    page.evaluate("selectDestination(0); findFlights()")
    page.wait_for_function("!S.loading && S.phase===4 && S.flights.length>0", timeout=20000)
    page.evaluate("S.selectedFlight=0; findHotels()")
    page.wait_for_function("!S.loading && S.phase===5 && S.hotels.length>0", timeout=20000)
    page.evaluate("S.selectedHotel=0; findCarRentals()")
    page.wait_for_function("!S.loading && S.phase===6 && S.carRentals.length>0", timeout=20000)
    page.evaluate("S.selectedCar=0; findAttractions()")
    page.wait_for_function("!S.loading && S.phase===7 && S.attractions.length>0", timeout=20000)
    page.evaluate("S.selectedAttractions=[0,1]; generateItinerary()")
    page.wait_for_function("!S.loading && S.phase===8 && !!S.itinerary", timeout=25000)
    page.evaluate("setPhase(9)")
    page.wait_for_function("S.phase===9", timeout=5000)
    page.wait_for_timeout(2300)
    health = page.evaluate("""() => { const card=document.querySelector('.health-card'); const r=S._tripReview||null; return {text:card?card.innerText:'', shown:document.querySelector('.health-num')?.innerText, score:r?r.scoreBefore:null}; }""")
    if health["score"] is None:
        check("הערכת טיוטה" in health["text"] and "Budget" not in health["text"] and "Activities" not in health["text"] and "Excellent" not in health["text"] and "Good" not in health["text"],
              "draft Trip health labels, rating and hints are localized in Hebrew", health)
    else:
        check(health["shown"] == str(health["score"]) and "Budget" not in health["text"] and "Excellent" not in health["text"] and "Good" not in health["text"],
              "Trip health labels and rating are localized in Hebrew while score matches Check trip", health)
    page.locator("#tripModeWork").click()
    page.wait_for_selector("#summaryToolsStrip", timeout=5000)
    page.wait_for_timeout(300)
    page.locator(".summary-tool-btn[data-edit-tool=today]").click()
    page.wait_for_timeout(1300)
    today = page.evaluate("""() => {
      const root=document.getElementById('editPanelHost'); const txt=root?root.innerText:'';
      const tabs=[...document.querySelectorAll('.today-tabs .insight-tab')].map(e=>e.innerText.trim());
      const title=root?root.querySelector('.review-title')?.innerText:'';
      const controls=[...document.querySelectorAll('#editPanelHost textarea, #editPanelHost select, #editPanelHost input')].filter(e=>e.id!=='flightDelayMin' && e.type!=='time' && e.type!=='checkbox' && e.id!=='todayTransitNote' || e.id==='todayTransitNote').map(e=>({id:e.id, cls:e.className, border:parseFloat(getComputedStyle(e).borderTopWidth), radius:parseFloat(getComputedStyle(e).borderTopLeftRadius), bg:getComputedStyle(e).backgroundColor}));
      const eng=['Trip Watch','Getting around today','Check live forecast','Simulate rain alert','Demo-only','Refresh Today','Also adds an in-app notification','Alerts:'].filter(s=>txt.includes(s));
      const ta=document.getElementById('todayTransitNote'), sel=document.getElementById('flightStatusSelect');
      return {tabs, title, eng, ta:{cls:ta?.className, bg:ta?getComputedStyle(ta).backgroundColor:null, border:ta?parseFloat(getComputedStyle(ta).borderTopWidth):0, radius:ta?parseFloat(getComputedStyle(ta).borderTopLeftRadius):0}, sel:{cls:sel?.className, bg:sel?getComputedStyle(sel).backgroundColor:null, border:sel?parseFloat(getComputedStyle(sel).borderTopWidth):0, radius:sel?parseFloat(getComputedStyle(sel).borderTopLeftRadius):0}};
    }""")
    check(len(today["tabs"]) == 2 and today["tabs"][0] != "Today & alerts" and today["tabs"][0] != today["title"],
          "Today tab label is not a duplicate of the card title (and is localized)", today)
    check(len(today["eng"]) == 0, "Today / Trip Watch visible UI has no leftover English strings in Hebrew", today["eng"])
    check(today["ta"]["cls"] == "textarea" and today["sel"]["cls"] == "select" and today["ta"]["border"] > 0 and today["ta"]["radius"] > 4 and today["sel"]["border"] > 0 and today["sel"]["radius"] > 4,
          "Today and Calendar controls use the shared styled input/select/textarea classes", today)
    page.evaluate("showSettingsModal()")
    page.wait_for_timeout(500)
    s_res = page.evaluate("""() => {
      const i=document.querySelector('.settings-search input'); const ico=document.querySelector('.settings-search-ico');
      const ir=i.getBoundingClientRect(), cr=ico.getBoundingClientRect(); const cs=getComputedStyle(i);
      S.serverMode='openjiuwen'; renderSettingsModal();
      return {padL:parseFloat(cs.paddingLeft), padR:parseFloat(cs.paddingRight), iconOnStart: cr.left >= ir.left && cr.right <= ir.right, gapFromIcon: Math.min(Math.abs(cr.left-ir.right), Math.abs(ir.right-cr.right)), ph:i.placeholder};
    }""")
    page.wait_for_timeout(350)
    settings = page.evaluate("""() => { const car=document.querySelector('.count-cell[data-count-key=numCarRentals] .count-label'); const hint=document.querySelector('.results-hint'); return {car:car?car.innerText:'', hint:hint?hint.innerText:'', hintEng: hint ? hint.innerText.includes('Options shown') : false}; }""")
    check(s_res["padL"] >= 34 and s_res["padR"] >= 34 and s_res["iconOnStart"] and not s_res["ph"].startswith("Search settings"),
          "Settings search keeps icon clearance in RTL and translates its placeholder", s_res)
    check(settings["car"] != "Cars" and settings["car"] != "" and not settings["hintEng"] and settings["hint"] != "",
          "Settings counts labels and results hint are localized (no English Cars / Options shown)", settings)
    page.evaluate("closeSettingsModal()")
    page.wait_for_timeout(200)
    check(len(errors) == 0, "RTL/l10n flow has zero console/page errors", errors[:4])
    check(len(bad) == 0, "RTL/l10n flow has zero 4xx/5xx responses", bad[:4])
    ctx.close()


def main():
    t0 = time.time()
    before_ids = _server_trip_ids()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            run_first_run_flow(browser)
            run_desktop_flow(browser)
            run_skip_flow(browser)
            run_settings_flow(browser)
            run_mobile_flow(browser)
            run_v2_tools_flow(browser)
            run_rich_demo_flow(browser)
            run_rtl_l10n_flow(browser)
        finally:
            browser.close()
            # Keep the real Trip Library clean: remove only trips created by this run.
            for tid in sorted(_server_trip_ids() - before_ids):
                if tid == "sample_bca_5d":
                    continue
                try:
                    urllib.request.urlopen(urllib.request.Request(BASE + "/api/trips/" + tid, method="DELETE"), timeout=3)
                except Exception:
                    pass
    print(f"\n=== Result: {len(FAILURES)} failure(s) in {time.time()-t0:.1f}s ===")
    for f in FAILURES:
        print(f)
    print(f"Screenshots: {OUT}")
    sys.exit(1 if FAILURES else 0)


if __name__ == "__main__":
    main()
