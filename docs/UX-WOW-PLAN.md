# TripWise — 2026 UX "WOW" Plan

> Source: UX/design critique of the live app (desktop 1440×920 + mobile 390×844), benchmarked against 2026 consumer AI/travel apps.
> Baseline score: **5/10 overall** (desktop ~6.5, mobile ~2.5). Target: **9+/10** — a credible, polished consumer-grade travel planner demo.
> This document is the implementation checklist. Tick items as they land; every item includes *what to do* and *how to verify*.

## Ground rules (keep these, do not regress)

- [x] **G1 — Keep the warm dark editorial identity** (Playfair Display + DM Sans, coral `#E76F51`, teal `#2A9D8F`, gold `#E9C46A`, cream `#F6F2EA`). Elevate it to Settings-modal-level polish; do not switch to generic blue/purple SaaS styling.
- [x] **G2 — No Done button in Settings.** Changes apply instantly; close via ×, backdrop, Esc. (The critique suggested adding it back; this is intentionally rejected per product owner.)
- [x] **G3 — Keep the aligned mode vocabulary** everywhere: **Deep Planning** (JiuwenSwarm), **Quick Planning** (openJiuwen Native), **Instant Preview** (Sample Trip), in that order.
- [x] **G4 — Keep Sample Trip honesty**: it is a pre-built example, inputs are not supposed to silently alter a fixed plan, no AI model/key/gateway is used.
- [x] **G5 — Zero-build constraint**: vanilla JS/CSS/HTML only, no bundler/framework. Reuse existing tokens/components where possible.
- [x] **G6 — Verify visually**: use Playwright (`C:\Workspace\openjiuwen\jiuwenswarm\.venv\Scripts\python.exe`) at 1440×920 and 390×844 with mobile emulation for every major change; keep a screenshot archive for review.
- [x] **G7 — Cache-busting**: bump `?v=` asset version on JS/CSS changes; version/rename changed README media so GitHub camo picks up new files.

---

## Phase 0 — Trust & correctness (logic, math, navigation)

### 0.1 Date semantics (nights vs days)
- [x] **0.1.1 Define one date model.** In `static/js/helpers.js` add `tripNights(from,to)` (whole nights, min 1) and `tripDays(from,to)` (`nights + 1`). Decide: dates are **check-in → check-out**. Replace ambiguous `days()` usage in `api_call.js`, `context_bar.js`, `phase_renderer_itinerary.js`, `phase_renderer_summary.js`. The wizard context bar should show "(2 nights · 3 days)" or similar unambiguous copy.
- [x] **0.1.2 Relabel the Budget step.** In `static/js/phase_renderer_budget.js` rename labels to **Check-in** / **Check-out**, keep validation `checkOut > checkIn`, and update helper text so users understand checkout day is departure day.
- [x] **0.1.3 Fix hotel / car / summary durations.** In `phase_renderer_summary.js` replace hard-coded "(price/night × 1 nights)" with computed nights and a pluralization helper (`1 night`, `2 nights`). Car rental days derive from nights (pickup/drop-off logic consistent with itinerary). Verify the sample plan: 2027-01-13 → 2027-01-15 = 2 nights / 3 days, consistent with a Day 1 arrival + Day 3 departure or corrected sample data.
- [x] **0.1.4 Acceptance:** no "1 nights" anywhere; countdown, context bar, hotel nights, car days, itinerary day count and date ranges all agree for the same trip.

### 0.2 Unified budget model (single source of truth)
- [x] **0.2.1 Create `computeBudget()`.** In a new/existing helper (`helpers.js` or `budget_donut_chart.js`) return `{ flights, accommodation, carRental, activities, food, localTransport, misc, total, budget, remaining, perCategory }`. All consumers — context bar progress, summary cost cards, donut chart, trip health score — read from this single function.
- [x] **0.2.2 Reconcile itinerary vs budget.** Decide product behavior: either (a) include food/local transport as its own budget segment (estimated from traveler count/days) or (b) show itinerary line items as "on-site estimate — not included in trip total" and show a combined "Estimated all-in total". Ensure the donut total and itinerary line items cannot contradict each other; add a test for the sample data.
- [x] **0.2.3 Fix "record range" weather copy.** In `weather_fetch.js` change "Record range: X° to Y°" to **"Last year's typical range: X° to Y°"** (the data is previous-year same-period range, not an all-time record).
- [x] **0.2.4 Render the Trip Health Score.** `renderTripHealthScore()` in `trip_health_score.js` is dead code. Either render it in the Summary budget area (using `computeBudget()` values so it agrees with donut/remaining) or remove the file; prefer rendering it with a clear label ("Budget health" / "Trip health") and tooltip breakdown.
- [x] **0.2.5 Acceptance:** sample trip donut total = sum of its segments = remaining calculation from budget; itinerary/estimates clearly explained; health score visible and consistent; weather copy accurate.

