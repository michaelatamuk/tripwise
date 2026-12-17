<div align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/hero-mobile-v3.svg">
    <img src="docs/assets/hero-v2.svg" alt="TripWise — AI trip planner: a journey from flight to road to walking path, with day pins 1, 2 and 3" width="100%">
  </picture>
</div>

<h1 align="center">TripWise</h1>

<p align="center">
  <strong>Plan a whole trip with an AI assistant — see every step, and take it with you.</strong><br>
  TripWise turns a few answers into destinations, flights, stays, attractions and a
  day-by-day plan. Then it brings everything together in one clean trip view, with simple
  tools for changes, bookings and the days of your trip.
</p>

<p align="center">
  <a href="https://openjiuwen.com/en/"><img alt="Powered by openJiuwen" src="https://img.shields.io/badge/Powered_by-openJiuwen-181B23?style=flat-square&labelColor=E76F51"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-181B23?style=flat-square&logo=python&logoColor=F4A261">
  <img alt="Python server local" src="https://img.shields.io/badge/Python_server-local-181B23?style=flat-square&logo=fastapi&logoColor=2A9D8F">
  <img alt="Local-first" src="https://img.shields.io/badge/Local--first-SQLite-181B23?style=flat-square&logo=sqlite&logoColor=2A9D8F">
  <img alt="No build step" src="https://img.shields.io/badge/No_build_step-181B23?style=flat-square&logo=javascript&logoColor=E9C46A">
</p>

<p align="center">
  <sub>Read in: <a href="README-RU.md">Русский</a> · <a href="README-HE.md">עברית</a> · <a href="README-ZH.md">简体中文</a></sub>
</p>

## Watch the tour

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/tripwise-tour-mobile-v4.webp">
    <img src="docs/assets/tripwise-tour-v2.webp" alt="TripWise tour — from a few answers to destinations, flights, stays, attractions, itinerary and the finished trip" width="100%">
  </picture>
</p>
<p align="center"><sub>Product tour · <a href="docs/assets/tripwise-tour-v2.mp4">Download MP4</a></sub></p>

---

## Why TripWise

TripWise plans a trip with you, in plain words.

- **You answer a few questions** — who is going, dates, budget and what you like.
- **It suggests a full trip** — where to go, flights, hotels, a car, what to see, and a day-by-day plan on a map.
- **You can change and check the plan** — ask for changes in plain words, pick a ready plan style, check the trip for problems, test a day, and keep bookings and spending in one place.
- **It stays on your computer** — no account, cloud or subscription needed. Your trips are saved on your computer, and the app also keeps a copy in your browser.

While the plan is being made, the screen has three simple parts: steps and options on the left, the main content in the middle with a short trip summary at the top, and an **Agent Activity** panel on the right that shows what the planner is doing. You do not need to learn any tools before you start.

Once a trip exists, two buttons at the top let you switch views:

- **View trip** — a clean reading screen with your map, day-by-day plan, budget, bookings and good-to-know cards.
- **Work on trip** — a separate working screen opened from the **Trip details** row. On desktop it shows a tool rail; on mobile it becomes a clean hub list with **Plan** (**Make changes**, **Trip check**, **Trip style**, **Compare planners**, **Multi-city**) and **Manage trip** (**Bookings & prices**, **Today & alerts**, **Spending**, **Calendar sync**). Each tool opens as a focused screen with **← Back**.

**New trip** appears in the header once a trip has some progress. **Save Trip** updates the same trip in **My Trips**, so you do not get duplicate copies.

<details>
<summary><strong>All trip tools — after you know the basics</strong></summary>

