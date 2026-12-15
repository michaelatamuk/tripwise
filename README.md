<div align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/hero-mobile-v3.svg">
    <img src="docs/assets/hero-v2.svg" alt="TripWise — AI trip planner" width="100%">
  </picture>
</div>

<h1 align="center">TripWise</h1>

<p align="center">
  <strong>Plan a whole trip with an AI assistant — and watch every step.</strong><br>
  TripWise turns a few answers into suggested destinations, flights, stays, attractions and a
  day-by-day plan, then brings it all together on one shareable trip page.
</p>

<p align="center">
  <a href="https://openjiuwen.com/en/"><img alt="Powered by openJiuwen" src="https://img.shields.io/badge/Powered_by-openJiuwen-181B23?style=flat-square&labelColor=E76F51"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-181B23?style=flat-square&logo=python&logoColor=F4A261">
  <img alt="Local Python server" src="https://img.shields.io/badge/Python_server-local-181B23?style=flat-square&logo=fastapi&logoColor=2A9D8F">
  <img alt="No build step" src="https://img.shields.io/badge/No_build_step-181B23?style=flat-square&logo=javascript&logoColor=E9C46A">
</p>

<p align="center">
  <sub>Read in: <a href="README-RU.md">Русский</a> · <a href="README-HE.md">עברית</a> · <a href="README-ZH.md">简体中文</a></sub>
</p>

## Watch the tour

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/tripwise-tour-mobile-v7.webp">
    <img src="docs/assets/tripwise-tour.webp?v=5" alt="TripWise tour - from brief to destinations, flights, hotels, itinerary and Your Trip" width="100%">
  </picture>
</p>
<p align="center"><sub>Product tour · <a href="docs/assets/tripwise-tour.mp4?v=5">Download MP4</a></sub></p>

---

## Why TripWise

TripWise plans a trip with you, in plain words.

- **You answer a few questions** — who is going, dates, budget and what you like.
- **It suggests a full trip** — where to go, flights, hotels, what to see, and a day-by-day plan on a map.
- **You can change and check the plan** — ask for changes in plain words, check the trip for problems, and keep bookings and spending in one place.
- **It stays on your computer** — no account or cloud needed.

**Your Trip** is a clean view of your trip. Once a trip exists, a compact trip bar appears above it with a **View trip / Work on trip** switch. **View trip** is the clean reading screen; **Work on trip** opens the separate working screen with all change/check/booking/day tools grouped by what you want to do. You do not need to learn any tools before you start.

<details>
<summary><strong>All trip tools — after you know the basics</strong></summary>

| Plan and change | Trip tools | Your data |
|---|---|---|
| **Change My Trip** — say what you want different in your own words; preview the change before applying, undo anytime | **Booking Inbox** — paste or upload a booking confirmation (text, PDF or photo); reads scans, hides card numbers, compares it with your plan | **Local library** — saves trips on your computer with change history, undo, export/import and backup |
| **Trip check** — checks the plan for problems (over budget, tight timing, bad weather, too much walking, unconfirmed prices); offers one-click safe fixes | **Today & Watch** — shows today's plan, re-plans the day if something changes, and sends weather alerts | **Settings** — choose how to plan, add an AI model key, set email/phone alerts, backup or export your trip |
| **Plan Arena** — compares the fast plan and the slower, more detailed plan side by side | **Offline & Spend** — keeps an offline copy of the trip and a calendar file, installs as an app, tracks spending and remembers your travel preferences | **Optional AI suggestions** — the AI can suggest fixes and one extra plan idea; each suggestion is checked before it can be applied |
| **Safe changes** — every plan edit shows a preview first, and locked items offer alternatives inside Change trip | **Insights** — shows where prices came from, compares alternative plans, tests changes to one day, shares a read-only link | **5-day demo** — a ready-made example trip to try all the tools: `My Trips → Load 5-day demo` |

- **Three ways to plan:** Deep — slower and more detailed; Quick — fast with an AI key; Instant Preview — a ready-made example with no key.
- **Watch the plan being made:** each step shows its progress and timing.
- **One page for the trip:** map, local time, weather, exchange rates, phrases, budget, packing list, sharing and print/PDF.
- Prices in Quick and Deep are **estimates from the planner**, not live booking quotes.
- Scans and photos are read **on your computer** — no online text-recognition service.
- TripWise runs **on your computer for one person**: no account or cloud needed.

</details>

---

## A look inside

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/screens/summary-mobile-v5.webp?v=6">
    <img src="docs/assets/screens/summary-map-v5.webp?v=6" alt="TripWise trip overview with a map of numbered day markers" width="100%">
  </picture>