### 0.3 Money/date formatting & copy sweep
- [x] **0.3.1 Add `fmtMoney(amount, opts)`** in `helpers.js`: uses ISO currency code (USD/EUR/GBP/…), currency symbol map (or `Intl.NumberFormat`), thousands separators (`$1,146` or `USD 1,146`), consistent per-night/per-person suffixes. Replace raw `${S.budget.currency}` concatenations across `phase_renderer_*.js`, `context_bar.js`, `budget_donut_chart.js`, `departure_countdown.js` (raw "2000 USD ($)", "26 USD ($)" etc.). Keep the pretty label "USD ($)" only inside the `<select>` option text; store/use code `USD` in state or parse it with `_budgetCCY()`.
- [x] **0.3.2 Add `fmtDate(iso, opts)`** in `helpers.js`: human dates (`13 Jan 2027`) for context bar, countdown, hero, summary; keep ISO only inside `<input type="date">` values. Fix arrow/range formatting.
- [x] **0.3.3 Pluralization helper** `plural(n, singular, plural?)`; use for nights/days/travelers/stops/attractions.
- [x] **0.3.4 Copy sweep** (exact strings):
  - "Useful Phrases in Spain" → **"Useful phrases in Spanish"** (and other languages via language name, not country) in `local_phrases.js`.
  - "Accommodation" step labels vs "Hotels" — pick **Hotels** consistently (wizard, context bar, summary cards/health).
  - "Car Rental" vs "Car" consistent labels.
  - Currency selector value consistency: no duplicated "USD ($)" in prices.
- [x] **0.3.5 Acceptance:** UI prices all formatted with separators/symbols, dates human-readable, no "USD ($)" repetition, no mismatched country/language labels.

### 0.4 Skip / advance flow fixes
- [x] **0.4.1 Each step owns its own skip action.** Remove cross-step skip buttons:
  - Destinations: remove "No Flights →".
  - Flights: remove "No Hotel →"; add **"Skip flights — I'll book my own"** secondary button on Flights.
  - Hotels: remove "No Car →"; add **"Skip hotels"** on Hotels.
  - Car Rental: add **"Skip car rental"** on Car Rental.
  - Attractions: keep **"Skip attractions"** on Attractions.
  - All skip actions advance to the next step with explicit skipped flag set (`flightsSkipped`, `hotelsSkipped`, `carSkipped`, `attractionsSkipped`) and clear selections for that category.
- [x] **0.4.2 Primary CTA gating:** primary advance disabled until an option is selected; skip is the explicit alternative. Keep back buttons.
- [x] **0.4.3 Explicit skip state in Summary:** compute skipped cards from `*Skipped` flags, never `flights.length === 0`. Render a clean "Not included — arranging independently" card with an "Add flights/hotels/car/attractions" button that jumps to that step. Never render airline `N/A` / price `0 USD`.
- [x] **0.4.4 Fix `skipFlights()`/`skipHotels()`/`skipCarRental()`/`skipAttractions()`** in `task_launchers.js`: ensure they don't leave half-selected indices; reset downstream stale data appropriately or mark it stale.
- [x] **0.4.5 Acceptance:** test path Destinations → Select → Flights → "Skip flights" → Hotels; Summary shows clean "Flights not included" card; skipping hotels/car/attractions works; no N/A/0 cards.

### 0.5 Edit-friendly navigation (never trap the user)
- [x] **0.5.1 Track max reached step** `S.maxPhase` (initial 0; update in `navigation.js`/`setPhase` when advancing). Render stepper steps `i <= S.maxPhase` as clickable; Summary remains reachable after clicking back to any earlier step.
- [x] **0.5.2 Edit mode banner:** when user navigates back from Summary (or a completed step), show a slim top-of-content banner "Editing trip · ← Back to Summary" (button returns to phase 9 without re-running).
- [x] **0.5.3 Avoid needless re-runs:** mark downstream data stale only when inputs change (`S.dirty` flags), or offer "Keep current results" while editing; step CTAs should not force re-running every downstream agent for an untouched plan. Keep first-run flow unchanged.
- [x] **0.5.4 Acceptance:** Summary → Destinations → Summary works in 2 clicks; completed stepper steps all remain clickable; changing hotel does not require re-running attractions/itinerary unless chosen.