| View trip | Work on trip | Your data |
|---|---|---|
| **Map & plan** — numbered pins by day, list or timeline view, budget, trip health and daily costs | **Plan:** **Make changes** (say what to change, preview it, apply or undo; locked items offer alternatives), **Trip check** (Issues + Facts & sources), **Trip style** (ready Value / Balanced / Experience versions), **Compare planners** (Quick vs Deep), **Multi-city** | **My Trips** — saved trips with change history and duplicate copies grouped together; shows the current unsaved trip as a draft with **Save to My Trips**; **New trip** starts fresh (with confirmation) and keeps language, mode and Travel memory |
| **Actions** — Save Trip, Share trip link, **Plan together**, WhatsApp, Email, Packing List, Read Aloud, Print/PDF | **Manage trip:** **Bookings & prices** (Booking Inbox: paste or upload text, email, PDF or photo; text recognition stays on your computer; card numbers hidden; live prices when provider keys are connected), **Today & alerts** + **Test a day**, **Spending** (real costs and CSV export), **Calendar sync** (paste `.ics` or connect calendar links, review proposed time updates before Apply) | **Settings** — Planning & AI (three modes, model key/endpoint, results per step), **Assistant preferences** (global defaults saved automatically: trip goal, pace, walking limit, quiet hours; applies to every trip), **Travel memory**, Account & sync, Language & format, Notifications, Privacy & data |
| **More** — Trip debrief, Copy itinerary, **Download offline pack**, **Add to calendar (.ics)**, History | On phones, **Work on trip** is a compact grouped list (**Plan** / **Manage trip**) and each tool opens as its own screen with **← Back** — no cramped chip grid. | **Help center** — four languages, with **Feedback** at the top (saved on this device only, never sent anywhere) · **5-day demo** — `My Trips → Open sample` (clean sample: Barcelona, Casa Fuster Hotel, $3,260 estimated of $3,400, 0 blockers/warnings) |

- **Plan together** opens a **Trip Room** for that trip: People (members, roles, invite code, join with code), Discussion, Votes, and Confirmations (a private forwarding address, plus paste or import a confirmation). Accounts and sync are optional and live in Settings.
- **Share trip link** copies a ready-to-share snapshot of the current trip. No server record is needed.
- **Assistant:** a daily conversation in the **Assistant** sheet. Ask a question or tap a **Quick check** — it fills the composer so you can edit before pressing **Send**; your messages and replies stay in one persistent thread per trip. Suggested changes arrive as proposals with **Apply / Dismiss** and **Undo** — nothing is changed automatically. The **⋯** menu holds the occasional screens: **Checks** (reusable watches such as Watch weather, Day briefing, Check booking, Check calendar, with Check now / Pause / Remove) and **History** (what the assistant checked and changed). One-off chat requests never create checks. Alerts are preview-only and are not sent. Global **Assistant preferences** live in **Settings → Plan → Assistant preferences** and auto-save for all trips. Free-text edits in the deterministic local agent understand four built-in commands (swap hotel to a boutique, cut budget by 15%, make Day 2 kid-friendly and less walking, add one day in Girona) and otherwise answer with those suggestions instead of inventing a change.
- **Local-first details:** Travel memory and preferences never leave your device. **Feedback** is stored on your device in the local database table `user_feedback`; on the free hosted demo it disappears when the server restarts. Scans and photo confirmations are read on your computer.
- **Watch the plan being made:** the **Agent Activity** panel shows each planning step's progress and timing. Trip Watch can also check weather and send optional email or phone alerts when notifications are set up.
- **Optional AI suggestions:** the AI can suggest fixes or one extra plan idea; every suggestion is checked first and waits for your approval.
- **One page for your trip:** map, local time, weather, exchange rates, phrases, budget, packing list, sharing and print/PDF.
- **Three ways to plan:** **Deep Planning** (JiuwenSwarm — slower and more thorough), **Quick Planning** (openJiuwen Native with a model key — fast), and **Instant Preview** (a ready-made sample with no key or model).
- **Prices are estimates:** in Quick, Deep and the sample, prices are estimates from the planner — not live booking quotes — unless a live provider is connected.
- **The 5-day sample in My Trips** is a ready-made trip for trying every tool without an AI key.

</details>

---

## A look inside

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/screens/view-overview-mobile-v3.webp">
    <img src="docs/assets/screens/view-overview-v1.webp" alt="TripWise trip overview — Save Trip and trip actions above a map of numbered day pins, budget breakdown, daily itinerary and trip health" width="100%">
  </picture>