</p>
<p align="center"><sub><strong>Trip overview</strong> — every stop pinned to the map by day, with your budget, a trip score and the day-by-day plan alongside.</sub></p>

<table>
  <tr>
    <td width="50%" align="center" valign="top">
      <picture>
        <source media="(max-width: 640px)" srcset="docs/assets/screens/destinations-mobile-v2.webp">
        <img src="docs/assets/screens/destinations-v4.webp?v=2" alt="Suggested destination cards while the plan is being made">
      </picture>
    </td>
    <td width="50%" align="center" valign="top">
      <picture>
        <source media="(max-width: 640px)" srcset="docs/assets/screens/itinerary-mobile-v2.webp">
        <img src="docs/assets/screens/itinerary-v4.webp?v=2" alt="Day-by-day itinerary with timed activities and costs">
      </picture>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top"><sub><strong>Pick a destination</strong> — photo, match score, highlights and estimated prices.</sub></td>
    <td width="50%" align="center" valign="top"><sub><strong>Review every day</strong> — timed activities, costs, notes and map pins.</sub></td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top">
      <picture>
        <source media="(max-width: 640px)" srcset="docs/assets/screens/summary-booking-mobile-v2.webp?v=6">
        <img src="docs/assets/screens/summary-booking-v4.webp?v=6" alt="Flight, accommodation and car rental cards">
      </picture>
    </td>
    <td width="50%" align="center" valign="top">
      <picture>
        <source media="(max-width: 640px)" srcset="docs/assets/screens/summary-cards-mobile-v2.webp?v=6">
        <img src="docs/assets/screens/summary-cards-v5.webp?v=6" alt="Local time, weather, exchange rate and useful phrases">
      </picture>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top"><sub><strong>Everything you booked</strong> — flight, stay, car and attractions in one place.</sub></td>
    <td width="50%" align="center" valign="top"><sub><strong>Useful during the trip</strong> — local time, weather, exchange rates and phrases.</sub></td>
  </tr>
</table>

> Screenshots are real captures from **Instant Preview (Sample Trip)**: Paris → Barcelona, 2 travelers, 1 night · 2 days, $2,000 budget. Photos, weather, exchange rates and map tiles still come from online services.

---

## How it works

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/journey-mobile.svg">
    <img src="docs/assets/journey.svg" alt="TripWise planning flow: you fill in Travelers, Budget and Preferences; the agent plans Destinations, Flights, Hotels, Car Rental, Attractions and Itinerary; then Your Trip" width="100%">
  </picture>
</p>

TripWise walks you through **three stages**. Once a trip exists, the trip bar switches between **View trip** and **Work on trip**. Short sub-steps inside each stage keep every screen compact on phones and desktops.

1. **Trip details** — three quick sub-steps with progress dots:
   - **Who & from where** — travelers, departure city, special needs.
   - **Dates & budget** — when first (dates, flexibility), then how much (total and currency).
   - **Preferences** — interests, travel style and main priority.
2. **Choose options** — six compact section tabs with only the active section shown: **Destinations**, **Flights**, **Hotels**, **Car Rental**, **Attractions** and **Itinerary**. Pick an option, skip a section or go back; completed tabs get a check mark.
3. **Your Trip** — a clean viewing screen (map, plan, budget, bookings, packing and sharing). The trip bar above it switches to **Work on trip**, a separate working screen with four groups (Change the plan; Check & book; On the day; Understand your trip) covering Change My Trip, Check trip, Plan Arena, Booking Inbox, Today & Watch, Tradeoffs, Insights and Offline & Spend.

Each step remembers your earlier answers. Results appear as cards: pick one, generate again, skip a section or go back and change your mind. **Quick Planning** gives fast estimates from the AI model; **Deep Planning** takes longer and gives a more detailed plan.

### Small details that matter

- **Plan:** photos, ratings, prices, pros and cons, skip steps, timeline view.
- **Explore:** map pins by day, local time, weather, exchange rates, budget charts, phrases.
- **Take it with you:** saved trips, share links, an offline copy of the trip, calendar file, install as an app, spending tracker, packing list, print/PDF.

---

## Run it in a minute