### 0.6 Settings mode switch side effects
- [x] **0.6.1 `setServerMode()` re-renders current screen.** In `settings_modal.js` after updating state/badge/settings call `if (!S.loading) render()` so the Preferences CTA/note and sample banner immediately match the new mode; no stale "Show sample trip" button after switching to an AI engine.
- [x] **0.6.2 Canonical sample state on switching** to Instant Preview (see Phase 3.2) — decide and implement there; ensure switching doesn't leave unrelated engine state confusing UI.

### 0.7 Other correctness bugs
- [x] **0.7.1 Expandable card clipping:** `_expandCard()` in `phase_renderer_summary.js` hardcodes `max-height:600px`; long attraction lists clip at 7–10 items. Use `max-height:2000px` when open or CSS grid transition, and verify 10 items.
- [x] **0.7.2 Share link size:** `share_trip_url.js` base64-encodes entire `S` (~18.6k chars for sample due to images). Build a compact snapshot (only user inputs/selections/itinerary, exclude image caches/status/logs), optionally compress (`CompressionStream`/lz-string) and shorten; verify link < ~2–4k chars and still restores trip. Keep backward compatibility for old hashes if cheap.
- [x] **0.7.3 Hotel photos accuracy:** `fetchHotelImages()` falls back `hotel → neighborhood → city`; this can show a city/neighborhood photo as the hotel. Prefer exact hotel match via MediaWiki search; if fallback used, show a small "Neighborhood photo" badge or use a labeled placeholder. Add photo attribution (Wikimedia) in a subtle footer/help.
- [x] **0.7.4 Destination hero fallback:** `renderDestHeroBanner()` should render a gradient/initial fallback banner (same visual language as destination card fallback) instead of collapsing layout when image missing.
- [x] **0.7.5 External data resilience:** add timeout + error/retry states for weather, exchange rate, hero images:
  - weather card fallback: "Weather unavailable · Retry" with 5–8s timeout; never stuck "Loading weather…".
  - FX card: show source + "updated" time or fallback cached/default rate with label.
  - Map tiles failure: subtle message if tiles error (optional).
- [x] **0.7.6 Legacy modals Escape/confirm:** Saved Trips modal closes on Escape; delete saved trip asks confirmation or offers Undo; Packing modal closes on Escape (covered in modal helper 3.4).
- [x] **0.7.7 Settings dead CSS cleanup:** remove `.settings-foot` / `.settings-status` / `.settings-done` CSS if unused (G2: no Done footer), fix invalid/truncated `prefers-reduced-motion` rule at bottom of `app-shell.css`.
- [x] **0.7.8 Sample log duplication:** sample events appear twice ("Loading the pre-built sample trip…", "Preparing example destinations…", plus "Response complete"). In `services/sample_service.py` / `agent_status.js` avoid emitting both `chat.delta` and `agent.status` with identical text, and ensure one clean status trail.

---

## Phase 1 — Mobile 390×844 (make it genuinely usable)

### 1.1 Header & global layout
- [x] **1.1.1 Fix 611px horizontal overflow.** In `static/css/responsive.css` at `max-width:640px`: allow `.header { flex-wrap: wrap; row-gap: 10px; }`; hide or shrink `.brand-credits` to a single small "Powered by openJiuwen" line; move `.header-right` to its own full-width row with 44px-tall My Trips/Settings buttons; set `min-width:0` on brand content.
- [x] **1.1.2 Guardrail:** remove reliance on `overflow-x:hidden` masking; ensure `document.documentElement.scrollWidth === innerWidth` at 390px on all 10 phases, Settings, Saved Trips, Packing List.

### 1.2 Defaults & inputs
- [x] **1.2.1 Default traveler profile:** change `static/js/state.js` defaults to **2 adults, 0 children, specialNeeds: "", origin: "Paris"** (no child age shown unless children > 0). Update sample plan narrative if it assumes adult+child (sample service can keep its own plan or align defaults; avoid contradiction between profile and sample copy).
- [x] **1.2.2 Fix input focus loss:** `bindInputs()` calls `render()` on every `input` event for children count, stealing focus; re-render only on `change` or targeted DOM update; verify typing child ages works smoothly on desktop/mobile.
- [x] **1.2.3 Date inputs / validation** already validate end > start; ensure mobile date picker works and error hint readable.

