<div align="center">
  <img src="docs/assets/hero.svg" alt="TripWise — AI trip planner" width="100%">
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
  <img src="docs/assets/tripwise-tour.webp?v=3" alt="TripWise tour — one-click Instant Preview through destinations, flights, hotels, car rental, attractions, itinerary and the trip dashboard" width="100%">
</p>
<p align="center"><sub>64-second product tour · <a href="docs/assets/tripwise-tour.mp4?v=3">Download MP4</a></sub></p>

---

## Why TripWise

- **From brief to itinerary.** Travelers, dates, budget and interests become scored destinations, flight and stay options, attractions and a timed day-by-day plan. Each step owns its skip action — skip flights, hotels, car rental or attractions if you'd rather arrange those yourself.
- **You can watch the agent work.** A calm status chip expands into a live Agent Activity panel while planning, showing which engine is answering and what each step is doing. Expand any event — or hit **Expand all** — to inspect the full tool arguments, results and model answer, and a "How this trip was planned" drawer keeps the story on the summary.
- **Three ways to plan, one interface.** JiuwenSwarm for **Deep Planning** — slower, more thorough steps that spend more tokens. openJiuwen Native for **Quick Planning** — in-process with just a model API key. Sample Trip for **Instant Preview** — a pre-built example with fixed sample values and no setup, model or key. Or open it in one click with **Preview a finished trip** on the first screen.
- **A trip dashboard, not a dump.** An action-first summary puts dates, travelers, budget and Save/Share in the hero, links the map with your day-by-day itinerary in both directions, shows an all-in budget estimate with a trip health score, and keeps bookings and local phrases a tap away.
- **Works on your phone too.** Every screen is responsive down to 390px: no horizontal scrolling, auto-centering step nav, a sticky Save/Share bar, wrapped Settings counts and the Agent Activity panel as a bottom sheet.

---

## A look inside

<p align="center">
  <img src="docs/assets/screens/summary-map-v3.webp" alt="TripWise trip summary: hero with dates and actions, trip map with numbered day pins, and budget breakdown" width="100%">
</p>
<p align="center"><sub><strong>The trip dashboard</strong> — a cinematic hero with Save/Share and trip facts, a day-filtered OpenStreetMap linked to the itinerary, and budget health at a glance.</sub></p>

<table>
  <tr>
    <td width="50%">
      <img src="docs/assets/screens/destinations-v3.webp" alt="Scored destination cards with photos and the Instant Preview notice">
    </td>
    <td width="50%">
      <img src="docs/assets/screens/itinerary-v3.webp" alt="Day-by-day itinerary with timed activities and costs">
    </td>
  </tr>
  <tr>
    <td align="center"><sub><strong>Pick a destination</strong> — photo, scores, highlights and estimates.</sub></td>
    <td align="center"><sub><strong>Review every day</strong> — timed activities, costs, notes and map pins.</sub></td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/assets/screens/summary-budget-v3.webp" alt="Trip map beside budget breakdown, trip health score and bookings">
    </td>
    <td width="50%">
      <img src="docs/assets/screens/summary-cards-v3.webp" alt="Live clocks, typical weather, exchange rate and Spanish phrases">
    </td>
  </tr>
  <tr>
    <td align="center"><sub><strong>Budget &amp; trip health</strong> — booked costs plus an on-site estimate, with a health score that uses the same numbers.</sub></td>
    <td align="center"><sub><strong>Useful on the ground</strong> — clocks, typical weather, live rates and Spanish phrases.</sub></td>
  </tr>
  <tr>
    <td width="62%" align="center" valign="top">
      <img src="docs/assets/screens/settings-v6.webp" alt="TripWise settings — Deep Planning, Quick Planning and Instant Preview cards" width="100%">
      <br><sub><strong>Three planning modes</strong> — Deep Planning, Quick Planning or Instant Preview, applied instantly.</sub>
    </td>
    <td width="38%" align="center" valign="top">
      <img src="docs/assets/screens/mobile-summary-v3.webp" alt="TripWise summary on a 390px phone screen with a sticky Save/Share bar" width="64%">
      <br><sub><strong>On your phone</strong> — sticky Save/Share bar, jump nav and no horizontal scrolling.</sub>
    </td>
  </tr>