**You need:** Python 3.11+. The commands below use [uv](https://docs.astral.sh/uv/); `start.bat` / `start.ps1` also work with a normal Python install. No Node.js and no build step.

```bash
git clone https://github.com/michaelatamuk/tripwise.git
cd tripwise
cp .env.example .env
uv sync
uv run main.py
```

Open **http://localhost:3025**.

**One-click start (runs on your computer)**
- Windows: double-click **start.bat** (or run `powershell -ExecutionPolicy Bypass -File .\start.ps1`). On first run it sets everything up and opens TripWise at http://localhost:3025.
- Docker: `docker compose up -d --build` (data stays in the `tripwise-data` volume). Publishing a public URL and CI image builds are covered in [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) (for a no-card demo see [`docs/RENDER-FREE.md`](docs/RENDER-FREE.md)) — GitHub Pages alone cannot run the Python server.
- Public deployment check: set `TRIPWISE_ACCESS_PASSWORD` to require a simple login (HTTP Basic auth); without it TripWise stays open in local mode.
- TripWise is made for **one person on their own computer**: no account, cloud or subscription is needed. A multi-user cloud version would be a separate product and is not switched on by default.
- Scanned PDFs and photo confirmations are read **on your computer** with the included text-recognition engine — nothing is sent online. The first scan may take a few seconds; up to 3 pages of a scanned PDF are read. If it is not installed, Booking Inbox says so and text, PDF and email confirmations still work.


> **Before your first step:** TripWise opens in **Deep Planning** mode by default. Open **Settings** and pick **Deep Planning** (JiuwenSwarm; needs its own server running), **Quick Planning** (openJiuwen Native; needs a model key), or **Instant Preview** (Sample Trip; nothing to set up).

- **Want Deep Planning?** It needs a JiuwenSwarm server, which is not included. Keep `JIUWENSWARM_WS_URL=ws://localhost:19000/ws` or point it at your server.
- **Want Quick Planning?** Pick **openJiuwen Native** and put a model key in `.env` (or set it in the environment):

```env
OPENJIUWEN_API_KEY=your-key-here        # or ANTHROPIC_API_KEY / DEEPSEEK_API_KEY
# OPENJIUWEN_MODEL=deepseek-chat
# OPENJIUWEN_BASE_URL=https://api.deepseek.com/anthropic
```

  `.env.example` includes a placeholder `ANTHROPIC_API_KEY=sk-ant-your-key-here` — remove or replace it before using openJiuwen Native, which uses that variable if the other key is missing. If you set `OPENJIUWEN_BASE_URL` to another service, set `OPENJIUWEN_MODEL` to a model it offers.
- **No key or server?** In Settings choose **Sample Trip** (**Instant Preview**) — a ready-made Paris → Barcelona example loads instantly, with no AI model. It ignores your inputs; the map, photos, weather and exchange rates still come from the internet.

---

## Pick how to plan

- **JiuwenSwarm — Deep Planning.** Uses a separate JiuwenSwarm server. Takes longer and gives a more detailed plan. **Typical speed:** minutes per step. **You need:** a running JiuwenSwarm server (not included).
- **openJiuwen Native — Quick Planning.** Runs inside TripWise with an AI model key. Fast; prices and availability are estimates from the AI model. **Typical speed:** seconds per step. **You need:** an AI model key (DeepSeek by default).
- **Sample Trip — Instant Preview.** Loads a ready-made Paris → Barcelona example instantly with fixed sample values. One click from the welcome screen. **Typical speed:** instant. **You need:** nothing.

<details>
<summary><strong>Which should I choose?</strong></summary>

- **Want the most detailed plan and don't mind waiting?** Pick **Deep Planning** (JiuwenSwarm) — it takes more time to think each step through.
- **Want a real plan fast?** Pick **Quick Planning** (openJiuwen Native) — it needs only a model key.
- **Just want to look around?** In Settings choose **Sample Trip** (**Instant Preview**) — no key, no model, no server. It shows a ready-made example; the map, photos, weather and exchange rates still come from the internet.

For JiuwenSwarm you can also choose a chat mode in Settings: **Agent**, **Performance**, **Cluster** (a team of agents) or **Code**.

</details>

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/screens/settings-mobile-v2.webp">
    <img src="docs/assets/screens/settings-v8.webp" alt="TripWise settings — three planning modes and result counts" width="100%">
  </picture>
</p>
<p align="center"><sub><strong>Settings</strong> — pick how the plan is made: Deep Planning, Quick Planning or Instant Preview, plus options for each step.</sub></p>

---

## How it is built

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/architecture-mobile-v2.svg">
    <img src="docs/assets/architecture-v5.svg" alt="TripWise architecture — browser app, local Python server and three planning modes" width="100%">
  </picture>
</p>

TripWise is a web page plus a small local Python server on port `3025`. Your trips are stored in your browser and in a local file, `data/tripwise.db`. The sample preview works without a key, server or internet; weather, exchange rates, maps and some photos come from public online services when you are online. The Offline Pack is one file that works without internet.

<details>
<summary><strong>Developer reference: project files</strong></summary>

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

<details>
<summary><strong>Developer reference: API endpoints and settings</strong></summary>

| Endpoint | Purpose |
|---|---|
| `POST /api/travel/stream` · `/api/travel` | Run one planning step (streaming SSE or JSON) |
| `GET /health` · `GET /api/config` | Health and UI defaults |
| `GET/POST /api/trips` · `/api/trips/{id}` | Trip library, revisions, undo, export/import, backup |
| `POST /api/trips/{id}/patch` | Validated patch preview/apply with locks and undo |
| `POST /api/travel/replan/stream` | Change My Trip preview (destination-aware) |
| `POST /api/travel/review/stream` · `/api/trips/{id}/review/apply` | Trip check findings and safe fixes |
| `POST /api/travel/arena/stream` · `/api/trips/{id}/arena/merge` | Plan Arena runs and merge |
| `POST /api/trips/{id}/documents` · `/reconcile` | Booking Inbox upload, redaction, parsing, reconciliation |
| `GET /api/trips/{id}/today` · `POST /api/travel/day-replan/stream` | Today view and day re-plan |
| `GET/POST /api/trips/{id}/watch` · `.../watch/check` · `.../watch/simulate` | Trip Watch, live forecast, simulated alert |
| `POST /api/trips/{id}/offline-pack` · `GET .../calendar.ics` | Offline HTML pack and calendar export |
| `GET/POST/PATCH/DELETE /api/trips/{id}/expenses` · `.../expenses.csv` | Spend Tracker and CSV |
| `GET/POST/PATCH/DELETE /api/memories` | Opt-in Travel Memory |
| `POST /api/travel/decision-demo/stream` · `POST /api/travel/decisions` | Tradeoff Interrupts |
| `POST /api/travel/scenarios` · `/api/trips/{id}/scenarios/choose` | Scenario Compare and apply |
| `POST /api/travel/simulate-day` · `/api/trips/{id}/simulate-day/fix` | Trip Simulator and Fix Day |
| `POST /api/trips/{id}/claims/recheck` · `GET /api/evals` · `/api/evals.csv` | Claim Ledger and run metrics |
| `POST /api/trips/{id}/share` · `DELETE .../share/{token}` · `GET /s/{token}` | Read-only share links |
| `GET /sw.js` · `/static/manifest.webmanifest` | PWA service worker and manifest |

| Environment variable | Default | Purpose |
|---|---|---|
| `OPENJIUWEN_MODEL` | `deepseek-chat` | Model used by openJiuwen Native |
| `OPENJIUWEN_BASE_URL` | `https://api.deepseek.com/anthropic` | Model endpoint (Anthropic-compatible or OpenAI-style) |
| `OPENJIUWEN_API_KEY` | — | Key for openJiuwen Native (falls back to `ANTHROPIC_API_KEY` / `DEEPSEEK_API_KEY`) |
| `JIUWENSWARM_WS_URL` | `ws://localhost:19000/ws` | JiuwenSwarm gateway WebSocket |
| `DEFAULT_JIUWENSWARM_MODE` | `agent` | `agent`, `agent.fast`, `team` or `code.normal` |
| `HOST` / `PORT` | `0.0.0.0` / `3025` | Where the app listens |
| `WS_TIMEOUT` | `1800` | Max seconds per agent step |
| `VERBOSE_LOGS` | `false` | Log full prompts and raw gateway events |
| `TRIPWISE_WATCH_POLL_INITIAL_DELAY` / `TRIPWISE_WATCH_POLL_INTERVAL_SEC` | `90` / `900` | Trip Watch background poller timing (seconds) |
| `TRIPWISE_SMTP_*` / `TRIPWISE_NOTIFY_EMAIL_TO` | — / `587` | Optional SMTP email for Trip Watch notifications |
| `TRIPWISE_NOTIFY_WEBHOOK_URL` / `TRIPWISE_NOTIFY_WEBHOOK_TOKEN` | — | Optional phone-push webhook for Trip Watch notifications |

</details>

Run the tests with `uv run pytest` (187 tests covering planning modes, Foundation Patch Engine, Re-plan, Review, Arena, Booking Inbox, Today/Watch, Offline/Spend/Memory, Tradeoff Interrupts, deployment guards and supporting features).

Run the UX guardrail (server on `:3025`, Playwright Chromium installed): `python scripts/ux_guardrail.py` — desktop + 390px mobile flows, new trip-tool modals, downloads and overflow/a11y checks.

## License

MIT — see [`LICENSE`](LICENSE).

---

<div align="center">
  <sub>Powered by <a href="https://openjiuwen.com/en/">openJiuwen</a> — <a href="https://openjiuwen.com/en/">Website</a> · <a href="https://github.com/openJiuwen-ai">GitHub</a> · <a href="https://gitcode.com/openJiuwen">GitCode</a></sub><br>
  <sub>Maps © OpenStreetMap contributors · Built with FastAPI and Leaflet.</sub>
</div>