### 1.3 Stepper & context bar on mobile
- [x] **1.3.1 Auto-center active step:** after `renderStepper()` call `document.querySelector('.stepper .step.active')?.scrollIntoView({inline:'center', block:'nearest'})` (or use `scrollIntoView` only horizontally; avoid jumping page). Add edge fade affordance / `scroll-snap-type: x proximity` on `.stepper`.
- [x] **1.3.2 Compact mobile stepper option:** if space is tight, show `Step 4 of 10 · Destinations` pill plus scrollable steps; at minimum active step always visible.
- [x] **1.3.3 Context bar:** cap to two lines on mobile with a "Trip details ▾" expander/sheet showing full trip summary (otherwise it consumes 200px+ on Attractions/Itinerary). Ensure it never overflows horizontally.

### 1.4 Summary on mobile
- [x] **1.4.1 Fix 3-column info row:** create `.summary-info-grid` wrapper in `phase_renderer_summary.js`; desktop `repeat(3,1fr)`, mobile `1fr` (or horizontal snap cards). Weather text must not break letter-by-letter; FX card visible without horizontal scroll.
- [x] **1.4.2 Reduce scroll height:** collapse booking card details by default on mobile; render useful phrases as horizontal snap chips or an accordion; compact hero/countdown; target summary scroll height ≤ ~4,000px or add jump navigation.
- [x] **1.4.3 Sticky bottom action bar (mobile):** Save · Share · More (Packing/Print/Copy) fixed bottom with safe-area padding; avoid actions buried at y≈6798px.
- [x] **1.4.4 Itinerary rows on mobile:** put cost inline beside time/activity instead of wrapping under description (saves ~50px per item); verify readable layout.

### 1.5 Agent Activity & Settings on mobile
- [x] **1.5.1 Agent Activity mobile:** replace 300px block under CTA with a compact status pill/bar during planning and a bottom-sheet/drawer on tap (reuse calm-states design from Phase 4). Fix loader copy "Watch the Agent Activity panel on the right" → "Watch planning progress" (no "on the right" on mobile).
- [x] **1.5.2 Settings counts strip:** at ≤600px `grid-template-columns: repeat(3, minmax(0,1fr))` wrapping (3+2) or allow 2 columns; no clipped "Attractions"; no Horizontal overflow; confirm modal fits 390×844 and scrolls internally only if needed.
- [x] **1.5.3 Touch targets ≥44px** for header buttons, stepper pills, event controls, modal close, selectable checks.

---

## Phase 2 — Summary as a "Trip Command Center"

### 2.1 Desktop layout & hierarchy
- [x] **2.1.1 Constrain & structure layout:** `.container.summary-full { max-width: 1240px; margin-inline: auto; }` (currently 1376px). Desktop two-column dashboard:
  - Main column: compact hero + trip meta chips, countdown chip, **map**, **daily itinerary** (primary content).
  - Right rail: trip actions, budget card (donut + remaining + health score), booking cards, phrases/collapsible essentials.
- [x] **2.1.2 Compact hero & actions first:** shrink hero from ~220px to ~170–190px or overlay meta; move dates/travelers/budget into chips; fold countdown into a compact chip beside dates (no 133px full-width card); place **Save / Share / Print** as sticky/always-visible actions near top (sticky bar or hero overlay); keep full share menu reachable.
- [x] **2.1.3 Booking cards:** default-collapse long details (`.expand-body`) on desktop too or reduce card height; visible summary = brand/name, route/neighborhood, price, rating, one-line description. Keep clean "Not included — arranging independently" states for skipped categories (Phase 0.4).
- [x] **2.1.4 Budget donut & health score cards:** wrap donut in a proper `.card` with title ("Budget breakdown"), total, remaining, legend; place `renderTripHealthScore()` card (using `computeBudget()`) side-by-side or directly below in right rail; no bare `.donut-wrap` floating at bottom.
- [x] **2.1.5 Phrases placement:** move "Useful phrases" below Budget/booking rail; collapsed or compact on desktop, horizontal chips/accordion on mobile.
- [x] **2.1.6 Section navigation:** add sticky section nav/pills (`Overview · Itinerary · Map · Budget · Share`) or sticky bottom bar so long summary is navigable; smooth scroll anchors with offset under header.
- [x] **2.1.7 Typography on Summary:** raise all sub-12px text nodes to ≥12px (notes/labels 13–14px); verify count of <12px nodes = 0 (or only non-essential legal captions).
- [x] **2.1.8 Acceptance:** Summary answers in first viewport: where/when/travelers, total vs budget, health, primary Save/Share action; desktop scroll height significantly reduced (target < ~2,800px); no contradictory numbers.

---

## Phase 3 — Instant Preview (one-tap, zero contradiction)