</p>
<p align="center"><sub><strong>Trip overview</strong> — Save Trip, Share trip link and the other trip buttons at the top; every stop pinned to the map by day, with your budget, trip score and day-by-day plan beside it.</sub></p>

<table>
  <tr>
    <td width="50%" align="center" valign="top">
      <picture>
        <source media="(max-width: 640px)" srcset="docs/assets/screens/destinations-mobile-v3.webp">
        <img src="docs/assets/screens/destinations-v6.webp" alt="Suggested destination cards in the planning workspace">
      </picture>
    </td>
    <td width="50%" align="center" valign="top">
      <picture>
        <source media="(max-width: 640px)" srcset="docs/assets/screens/hotels-mobile-v1.webp">
        <img src="docs/assets/screens/hotels-v1.webp" alt="Hotel cards with photos, match score, perks and estimated nightly prices">
      </picture>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top"><sub><strong>Pick a destination</strong> — photos, match score, highlights and estimated prices while you plan.</sub></td>
    <td width="50%" align="center" valign="top"><sub><strong>Pick a stay</strong> — hotel photos, match score, perks and estimated nightly prices; skip stays if you don't need them.</sub></td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top">
      <picture>
        <source media="(max-width: 640px)" srcset="docs/assets/screens/itinerary-mobile-v4.webp">
        <img src="docs/assets/screens/itinerary-v7.webp" alt="Day-by-day itinerary with timed activities, costs, notes and map pin numbers">
      </picture>
    </td>
    <td width="50%" align="center" valign="top">
      <picture>
        <source media="(max-width: 640px)" srcset="docs/assets/screens/good-to-know-mobile-v1.webp">
        <img src="docs/assets/screens/good-to-know-v1.webp" alt="Good to know — live clocks, weather forecast, exchange rate, before-you-go checklist, official sources and useful phrases">
      </picture>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top"><sub><strong>Review every day</strong> — timed activities, costs, notes and map pins, with list and timeline views.</sub></td>
    <td width="50%" align="center" valign="top"><sub><strong>Good to know</strong> — live clocks, weather forecast, exchange rate, useful phrases and a before-you-go checklist with official sources.</sub></td>
  </tr>
</table>

> Screenshots are real captures from the built-in **Instant Preview** sample (Paris → Barcelona, 2 travelers, 1 night · 2 days, $2,000) and the **5-day Barcelona & Costa Brava sample** in My Trips. The sample content is pre-built and uses no AI model; photos, weather, exchange rates and map tiles still load from online services.

---

## How it works

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/journey-mobile-v3.webp">
    <img src="docs/assets/journey-v3.webp" alt="TripWise planning flow: Trip details, Choose options, Your trip" width="100%">
  </picture>
</p>

TripWise starts with a simple **Where to next?** prompt: describe the trip in one line and press **Build my trip**, choose **Or build it step by step** for the guided wizard, or open **See a sample trip** first. The wizard walks through **three stages**. While you plan on desktop, the screen has three parts: steps and options on the left, the workspace in the middle with a short trip summary, and the **Agent Activity** panel on the right. On phones the wizard is a single column: a slim `Step X of 9` progress strip, one clean form card and a floating **Back / Next** dock; the `Trip draft` sheet shows the same choices and budget breakdown as the desktop right panel. The top summary shows the route, dates, travelers, budget, chosen flight and hotel, and a budget meter; when it is full, **Trip details** opens the rest. Once a trip exists, the buttons at the top switch between **View trip** and **Work on trip**.

1. **Trip details** — three quick steps:
   - **Who & from where** — travelers, departure city, special needs.
   - **Dates & budget** — dates and flexibility first, then total and currency.
   - **Preferences** — interests, travel style and main priority.
2. **Choose options** — six sections, with only the active one on screen: **Destinations**, **Flights**, **Hotels**, **Car Rental**, **Attractions** and **Itinerary**. Pick an option, skip a section or go back; finished sections get a check mark.
3. **Your trip** — **View trip** is the clean reading screen: map pins by day, day-by-day plan, budget, trip health, bookings and good-to-know cards. **Work on trip** opens from the **Trip details** row and groups nine tools under **Plan** (**Make changes**, **Trip check**, **Trip style**, **Compare planners**, **Multi-city**) and **Manage trip** (**Bookings & prices**, **Today & alerts**, **Spending**, **Calendar sync**), with a focused tool view and **← Back** on mobile. **New trip** in the header (and in My Trips) is hidden on a blank first step, appears once the trip has progress, asks before resetting, and keeps your language, planning mode and Travel memory.