</table>

> Screenshots are real captures from **Instant Preview (Sample Trip)**: Paris → Barcelona, 2 travelers, 1 night · 2 days, $2,000 budget. Photos, weather, exchange rates and map tiles still come from public internet services.

---

## How it works

<p align="center">
  <img src="docs/assets/journey.svg" alt="TripWise planning flow: you fill in Travelers, Budget and Preferences; the agent plans Destinations, Flights, Hotels, Car Rental, Attractions and Itinerary; then your Summary" width="100%">
</p>

TripWise is a ten-screen wizard. You answer three quick questions; the agent plans up to six steps from that brief; the last screen brings everything together. In a hurry? **Preview a finished trip** on the first screen opens a complete Instant Preview in one click — no setup needed.

1. **Travelers** — who's going and where from.
2. **Budget** — dates, currency and total budget.
3. **Preferences** — interests, travel style and top priority.
4. **Destinations** — scored matches with highlights and price estimates.
5. **Flights** — round-trip options; skip flights on this step if you'd rather book your own.
6. **Hotels** — stays with ratings, amenities and neighbourhoods; skip hotels on this step.
7. **Car Rental** — pickup, transmission and features; skip car rental on this step.
8. **Attractions** — pick what to include; skip attractions on this step.
9. **Itinerary** — a timed day-by-day plan.
10. **Summary** — action-first dashboard with map, itinerary, budget, bookings, packing and sharing tools.

Later steps remember earlier choices because every step receives your trip context. Results appear as selectable cards: pick an option, regenerate a step, skip a category on its own step, or click any completed step in the top bar to edit — a banner keeps **Back to Summary** one click away. **Quick Planning** answers with model estimates; **Deep Planning** takes longer and uses more tokens for a more thorough pass.

### Small details that matter

| Plan | Explore | Take it with you |
|---|---|---|
| Photos, ratings, prices and tips on every option | Map with day-filter chips, numbered pins and hotel marker linked to itinerary rows | Saved trips in your browser |
| Outbound and return flight details with pros and cons | Home and destination clocks, typical weather and exchange rate | Compact shareable link that restores the trip |
| Skip flights, hotels, car rental or attractions on their own step | All-in budget (booked + on-site estimate), donut chart and trip health score | Copy, WhatsApp, email and print/PDF |
| Timeline view for the day-by-day plan | Language-aware phrases, collapsible bookings and "How this trip was planned" | Packing list with check-offs and read-aloud |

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

> **Just want to look around?** Click **Preview a finished trip** on the first screen — it loads a complete **Instant Preview** (Sample Trip) in one click with no key, model or gateway. You can also open **Settings** and pick **Deep Planning** (**JiuwenSwarm**, needs a running gateway), **Quick Planning** (**openJiuwen Native**, model API key), or **Instant Preview** (**Sample Trip**, fixed sample values, zero setup).

- **Want Deep Planning?** JiuwenSwarm needs a running JiuwenSwarm gateway, which is not bundled in this repo. Keep `JIUWENSWARM_WS_URL=ws://localhost:19000/ws` or point it at your gateway.
- **Want Quick Planning?** Pick **openJiuwen Native** and put a key in `.env` (or export it):

```env
OPENJIUWEN_API_KEY=your-key-here        # or ANTHROPIC_API_KEY / DEEPSEEK_API_KEY
# OPENJIUWEN_MODEL=deepseek-chat
# OPENJIUWEN_BASE_URL=https://api.deepseek.com/anthropic
```

  `.env.example` ships with a placeholder `ANTHROPIC_API_KEY=sk-ant-your-key-here` — remove or replace it before using openJiuwen Native, which falls back to that variable. If you point `OPENJIUWEN_BASE_URL` at another provider, set `OPENJIUWEN_MODEL` to a model it serves.