### 3.1 One-click preview from landing
- [x] **3.1.1 Landing CTA:** on Travelers (phase 0) add secondary action **"Preview a finished trip →"** (beside primary Continue). Clicking it:
  1. sets `S.serverMode = 'sample'` (persists setting),
  2. applies canonical sample profile/budget/prefs/dates (e.g., 2 adults, 0 children, Paris, $2,000, fixed sample dates) OR uses clearly labeled fixed sample values,
  3. sets phase to Destinations and runs `findDestinations()`/loads instant preview results immediately (or jumps straight to sample Destination results).
  Verify no leftover user inputs can distort the plan; all Sample Trip notice/banner state renders correctly.
- [x] **3.1.2 Keep "Plan my own trip" path unchanged** (three setup screens for AI engines). If user is in sample mode and navigates back to Travelers/Budget/Preferences, screens are clearly marked or read-only with "Preview uses fixed sample values" note, and inputs don't alter the fixed sample results.
- [x] **3.1.3 Fast path from Settings:** selecting Instant Preview in Settings while on Preferences should also work cleanly; optionally offer "Show sample trip" CTA preserved on Preferences.

### 3.2 Canonical sample state
- [x] **3.2.1 Reset/apply canonical values on entering sample mode** (`setServerMode('sample')` or preview launcher): fixed profile/budget/prefs matching the sample plan (Barcelona/Lisbon, 2 days, $2,000, adult/child or revised default narrative). This fixes "inputs are ignored but actually alter dates/currency/traveler display".
- [x] **3.2.2 Ensure sample summary/itinerary copy stays truthful** with canonical state (e.g., if defaults change to 2 adults/0 children, update sample itinerary text accordingly or keep sample profile consistent with its narrative).
- [x] **3.2.3 One naming system:** mode = **Instant Preview**, badge/settings card title = Sample Trip or align to one primary name; check consistency across Settings card desc, notice above Agent Activity, loader ("Preparing your sample trip…"), summary credit, README.

### 3.3 Conversion touchpoint
- [x] **3.3.1 Add a subtle "Plan a trip like this →" CTA** at the end of sample Summary / notice (opens Settings or returns to Travelers for an AI engine), making sample a funnel, not a dead end.

---

## Phase 4 — Agent Activity: calm planning theater

### 4.1 Three states
- [x] **4.1.1 Idle (form steps):** collapse the 380px panel to a slim status chip/row above content or in the right column: e.g., `● Instant Preview · no model` / `● Deep Planning · ready` + **"Show agent log"** toggle. No large empty box, no 6-item legend. Default collapsed on every non-loading screen (desktop & mobile); remember user toggle in session state.
- [x] **4.1.2 Running:** show full activity panel with user-facing milestone feed:
  - Map raw events to human lines: `Finding destinations…`, `Comparing 2 flight options…`, `Checking 3 stays…`, `Building your day-by-day plan…`, `Done`.
  - Keep raw event taxonomy/legend behind a `<details>` **"Technical log"** toggle; hide legend when log empty.
  - Deduplicate identical status/delta lines from sample service (Phase 0.7.8).
- [x] **4.1.3 Summary:** add a **"How this trip was planned"** button/drawer/accordion in Summary containing the activity log + backend/mode metadata (so the planning story is available at review time).

### 4.2 Panel layout fixes
- [x] **4.2.1 Header overflow at 1440px:** title block + controls currently 353px inside 336px client → wrap/compact; reduce title/subtitle widths, allow flex-wrap, move clear/expand controls into compact icon buttons with `aria-label`, ensure trash control fully visible.
- [x] **4.2.2 Mobile:** Agent Activity becomes a top status pill while running; tap opens bottom sheet with events/log; no 300px console block after the CTA; loader hint "Watch planning progress" without "on the right".
- [x] **4.2.3 Accessibility:** event buttons ≥32–44px targets, `aria-label`s, `role="status" aria-live="polite"` for status/loader/events count.

---

## Phase 5 — Visual system: unify to 2026 polish