Each step remembers your earlier answers. Results appear as cards: pick one, generate again, skip a section or go back and change your mind. **Quick Planning** gives fast results from your AI model; **Deep Planning** takes longer and builds a fuller plan; **Instant Preview** uses a ready-made sample and needs no model or key.

### Small details that matter

- **Plan:** photos, ratings, prices, pros and cons, skip steps, list or timeline itinerary, and a multi-city builder.
- **Explore:** map pins by day with day filters, local clocks, weather, exchange rates, budget charts, phrases and before-you-go links.
- **Take it with you:** saved trips with duplicate copies grouped together and changes you can undo, a shareable trip link, an offline pack in one HTML file, calendar `.ics` export, install as an app, a spending tracker, packing list, read aloud, print/PDF, and Trip Room collaboration (people, discussion, votes, confirmations).
- **Calendar sync:** paste or load an `.ics` file, or connect a calendar link for reading. TripWise matches events to confirmed flights, stays and cars by confirmation or flight number and suggests time updates. Nothing changes until you press **Apply**.
- **On phones:** a 390px-friendly layout with a compact header, itinerary and collapsible day accordion first, a dark clustered map, a bottom-sheet Assistant and focused tool screens — no horizontal scrolling.
- **Clear states:** an unsaved trip appears as a draft in My Trips until you save it; **Save Trip** updates the same entry on repeat clicks; search, empty states and errors are clear, not silent.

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
- Docker: `docker compose up -d --build` (data stays in the `tripwise-data` volume). For a public URL and CI image builds, see [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md); for a free no-card demo, see [`docs/RENDER-FREE.md`](docs/RENDER-FREE.md). GitHub Pages alone cannot run the Python server.

**TW 4.0 safe agentic companion:** deterministic verified proposals with explicit Apply / Dismiss / Undo, Assistant conversation with persistent history and quick checks, global Assistant preferences in Settings, reusable **Checks** plus a separate **History** log, Today briefing, proactive planning advisories, one scheduler with shadow/quiet-hours controls, offline wallet and offline capture queue. Free-text chat runs the deterministic edit workflow (no automatic LLM edits); the three-way UI modes are unchanged. See [`docs/TW-4.0-RELEASE-NOTES.md`](docs/TW-4.0-RELEASE-NOTES.md) for what is included, operator flags and honest 4.1 deferrals.
- Public deployment check: set `TRIPWISE_ACCESS_PASSWORD` to require a simple login (HTTP Basic auth); without it TripWise stays open in local mode.
- TripWise is made for **one person on their own computer**: no account, cloud or subscription is needed. Accounts, trip groups and sync are optional and not required for planning; a full multi-device cloud version would be a separate product and is not switched on by default.
- Scanned PDFs and photo confirmations are read **on your computer** with the included text-recognition engine; nothing is sent online. The first scan may take a few seconds; up to 3 pages of a scanned PDF are read. If the engine is not installed, Booking Inbox says so, and text, PDF and email confirmations still work.

> **Before your first step:** TripWise opens in **Deep Planning** mode by default. Open **Settings** and pick **Deep Planning** (JiuwenSwarm; needs its own server running), **Quick Planning** (openJiuwen Native; needs a model key), or **Instant Preview** (Sample Trip; nothing to set up).

- **Want Deep Planning?** It needs a JiuwenSwarm server, which is not included. Keep `JIUWENSWARM_WS_URL=ws://localhost:19000/ws` or point it at your server.
- **Want Quick Planning?** Pick **openJiuwen Native** and put a model key in `.env` (or set it in the environment):

