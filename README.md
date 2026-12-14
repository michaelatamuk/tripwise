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

## TripWise 2.0 — what you can do with a trip

The final **Your Trip** step has two clear tabs:

- **Overview** (default) — a clean, view-only screen: hero, map, daily itinerary, budget breakdown, bookings, good to know, local phrases and sharing/print.
- **Manage trip** — all trip tools in one place: **Change My Trip**, **Check trip**, **Plan Arena**, **Booking Inbox**, **Today & Watch**, **Tradeoffs**, **Insights** and **Offline & Spend**.

**Plan and change**
- **Change My Trip** — ask for a change in plain language (swap hotel, cut budget 15%, make Day 2 kid-friendly, add a day). You see a validated preview diff before anything changes; Apply / Discard / Undo are supported, locked bookings stay protected and suggestions fit the destination.
- **Trip check** — open **Manage trip → Check trip** and click **Check my trip** (then **Check again**). It looks at budget, timing between stops, opening hours, weather risk, walking pace/diet and unconfirmed prices, with evidence for every finding. It only checks — the plan changes only when you click **Apply safe fixes** (and you can undo). Live Quick/Deep trips use their own selections and wording: prices are clearly marked as planner estimates, not live quotes.
- **Plan Arena** — compare Quick Planning and Deep Planning side by side: workflow nodes, critic notes, replay fixtures and a scorecard (unreported values show `—`).
- **Tradeoff Interrupts** — pauses before a major tradeoff, offers 2–3 choices with money/time impact, and picks a safe default on timeout. Plan-changing choices create a normal revision; keep-current choices leave the plan unchanged.

**Keep it real on the ground**
- **Booking Inbox** — paste or upload a confirmation (`.txt`, `.md`, `.eml`, text-based `.pdf`, scanned `.pdf` or a `.png`/`.jpg` photo). Scanned PDFs and photos are read locally with the bundled RapidOCR engine (no external service); card numbers, CVV and passwords are removed before storage; provider contacts are extracted only when present; the booking is reconciled with the plan and applied with Undo.
- **Today & Trip Watch** — day timeline, current/next stop, remaining budget and “Something changed?” day re-plans. Trip Watch checks 15-day eligibility, fetches a clearly labelled live Open-Meteo forecast, polls active watches in the background and records every alert in the in-app log. Email (SMTP) and phone webhook notifications can be configured in Settings; the simulated demo alert stays clearly labelled.
- **Insights** — Claim Ledger with source validation, Scenario Compare with one-click apply, Trip Simulator with Fix Day, revocable read-only share links, and run metrics/evals with CSV export.
- **Offline & Spend** — self-contained Offline Trip Pack HTML (works with no external requests), `.ics` calendar export, PWA install with offline banner and last-trip restore, Spend Tracker with FX normalization, forecast, CSV export and **Apply saving**, plus opt-in Travel Memory (wizard hints, live context merge and confirm-first Trip Debrief).

**Your data**
- **Local-first trip library** — SQLite-backed trips with revision history, undo/restore, export/import and backup; My Trips is newest-first with search. TripWise is intentionally single-user and local-first: no accounts, cloud or subscription are required.
- **Settings** — edit the Quick Planning model key/model/base URL and Trip Watch email/phone-webhook settings (secrets are masked) with **Test connection** and **Send test notification**. Download a full JSON backup, restore from backup or export the current trip. Everything lives in local `data/tripwise.db`; `.env` values remain as fallback.
- **Optional AI help** — with a model API key in Quick/Deep mode, an optional AI proposer can suggest up to 2 alternative fixes in **Trip check** and one extra **Scenario Compare** variant. Every proposal is validated by the Patch Engine (schema, locks, budget) and clearly badged; invalid ones are ignored. Sample/Instant Preview stays deterministic.
- **Full 5-day demo** — open **My Trips → Load 5-day demo** for the rich Barcelona & Costa Brava trip (5 days / 4 nights, 2 travelers, $3,580 all-in vs $3,400 budget) with all 5 check lanes, safe fixes, Booking Inbox reconciliation, Plan Arena merge, scenarios, Today & Watch, offline pack and spend tracker. Applying fixes, scenarios or booking confirmations refreshes the canonical totals automatically.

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
        <img src="docs/assets/screens/review-board-v1.webp?v=2" alt="Trip check showing 5 lanes, findings with evidence and Apply safe fixes">
      </picture>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/screens/booking-inbox-v1.webp?v=2" alt="Booking Inbox parsing a hotel confirmation, redaction badge and mismatches against the plan">
    </td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top"><sub><strong>Trip check</strong> — 5 lanes, findings with evidence, and one-click safe fixes via the Trip Patch Engine.</sub></td>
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
  <img src="docs/assets/screens/manage-trip-v1.webp?v=2" alt="Manage trip tab with Change My Trip, Check trip, Plan Arena, Booking Inbox, Today and Offline tools" width="100%">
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
10. **Your Trip** — two tabs: **Overview** (a clean view of map, itinerary, budget, bookings, packing and sharing) and **Manage trip** for Change My Trip, Check trip, Plan Arena, Booking Inbox, Today & Watch, Tradeoffs, Insights and Offline & Spend.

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

**Prerequisites:** Python 3.11+. The steps below use [uv](https://docs.astral.sh/uv/); `start.bat` / `start.ps1` work with a plain Python install too. No Node.js or build step.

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
| `POST /api/travel/review/stream` · `/api/trips/{id}/review/apply` | Trip check findings, evidence and safe fixes |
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