### 5.1 Design tokens & surfaces
- [x] **5.1.1 Add tokens in `static/css/theme.css`:** `--bg:#0B0C10` (or keep pure black only as deepest base), `--surface-1:#14161D`, `--surface-2:#1B1E27`, `--surface-3:#232734`, `--border:rgba(255,255,255,.08)`, `--border-strong:rgba(255,255,255,.14)`, radii (`--r-lg:18px`, `--r-md:12px`, `--r-sm:9px`), elevation shadows/inset highlight. Add `color-scheme: dark` on `:root`.
- [x] **5.1.2 Migrate cards/modals/inputs** from uniform `2px solid #2A2D37` to 1px hairline borders + subtle top highlight/gradient matching Settings modal; unify `.card`, `.modal-box` (Saved Trips/Packing), `.notice`, inputs, buttons. Ensure visual consistency between Settings modal (benchmark) and main app.
- [x] **5.1.3 Unify legacy modals:** Saved Trips, Packing List, and any prompt modal adopt `.settings-modal`-style header/close/body/footer shell; dark native controls (`accent-color: var(--accent)`; custom dark checkbox styling for packing list; no white native checkboxes).
- [x] **5.1.4 Unify header:** collapse two black sponsor blocks into a compact single bar; move "Website | GitHub | GitCode" partner links into an About/Built-with-openJiuwen footer/popover (keep "Powered by openJiuwen" visible but secondary); change `.brand-title .accent` from cyan `#2cc7ff` to palette (coral/cream) so header belongs to the same brand system. Keep header buttons prominent, reachable, 44px on mobile.

### 5.2 Icons, color semantics, selection
- [x] **5.2.1 Inline SVG icon set:** create compact stroke SVG icons matching Settings’ style (`_ICON_*` approach); replace functional emoji in steps/cards/buttons/modals (👤💰🎯🌍✈️🏨🚗🎭📅🗺️💾📂⚙️🤖 etc.) with these icons; keep emoji only in warm microcopy/celebratory moments if desired.
- [x] **5.2.2 Semantic score colors:** `scoreCircle` / ring values: teal for ≥80, gold for 60–79, coral for <60; stop painting all rings coral. Apply to destinations, match scores etc. Ensure text contrast.
- [x] **5.2.3 Consistent selectable cards:** every selectable card (destinations, flights, hotels, cars, attractions) shows a clear `✓ Selected` badge/check + selected border/glow; flights currently only border. Add `hover`/`active` transitions on `.btn`, `.pill`, `.card.selectable` (lift/border brighten), not just destination image zoom.
- [x] **5.2.4 Motion polish:** subtle fade/slide-up on screen transitions, number count-up/ring animation on Summary, smooth collapse for details, map pin pop; all gated behind `prefers-reduced-motion` (fix truncated rule in `app-shell.css`). Keep animations fast (≤200–350ms) and never block input.

---

## Phase 6 — Signature moves: linked map + itinerary workspace

- [x] **6.1 Dark-friendly map treatment:** style OSM tiles for dark UI (CSS filter `invert`/`hue-rotate`/brightness with tested contrast, or a keyless dark tile provider if safe) — keep attribution clearly readable; test pins and popups remain legible.
- [x] **6.2 Day filter chips:** above map add day chips (`All · Day 1 · Day 2 …`, colored per day) that filter/highlight pins and dim others; clicking again resets. Sync with summary daily itinerary day headers.
- [x] **6.3 Pin overlap fixes:** offset/cluster overlapping pins (e.g., spiderfy/cluster near center or small deterministic angular offsets), ensure all day numbers visible at sample zoom; re-fit bounds after filtering.
- [x] **6.4 Two-way linkage:** clicking an itinerary row flies/zooms to its pin and opens popup + highlights row; clicking a pin scrolls to corresponding itinerary row and highlights it. Works on desktop and mobile; keyboard-accessible rows/buttons.
- [x] **6.5 Map legend / affordance:** compact legend (day colors + hotel pin), "Open in map" behavior clear; handle tile load failure with fallback message.

---

## Phase 7 — Accessibility & inclusive polish

- [x] **7.1 Contrast fixes:** filled coral `#E76F51` with white text is 3.09:1 (fails AA). Darken filled controls to `#C4502F`/similar (white text ≥4.5:1) OR use dark text `#1A0F0C` on coral (6.08:1). Apply to `.btn.primary`, `.pill.selected`, `.step.active`, `.badge`, active settings accents. Raise metadata text to ≥12px and notes to 13px on Summary and globally (audit `<12px` nodes).
- [x] **7.2 Focus visibility:** global `:focus-visible { outline: 2px solid #F5B19E; outline-offset: 2px; }` for buttons, links, cards, inputs, pills, stepper steps, modal controls; remove default invisible outline reliance.
- [x] **7.3 Keyboard operability:** convert clickable `div` cards, stepper done steps, expandable headers (`▲ Hide details`) to `<button>`/role+tabindex+Enter/Space handlers with visible focus; ensure form labels associated (`label` wrapping or `for`/`id`), range/select accessible names.
- [x] **7.4 Modal helper:** create reusable `openModal/closeModal` helper (~25 lines): store trigger element, move focus to close/first interactive on open, trap Tab within modal, close on Esc, restore focus to trigger. Apply to Settings, Saved Trips, Packing List; add `role="dialog" aria-modal="true" aria-labelledby` and `aria-label` on icon-only close/delete buttons. Ensure Escape works for every modal.
- [x] **7.5 Status/live regions:** loader and task status use `role="status" aria-live="polite"`; active stepper step gets `aria-current="step"`; event icon buttons get `aria-label`; toast/status buttons keep accessible names.
- [x] **7.6 Touch targets:** ≥44px on mobile for header buttons, stepper, event controls, modal close, card actions; event buttons desktop ≥28–32px.
- [x] **7.7 Reduced motion:** complete the truncated `@media (prefers-reduced-motion:reduce)` rule so all animations/transitions are disabled; verify CSS parses without warnings.