```env
OPENJIUWEN_API_KEY=your-key-here        # or ANTHROPIC_API_KEY / DEEPSEEK_API_KEY
# OPENJIUWEN_MODEL=deepseek-chat
# OPENJIUWEN_BASE_URL=https://api.deepseek.com/anthropic
```

  If you use `ANTHROPIC_API_KEY`, replace the placeholder in `.env.example` before using openJiuwen Native. If you point `OPENJIUWEN_BASE_URL` at another service, set `OPENJIUWEN_MODEL` to a model it offers.

- **No key or server?** In Settings choose **Sample Trip** (**Instant Preview**) — a ready-made Paris → Barcelona example loads with no AI model. It ignores your planning inputs; the map, photos, weather and exchange rates still come from the internet. For a richer example, open **My Trips → Open sample** (5-day Barcelona & Costa Brava).

---

## Pick how to plan

- **JiuwenSwarm — Deep Planning.** Runs on a separate JiuwenSwarm server (not included). Takes longer and gives a more detailed plan. **Speed:** minutes per step. **You need:** a running JiuwenSwarm server.
- **openJiuwen Native — Quick Planning.** Runs inside TripWise with an AI model key. Fast; prices and availability are estimates from the model. **Speed:** seconds per step. **You need:** a model key (DeepSeek by default).
- **Sample Trip — Instant Preview.** Uses ready-made Paris → Barcelona data with no AI model or key. Pick it in Settings to fill the sample profile and walk through every screen instantly. **Speed:** instant. **You need:** nothing (maps, photos, weather and exchange rates still need internet).

<details>
<summary><strong>Which should I choose?</strong></summary>

- **Want the most detailed plan and don't mind waiting?** Pick **Deep Planning** (JiuwenSwarm) — it takes more time to think each step through.
- **Want a real plan fast?** Pick **Quick Planning** (openJiuwen Native) — it needs only a model key.
- **Just want to look around?** In Settings choose **Sample Trip** (**Instant Preview**) — no key, no model, no server. It shows a ready-made example; or load the 5-day sample from **My Trips**.

For JiuwenSwarm you can also choose a chat mode in Settings: **Agent**, **Performance**, **Cluster** (a team of agents) or **Code**.

</details>

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/screens/settings-mobile-v3.webp">
    <img src="docs/assets/screens/settings-v9.webp" alt="TripWise Settings — Planning &amp; AI with three planning modes and results per step">
  </picture>
</p>
<p align="center"><sub><strong>Settings</strong> — choose how the plan is made (Deep Planning, Quick Planning or Instant Preview), open AI connection for model details, and choose results per step. The left menu also holds Assistant preferences (global, auto-saved), Travel memory, Account &amp; sync, Language &amp; format, Notifications and Privacy &amp; data.</sub></p>

---

## How it is built

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/architecture-mobile-v2.svg">
    <img src="docs/assets/architecture-v5.svg" alt="TripWise architecture — browser app, local FastAPI server, and three planning modes" width="100%">
  </picture>
</p>

TripWise is a web page plus a small local Python server on port `3025`. Your trips are stored in your browser and in a local file, `data/tripwise.db`. The sample preview works without an AI key, model or AI gateway; weather, exchange rates, maps and photos come from public online services when you are online. The Offline Pack is one file that works without internet.

<details>
<summary><strong>Developer reference: project files</strong></summary>

```text
main.py · config.py · routers/   FastAPI app, planning endpoints, trip APIs and configuration
services/                         planners (openJiuwen Native, JiuwenSwarm, samples), SQLite store,
                                  edits, checks, review, arena, bookings, today/alerts, offline pack,
                                  spending, memory, plan styles, day simulator, sharing, calendar
                                  sync, feedback, collaboration and evals
utils/                            prompts, JSON parsing, context building
static/                           HTML, CSS, JS, images, icons, manifest and service worker
tests/ · scripts/                 pytest suite, UX guardrail and accessibility audit
docs/                             screenshots, tour, deployment and guides
```

</details>

<details>
<summary><strong>Developer reference: API groups and settings</strong></summary>

