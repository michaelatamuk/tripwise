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
    <source media="(max-width: 640px)" srcset="docs/assets/tripwise-tour-mobile-v6.webp">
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

## How it works

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/journey-mobile.svg">
    <img src="docs/assets/journey.svg" alt="TripWise planning flow: you fill in Travelers, Budget and Preferences; the agent plans Destinations, Flights, Hotels, Car Rental, Attractions and Itinerary; then your Summary" width="100%">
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
10. **Summary** — map, bookings, budget, packing and sharing tools.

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
- Saved trips in your browser
- Shareable link that restores the trip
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

> **Before your first step:** TripWise starts in **JiuwenSwarm** mode. Open **Settings** and pick **Deep Planning** (**JiuwenSwarm**, needs a running gateway), **Quick Planning** (**openJiuwen Native**, model API key), or **Instant Preview** (**Sample Trip**, zero setup).

- **Want Deep Planning?** JiuwenSwarm needs a running JiuwenSwarm gateway, which is not bundled in this repo. Keep `JIUWENSWARM_WS_URL=ws://localhost:19000/ws` or point it at your gateway.
- **Want Quick Planning?** Pick **openJiuwen Native** and put a key in `.env` (or export it):

```env
OPENJIUWEN_API_KEY=your-key-here        # or ANTHROPIC_API_KEY / DEEPSEEK_API_KEY
# OPENJIUWEN_MODEL=deepseek-chat
# OPENJIUWEN_BASE_URL=https://api.deepseek.com/anthropic
```

  `.env.example` ships with a placeholder `ANTHROPIC_API_KEY=sk-ant-your-key-here` — remove or replace it before using openJiuwen Native, which falls back to that variable. If you point `OPENJIUWEN_BASE_URL` at another provider, set `OPENJIUWEN_MODEL` to a model it serves.
- **No API key or gateway?** In Settings choose **Sample Trip** (**Instant Preview**) — a pre-built Paris → Barcelona example loads instantly with no AI model. Your inputs are ignored; the trip summary's map, images, weather and rates still use the internet.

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
tests/       pytest suite (modes, routing, JSON parsing)
docs/assets/ README visuals and screenshots
```

</details>

| Endpoint | Purpose |
|---|---|
| `POST /api/travel/stream` | Run one planning step; streams SSE events and a final JSON result |
| `POST /api/travel` | Same, non-streaming fallback |
| `GET /health` · `GET /api/config` | Health and UI defaults |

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

Run the tests with `uv run pytest`.

---

<div align="center">
  <sub>Powered by <a href="https://openjiuwen.com/en/">openJiuwen</a> — <a href="https://openjiuwen.com/en/">Website</a> · <a href="https://github.com/openJiuwen-ai">GitHub</a> · <a href="https://gitcode.com/openJiuwen">GitCode</a></sub><br>
  <sub>Maps © OpenStreetMap contributors · Built with FastAPI and Leaflet.</sub>
</div>