---

## Phase 8 — Verification, docs & media refresh

### 8.1 Automated checks / tests
- [x] **8.1.1 Unit tests (pytest):** add tests for date/nights/days helpers (JS not covered by pytest; test Python-side if logic shared—at minimum ensure existing 10 tests pass), budget formatting functions via Playwright assertions, `resolve_server_mode`, JSON parser. If adding JS logic tests, run via Node scripts or Playwright page.evaluate assertions.
- [x] **8.1.2 Playwright UX guardrail script:** navigate all 10 phases in Sample Trip mode at 1440×920 and mobile 390×844 (with `is_mobile=True`, `device_scale_factor=3` or 1); assert:
  - `document.documentElement.scrollWidth === innerWidth` on every screen + modals.
  - no horizontal clipped header buttons; Settings "Attractions" count visible.
  - Summary height reduced target; summary contains no text < 12px (report list).
  - skip flows produce clean Summary cards (no N/A / 0).
  - Summary → earlier step → Summary navigation works.
  - zero console/page errors.
- [x] **8.1.3 Accessibility smoke:** tab through header/stepper/settings/modal; Esc closes all modals and restores focus; focus ring visible; contrast spot-check badges/buttons.

### 8.2 Content/docs/media
- [x] **8.2.1 Update README copy** only if user-facing behavior/copy changes (dates model, Instant Preview one-tap, Settings wording, labels). Keep aligned mode vocabulary and order.
- [x] **8.2.2 Refresh README screenshots & tour video** after visual changes complete (desktop 1440×920 native + sample screens, mobile screenshot optional). Use new versioned filenames to bust GitHub camo cache (e.g., `-v3.*` / `tripwise-tour-v3.*`), then delete old files and update README refs. Update `settings-v*`, `destinations-v*`, etc. as needed; verify links via `check_readme.py`.
- [x] **8.2.3 Cache-busting:** bump static asset query version (`?v=11+`) on CSS/JS changes; ensure no-cache middleware works; never leave stale cached UI in verification.
- [x] **8.2.4 Commit/push milestones** only after user confirms or per session instruction; keep working tree clean.

---

## Suggested execution order (one commit or a few logical commits)

1. **Phase 0** (correctness/trust) — foundation everything else depends on.
2. **Phase 1 + 2** (mobile emergency fixes + Summary command center) — biggest visible WOW leap.
3. **Phase 3 + 4** (one-tap Instant Preview + calm Agent Activity).
4. **Phase 5 + 7** (design tokens/icons/semantic color/motion + accessibility).
5. **Phase 6** (linked map + itinerary workspace).
6. **Phase 8** (tests, README/media refresh, final verification).

## Definition of Done (final acceptance)
- [x] Desktop 1440×920: all screens feel like one cohesive 2026 product (Settings-modal quality); Summary is action-first, compact, truthful; planning modes clear and consistent.
- [x] Mobile 390×844: zero horizontal overflow, reachable header/settings, readable Summary, usable stepper/context/agent activity, 44px touch targets.
- [x] Budget/date/nights/currency numbers agree everywhere; no raw "USD ($)", no "1 nights", no contradicting totals.
- [x] Skipping any step produces a clean Summary; editing from Summary is safe and cheap; Instant Preview is one click and self-consistent.
- [x] Accessibility gates pass (contrast, focus, keyboard, modal focus/Escape/restore, reduced motion).
- [x] Tests and Playwright guardrail pass, README screenshots/video refreshed and cache-busted, pushed cleanly.

---

## Implementation results (verified)