- **Planning:** `POST /api/travel/stream` and `/api/travel` run one planning step; `POST /api/travel/replan/stream` previews a change; `POST /api/travel/review/stream` checks the trip and `/api/trips/{id}/review/apply` applies safe fixes; `POST /api/travel/arena/stream` compares Quick and Deep and `/api/trips/{id}/arena/merge` merges them; `POST /api/travel/decisions` and `/api/travel/decision-demo/stream` handle tradeoff choices; `POST /api/travel/scenarios` and `/api/trips/{id}/scenarios/choose` handle plan styles; `POST /api/travel/simulate-day` and `/api/trips/{id}/simulate-day/fix` test and fix a day.
- **Trips and edits:** `/api/trips` and `/api/trips/{id}` manage saved trips, revisions, undo, export/import and backup; `/api/trips/{id}/patch` previews and applies locked edits; `/api/trips/{id}/documents` and `/reconcile` handle Booking Inbox uploads and checks; `/health` and `/api/config` return server health and UI defaults.
- **During the trip:** `/api/trips/{id}/today` and `POST /api/travel/day-replan/stream` cover the day view and re-plan; `/watch`, `/watch/check` and `/watch/simulate` cover alerts and simulated alerts; `/offline-pack` and `/calendar.ics` create the offline file and calendar export; `/calendar/...` handles `.ics` import, matches, apply/dismiss, connections and subscription tokens; `/expenses` and `/expenses.csv` cover spending; `/claims/recheck`, `/api/evals` and `/api/evals.csv` cover facts and metrics.
- **Assistant and agent:** `GET/PUT/DELETE /api/agent/preferences` store global assistant defaults (goal, pace, walking limit, quiet hours) and work without an open trip; `/api/trips/{id}/agent/brief`, `/proposals`, `/agent/proposals/{id}/approve|reject|undo`, `/missions` and `/agent/missions/{id}/run` cover trip briefs, approval-only proposals and reusable checks; `POST /api/trips/{id}/agent/chat` runs a one-off free-text edit without creating a check; `/events` and `/events/stream` feed History; `GET /api/agent/capabilities` reports availability and preview flags.
- **Groups and data:** `/api/trips/{id}/members`, `/comments`, `/votes`, `/invites` and `/inbound-token` power Trip Room; `/api/memories` stores Travel memory; `/api/feedback` stores and manages local feedback in `user_feedback`; `/api/trips/{id}/share` and `/s/{token}` are an optional server share API (the UI uses **Share trip link**); `/sw.js` and `/static/manifest.webmanifest` serve the app shell.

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
| `TRIPWISE_WATCH_POLL_INITIAL_DELAY` / `TRIPWISE_WATCH_POLL_INTERVAL_SEC` | `90` / `900` | Trip Watch background poll timing (seconds) |
| `TRIPWISE_SMTP_*` / `TRIPWISE_NOTIFY_EMAIL_TO` | — / `587` | Optional email alerts for Trip Watch |
| `TRIPWISE_NOTIFY_WEBHOOK_URL` / `TRIPWISE_NOTIFY_WEBHOOK_TOKEN` | — | Optional phone-push webhook for Trip Watch alerts |

</details>

Run the tests with `uv run pytest` — the suite covers planning modes, trip edits and undo, checks, Quick vs Deep, tradeoff choices, Booking Inbox, Today and alerts, offline pack, spending, Travel memory, day simulation, calendar, groups, deployment and supporting features.

Run the UX guardrail (server on `:3025`, Playwright Chromium installed): `python scripts/ux_guardrail.py` — desktop + 390px mobile flows, inline panels, Trip Room, New trip, downloads, overflow and console checks. Accessibility audit: `python scripts/a11y_audit.py --url http://localhost:3025` — axe-core across 19 screens.

## License

MIT — see [`LICENSE`](LICENSE).

---

<div align="center">
  <sub>Powered by <a href="https://openjiuwen.com/en/">openJiuwen</a> — <a href="https://openjiuwen.com/en/">Website</a> · <a href="https://github.com/openJiuwen-ai">GitHub</a></sub><br>
  <sub>Maps © OpenStreetMap contributors · Built with FastAPI and Leaflet.</sub>
</div>
