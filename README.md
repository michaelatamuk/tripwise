<div align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/hero-mobile-v3.svg">
    <img src="docs/assets/hero-v2.svg" alt="TripWise — AI trip planner" width="100%">
  </picture>
</div>

<h1 align="center">TripWise</h1>

<p align="center">
  <strong>Plan a whole trip with an AI agent — and watch every step.</strong><br>
  TripWise turns a short brief into scored destinations, flights, stays, attractions and a
  day-by-day itinerary, then wraps it all in a shareable trip summary.
</p>

<p align="center">
  <a href="https://openjiuwen.com/en/"><img alt="Powered by openJiuwen" src="https://img.shields.io/badge/Powered_by-openJiuwen-181B23?style=flat-square&labelColor=E76F51"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-181B23?style=flat-square&logo=python&logoColor=F4A261">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-SSE-181B23?style=flat-square&logo=fastapi&logoColor=2A9D8F">
  <img alt="Vanilla JS" src="https://img.shields.io/badge/JS-zero_build-181B23?style=flat-square&logo=javascript&logoColor=E9C46A">
</p>

## Watch the tour

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/tripwise-tour-mobile-v7.webp">
    <img src="docs/assets/tripwise-tour.webp?v=5" alt="TripWise tour — from brief to destinations, flights, hotels, itinerary and trip summary" width="100%">
  </picture>
</p>
<p align="center"><sub>Product tour · <a href="docs/assets/tripwise-tour.mp4?v=5">Download MP4</a></sub></p>

---

## Why TripWise

- **From brief to itinerary.** Travelers, dates, budget and interests become scored destinations, flight and stay options, attractions and a timed day-by-day plan. Skip flights, hotels, car rental or attractions if you'd rather arrange those yourself.
- **You can watch the agent work.** A live Agent Activity panel shows which engine is answering, the status and timing of each step, and the events that engine reports. Tool calls and reasoning stream in when you use JiuwenSwarm.
- **Three ways to plan, one interface.** JiuwenSwarm for **Deep Planning** — slower, more thorough steps that spend more tokens. openJiuwen Native for **Quick Planning** — in-process with just a model API key. Sample Trip for an **Instant Preview** — a pre-built example with no setup, model or key.
- **One page for the whole trip.** Map pins by day, home and destination clocks, weather and climate, currency conversion, local phrases with pronunciation, budget breakdown, packing list, sharing and print/PDF.

---

## TripWise 2.0 — from plan to trip cockpit

The final step of the wizard now has two clear views:

- **Overview** (default) — a clean, view-only trip screen: hero, map, daily itinerary, budget breakdown, bookings, good to know, local phrases and sharing/print. No management clutter.
- **Manage trip** — a separate tab with all live operations in one place: **Change My Trip**, **Trip Review Board**, **Plan Arena**, **Booking Inbox**, **Today & Watch**, **Tradeoffs**, **Insights** and **Offline & Spend**.