- **Unit tests:** `uv run pytest` → 16 passed (modes, parser, sample data consistency, mode-aware prompts).
- **External data:** weather/clock/hotel geocoding now goes through a same-origin `/api/geocode` proxy backed by Open-Meteo geocoding (Nominatim was rate-limiting/causing browser CORS errors); weather loads its historical range and no longer logs console errors.
- **Playwright guardrail:** `scripts/ux_guardrail.py` covers the desktop flow, skip flow, Settings/mode switching, mobile 390×844 flow, modals, share link and accessibility basics — **118 checks passed, 0 failures**, with zero console/page errors and zero 4xx/5xx responses.
- **Mobile layout:** 0 horizontal overflow on all 10 screens and every modal; header actions on their own 44px row; Settings counts wrap 3+2; Agent Activity is a bottom sheet with an explicit close button.
- **Summary:** desktop is an action-first two-column dashboard (~3,091px tall) with Save/Share in the hero, light OSM map + linked itinerary, budget card (booked + on-site estimate), Trip health card, collapsible bookings and a "How this trip was planned" drawer. Mobile summary drops from 7,141px to ~5,537px and adds a sticky jump nav + fixed Save/Share/More bar; visible text under 12px = 0 on desktop and mobile.
- **Budget & dates:** single `computeBudget()` model. Sample run: flights $196 + hotels $280 + car $90 + attractions $72 + on-site estimate $272 = **$910 all-in** of $2,000 (46%), with 1 night · 2 days consistent across context bar, hero, hotel nights, car days and itinerary.
- **Share link:** 18,576 → **3,295 chars** (compact keys + deflate-raw, lossless round-trip).
- **Contrast:** primary button 3.09:1 → **6.05:1** (dark ink on coral); global `:focus-visible` ring, keyboard-operable cards/steps, modal focus trap + Escape + focus restore.
- **Agent Activity expand/collapse:** restored real, purposeful expand/collapse. Each event keeps its full payload (tool arguments, tool results, agent arguments/results, final model answer) alongside a concise human summary. Expandable events show a chevron and a one-line payload preview when collapsed; expanding reveals the complete raw payload (no truncation). Global ▼ Expand all / ▶ Collapse all (and the `E` shortcut) toggle every expandable event; each expandable card uses a single rotating chevron (no duplicate text label) with `aria-expanded` and a tooltip, and simple lifecycle rows without payloads are not fake-collapsible. Newest events auto-expand while planning, older ones auto-collapse; manual toggles are respected. The Technical log toggle still exposes raw event payloads and type tags inline.
- **Quick Planning fix:** prompts are now mode-aware (`allow_web_search=False` for in-process openJiuwen Native), so the model returns JSON estimates instead of replying "I don't have a web search tool". Verified live: destinations task returned 2 valid JSON destinations in ~2.2s with clean SSE events.
- **Agent Activity chip (2026 refresh):** sans-serif label, bot icon with live status dot (gold pulsing while working, teal when completed, red on error), human copy ("Completed · N updates", "No activity yet", live milestone while running) and the planning mode as passive subtitle metadata ("Quick Planning · Completed · 4 updates") with only the chevron on the right — no nested pill-button look, serif utility chrome or "events logged" developer phrasing.
- **Map treatment:** kept standard light OpenStreetMap tiles (no provider change, no API key) — the light basemap reads better against the dark summary shell than the earlier CSS-inverted dark tiles. Day-filter chips, overlapping-pin offsets, popup styling, tile-error fallback and two-way itinerary linkage remain.
- **Sample hero:** removed the "Instant Preview · prebuilt sample trip" eyebrow from the sample summary hero so the destination/trip content leads; provenance stays in the side sample note, summary footer, Settings and README caption.
- **Good to know polish:** Live clocks, Typical weather and Exchange rate cards share one equal height (227px) with a compact weather card (no duplicate city pill, inline precipitation, tighter note); Useful phrases is expanded by default so trip content leads, while remaining collapsible.
- **Instant Preview focus (product direction):** removed the read-only banner and all mode-upsell buttons inside Instant Preview (sidebar note button and summary footer CTA). Sample honesty remains in the informational side note, summary footer credit and Settings; users can still switch modes from Settings if they choose.
- **Hotel photos:** `fetchHotelImages()` now follows Wikipedia redirects (`Hotel Arts Barcelona → Hotel Arts`) and falls back to Spanish/Catalan Wikipedia page images (`Casa Fuster`), so both sample hotels show real photos; recording waits for hotel images before advancing.
- **Media & cache-busting:** README screenshots refreshed to the restored wide + 2×2 framed layout (`*-v4`, `settings-v7`, macOS window framing) with the content-focused wide map shot (`summary-map-v5`), old screenshots removed, 64-second tour re-recorded (animated WebP + MP4, `?v=4`), static assets bumped to `?v=11` and media URLs use fresh cache-busting query versions.