- **No API key or gateway?** Use **Instant Preview** (**Sample Trip**) — either click **Preview a finished trip** on the first screen or choose it in Settings. A pre-built Paris → Barcelona example (2 travelers, 1 night · 2 days) loads instantly with fixed sample values and no AI model. The trip summary's map, images, weather and rates still use the internet.

---

## Pick how to plan

| Option | What it does | Typical speed | You need |
|---|---|---|---|
| **JiuwenSwarm** | **Deep Planning** - connects to a local JiuwenSwarm gateway over WebSocket. Thinks longer, uses more tokens, slower but more thorough. | Minutes per step | A running JiuwenSwarm gateway (not bundled) |
| **openJiuwen Native** | **Quick Planning** — runs the `openjiuwen` SDK inside the TripWise server, one model turn per planning step. Fast; prices and availability are model estimates. | Seconds per step | A model API key (DeepSeek by default) |
| **Sample Trip** | **Instant Preview** - loads a pre-built Paris → Barcelona example instantly with fixed sample values. One click from the welcome screen. No model, no key, no gateway. | Instant | Nothing |

<details>
<summary><strong>Which should I choose?</strong></summary>

- **Want the deepest plan and don't mind the wait?** Pick **JiuwenSwarm** — **Deep Planning** spends more time and tokens thinking each step through.
- **Want real plans fast?** Pick **openJiuwen Native** — **Quick Planning** runs in-process with a DeepSeek (or Anthropic-compatible) model key.
- **Just want to see the app?** Click **Preview a finished trip** on the welcome screen (or pick **Instant Preview** in Settings) — no key, no model, no gateway. It loads a pre-built example with fixed sample values. The trip summary's map, images, weather and rates still fetch from the internet.

For JiuwenSwarm you can also choose a chat mode in Settings: **Agent**, **Performance**, **Cluster** (multi-agent team) or **Code**.

</details>

---



## Under the hood

<p align="center">
  <img src="docs/assets/architecture-v5.svg" alt="TripWise architecture — browser SPA, FastAPI backend and three planning modes" width="100%">
</p>

**Stack:** FastAPI + server-sent events on `:3025`; a zero-build vanilla JS single-page app with Leaflet/OpenStreetMap; trip state lives in the browser (`localStorage` plus a shareable URL hash). Live weather, exchange rates, geocoding and some images come from public internet services.

<details>
<summary><strong>Project layout</strong></summary>

```text
main.py · config.py · routers/travel.py      FastAPI app, SSE endpoint, configuration
services/    openjiuwen_service.py           openJiuwen Native (in-process SDK)
             jiuwenswarm_service.py          JiuwenSwarm (WebSocket agent)
             sample_service.py               pre-built sample trip (no model)
utils/       prompts.py · json_parser.py · context_builder.py
static/      index.html · css/ · js/ · pics/
tests/       pytest suite (modes, routing, JSON parsing, sample data)
scripts/     ux_guardrail.py — Playwright desktop + mobile UX checks
docs/assets/ README visuals and screenshots
```

</details>

| Endpoint | Purpose |
|---|---|
| `POST /api/travel/stream` | Run one planning step; streams SSE events and a final JSON result |
| `POST /api/travel` | Same, non-streaming fallback |
| `GET /health` · `GET /api/config` | Health and UI defaults |
| `GET /api/geocode?q=` | Same-origin geocoding proxy (Open-Meteo) for weather, clocks and the hotel pin |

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

Run the unit tests with `uv run pytest`. With the app running on `:3025`, `python scripts/ux_guardrail.py` (requires Playwright + Chromium) checks the desktop and 390px mobile flows, skip flow, edit navigation, modals/accessibility, share-link size and layout overflow end to end.

---

<div align="center">
  <sub>Powered by <a href="https://openjiuwen.com/en/">openJiuwen</a> — <a href="https://openjiuwen.com/en/">Website</a> · <a href="https://github.com/openJiuwen-ai">GitHub</a> · <a href="https://gitcode.com/openJiuwen">GitCode</a></sub><br>
  <sub>Maps © OpenStreetMap contributors · Built with FastAPI and Leaflet.</sub>
</div>