- **Change My Trip (Re-plan Copilot).** Ask for a change in plain language (swap hotel, cut budget 15%, make Day 2 kid-friendly, add a day). It streams a validated preview diff before anything changes, respects locked bookings/days/items, supports Apply / Discard / Undo, and adapts suggestions to the destination. When a model API key is configured in Quick/Deep mode an optional **AI proposer** can draft the patch; every proposal is validated by the Patch Engine (schema, locks, budget) with silent deterministic fallback, and Sample mode stays fully deterministic.
- **Trip check (Review Board).** Deterministic checks across budget, schedule/travel time, opening hours, weather and fit/diet, each with evidence and a source label. Open **Manage trip → Check trip** and click **Check my trip** (then **Check again**); a toast confirms completion with the score and number of available fixes. It only checks — the plan changes only when you click **Apply safe fixes**, through the Trip Patch Engine; locked items stay protected.
- **Plan Arena.** Compare Quick Planning and Deep Planning side by side with workflow nodes, critic notes, replay fixtures and a scorecard that shows `—` for values a run did not report.
- **Booking Inbox.** Drop or paste confirmation text, or load a `.txt`, `.eml` (including PDF attachments) or text-based `.pdf` hotel/flight confirmation. Payment card, CVV and password data are redacted before storage; parsed fields are editable, provider contacts (phone/email/website/address) are extracted when present in the confirmation and carried into the Offline Pack, reconciled against the plan into conflicts, and applied as confirmed bookings with Undo.
- **Today & Trip Watch.** A day-by-day live view with current/next stop, remaining budget, confirmation codes and statuses. “Something changed?” chips (rain, flight delay, skip walking, cut today's cost) stream a day re-plan with diff and Undo. Trip Watch checks 15-day forecast eligibility, can fetch a clearly labeled **Live forecast (Open-Meteo)** adapter result with `Check live forecast` and also polls active watches in the background (graceful unavailable fallback, no duplicate alerts), keeps the clearly labeled simulated demo alert, and offers recovery options. Each alert is recorded in an **in-app notification log** and, when configured, delivered by **email (SMTP)** and/or a **phone push webhook**; the Today modal shows channel status and recent notifications.
- **Offline & Spend.** Download a single self-contained **Offline Trip Pack** HTML (inline CSS/JS/state, schematic SVG route map, checklists, notes, offline spend logging, no external requests), export **.ics** calendar events, install as a **PWA** with app-shell caching, an offline banner and automatic restore of the last opened trip from a local snapshot when the network drops (the map degrades to a clear offline notice), log actual spend via quick-add with FX normalization, planned-vs-actual accounting with end-of-trip forecast, remaining daily allowance and category bars, CSV export, one-click **Apply saving** proposals through the Patch Engine, and manage opt-in **Travel Memory** preferences (toggle/delete/add; disabled or deleted preferences are not applied), show a **Prefilled from Travel Memory** hint with chips on the Travelers, Budget and Preferences wizard steps, merge those defaults into the live planning context, and use the confirm-first **Trip Debrief · Save a memory** modal (nothing is saved until you confirm).
- **Tradeoff Interrupts.** Pauses before committing a major tradeoff, asks for a choice among 2–3 options with money/time impacts, and falls back to a safe default on timeout. Destination-aware, with at most 2 gates per run. Plan-changing choices (trim hotel, raise budget, free park/old-town morning) apply a scoped Patch Engine proposal and create a revision; keep-current choices record the decision without changing the plan.
- **Insights.** Ground-truth **Claim Ledger** with coverage and source validation, **Scenario Compare** (Value / Balanced / Experience) with one-click apply, **Trip Simulator** with estimated travel timing and **Fix Day**, read-only **share links** that can be revoked, and a **run metrics / evals** strip with CSV export.
- **Local-first trip library.** SQLite-backed trips with revision history, undo/restore, export/import/backup, plus client fallback; My Trips is newest-first with search by destination or date.
- **Data & privacy.** Settings now exposes local data controls: download a full JSON backup (trips, revisions, memories, settings), restore from a backup file, and export the current trip JSON. Everything stays in local `data/tripwise.db` by default.
- **Connections & notifications in Settings.** The Settings modal now edits the Quick Planning model key/model/base URL and Trip Watch email/phone-webhook settings (secrets are masked), with **Test connection** (real lightweight model request, deep/sample checks) and **Send test notification** buttons. Settings are stored locally in `tripwise.db` and fall back to `.env` values.
- **Honest Review Board for live trips.** Review findings, lane summaries and evidence claims are derived from the current trip's own selections and itinerary: live Quick/Deep trips say "Prices in this plan are estimates from the planner, not live fares or confirmed availability. Check final prices with the airline, hotel or ticket provider before booking." and "Local checks on this trip", never "Instant Preview", "checks are not connected" or bundled Barcelona sample claims/narratives. Sample trips keep their curated Barcelona narrative.
- **AI suggestions in Review Board.** In Quick/Deep mode with a model API key, the Review Board asks the optional AI proposer for up to 2 alternative fixes; only proposals accepted by the Patch Engine (schema, locks, budget) are shown with an Apply AI suggestion button and an AI suggestion · validated by Patch Engine badge. The same optional AI proposer can add one AI-proposed Scenario Compare variant in Quick/Deep mode (validated, clearly badged). Sample mode stays deterministic. Per-trip .txt/.md/.eml/.pdf confirmations are parsed; scanned (text-layer-free) PDFs and PNG/JPG photos are OCRed locally with the bundled RapidOCR engine (no external service or API key), and field labels/dates/totals/contacts are extracted by the same deterministic parser. If the OCR package is missing, Booking Inbox reports a clear ocr_not_installed message and keeps text/PDF/EML ingestion working.
- **Full 5-day demo dataset in the GUI.** Open **My Trips → Load 5-day demo** to load the rich canonical sample_bca_5d trip (Barcelona & Costa Brava, 5 days / 4 nights, 2 travelers, ,580 all-in vs ,400 budget) directly into the real Overview/Manage trip screen: all 5 Review lanes with 6 safe fixes, Booking Inbox reconciliation, Plan Arena merge, 3 scenarios, Today & Watch, offline pack and spend tracker. Review fixes, scenario apply, booking confirmation and undo refresh the canonical totals and hotel/confirmation state automatically.

---

## A look inside

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/screens/summary-mobile-v5.webp">
    <img src="docs/assets/screens/summary-map-v5.webp" alt="TripWise trip summary with a map of numbered day markers" width="100%">
  </picture>
</p>
<p align="center"><sub><strong>Trip summary</strong> — every stop pinned to the map by day, with your budget, trip health and day-by-day itinerary alongside.</sub></p>

<table>
  <tr>
    <td width="50%" align="center" valign="top">
      <picture>
        <source media="(max-width: 640px)" srcset="docs/assets/screens/destinations-mobile-v2.webp">
        <img src="docs/assets/screens/destinations-v4.webp" alt="Scored destination cards with live agent activity">
      </picture>
    </td>
    <td width="50%" align="center" valign="top">
      <picture>
        <source media="(max-width: 640px)" srcset="docs/assets/screens/itinerary-mobile-v2.webp">
        <img src="docs/assets/screens/itinerary-v4.webp" alt="Day-by-day itinerary with timed activities and costs">
      </picture>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top"><sub><strong>Pick a destination</strong> — photo, scores, highlights and estimates.</sub></td>
    <td width="50%" align="center" valign="top"><sub><strong>Review every day</strong> — timed activities, costs, notes and map pins.</sub></td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top">
      <picture>
        <source media="(max-width: 640px)" srcset="docs/assets/screens/summary-booking-mobile-v2.webp">
        <img src="docs/assets/screens/summary-booking-v4.webp" alt="Flight, accommodation and car rental cards">
      </picture>
    </td>
    <td width="50%" align="center" valign="top">
      <picture>
        <source media="(max-width: 640px)" srcset="docs/assets/screens/summary-cards-mobile-v2.webp">
        <img src="docs/assets/screens/summary-cards-v5.webp" alt="Live clocks, climate, exchange rate and local phrases">
      </picture>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top"><sub><strong>Everything you booked</strong> — flight, stay, car and attractions in one place.</sub></td>
    <td width="50%" align="center" valign="top"><sub><strong>Useful on the ground</strong> — clocks, climate, live rates and phrases.</sub></td>
  </tr>
</table>

> Screenshots are real captures from **Instant Preview (Sample Trip)**: Paris → Barcelona, 2 travelers, 1 night · 2 days, $2,000 budget. Photos, weather, exchange rates and map tiles still come from public internet services.

---

## TripWise 2.0 in action

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/screens/rich-summary-mobile-v1.webp?v=2">
    <img src="docs/assets/screens/rich-summary-v1.webp?v=2" alt="TripWise 2.0 Overview of the 5-day Barcelona & Costa Brava demo trip with Overview and Manage trip tabs, map, budget and itinerary" width="100%">
  </picture>
</p>
<p align="center"><sub><strong>5-day demo trip · Overview</strong> — load it from <strong>My Trips → Load 5-day demo</strong>: a clean view-only trip with <strong>Overview / Manage trip</strong> tabs, $3,580 all-in vs $3,400 budget (incl. city tax) and the full daily itinerary.</sub></p>

<table>
  <tr>
    <td width="50%" align="center" valign="top">
      <picture>
        <source media="(max-width: 640px)" srcset="docs/assets/screens/review-board-mobile-v1.webp?v=2">
        <img src="docs/assets/screens/review-board-v1.webp?v=2" alt="Trip Review Board showing 5 lanes, findings with evidence and Apply safe fixes">
      </picture>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/screens/booking-inbox-v1.webp?v=2" alt="Booking Inbox parsing a hotel confirmation, redaction badge and mismatches against the plan">
    </td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top"><sub><strong>Trip Review Board</strong> — 5 lanes, findings with evidence, and one-click safe fixes via the Trip Patch Engine.</sub></td>
    <td width="50%" align="center" valign="top"><sub><strong>Booking Inbox</strong> — pasted confirmations are redacted, parsed and reconciled against the plan.</sub></td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/screens/insights-v1.webp?v=2" alt="Insights modal with Claim Ledger, Scenario Compare, Trip Simulator, read-only share and evals">
    </td>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/screens/today-watch-v1.webp?v=2" alt="Today & Trip Watch modal with day timeline, now/next, remaining budget and simulated weather alert">
    </td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top"><sub><strong>Insights</strong> — Claim Ledger, Scenario Compare &amp; budget optimizer, Trip Simulator/Fix Day, read-only share and run metrics.</sub></td>
    <td width="50%" align="center" valign="top"><sub><strong>Today &amp; Trip Watch</strong> — day-of view, disruption re-planning and clearly labeled simulated alerts with recovery options.</sub></td>
  </tr>
</table>

<p align="center">
  <img src="docs/assets/screens/manage-trip-v1.webp?v=2" alt="Manage trip tab with Change My Trip, Review Board, Plan Arena, Booking Inbox, Today and Offline tools" width="100%">
</p>
<p align="center"><sub><strong>Manage trip</strong> — every live operation lives on its own tab, while the Overview stays a clean trip screen.</sub></p>

> These captures use the rich 5-day **Barcelona & Costa Brava** demo dataset (2 travelers, dates anchored to the next Saturday at least 5 days away).

---

## How it works

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/journey-mobile.svg">
    <img src="docs/assets/journey.svg" alt="TripWise planning flow: you fill in Travelers, Budget and Preferences; the agent plans Destinations, Flights, Hotels, Car Rental, Attractions and Itinerary; then your Trip Overview" width="100%">
  </picture>
</p>

TripWise is a ten-screen wizard. You answer three quick questions; the agent plans up to six steps from that brief; the last screen brings everything together.

1. **Travelers** — who's going and where from.
2. **Budget** — dates, currency and total budget.
3. **Preferences** — interests, travel style and top priority.
4. **Destinations** — scored matches with highlights and price estimates.
5. **Flights** — round-trip options; skippable.
6. **Hotels** — stays with ratings, amenities and neighbourhoods; skippable.
7. **Car Rental** — pickup, transmission and features; skippable.
8. **Attractions** — pick what to include; skippable.
9. **Itinerary** — a timed day-by-day plan.
10. **Your Trip** — two tabs: **Overview** (a clean view of map, itinerary, budget, bookings, packing and sharing) and **Manage trip** for Re-plan, Review, Arena, Booking Inbox, Today & Watch, Tradeoffs, Insights and Offline & Spend.

Later steps remember earlier choices because every step receives your trip context. Results appear as selectable cards: pick an option, regenerate a step, skip flights/hotels/car/attractions, or go back and change your mind. **Quick Planning** answers with model estimates; **Deep Planning** takes longer and uses more tokens for a more thorough pass.

### Small details that matter

**Plan**
- Photos, ratings, prices and tips on every option
- Outbound and return flight details with pros and cons
- Skip flights, hotels, car rental or attractions
- Timeline view for the day-by-day plan

**Explore**
- Interactive map with numbered day pins and a hotel pin
- Home and destination clocks, weather and climate
- Live exchange rate and local budget conversion
- Budget bar, donut chart, trip health score and useful phrases

**Take it with you**
- Saved trips in your browser and the local trip library
- Shareable link that restores the trip, plus revocable read-only companion links
- Offline Trip Pack HTML, `.ics` calendar export and PWA app-shell offline caching
- Spend Tracker with actual spend, FX normalization and CSV export
- Copy, WhatsApp, email and print/PDF
- Packing list with check-offs and read-aloud

---

## Run it in a minute

**Prerequisites:** Python 3.11+ and [uv](https://docs.astral.sh/uv/). No Node.js or build step.

```bash
git clone https://github.com/michaelatamuk/tripwise.git
cd tripwise
cp .env.example .env
uv sync
uv run main.py
```

Open **http://localhost:3025**.

**One-click start (local-first product)**
- Windows: double-click **start.bat** (or run powershell -ExecutionPolicy Bypass -File .\start.ps1). It creates the local environment on first run and opens TripWise on http://localhost:3025.
- Docker: docker build -t tripwise . then docker run -p 3025:3025 -v tripwise-data:/app/data tripwise (data stays in the local volume).
- TripWise is intentionally **local-first single-user**: no accounts, cloud or subscription are required. A multi-user cloud service (login, sharing across people, billing) would be a separate product and is not enabled by default.
- Scanned PDFs and photo confirmations are OCRed locally with the bundled `rapidocr-onnxruntime` engine (models included in the package, no network call; first OCR call takes a few seconds while the model loads). If the package is not installed, Booking Inbox clearly reports `OCR engine is not installed` and keeps text/PDF/EML ingestion working. The first 3 pages of a scanned PDF are read.


> **Before your first step:** TripWise starts in **JiuwenSwarm** mode. Open **Settings** and pick **Deep Planning** (**JiuwenSwarm**, needs a running gateway), **Quick Planning** (**openJiuwen Native**, model API key), or **Instant Preview** (**Sample Trip**, zero setup).

- **Want Deep Planning?** JiuwenSwarm needs a running JiuwenSwarm gateway, which is not bundled in this repo. Keep `JIUWENSWARM_WS_URL=ws://localhost:19000/ws` or point it at your gateway.
- **Want Quick Planning?** Pick **openJiuwen Native** and put a key in `.env` (or export it):

```env
OPENJIUWEN_API_KEY=your-key-here        # or ANTHROPIC_API_KEY / DEEPSEEK_API_KEY
# OPENJIUWEN_MODEL=deepseek-chat
# OPENJIUWEN_BASE_URL=https://api.deepseek.com/anthropic
```

  `.env.example` ships with a placeholder `ANTHROPIC_API_KEY=sk-ant-your-key-here` — remove or replace it before using openJiuwen Native, which falls back to that variable. If you point `OPENJIUWEN_BASE_URL` at another provider, set `OPENJIUWEN_MODEL` to a model it serves.
- **No API key or gateway?** In Settings choose **Sample Trip** (**Instant Preview**) — a pre-built Paris → Barcelona example loads instantly with no AI model. Your inputs are ignored; the trip overview's map, images, weather and rates still use the internet.

---

## Pick how to plan

- **JiuwenSwarm — Deep Planning.** Connects to a local JiuwenSwarm gateway over WebSocket. Thinks longer, uses more tokens, slower but more thorough. **Typical speed:** minutes per step. **You need:** a running JiuwenSwarm gateway (not bundled).
- **openJiuwen Native — Quick Planning.** Runs the `openjiuwen` SDK inside the TripWise server, one model turn per planning step. Fast; prices and availability are model estimates. **Typical speed:** seconds per step. **You need:** a model API key (DeepSeek by default).
- **Sample Trip — Instant Preview.** Loads a pre-built Paris → Barcelona example instantly with fixed sample values. One click from the welcome screen. No model, no key, no gateway. **Typical speed:** instant. **You need:** nothing.

<details>
<summary><strong>Which should I choose?</strong></summary>

- **Want the deepest plan and don't mind the wait?** Pick **JiuwenSwarm** — **Deep Planning** spends more time and tokens thinking each step through.
- **Want real plans fast?** Pick **openJiuwen Native** — **Quick Planning** runs in-process with a DeepSeek (or Anthropic-compatible) model key.
- **Just want to see the app?** In Settings choose **Sample Trip** — **Instant Preview**, no key, no model, no gateway. It loads a pre-built example; your inputs are ignored. The trip summary's map, images, weather and rates still fetch from the internet.

For JiuwenSwarm you can also choose a chat mode in Settings: **Agent**, **Performance**, **Cluster** (multi-agent team) or **Code**.

</details>

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/screens/settings-mobile-v2.webp">
    <img src="docs/assets/screens/settings-v8.webp" alt="TripWise settings — three planning modes and result counts" width="100%">
  </picture>
</p>
<p align="center"><sub><strong>Settings</strong> — Deep Planning (JiuwenSwarm), Quick Planning (openJiuwen Native) or Instant Preview (Sample Trip), plus options per step.</sub></p>

---

## Under the hood

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/architecture-mobile-v2.svg">
    <img src="docs/assets/architecture-v5.svg" alt="TripWise architecture — browser SPA, FastAPI backend and three planning modes" width="100%">
  </picture>
</p>

**Stack:** FastAPI + server-sent events on `:3025`; a zero-build vanilla JS single-page app with Leaflet/OpenStreetMap; trip state lives in the browser (`localStorage` plus a shareable URL hash) and syncs to a local SQLite trip library (`data/tripwise.db`). Deterministic sample/preview paths work without an API key, gateway or network; live weather, exchange rates, geocoding and some images come from public internet services when online. The Offline Pack is a single file with no external requests.

<details>
<summary><strong>Project layout</strong></summary>

```text
main.py · config.py · routers/travel.py      FastAPI app, SSE planning endpoints, configuration
routers/trips.py                             Trip library, patch, review, arena, bookings, today, watch,
                                             offline pack, expenses, memories, scenarios, simulator, share, evals
services/    openjiuwen_service.py           openJiuwen Native (in-process SDK)
             jiuwenswarm_service.py          JiuwenSwarm (WebSocket agent)
             sample_service.py               pre-built sample trip (no model)
             sample_v2.py                    rich 5-day Barcelona & Costa Brava sample + fixtures
             store.py                        SQLite trips/revisions/runs/memories/settings/backups
             patch_engine.py                 locked, validated trip patches + preview/apply/undo
             checker.py                      budget, schedule/travel, hours, weather, fit checks
             review_service.py · arena_service.py · booking_service.py
             today_service.py · watch_service.py
             replan_service.py · decisions.py
             offline_pack_service.py · spend_service.py · memory_service.py
             scenario_service.py · simulator_service.py · share_service.py · eval_service.py
utils/       prompts.py · json_parser.py · context_builder.py
static/      index.html · css/ · js/ · pics/ · icons/ · manifest.webmanifest · sw.js
tests/       pytest suite (planning modes, parser, foundation, replan, review, arena, bookings,
             today/watch, offline/spend/memory, decisions, supporting features)
scripts/     ux_guardrail.py — Playwright desktop + mobile UX guardrail
docs/assets/ README visuals and screenshots
```

</details>

| Endpoint | Purpose |
|---|---|
| `POST /api/travel/stream` | Run one planning step; streams SSE events and a final JSON result |
| `POST /api/travel` | Same, non-streaming fallback |
| `GET /health` · `GET /api/config` | Health and UI defaults |
| `GET/POST /api/trips` · `/api/trips/{id}` | Trip library, revisions/restore/undo, export/import, backup |
| `POST /api/trips/{id}/patch` | Validated Trip Patch Engine apply/preview with locks and undo |
| `POST /api/travel/replan/stream` | Re-plan Copilot SSE preview (destination-aware) |
| `POST /api/travel/review/stream` · `/api/trips/{id}/review/apply` | Review Board findings, evidence and safe fixes |
| `POST /api/travel/arena/stream` · `/api/trips/{id}/arena/merge` | Plan Arena Quick/Deep workflow, replays and merge |
| `POST /api/trips/{id}/documents` · `/reconcile` | Booking Inbox upload, redaction, parsing and reconciliation |
| `GET /api/trips/{id}/today` · `POST /api/travel/day-replan/stream` | Today view and disruption day re-plan |
| `GET/POST /api/trips/{id}/watch` · `POST .../watch/check` · `.../watch/simulate` | Trip Watch toggle, forecast status, live Open-Meteo forecast check, simulated demo alert |
| `POST /api/trips/{id}/offline-pack` · `GET .../calendar.ics` | Self-contained offline HTML and calendar export |
| `GET/POST/PATCH/DELETE /api/trips/{id}/expenses` · `.../expenses.csv` | Spend Tracker CRUD, quick-add, summary and CSV |
| `GET/POST/PATCH/DELETE /api/memories` | Opt-in Travel Memory |
| `POST /api/travel/decision-demo/stream` · `POST /api/travel/decisions` | Tradeoff Interrupts pause/resolve protocol |
| `POST /api/travel/scenarios` · `/api/trips/{id}/scenarios/choose` | Scenario Compare and apply |
| `POST /api/travel/simulate-day` · `/api/trips/{id}/simulate-day/fix` | Trip Simulator and Fix Day |
| `POST /api/trips/{id}/claims/recheck` · `GET /api/evals` · `GET /api/evals.csv` | Claim Ledger and run metrics |
| `POST /api/trips/{id}/share` · `DELETE .../share/{token}` · `GET /s/{token}` | Read-only companion share links |
| `GET /sw.js` · `/static/manifest.webmanifest` | PWA service worker and manifest |

| Environment variable | Default | Purpose |
|---|---|---|
| `OPENJIUWEN_MODEL` | `deepseek-chat` | Model used by openJiuwen Native |
| `OPENJIUWEN_BASE_URL` | `https://api.deepseek.com/anthropic` | Model endpoint (Anthropic-compatible or OpenAI-style) |
| `OPENJIUWEN_API_KEY` | — | Key for openJiuwen Native (falls back to `ANTHROPIC_API_KEY` / `DEEPSEEK_API_KEY`) |
| `JIUWENSWARM_WS_URL` | `ws://localhost:19000/ws` | JiuwenSwarm gateway WebSocket |
| `DEFAULT_JIUWENSWARM_MODE` | `agent` | `agent`, `agent.fast`, `team` or `code.normal` (older `*.plan` values are mapped automatically) |
| `HOST` / `PORT` | `0.0.0.0` / `3025` | Where the app listens |
| `WS_TIMEOUT` | `1800` | Max seconds per agent step |
| `VERBOSE_LOGS` | `false` | Log full prompts and raw gateway events |
| `TRIPWISE_WATCH_POLL_INITIAL_DELAY` / `TRIPWISE_WATCH_POLL_INTERVAL_SEC` | `90` / `900` | Trip Watch live-forecast background poller timing (seconds) |
| `TRIPWISE_SMTP_HOST` / `TRIPWISE_SMTP_PORT` / `TRIPWISE_SMTP_USER` / `TRIPWISE_SMTP_PASSWORD` / `TRIPWISE_SMTP_FROM` / `TRIPWISE_NOTIFY_EMAIL_TO` | — / `587` / — | Optional SMTP delivery for Trip Watch email notifications |
| `TRIPWISE_NOTIFY_WEBHOOK_URL` / `TRIPWISE_NOTIFY_WEBHOOK_TOKEN` | — | Optional phone-push webhook (JSON `{title,message,text,meta}`) for Trip Watch notifications |

Run the tests with `uv run pytest` (90 tests covering planning modes, Foundation Patch Engine, Re-plan, Review, Arena, Booking Inbox, Today/Watch, Offline/Spend/Memory, Tradeoff Interrupts and supporting features).

Run the UX guardrail (server on `:3025`, Playwright Chromium installed): `python scripts/ux_guardrail.py` — desktop + 390px mobile flows, new trip-tool modals, downloads and overflow/a11y checks.

---

<div align="center">
  <sub>Powered by <a href="https://openjiuwen.com/en/">openJiuwen</a> — <a href="https://openjiuwen.com/en/">Website</a> · <a href="https://github.com/openJiuwen-ai">GitHub</a> · <a href="https://gitcode.com/openJiuwen">GitCode</a></sub><br>
  <sub>Maps © OpenStreetMap contributors · Built with FastAPI and Leaflet.</sub>
</div>
