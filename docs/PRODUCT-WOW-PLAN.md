# TripWise 2.0 — Detailed Feature Plan

> Context: managers saw the original demo 1–2 months ago. The recent UX overhaul is polish — "nothing new" for them.
> Goal: add capabilities that make executives feel **something new and worth it** in a **3–5 minute live demo**, while making TripWise a genuinely useful **personal trip planner** and using the **openJiuwen multi-agent platform** where it adds value.
> Working checklist: tick items as they land. Every feature below has: data/contract, deterministic Sample path, UI, and tests.
> **Canonical implementation details:** `docs/PRODUCT-WOW-ENGINEERING-SPEC.md` (exact DDL, Pydantic/JSON schemas, API catalog/errors, full fixture values, prompts, UI states/test-IDs, edge cases, NFRs, task backlog with estimates, test/guardrail matrix). If a value here differs from the spec, the spec is canonical.

## Decision summary — right features, right priority

**Core value loop (build first, show in main demo):**
1. **Re-plan Copilot ("Change My Trip")** — safely change an existing plan.
2. **Trip Review Board ("Stress-test my trip")** — find and fix costly mistakes with evidence.
3. **Booking Inbox** — reconcile real confirmations with the plan.
4. **Live trip survival** — Today view + disruption re-plan + Trip Watch + Offline Pack.

**Shared engines (must exist before features):**
- **Trip Patch Engine** — all plan mutations (locks, validation, revision, undo).
- **Checker / Evidence Kernel** — deterministic checks + provenance.
- **SQLite Trip Store** — durable state, revisions, documents, events, expenses, memories, runs.

**Supporting / second-wave features (implement, but do not dilute main demo):**
- Spend Tracker, Travel Memory, Scenario Compare / Budget Optimizer, Claim Ledger UI, Tradeoff Interrupts, Trip Simulator, Plan Arena, read-only companion share, eval strip, `.ics`/PWA.

**Pitfalls to avoid:** no fake live data; no "chat with trip" without scoped validated patches; no multi-agent theatre without evidence; no group/social scope creep; no payments or real-booking claims; no Deep gateway on critical demo path; do not demo the old 1-night Paris → Barcelona sample.

---

## 1. Architecture, shared contracts, and demo data

### 1.1 Runtime and module layout
- [ ] **1.1.1 Single local process:** FastAPI (`main.py`) + `uvicorn` on `:3025`; SQLite file `data/tripwise.db` (create dir/file on startup, WAL mode, `foreign_keys=ON`, schema version table + idempotent migrations). No Redis/Celery/broker required.
- [ ] **1.1.2 Backend modules:**
  - `services/store.py` — sqlite3 connection/helpers, CRUD, migrations, transactions.
  - `services/clock.py` — injectable `now()`; env `TRIPWISE_FAKE_NOW` for tests; timezone helpers.
  - `services/sample_v2.py` — rich deterministic Barcelona + Costa Brava 5-day trip and fixtures.
  - `services/patch_engine.py` — patch validation/apply/revision/undo.
  - `services/checker.py`, `services/evidence.py` — checks, findings, claims.
  - `services/replan_service.py`, `services/review_service.py`, `services/booking_service.py`.
  - `services/today_service.py`, `services/watch_service.py`, `services/offline_pack_service.py`.
  - `services/spend_service.py`, `services/memory_service.py`, `services/scenario_service.py`.
  - `services/simulator_service.py`, `services/arena_service.py`, `services/eval_service.py`.
  - `routers/trips.py`, `routers/features.py`, `routers/documents.py`, `routers/share.py`.
- [ ] **1.1.3 Static modules:** `static/js/trip_store.js`, `replan_copilot.js`, `review_board.js`, `orchestration_canvas.js`, `booking_inbox.js`, `today_view.js`, `watch_alerts.js`, `offline_pack.js`, `spend_tracker.js`, `travel_memory.js`, `tradeoff_modal.js`, `scenario_compare.js`, `claim_ledger.js`, `trip_simulator.js`, `arena_panel.js`, `evals_strip.js`; CSS files matching existing warm dark identity; zero build.
- [ ] **1.1.4 No regression:** preserve existing wizard, three modes, light OSM map, expanded Agent Activity payloads, 390px mobile no-overflow, README layout/media conventions, cache-busting `?v=`.

### 1.2 Canonical data contracts (backend + frontend)
- [ ] **1.2.1 Trip snapshot (`TripState`):**
  `{id, title, status, origin, destination, dateFrom, dateTo, travelers:{adults,children}, currency, budget:{total, spent?}, selections:{flight, hotel, car, attractions[]}, itinerary:{days:[{date, title, items:[...]}]}, locks:{flights,hotel,car,items[],days[]}, bookings[], documents[], claims[], expenses[], memoriesApplied[]}`
  Item: `{id, time, endTime?, activity, location, lat?, lng?, cost, kind, tags[], notes, locked, booked?, source}`.
- [ ] **1.2.2 Patch object:**
  `{id, tripId, label, source: sample|ai|review|booking|watch|manual, ops:[{op:"swap_hotel"|"update_hotel"|"swap_flight"|"update_flight"|"swap_car"|"add_item"|"update_item"|"remove_item"|"move_item"|"add_day"|"update_day"|"update_budget"|"update_dates", ...}], changes:[{kind, before, after, deltaMoney?, deltaMinutes?, deltaWalkingKm?}], summary:"human text", deltas:{money, time, walkingKm}, warnings[], requiresConfirmation:bool, unresolved[]}`
- [ ] **1.2.3 Finding:** `{id, ruleId, lane:"budget"|"logistics"|"weather"|"fit"|"evidence", severity:"blocker"|"warning"|"info", title, detail, evidence:[{label, value, source, sourceUrl?, checkedAt?}], affectedItemIds[], fixPatchId?, fixable:bool, disabledReason?}`
- [ ] **1.2.4 Claim:** `{id, tripId, field, value, sourceType:"live"|"official"|"estimate"|"unknown", sourceUrl?, checkedAt?, method, editable?}`. `verified` requires `http(s)` URL + `checkedAt` + method; otherwise forced `estimate`/`unknown`.
- [ ] **1.2.5 Run metrics:** `{id, tripId, mode:"deep"|"quick"|"sample", source:"live"|"replayed"|"sample", agents[], toolsCount, elapsedMs, tokensIn?, tokensOut?, costUsd?, tokensReported:bool, costReported:bool, criticRevisions, jsonValid, constraintsMet, schemaVersion, createdAt}`. Missing backend numbers display `—`, never invented.
- [ ] **1.2.6 Decision request:** `{id, tripId, prompt, options:[{id, label, impacts:{money?, time?, walkingKm?, note?}}], timeoutSec, defaultOptionId, status:"pending"}`.
- [ ] **1.2.7 SSE envelope:** every stream event `{type, eventId, ts, ...}`; types: `step`, `workflow`, `proposal`, `decision.request`, `metrics`, `done`, `error`. Error `{code, message, retryable}`; one SSE stream per action; client reconciles by `eventId`.

### 1.3 Rich demo dataset — `sample_barcelona_costa_brava`
- [ ] **1.3.1 Trip:** "Barcelona & Costa Brava", 2 adults, from Paris, **5 days / 4 nights**, dates dynamically `today+7 .. today+11` (via `clock.now()`; frozen in tests) so live weather forecast/Trip Watch window works. Budget **$3,400** all-in target.
- [ ] **1.3.2 Seeded selections/costs:**
  - Flights: Air France CDG↔BCN, 2 travelers, **$640** total (`AF-1244` out, `AF-1251` return).
  - Hotel: **Hotel Arts Barcelona**, 4 nights × $420 = **$1,680**.
  - Car: Europcar Volkswagen Golf, 4 days × $60 = **$240**.
  - Attractions: Sagrada Família ($104), Park Güell ($40), Camp Nou Experience ($92), Girona Cathedral & Jewish Quarter ($24) = **$260**.
  - On-site estimate: meals/local transport/extra **$700**.
  - Selected/booked subtotal: $3,520. **City tax $60 is omitted** from current estimate → all-in **$3,580**, **$180 over budget**.
  - Full itinerary: Day 1 arrival + Gothic Quarter; Day 2 Sagrada + Park Güell + Barceloneta dinner (too packed); Day 3 Montjuïc/Mercat del Born (closed Monday); Day 4 Girona/Costa Brava day trip; Day 5 return. Include coordinates, times, walking distances, tags `outdoor|indoor|kid-friendly|vegetarian|paid|free`.
- [ ] **1.3.3 Seeded real issues (used by Review Board, Simulator, Watch):**
  - `BUDGET-TAX`: $180 over after city tax (fix: swap hotel to Casa Fuster $340/night → −$320 or trim car/onsite).
  - `SCHEDULE-DAY2`: Sagrada timed entry 09:00–10:30 → Park Güell timed entry 10:15; Sagrada→Park ~3.3 km at 18 km/h = 11 min + parking 15 + buffer 10 = 36 min ⇒ arrive 11:06, **missed slot by 51 min** (canonical fix: rebook Park entry 12:00–13:30, shift lunch to 13:45–14:45).
  - `WEATHER-DAY2`: simulated rain alert 09:00–12:00, 70% probability, Park Güell outdoor (options: swap Park Güell → Museu Nacional −$16 / −0.8 km walking, or move Park to Day 3 09:30 and Montjuïc to Day 2 15:00).
  - `HOURS-DAY3`: Mercat del Born closed Monday (fix: swap to Santa Maria del Mar, free indoor).
  - `FIT-DAY2`: walking ~9.4 km exceeds moderate pace 7 km (fix: remove Gothic walking tour / taxi transfer).
  - `DIET-DAY3`: dinner venue has no vegetarian main (fix: swap restaurant).
  - `EVIDENCE-PRICES`: hotel/flight/attraction prices are estimates, not live confirmed.
- [ ] **1.3.4 Deterministic fixtures:** booking confirmations (hotel + flight text and simple PDF), sample expenses, sample memory profile, arena replay runs, simulated watch event, expected patches/revisions. All fixtures versioned under `services/fixtures/`.
- [ ] **1.3.5 Acceptance:** loading sample v2 renders full 5-day summary, map, budget, health, review/claim data in <2s offline (no external calls required for core values; weather/FX/photos may use live with labeled fallback).

---

## 2. Phase A — Foundation & shared engines

### A1. Durable local storage + Trip Library
- [ ] **A1.1 SQLite schema (all tables/columns):**
  - `schema_meta(key,value)`; `trips(id TEXT PK, title, status, destination, date_from, date_to, state_json, created_at, updated_at)`.
  - `trip_revisions(id TEXT PK, trip_id FK, seq INTEGER, label, source, state_json, diff_json, created_at)` + index `(trip_id, seq)`.
  - `bookings(id, trip_id, type, provider, confirmation, check_in, check_out, depart, return, location, price, currency, status, source_document_id, confidence, raw_json, created_at, updated_at)`.
  - `trip_documents(id, trip_id, filename, mime, size, text_excerpt, stored_path, created_at)`.
  - `watches(id, trip_id, active, settings_json, last_checked_at, created_at)`.
  - `trip_events(id, trip_id, type, severity, title, detail_json, status, created_at, resolved_at)`.
  - `expenses(id, trip_id, amount, currency, amount_base, category, note, spent_at, created_at)`.
  - `profile_memories(id, key, value, source_trip_id, confidence, user_edited, enabled, created_at, updated_at)`.
  - `claims(id, trip_id, field, value, source_type, source_url, checked_at, method, updated_at)`.
  - `runs(id, trip_id, mode, source, metrics_json, created_at)`.
  - `shares(id, trip_id, token, revoke_at?, created_at)` (optional H4).
  - `trip_documents` local files under `data/uploads/{trip_id}/`; dev/test DB path override `TRIPWISE_DB`.
- [ ] **A1.2 Trips API:** `GET /api/trips?status=`, `POST /api/trips`, `GET/PUT/DELETE /api/trips/{id}`, `POST /api/trips/{id}/duplicate`, `GET /api/trips/{id}/revisions`, `POST /api/trips/{id}/restore/{revisionId}`, `POST /api/trips/{id}/revisions/{revisionId}/undo`; autosave debounce 600ms; migrate legacy `localStorage` tripwise saves and URL-hash trips once; fallback to localStorage only when fetch fails.
- [ ] **A1.3 Trip Library UI:** landing "My Trips" sheet/page with Upcoming / Drafts / Past, open/rename/duplicate/archive/delete confirm, "New trip", "Preview a finished trip"; active `tripId` in state and URL; empty states; mobile-friendly.
- [ ] **A1.4 Export/Import/Backup:** `GET /api/trips/{id}/export` JSON; `POST /api/trips/import` (validate schema/version, duplicate-safe); `GET /api/backup` all trips+memories+settings; `POST /api/restore`; UI download/upload; privacy note "data stays on this machine".
- [ ] **A1.5 Tests:** persistence across reload/browser; server survives cleared browser storage; export→import deep-equal (excluding ids/timestamps); revision restore; migration from localStorage; corrupt import rejected 422.

### A2. Editable plan, locks, revisions
- [ ] **A2.1 Inline editing UI/API:** edit itinerary item activity/time/duration/location/cost/notes; add item; delete; move up/down; move to another day; edit day title/time; hotel/flight/car/attraction selection override. All edits become a validated Patch (or manual patch source) + new revision; never mutate state outside Patch Engine.
- [ ] **A2.2 Locks:** `locks.flights|hotel|car` booleans, `locks.items[]`, `locks.days[]`; UI lock toggle on booking cards and day/item headers; locked badge; lock state saved in TripState and respected by generator, re-plan, review fixes, watch recovery, simulator fixes, booking reconciliation; conflicting patches rejected with `reason:"locked"` and `affectedItem`.
- [ ] **A2.3 Live recompute:** after any apply/undo/restore call single `recomputeTrip(trip)`: `computeBudget()`, donut, health score, map pins/bounds, context bar, itinerary totals, countdown, save indicator/toast; no duplicate budget formulas (server `checker.budget_summary` mirrors JS).
- [ ] **A2.4 Revision history/undo:** every generation, edit, re-plan apply, review fix batch, booking reconcile, watch recovery, scenario choose creates revision `{seq,label,source,created_at,diff}`; UI History drawer with Restore + Undo last change (toast + topbar); max retention configurable (default keep all local).
- [ ] **A2.5 Tests:** edit changes total/map; lock blocks overwrite; restore and undo produce exact prior state; revision sequence monotonic; concurrent debounce autosave safe.

### A3. Shared engine — Trip Patch Engine
- [ ] **A3.1 Allowed ops + validators:**
  - `update_hotel`/`swap_hotel` (price/night, nights, name, location, lat/lng, amenities) — validate non-negative, dates match trip nights, not locked.
  - `update_flight`/`swap_flight` — times/dates/price/airline, valid airport codes, not locked.
  - `update_car`/`swap_car` — days/price/type, not locked.
  - `update_item`/`add_item`/`remove_item`/`move_item` — time format HH:MM, day exists, no duplicate id, valid cost/coords, locked checks.
  - `add_day`/`update_day`/`update_dates`/`update_budget` — date continuity, nights/date consistency, currency.
  - No arbitrary state replacement; unknown fields rejected.
- [ ] **A3.2 Validation pipeline:** schema (Pydantic) → no-op check → locks → references/indices → budget consistency (`all-in = selected + onsite + tax`; recompute server-side, reject mismatched claimed totals) → feasibility hard rules → apply in transaction → recompute checks → create revision/diff → return `{status, revisionId, trip, diff, findingsChanged}`. On over-constrained: `{status:"conflict", alternatives:[...]}` never silently breaks locks.
- [ ] **A3.3 Undo/restore:** restore previous revision snapshot; undo operation returns new revision or pointer with `diff`; all sources call `patch_engine.apply()`.
- [ ] **A3.4 Preview deterministic rules:** rule-based patch builders for hotel swap (Casa Fuster −$320), budget cut (target %), kid-friendly/less walking Day 2, add Girona day, cheaper, indoor swap, rain recovery, booking reconcile, review fixes; unknown → `{status:"unsupported", suggestions:[...]}`.
- [ ] **A3.5 Tests:** each op valid/invalid; lock enforcement every source; no-op/invalid/unknown rejected; budget arithmetic invariant; conflict returns alternatives; undo/restore; transaction rollback on validator failure.

### A4. Shared engine — Checker / Evidence Kernel
- [ ] **A4.1 Deterministic rules (no model):**
  - `BUDGET-MATH`: selected + onsite + taxes equals all-in; compare to budget; thresholds 90%/100%/over.
  - `SCHEDULE-OVERLAP`: item intervals overlap; travel feasibility = haversine distance ÷ mode speed (walk 4.5 km/h, drive 25 km/h city, transit 18 km/h + 10 min buffer) + visit duration vs next start; flag infeasible.
  - `OPENING-HOURS`: curated official-source snapshot for sample attractions/venues (closed weekday, open/close time) with source URL + fetched date; flag closed/disallowed slot.
  - `WEATHER-RISK`: if forecast/typical weather precip probability ≥60% or temp extreme during outdoor-tagged item → warning; if beyond 15-day window label `climate normals` not forecast.
  - `FIT-CONSTRAINT`: pace (walking km/day, stop count), child/mobility/dietary preferences vs item tags.
  - `EVIDENCE`: price/weather/hours claims without live/official URL+timestamp flagged as `estimate`.
  - `BOOKING-SYNC`: confirmed booking date/price/provider vs plan selection mismatch.
- [ ] **A4.2 Finding schema + evidence requirement:** every finding has `ruleId`, `lane`, `severity`, numeric/string evidence, `affectedItemIds`; cannot emit finding without evidence; `fix` only via Patch Engine builder.
- [ ] **A4.3 Claim ledger backend:** `claims` collected from sample snapshot, Open-Meteo weather response, FX response, `/api/geocode`, and planner output; `checkedAt` ISO timestamp; `verified` badge impossible unless `sourceUrl` http(s) + checkedAt + method; cache per trip; re-evaluate changed fields after edit.
- [ ] **A4.4 Tests:** each rule catches seeded issue in sample v2 and does not false-positive on clean fixture; opening-hours snapshot fixture; forecast window guard; claim cannot be marked verified without URL/time; haversine/travel-time unit tests; budget math parity with JS.

### A5. Strict AI validation & grounding
- [ ] **A5.1 Pydantic result schemas:** destinations, flights, hotels, cars, attractions, itinerary, review findings, review narrative, booking extraction, scenario variants, review/replan patches; JSON parse failure → single repair/retry pass with error message → clear `502/422` SSE error if still invalid; never render unvalidated data.
- [ ] **A5.2 Grounding checks:** normalize/validate stop/hotel coordinates via `/api/geocode` (country/city plausibility); only http/https URLs; price/date/cost bounds (positive, within 2× budget sanity unless flagged); date range validity; no NaN/empty required fields; reject invalid entry or mark estimate.
- [ ] **A5.3 Provenance UI:** chips `Verified` / `Estimate` / `Unknown` with "Why this?" popover showing source link, checkedAt, method; applies to weather, FX, prices, photos, geocode; summary cards link to Claim Ledger.
- [ ] **A5.4 Tests:** invalid JSON triggers one retry then structured error; fake URL/coords/negative cost rejected; schema roundtrip; provenance chip states; no unverified "Verified".

### A6. Settings, connections, privacy
- [ ] **A6.1 Connections tab:** store `OPENJIUWEN_API_KEY`, model, base URL, `JIUWENSWARM_GATEWAY_URL` server-side in local `data/settings.local.json` (gitignored, mode restricted), masked display, "Test connection" endpoint `POST /api/settings/test-connection`, clear button; never expose key to frontend logs.
- [ ] **A6.2 Personal defaults:** home city, currency, travelers, pace, dietary/mobility notes persisted via `GET/PUT /api/settings`; prefill fields; memory integration.
- [ ] **A6.3 Data controls:** export all, clear local data (trips, packing, settings, memories, documents, uploads) with typed confirm; privacy copy; `.gitignore` excludes data/settings/uploads.
- [ ] **A6.4 Tests:** masked key, test connection failure/success stub, clear removes DB rows/files, defaults prefill, no secrets in responses/logs.

---

## 3. Phase B — Re-plan Copilot ("Change My Trip")

### B1. Backend
- [ ] **B1.1 Endpoint:** `POST /api/travel/replan/stream` (SSE) body `{tripId?, tripState(compact), instruction, locks, constraints?, mode}`. Emits: `step` (Understanding → Checking constraints → Patching → Critic/validation → Ready), `workflow` optional, `proposal {patch, summary, alternatives?}`, `done`/`error`. Proposal is NOT applied until explicit apply.
- [ ] **B1.2 Live AI path:** revision prompt includes compact trip JSON, locks, allowed ops schema, instruction; asks ONLY patch JSON; server validates via Patch Engine; one repair retry; Critic pass checks locks/budget/feasibility; invalid/unsupported returns explanation + suggestions; endpoint `POST /api/trips/{id}/patches/apply` body `{patchId}` and `POST /api/trips/{id}/undo`.
- [ ] **B1.3 Deterministic Sample intents (through same Patch Engine validator):**
  - `swap hotel under $X / boutique`: Hotel Arts → Casa Fuster Hotel ($340/night, 4 nights → −$320; all-in $3,260, under budget $140; flights & locked items untouched).
  - `cut budget by N%`: target all-in; swap hotel, downgrade car to compact $45/day (−$60), remove one paid museum (−$24); show savings breakdown; if impossible → alternatives.
  - `make Day 2 kid-friendly and less walking`: swap Park Güell → CosmoCaixa Science Museum (indoor, kid-friendly, $24, −$16, −2.2 km walking) and Barceloneta Beach → Barcelona Aquarium (indoor, kid-friendly, $34, +$34, −1.7 km walking); net +$18, Day 2 walking −3.5 km; keep timed Sagrada; if Park Güell or beach locked → conflict alternatives.
  - `add one day in Girona`: extend `dateTo` +1 day, move return flight +1 day (+$80 change fee), car 5 days (+$60), add Day 6 Girona overnight (hotel $210 + meals $90), city tax +$15 → all-in delta +$455; if flights locked (default) return conflict alternatives (cancel add-day / unlock + change return flight / new one-way return), no partial date change.
  - `cheaper hotel`, `swap flight`, `add indoor`, `swap day`, `slower pace`, `make it cheaper` supported; unknown text returns `unsupported` with chips suggestions, no crash.
  - Optional local fields missing on live AI output → server fills from deterministic defaults labeled `rule-based edit`.
- [ ] **B1.4 Scope guard:** v1 edits itinerary/attraction swaps + at most one booking change; ambiguous/over-constrained returns `status:"conflict"` with 2–3 tradeoff options rendered as choices, no silent lock break.
- [ ] **B1.5 Tests:** each intent produces expected ops/deltas via Patch Engine; locked hotel/flight/item rejected with clear reason; unknown request 200 unsupported; live invalid patch rejected/repaired; proposal not applied until apply; apply→undo restores exact state; concurrent replan conflict handled.

### B2. UI
- [ ] **B2.1 Command bar:** on Summary and Itinerary: input "Ask TripWise to change this trip…" + chips (`Cheaper`, `Swap hotel`, `Kid-friendly Day 2`, `Add Girona day`, `Less walking`); disabled/read-only state for past trips; keyboard accessible; mobile bottom-docked without covering map.
- [ ] **B2.2 Streaming steps:** Agent Activity drawer shows replan steps with timings and payload expand/collapse; no duplicate mode labels; collapse to chip when done.
- [ ] **B2.3 Diff proposal card:** before → after rows (`Hotel Arts $420/night → Casa Fuster $340/night · −$320`), summary deltas (`All-in $3,580 → $3,260 · $140 under`), affected items, walking/time deltas, warnings, locked notes, `Apply changes` / `Discard`; conflict state lists alternatives with tradeoff impact.
- [ ] **B2.4 Apply/Undo/Discard:** Apply → `POST patches/apply` → skeleton ≤300ms → recompute map/budget/health + toast `Trip updated · Undo`; Discard leaves untouched and logs; Undo restores previous revision; map pin/labels update.
- [ ] **B2.5 Locks UI:** lock icons on booking cards + day headers + item rows with tooltips; locked state respected; locks included in request; unlocked/flights behave clearly.
- [ ] **B2.6 Guardrail:** desktop 1440×920 + mobile 390×844: run 4 chips, verify diff card, apply, budget/map updates, undo; locked hotel conflict; discard; zero console/page errors; screenshot.

---

## 4. Phase C — Trip Review Board, orchestration canvas, metrics / Plan Arena

### C1. Trip Review Board ("Stress-test my trip")
- [ ] **C1.1 Backend:** `POST /api/travel/review/stream` body `{tripId, tripState, mode}`; runs Checker Kernel on actual snapshot; groups findings into lanes `budget | logistics | weather | fit | evidence`; computes `scoreBefore`, `applyableCount`; emits `step`, `workflow`, `findings {lanes, findings[]}`, `done`.
- [ ] **C1.2 Parallel reviewers + judge:** live modes run specialist reviewer calls concurrently (JiuwenSwarm team or `asyncio.gather` Native calls) → judge dedupes/ranks narratives, preserving rule IDs/evidence; deterministic Preview uses cached reviewer narratives generated from same checks, labeled `Local checks + cached review` vs `Live agent review`; no invented findings beyond kernel.
- [ ] **C1.3 Seeded demo findings:** sample v2 produces: budget tax over $180; Day 2 missed Park Güell slot; rain risk 70% on outdoor Park Güell; Mercat del Born closed Monday; walking pace 9.2 km; non-vegetarian dinner option; estimated price claims; each with evidence + `fixable`.
- [ ] **C1.4 Apply safe fixes:** select all safe fixes / per-fix toggles → combined patch via Patch Engine → itinerary reorders/swaps, budget under cap, score improves; show before/after summary + diff + Undo; unfixable items disabled with reason; conflicts (locked item) show disabled/reason.
- [ ] **C1.5 API/tests:** `POST /api/trips/{id}/review/apply` body `{findingIds[]}` returns revised trip + diff; tests every seeded finding found, false-positive fixture clean, apply updates score/budget, locked fix rejected/disabled, deterministic output snapshot.

### C2. Visible orchestration canvas + Critic loop
- [ ] **C2.1 Workflow SSE schema:** `workflow {stepId, parentId?, agentId, agentName, role, status:"queued"|"running"|"done"|"rejected"|"approved", summary, tools[], elapsedMs?, tokens?, output?}`; JiuwenSwarm adapter maps agent/tool events; Sample deterministic script: Orchestrator → parallel Flights/Stays/Attractions → Itinerary → Budget Critic rejects first over-budget combo (`Over budget by $180 — city tax missing / swap hotel`) → Stays revises → Critic approves → Summary Writer; 250–400ms per step; same events power desktop Activity drawer and canvas.
- [ ] **C2.2 Canvas UI:** nodes + animated edges (Orchestrator → specialists → Itinerary → Critic → Final), status spinner/check/reject badge, elapsed, one-line summary; click node focuses step details; Critic rejection visible with message + return edge + green approval; collapses to strip `5 agents · 1 critic revision · 38s`; mobile vertical/scrollable no overflow; graceful fallback to Activity log when backend lacks workflow events.
- [ ] **C2.3 "How this trip was planned" upgrade:** timeline with workflow steps, critic notes, applied patches, review findings, evidence chips, approval status; opened from Summary.
- [ ] **C2.4 Tests:** SSE fixture replays exact states; canvas renders rejection→revision→approval; node click; collapse/expand; mobile layout; no errors/missing workflow fallback.

### C3. Run metrics & Plan Arena
- [ ] **C3.1 Metrics capture:** `eval_service.record_run()` stores `runs` row per generation/review/replan/arena: mode, agents, tools, elapsedMs, token/cost only if backend reports (`tokensReported`, `costReported`), critic revisions, `jsonValid`, `constraintsMet` (via Checker), schemaVersion; missing values null → UI `—`; never estimate unless labeled estimate and computed from returned token usage.
- [ ] **C3.2 Run strip UI:** completion strip e.g. `Deep Planning · 5 agents · 38.2s · 18.4k tokens · 1 critic revision · Verified JSON` / `Quick Planning · 1 turn · 2.2s · tokens n/a`; links to details.
- [ ] **C3.3 Plan Arena:** `POST /api/travel/arena/stream` body `{brief, modes:["quick","deep"]}`; live mode runs through real paths with health check + timeouts; deterministic demo uses bundled real recorded benchmark fixtures labeled `Replayed benchmark` + `Instant Preview` sample; `GET /api/trips/{id}/arena`; scorecard compare time, agents/tokens, constraints met, budget accuracy, concrete Deep win/miss; `POST /api/trips/{id}/arena/merge` body `{baseRunId, pickByDay}` applies chosen days via Patch Engine revision.
- [ ] **C3.4 Tests:** missing token/cost shows `—`; replay label enforced (`source:"replayed"`); merge produces valid revision/undo; arena endpoint offline fallback doesn't hang; recorded fixtures schema-valid.

---

## 5. Phase D — Booking Inbox

### D1. Documents & extraction
- [ ] **D1.1 API/storage:** `POST /api/trips/{id}/documents` multipart file (`.txt/.md/.eml/.pdf` up to 5 MB) or JSON `{text, filename}`; store file under `data/uploads/{trip_id}/{docId}` + `trip_documents` row; `GET /api/trips/{id}/documents`, `DELETE /api/trips/{id}/documents/{docId}`; local-only privacy note.
- [ ] **D1.2 Redaction & safety:** regex-redact card numbers (13–19 digits with Luhn), CVV/payment fields, passwords before storage excerpt/model call; never store payment credentials; reject >5MB/unsupported with 415/413/422; sanitize filenames; shown "payment details removed" badge.
- [ ] **D1.3 Extraction:**
  - Normalized `Booking` fields from §1.2.1: `type flight|hotel|car|attraction, provider, confirmation, checkIn/out|depart/return, location, price, currency, status:"confirmed"|"selected", sourceDocumentId, confidence`.
  - Deterministic parser templates for bundled sample hotel + flight confirmation text/PDF; structured LLM extraction (Pydantic schema + repair) for arbitrary text/PDF when live available; fallback to deterministic parser if LLM unavailable; fields editable in UI with confidence chips.
  - Malformed/unrecognized doc: 422 `{error:"unrecognized_booking", hint}`; no crash/no partial junk.
- [ ] **D1.4 Sample fixtures:** `fixtures/booking_hotel_arts.txt` (and PDF generated once): Hotel Arts Barcelona, guest 2 adults, **check-in 13 June (plan 12 June)**, check-out 16 June, 3 nights, **total $1,745 incl. tax/fees vs plan $1,680 → +$65**, confirmation `HA-7Q4K2M`, status confirmed. `fixtures/booking_flight_af.txt`: AF-1244 out 12 June 08:30 CDG→BCN, AF-1251 return 16 June 18:45 BCN→CDG, 2 travelers, $640, matches plan.
- [ ] **D1.5 UI:** "Booking Inbox" tab/modal with dropzone + paste area; parsed booking cards with editable fields, confirmation/status/source chip; doc list; redaction note; mobile-friendly; no file leaves machine except structured extraction call (document excerpt only).

### D2. Reconciliation & updates
- [ ] **D2.1 API:** `POST /api/trips/{id}/bookings/reconcile` body `{bookingId?, booking?}`; compares booking vs plan selection/itinerary: date mismatch (check-in/out/night count), price delta, provider/confirmation mismatch, overlap/missing night, unconfirmed plan selection, extra/missing booking; returns conflicts `[{conflictId, type, severity, planned, actual, deltaMoney?, fixable}]` + proposed patch.
- [ ] **D2.2 Apply reconciliation:** "Reconcile" applies patch via Patch Engine: e.g., hotel check-in 12→13 June, nights 4→3, price 1680→1745 (delta +$65), recompute budget/all-in, mark booking `confirmed`, update booking card `Selected → Confirmed` with confirmation `HA-7Q4K2M`, source doc link; flight confirmation marks flights confirmed; undoable revision.
- [ ] **D2.3 Booking cards:** Summary bookings show confirmation number, status chip, source doc, parsed price; skip unbooked selection label remains honest.
- [ ] **D2.4 Tests/guardrail:** paste/drop sample → fields + conflict banner (+$65, off-by-one date/night) → Reconcile → budget/booking card updated, revision/undo; matching flight no conflicts; malformed doc rejects gracefully; payment numbers never in DB/files/responses; missing PDF lib graceful error; zero console errors; mobile modal fits.

---

## 6. Phase E — Today / Live Companion, disruption re-plan, Trip Watch

### E1. Today / Live Trip view
- [ ] **E1.1 Today data:** derived from active TripState + `clock.now()`; `GET /api/trips/{id}/today?at=` returns destination local time, timezone, trip day index, today's items split `done|now|next|upcoming` using times/check-offs, next booking/confirmation codes, remaining budget, weather summary; demo override `?demoDay=2&demoTime=14:00` labeled "Demo clock" so 2027 trip is usable in demo/tests.
- [ ] **E1.2 UI:** "Today" entry on Trip Library/summary; date/time at destination + home; Now/Next card; today timeline with check-offs persisted in trip state (item `doneAt`) + revision; map focuses today's pins (filter); booking/confirmation codes copy; notes; packing progress; phrases shortcut; day switcher chips; mobile-first, no overflow, printable day card (print CSS); past/today entry if date matches.
- [ ] **E1.3 Tests:** clock freeze tests start/mid/end day; check-off persists across reload; demo day override; day switcher updates map/items; mobile no overflow; print view no buttons.

### E2. Disruption-aware day re-plan
- [ ] **E2.1 API:** `POST /api/travel/replan-day/stream` body `{tripId, dayIndex, reason:"rain"|"flight_delay"|"skip_walking"|"cut_cost"|"custom", instruction?, tripState}`; emits steps, proposal patch (day-scoped only + budget delta), `why` explanation; apply via Patch Engine → revision/undo.
- [ ] **E2.2 Deterministic rules (Sample):**
  - `rain` afternoon: Park Güell → Museu Nacional d'Art de Catalunya (indoor), adjust time, −$8, −0.4 km walking, keep timed Sagrada intact; locked outdoor item → conflict alternatives.
  - `flight_delay +2h`: shift arrival/check-in/dinner +2h, mark missed item skipped/rebook option, add note, recalc day durations.
  - `skip_walking/tired`: replace 3.2 km walking tour with taxi + 2 stops / café break, reduce walking ≥2 km, +$18 taxi, keep anchors.
  - `cut_cost`: cheapest low-cost swaps with savings summary; target day savings shown.
  - `custom`: rule fallback or live AI constrained to day ops; unknown → unsupported suggestions.
- [ ] **E2.3 UI "Something changed?"** action on Today/Summary with chips Rain / Flight delay / Skip walking / Cut today's cost / Custom; streaming activity; proposal diff (Park Guell -> CosmoCaixa Science Museum, -$16, indoor, -2.2 km walking); Apply/Discard/Undo updates Today/map/budget/weather.
- [ ] **E2.4 Guardrail/tests:** rain replan changes activity/indoor flag, budget/map update, undo restores; flight delay shifts times; locked item conflict alternatives; mobile no overflow; zero errors.

### E3. Trip Watch + Recovery Playbook
- [ ] **E3.1 Data/scheduler:** `watches` + `trip_events`; in-process asyncio scheduler started at app startup (`watch_service.start()`), configurable interval (default 30 min, `TRIPWISE_WATCH_INTERVAL`), polls Open-Meteo only for active saved trips within **15-day forecast window** (start/end within window; otherwise no fake forecast → status `outside_forecast_window` and note climate normals only); open-meteo failure logs, no alert; per-trip lock/rate limits.
- [ ] **E3.2 Rules:** threshold config in watch settings (precip probability ≥60% during outdoor item time window, temp extremes, high wind); creates event `{type:"weather_rain", severity, title, detail:{source:"open-meteo", sourceUrl, checkedAt, window, probability}, affectedItemIds, options:[recoveryPatch...]}`; dedupe same event per trip/day/type.
- [ ] **E3.3 Recovery options:** 2 options preserving locks/bookings (e.g., `Swap Park Güell to indoor museum (apply)`, `Move Park Güell to Day 3 morning`); each shows cost/time/walking/lock impact; apply via Patch Engine, event → `resolved` with applied revision; history/claim ledger; UI Alerts inbox card with source/timestamp and option buttons; watch on/off toggle.
- [ ] **E3.4 Demo simulated alert:** `POST /api/trips/{id}/watch/simulate` allowed only when sample/preview; creates event through same pipeline labeled **"Simulated alert (demo)"** + `source:"simulated"` (never says live/real timestamp as live); triggers alert card.
- [ ] **E3.5 API/tests:** `GET/POST /api/trips/{id}/watch`, `GET /api/trips/{id}/events`, `POST /api/trips/{id}/events/{eventId}/apply`, `POST .../dismiss`; tests simulated rain alert → recovery applied → event resolved/budget/map update; forecast-window guard blocks out-of-window live alert; dedupe; scheduler off in tests unless enabled; watch toggle persists.

---

## 7. Phase F — Offline Trip Pack, Spend Tracker, Travel Memory

### F1. Offline Trip Pack + `.ics` + PWA
- [ ] **F1.1 Offline pack API:** `POST /api/trips/{id}/offline-pack` returns HTML attachment (`Content-Disposition: tripwise-{trip}.html`) self-contained with inline CSS/JS/state JSON — **no external fonts/CDNs/tile requests**; works on `file://` airplane mode; includes Today/day cards, times, notes, confirmation codes, booking contacts, phrases, packing check-offs, item check-offs, spend quick-add + remaining budget, notes saved to embedded localStorage key; inline SVG schematic map from lat/lng (no tiles); "Open in maps" external links optional only when online; print styles; label "Offline snapshot {date}".
- [ ] **F1.2 `.ics` calendar export:** `GET /api/trips/{id}/calendar.ics` (text/calendar; RFC5545, CRLF, UTC or TZID, UID, SUMMARY, LOCATION, DTSTART/DTEND, DESCRIPTION): flights, hotel check-in/out, timed itinerary items, car pickup/return; validate with ical parser in tests; include `?download=1`.
- [ ] **F1.3 Booking/packing tracker:** per-trip packing check-offs keyed `tripId` (store in TripState/revision), booking confirmations/notes/links on booking cards, printable summary.
- [ ] **F1.4 PWA (optional alongside offline pack):** `manifest.webmanifest` (name, icons, theme), service worker caching app shell/static (`?v=` cache name versioned, cleanup old caches on activate), active trip snapshot cached, offline banner `Offline — showing saved trip`, graceful retry when back online, no SW in local file; offline fallback for landing/summary/day/phrases/packing.
- [ ] **F1.5 Tests:** Playwright offline mode loads cached trip + offline banner; downloaded pack opened via `file://` offline shows trip/check-offs/expense/remaining budget/SVG map; `.ics` parsed events counts/times; no external requests in pack (assert request interceptor zero network); pack size reasonable (<2MB).

### F2. Spend Tracker / Budget Copilot
- [ ] **F2.1 Data/API:** `expenses` table/expense schema `{id, tripId, amount, currency, amountBase, category, note, spentAt}`; `GET /api/trips/{id}/expenses`, `POST`, `PATCH /api/trips/{id}/expenses/{expenseId}`, `DELETE`; `POST /api/trips/{id}/expenses/quick-add` body `{text}` accepts patterns: `Dinner €48 for two, taxi €14`, `$25 museum`, `coffee 4.50 EUR`; regex parse amounts/currency/categories; cached FX conversion to trip currency (live FX if available, otherwise cached/fallback label); optional LLM fallback only if live available; returns created expenses + remaining budget.
- [ ] **F2.2 Accounting model:** explicit definitions in `services/spend_service.py` and UI legend: `planned` selected+onsite, `prepaid` booked/category totals, `actual` expenses; avoid double-count: display `planned vs actual`, `remaining daily allowance`, `end-of-trip forecast` (actual run-rate + remaining planned), category bars; never subtract prepaid twice; budget strip in Summary/Today/offline pack.
- [ ] **F2.3 Suggestions:** rules + Patch Engine: if forecast over budget, suggest low-cost swaps (`Swap tomorrow's paid museum for free walking tour → finish $120 under`), show diff/apply; CSV export `GET /api/trips/{id}/expenses.csv`.
- [ ] **F2.4 UI/tests:** quick-add input with examples, category chips, editable/delete expenses, totals match budget math, CSV download, offline pack spend log sync only in pack local state; tests parse currency variants/FX fallback/accounting no double count/CSV/suggestions valid patch.

### F3. Travel Memory (inspectable local profile)
- [ ] **F3.1 Store/API:** `profile_memories` seeded sample: `avoid_rental_car` (prefer trains/taxis), `no_activities_before_0930`, `walkable_neighborhoods`, `vegetarian_friendly_dining`; fields `{id, key, value, sourceTripId, confidence, userEdited, enabled}`; `GET /api/memories`, `POST`, `PATCH /api/memories/{id}`, `DELETE`; no sensitive trait inference; user-editable text; opt-in toggle.
- [ ] **F3.2 UI & application:** "For you" panel in Trip Library/Settings with toggle/edit/delete, source trip label, confidence; memory chips in wizard ("Prefilled because…") when defaults applied; merge rules into default preferences/prompts (`avoid car` hides/skips car suggestion, `no activities before 09:30` adjusts new itinerary start); post-trip debrief modal asks confirm before adding any memory; deleting/disabling immediately stops application.
- [ ] **F3.3 Tests:** memory applied to new trip defaults/itinerary; disable/delete stops application; no auto-add without confirm; API validation; no sensitive attributes seeded.

---

## 8. Phase G — Tradeoff Interrupts ("Ask me before you commit")

- [ ] **G1.1 Protocol:** SSE `decision.request {id, tripId, prompt, options:[{id,label,impacts:{money,time,walkingKm,note}}], timeoutSec, defaultOptionId}` emitted mid-stream; in-memory `DecisionRegistry` maps pending id → `asyncio.Future`; `POST /api/travel/decision` `{id, choiceId}` resolves and resumes same stream; timeout picks `defaultOptionId` and logs `timed_out`; disconnect cancels with safe default; concurrency safe per stream; max 2 gates per run (`decisionCount` cap).
- [ ] **G1.2 Deterministic gates (Sample):**
  - Gate `FLIGHT-BUDGET`: nonstop saves 5h but +$240 → would be $80 over budget: options `Nonstop + trim hotel` / `1-stop + keep hotel` / `Raise budget to $3,480`; each option produces a scoped Patch via Patch Engine after choice.
  - Gate `TICKET-PARK`: timed Sagrada ticket $104 vs free park morning; option impacts cost/time/walking; second gate only if first fired; never >2 questions.
  - JiuwenSwarm adapter maps gateway interactive question events if supported; else TripWise orchestration layer owns pause/resume.
- [ ] **G1.3 UI:** decision card in activity/chat area with prompt, option cards + quantified impacts, choose button; loading/paused state; chosen option recorded in revision history/plan ledger (`decision` event); mobile accessible + keyboard; timeout visibly selects default.
- [ ] **G1.4 Tests:** endpoint pauses until choice; resume returns final patch; timeout chooses default; invalid id 404/409; concurrent decisions isolated; >2 gate attempt blocked; Preview scripted gates use same protocol; zero console errors.

---

## 9. Phase H — Supporting features

### H1. Scenario comparison + budget optimizer
- [ ] **H1.1 API/data:** `POST /api/travel/scenarios` or `/stream` `{tripId, tripState}` returns 3 variants `Value | Balanced | Experience` with `variantId, label, allInCost, budgetDelta, pace, hotelClass, highlights[], healthScore, patch`; Sample builds deterministic variants from base trip via Patch Engine builders (Value: Casa Fuster + compact car + free walking; Balanced: base trimmed under budget; Experience: Hotel Arts + nonstop + extra Girona); live modes use AI schema + validator; no fake prices.
- [ ] **H1.2 UI:** compare cards with all-in cost, pace, hotel class, highlights, health; "Choose this" applies variant patch via Patch Engine (revision/undo); budget slider + toggles (`Fit under $X`, faster flights, boutique, no car) recalculate using deterministic rules and show suggested swaps; mobile horizontal scroll/snap; tests each variant valid patch, choose applies/undo, slider clamps, no negative balance, zero errors.

### H2. Ground Truth Claim Ledger ("Verify trip")
- [ ] **H2.1 API/UI:** `GET /api/trips/{id}/claims` groups claims; `POST /api/trips/{id}/claims/recheck` refreshes live weather/FX/geocode claims; Coverage % = verified/material claims; ledger drawer lists material claims with value, source type (`live|official|estimate|unknown`), source link, checkedAt, method; filters `All / Grounded numbers only / Estimates`; provenance chips on Summary cards + "Why this?" popover; re-check changed claims after edit; claim status cannot say verified without URL+timestamp (enforced server-side).
- [ ] **H2.2 Tests:** coverage math fixture; no verified without URL/timestamp; offline sample snapshot works; re-check updates checkedAt; UI filter/chips; zero errors.

### H3. Trip Simulator ("Run the trip")
- [ ] **H3.1 API/service:** `POST /api/travel/simulate-day` `{tripId, tripState, dayIndex}` returns `{timeline:[{t,lat,lng,itemId,phase}], conflicts:[findings], estimates:{travelMethod, speedKmh, bufferMin}}`; deterministic kinematic simulation along itinerary distances; Checker rules for overlap/travel/opening/slot (seeded Day 2 Sagrada→Park Güell conflict: arrive 16:20 vs slot 16:00 etc.); transparent estimated transit/hours labels.
- [ ] **H3.2 UI:** in Summary/Itinerary "Simulate day" opens player: animate marker along route (Leaflet polyline or map pin), scrub timeline/speed, day selector; conflict cards at affected times; "Fix Day" applies selected fixes via Patch Engine preserving timed tickets where possible (revision/undo); mobile playable/no overflow; tests sim output deterministic, seeded conflict appears, fix updates itinerary/budget, undo, labels not fake live.

### H4. Read-only companion share (optional, low priority)
- [ ] **H4.1 API/page:** `POST /api/trips/{id}/share` creates token (`shares` table), `GET /s/{token}` renders read-only live snapshot responsive trip page (no edit controls, no API keys, show "Updated {time}" and expiry/revoke); `DELETE /api/trips/{id}/share/{token}` revokes → 404; copy share link; no group voting/social scope.
- [ ] **H4.2 Tests:** token unguessable, revoke works, read-only no mutation endpoints, expired/invalid 404, no secrets in page, mobile render.

### H5. Executive evaluation strip
- [ ] **H5.1 Eval service/API:** automatically evaluate each run: `jsonValid`, `budgetArithmeticValid`, `coordsResolvable`, `openingDaySanity`, `retries`, `criticRevisions`, `latencyMs`, `tokens/cost (if reported)`, `constraintsMet`; store in `runs.metrics_json`; `GET /api/evals?mode=&limit=` + CSV; dashboard table per mode with seed fixture runs for fresh demo; label live/replayed/sample distinctly; no invented numbers.
- [ ] **H5.2 Tests:** fixture eval calculations; missing data `—`; CSV columns; replay labels; UI table renders; zero errors.

---

## 10. Phase I — Demo package, docs, tests, Definition of Done

### I1. Executive demo script (≈4 minutes)
- [ ] **I1.1 Pre-demo:** preload rich `sample_barcelona_costa_brava` (5 days, 2 travelers, $3,400, seeded issues); pre-open hotel confirmation fixture and offline pack on phone/second tab; server running fresh DB; deterministic Preview path; clear cache-busted media.
- [ ] **I1.2 Script:**
  - `0:00–0:20` Open on loaded trip summary, not wizard: "Last time TripWise wrote a plan. Today it keeps the plan correct and alive."
  - `0:20–1:00` **Trip Review Board:** stress-test → 5 lanes with evidence → apply 4 safe fixes → budget under cap, missed slot fixed, score up.
  - `1:00–1:40` **Re-plan Copilot:** lock hotel + Sagrada → "Make Day 2 kid-friendly under $250" → diff (−$, walking, buffer) → Apply → Undo.
  - `1:40–2:20` **Booking Inbox:** drop/paste hotel confirmation → off-by-one date/night + $65 gap → Reconcile → Confirmed booking + updated budget.
  - `2:20–3:05` **Trip Watch / disruption:** turn Watch on → labeled demo rain alert Day 2 Park Güell → two recovery options with impacts → Apply → map/budget update + resolved history.
  - `3:05–3:35` **Take it with you:** export/open offline pack in airplane mode on phone → Today/next stop/confirmation/SVG schematic map → check off ticket → log "taxi €14" → remaining budget.
  - `3:35–4:00` **Close:** "How this trip was planned" timeline: planner → reviewer agents → applied patches → reconciled confirmation → watch recovery; metrics/evidence strip; "Models propose, deterministic tools verify, guardrails enforce — local-first."
  - Backup if time/feature issue: swap Watch or Booking order; never exceed 4 min; show Spend/Memory/Scenarios only on questions.
- [ ] **I1.3 Demo QA:** rehearse with network disabled (Preview/Sample all flagship flows), with API key absent, after browser storage clear; no console errors; verify timing; backup recorded video.

### I2. README, media, docs
- [ ] **I2.1 README features/copy:** add new capabilities concisely; keep existing layout/structure and responsive `<picture>` media; update captions only where needed; describe simulated/demo labels honestly; quickstart unchanged.
- [ ] **I2.2 Media:** refresh desktop + mobile screenshots/video for new flows using new versioned filenames/queries (cache-busting); keep 1308×888 framed desktop style; mobile native 390px portraits; verify all local links.
  - **Mobile tour contract:** must be a complete, smooth walkthrough — intro → first screen (Travelers) → Budget → Preferences → Destinations → Flights → Hotels → Car Rental → Attractions → Itinerary → Summary (all sections) → outro. Start on the first screen, show every step sequentially with visible cursor clicks/smooth scrolling, no skipped screens, no jump cuts/flicker, portrait frame that fits phone viewport; desktop tour follows the same full sequence.
  - **Mobile README media contract:** hero SVG has separate raised walking trail/attractions vs car road; architecture diagram shows FastAPI forking to 3 parallel engines; summary phone shot shows map + daily itinerary together (not map-only or budget-only) in a frame that fits the screen.
- [ ] **I2.3 Docs:** keep this plan local/internal (untracked or remove before public release; history retains); update `README` API/table if endpoints change.

### I3. Tests & guardrail matrix
- [ ] **I3.1 Pytest:** store/migrations/export-import; Patch Engine all ops/locks/rejections/undo/transactions; Checker each rule + clean fixture; schemas/grounding; replan intents; review findings/apply; booking parse/reconcile/redaction; watch window/simulated alert/recovery; offline HTML no external requests; ICS parser; expenses parser/accounting; memories; scenarios; claims; simulator; decisions timeout/concurrency; arena metrics/replay; share; evals.
- [ ] **I3.2 `scripts/ux_guardrail.py`:** add desktop + mobile flows for Re-plan (chips/diff/locks/apply/undo), Review Board (findings/lanes/apply fixes), canvas (reject→approve/collapse), Booking Inbox (paste/drop/reconcile), Today/replan-day/watch alert/apply, Offline pack, Spend quick-add, Memory toggle, Tradeoffs, Scenarios, Claim Ledger, Simulator, Arena/evals; desktop 1440×920 + mobile 390×844 no overflow; zero console/page errors; zero 4xx/5xx; screenshots.
- [ ] **I3.3 Final verification:** `pytest` all pass; guardrail 0 failures; network-off/API-key-off fallback check; cache-bust `?v=` bump; README links check; clean tree/commits pushed; plan doc status documented.

### I4. Definition of Done (per capability)
- [ ] Every feature has: backend/data contract + deterministic Sample path + valid live path/fallback + labeled provenance/simulation + mobile/desktop UI + pytest + guardrail + docs/demo script + zero regression in existing flows.
- [ ] Managers see at least 3 never-before capabilities: Re-plan Copilot with locks/diff/undo; Trip Review Board with evidence + one-click fixes; Booking Inbox reconciliation; plus live-trip recovery/offline/spend/memory/scenarios/tradeoffs as supporting proofs.
- [ ] All core scenarios work with no API key/gateway/network (Preview/Sample); simulated/replayed/estimated data clearly labeled; no fake live claims.
- [ ] Shared engines power every mutation/check; all tests + guardrail green; mobile clean; README/media refreshed.

---

## 11. Feature coverage map (every proposed feature → section)
- [ ] SQLite Trip Library + revisions/undo → **A1, A2**
- [ ] Editable plan + locks → **A2**
- [ ] Trip Patch Engine → **A3** (used by B, C, D, E, F, G, H)
- [ ] Checker / Evidence Kernel → **A4** (used by C, E, H)
- [ ] Strict AI validation + provenance chips → **A5**
- [ ] Settings/connections/privacy → **A6**
- [ ] Re-plan Copilot + diff/apply/undo → **B**
- [ ] Trip Review Board + fixes → **C1**
- [ ] Orchestration canvas + Critic loop + "How planned" → **C2**
- [ ] Run metrics + run strip + Plan Arena + merge → **C3**
- [ ] Booking Inbox + redaction + reconciliation → **D**
- [ ] Today / Live Companion → **E1**
- [ ] Disruption re-plan ("Something changed?") → **E2**
- [ ] Trip Watch + Recovery Playbook + simulated alert → **E3**
- [ ] Offline Trip Pack + `.ics` + PWA + packing tracker → **F1**
- [ ] Spend Tracker / Budget Copilot → **F2**
- [ ] Travel Memory → **F3**
- [ ] Tradeoff Interrupts → **G**
- [ ] Scenario compare + budget optimizer → **H1**
- [ ] Claim Ledger ("Verify trip") → **H2**
- [ ] Trip Simulator + Fix Day → **H3**
- [ ] Read-only companion share (optional) → **H4**
- [ ] Executive evaluation strip → **H5**
- [ ] Demo script, README/media, tests/guardrail, DoD → **I**

---

## 12. Leftovers after 2.0 + next major version (TripWise 3.0) — saved 2026-12-15

### 12.1 Leftovers to finish in current codebase
- [ ] **Single canonical trip state (wizard rewrite):** wizard still stores legacy `S` and mirrors via `canonicalStateFromLegacy` / `legacySnapshot`; finish canonical-first flow so rendered trip, budget, patch history and saved library share one source of truth (removes whole class of mismatches).
- [ ] **Cross-city data hygiene:** block Barcelona sample hotel/coordinates in non-Barcelona Patch Engine swaps (done in this slice) and repair saved mismatched trips at startup (done in this slice); add regression tests.
- [ ] **One demo only:** Instant Preview (2-day Paris-Barcelona) and My Trips 5-day Barcelona & Costa Brava demo duplicate the same pitch; decide ONE visible demo (or make Instant Preview open the 5-day demo) to stop confusing users.
- [ ] **Screenshots/README freshness:** old wizard screenshots still show pre-split/old labels in places; refresh after UI label changes; keep README plain, short and jargon-free for first-time readers.
- [ ] **Guardrail labels:** update `scripts/ux_guardrail.py` expected tool strip names (`Check trip` after rename) and run full desktop + mobile guardrail again.
- [ ] **Live planning validation:** validate model-generated hotel names/coordinates against the selected destination before saving; quick/deep results still rely on model estimates (must stay labeled as estimates).
- [ ] **Destination-aware deterministic fallbacks:** sample-specific Barcelona fix ops in checker/replan/scenarios must stay gated to sample/Barcelona trips (continue auditing).
- [ ] **Secrets at rest:** OpenJIUWEN key, SMTP password, webhook token are stored plaintext in SQLite; add OS keychain/encryption option and never expose masked values.
- [ ] **Security baseline for public hosting:** optional login/password gate (this slice adds HTTP Basic auth via env), CORS restriction option, rate limiting for `/api`, safer `/health` payload.
- [ ] **Tests/quality:** expand pytest around migrations, auth, deployment config, and rerun UX guardrail; keep docs/PRODUCT-WOW-* untracked.

### 12.2 Big bets for TripWise 3.0 (next major version)
1. **Real prices, availability and provider links** — connect flight/hotel/car/attraction providers (e.g. Amadeus/Kiwi/Skyscanner/Booking/Expedia/Tiqets partner APIs) so plans show live quotes, availability, deep links and price provenance instead of model estimates. Start with a provider abstraction + cached quotes + "live vs estimate" badges; booking/payments later (partner contracts, legal/tax).
2. **Live trip companion during travel** — flight status/delays/gate changes, weather/transit/traffic alerts, calendar + email/booking sync, push notifications on phone, offline maps/navigation, automatic day recovery suggestions. Current Watch only checks Open-Meteo rain inside 15 days.
3. **Optional accounts, cloud sync and group trips** — multi-device sync, family/friends co-planning, voting on options/scenarios, shared budget and expense splitting ("who owes whom"), comments/activity feed, permissions. Keep local-first mode and make cloud opt-in.
4. **Mobile/desktop product packaging** — native-feeling mobile app or installable desktop app: push notifications, offline maps, ticket wallet, quick access to bookings; auto-updates and one-click installer.
5. **Automated booking & payments** — only after provider links + accounts; partner checkout/affiliate first, in-app payment later (PCI, refunds, support, fraud, compliance).
6. **Localization & accessibility** — multi-language UI, localized dates/currencies/units, RTL, screen-reader/keyboard audits, larger touch targets; multiple currencies in canonical state (currently USD assumptions in mapping).
7. **Personalization & smarter planning** — richer travel profile, learned preferences across trips, budget/style personalization, explainable plan revisions, optional local/offline model mode, reusable trip templates and multi-city/round-the-world planning.
8. **Platform & ecosystem** — plugin/provider SDK, import from email/PDF/calendar, public API/webhooks, trip export to other tools, analytics/quality dashboard (evals) for planning accuracy and user outcomes.

### 12.3 Suggested order of execution
- Phase 1 (NOW): finish leftovers (canonical state, demo consolidation, security/deploy readiness, tests/guardrail).
- Phase 2: provider abstraction + live prices/availability/links with clear live/estimate badges.
- Phase 3: live trip companion (flight status, notifications, calendar/mail sync, offline maps).
- Phase 4: optional accounts/cloud sync + group collaboration/expense split.
- Phase 5: localization/accessibility + packaging + booking/payments partnership.

### 12.4 Deployment & public hosting plan (GitHub-ready)
- **Constraint:** GitHub Pages is static-only — cannot run FastAPI/SQLite/SSE. Use GitHub repo + Actions + container hosting (Render/Railway/Fly.io/Azure Container Apps/Cloud Run/VPS) or GitHub Codespaces for temporary demos only.
- **Assets added:** `Dockerfile` healthcheck, `docker-compose.yml` with named volume `/app/data`, `.github/workflows/docker-publish.yml` to build/push `ghcr.io/<owner>/tripwise`, `render.yaml` blueprint with disk + health path, `docs/DEPLOYMENT.md`.
- **Required hosting setup:** persistent volume for `data/tripwise.db` + uploads; env secrets (`OPENJIUWEN_API_KEY`, SMTP/webhook, `TRIPWISE_ACCESS_PASSWORD`); HTTPS; single replica for watch poller; long request/SSE timeouts; health check `/health`; optional sample-only mode without key.
- **Security gate before public URL:** enable `TRIPWISE_ACCESS_PASSWORD` (HTTP Basic auth, `/health` and read-only `/s/{token}` remain public), change default user, restrict CORS if needed, never commit `.env`.
- **Acceptance:** `docker compose up --build` works locally with volume persistence; unauthenticated `/` prompts for login while `/health` is 200; CI publishes image; deploy doc explains Render/Fly/VPS steps and backup (`Settings → backup` / volume snapshot).

### 12.5 What is still missing for a truly full 3.0 plan (added 2026-12-15)
The 8 big bets above are the product direction; a complete 3.0 plan also needs these workstreams:
1. **Privacy, security & compliance** — GDPR/CCPA-style export/delete, consent for email/calendar access, OAuth scope minimisation, encryption at rest/in transit, PII redaction beyond cards (passports, addresses, phone), audit log, data residency, vulnerability disclosure, abuse/rate limits.
2. **Reliability & observability** — error tracking, structured logs/metrics/traces, uptime checks, provider timeout/retry/circuit-breaker rules, clear degraded states when live providers fail, backup/restore drills, status page, token/cost budgets per user.
3. **Architecture & data evolution** — canonical schema v3 + migrations, multi-currency and time-zone correctness, provider quote cache with expiry, offline sync/conflict resolution (delta sync / CRDT), idempotent booking/document ingestion, stable IDs across providers.
4. **Provider & partnership strategy** — exact flight/hotel/car/ticket/transit/maps/weather/email/calendar providers, ToS/licensing, cost per call, caching policy, affiliate vs booking model, fallback provider chain, sandbox/test fixtures.
5. **Travel coverage gaps** — visas/entry rules/passport validity, travel advisories and emergency contacts, multi-city/open-jaw/one-way trips, trains/buses/ferries, accessibility needs, dietary/medical constraints, insurance, tax/fee breakdown, seasonality/crowds, carbon footprint.
6. **Planning quality & optimisation** — deterministic route/time solver, real opening hours and travel times, budget optimiser under constraints, multi-city sequencing, explainable changes, benchmark/eval datasets measuring plan accuracy and user satisfaction.
7. **Business model & AI cost controls** — free local mode vs paid hosted tier, bring-your-own key vs managed key, usage quotas, model routing/caching, cost ceilings, affiliate revenue, licensing of the open-source repo.
8. **UX, distribution & growth** — first-run onboarding/templates, in-app feedback, email-forwarding address for confirmations, browser clipper/extension, app-store packaging, import/export compatibility, localisation rollout, accessibility audit.
9. **Engineering release pipeline** — CI must run pytest + UX guardrail + security/dependency scanning (not just Docker publish), staging environment, feature flags, rollback plan, versioned API, migration tests and loading/performance tests.
10. **Support & operations** — in-app help, backup/restore docs, account deletion, migration path local → cloud, incident runbook, customer feedback loop and analytics privacy controls.

### 12.6 Decisions to lock before building the 3.0 phases
- Target user: solo traveller, families/groups, or travel agents/teams?
- Business model: fully open-source local tool, freemium hosted, or B2B/agency?
- Primary platform: web app, mobile app, desktop app, or PWA first?
- Local-first vs cloud stance: optional sync only, or cloud-default accounts?
- Languages/markets: English + Russian + Hebrew (RTL) + Simplified Chinese (zh-CN), decided 2026-12-15.
- Provider partners/API budgets and whether real booking/payments are in scope.
- AI data policy: which providers receive trip data, BYO-key default, local-model support.

---

## 13. TripWise 3.0 — Full product & delivery plan (2026-12-15)

### 13.1 Vision, users and principles
**Vision:** one trustworthy place to plan, check, book, share and live through a trip — usable offline on one computer, optionally synced across devices and travelling companions.

**Primary users**
- Solo/couple/family traveller planning a multi-day trip (primary).
- Small group of friends/family co-planning and sharing costs.
- Power traveller / travel organiser who wants saved preferences and repeatable workflows.
- (Secondary, later) travel agent / small agency needing client-ready plans.

**Principles**
1. Honest data: live prices are labelled live with source + timestamp; estimates are labelled estimates; never invent live quotes, availability or bookings.
2. Local-first by default: everything core works without account, cloud or key; cloud sync and accounts are opt-in.
3. One canonical trip state drives UI, checks, patches, exports, offline pack and sync.
4. Every mutation is validated, revisioned and undoable.
5. Plain language first: simple default screens, advanced tools tucked away, no internal jargon.
6. Privacy by design: minimal data sent to AI/providers, redaction, explicit consent, export/delete always available.
7. Graceful degradation: if a provider/AI/network fails, core planning, saved trips and offline pack still work.

**Non-goals for 3.0 initial release:** full OTA checkout/payment (affiliate/deep-link first), corporate travel policy engine, visa application processing, social network feed.

### 13.2 Decisions and default assumptions
| Decision | Recommended default | Alternative |
|---|---|---|
| Target segment first | solo/couple/family traveller (LOCKED) | groups/agents first |
| Business model | open-source local app + optional paid hosted plan later (LOCKED) | fully free / B2B |
| Primary platform | responsive web/PWA first, mobile shell later (LOCKED) | native mobile first |
| Cloud stance | local-first, opt-in account + sync; accounts/cloud YES in 3.0 (LOCKED) | cloud-default |
| Launch languages | English base + Russian, Hebrew (RTL), Simplified Chinese next (LOCKED) | all at once |
| Live data | provider abstraction; NO personal provider keys now -> honest estimates/free public data until keys added (LOCKED) | bundled single vendor |
| Booking/payments | affiliate/deep links first, checkout later (LOCKED) | partner checkout early |
| AI data policy | BYO key default; managed key later with explicit opt-in (LOCKED) | managed only |
| License | MIT open source (LOCKED) | Apache-2.0 / proprietary |
| Hosting | Render configs ready; owner has no accounts yet -> prepare only until account created (LOCKED) | VPS/Fly.io |
| Budget/timeline | no fixed budget -> low-cost default (local/free, Render minimal, AI BYO key, provider APIs deferred); ~8-month 3.0 calendar flexible (LOCKED) | funded team |

If product owner does not choose otherwise, Phase 1–4 assume these defaults.

#### 13.2.1 Owner decisions locked 2026-12-15
- **One demo:** the rich 5-day **Barcelona & Costa Brava** demo is the single visible demo; the old 2-day Instant Preview is retired from user-facing UI in P1-4 and kept only as deterministic sample/test fixture where needed.
- **Live provider keys:** owner has none now. Ship provider framework/cache + honest "estimate / not configured" states and free public data (Open-Meteo, OSM, FX) first; real adapters activate when keys/accounts exist. Never fake live prices.
- **Hosting:** Render chosen; configs live in `render.yaml`/README/DEPLOYMENT. Owner has no hosting logins yet, so no live deploy until owner creates Render account and connects repo; keep local Docker path as primary.
- **Business/license:** MIT License (LICENSE file added); optional paid hosted tier later, BYO model key default.
- **Accounts/cloud:** YES in 3.0 (P4): Postgres + email magic-link auth, local-first optional sync, invites/roles/voting/expense split.
- **Languages:** English base + Russian, Hebrew (RTL), Simplified Chinese (zh-CN) in P5; UI copy must avoid idioms/jargon that translate badly.
- **Budget/timeline:** no fixed budget/timeline. Default low-cost: local dev free, Render minimal paid instance only when deploying with disk, AI via owner's key, paid provider APIs deferred until owner decides. Calendar in 15.8 is a flexible estimate.

### 13.3 Target architecture (3.0)
- **Client:** existing vanilla JS SPA (zero build) + PWA service worker; optional Capacitor/Tauri wrapper later for store/desktop packaging.
- **Server:** FastAPI on port 3025; SSE streaming; single process for background pollers; optional worker process for provider refresh/notifications.
- **Canonical storage:** SQLite local file `data/tripwise.db`; schema v3 with migrations; optional PostgreSQL for cloud sync deployment (repository layer abstracted).
- **Canonical model:** `TripState` v3 becomes the only source of truth; legacy `S` is deprecated and removed once wizard/rendering read/write canonical directly; legacy snapshot import stays for existing trips.
- **Provider layer:** `services/providers/` with adapters: `flights`, `hotels`, `cars`, `attractions`, `weather`, `fx`, `geocode`, `routing/transit`; each returns normalized quotes with `sourceType(live|estimate|unavailable)`, `provider`, `quoteId`, `fetchedAt`, `expiresAt`, `deepLink`, `price`, `currency`, `conditions`. Cache table with TTL; no provider call in Sample/Instant Preview mode.
- **AI layer:** model router (Quick/Deep/JiuwenSwarm; optional managed key/BYO key), strict JSON validation, prompt versioning, eval harness, token/cost metering and caps; AI never invents provider data — it may only propose actions on validated data.
- **Auth/cloud (optional):** email magic-link or OAuth; sessions; per-user trips owned/shared via roles (`owner`, `editor`, `viewer`); invite links; sync endpoint with revision-based conflict detection; local export/import remains complete.
- **Notifications:** background poller (single instance/lock), outbox table with retries; channels in-app, email SMTP, webhook push, mobile push later; user-configurable quiet hours.
- **Observability:** structured JSON logs, request IDs, `/metrics` optional, error tracking hook (Sentry-compatible DSN env), provider latency/error counters, cost ledger per trip/user.
- **Security:** optional HTTP Basic gate (already added) → full auth for cloud; secret encryption/keychain; rate limiting; CSRF/same-site cookies; strict CORS configurable; dependency and container scanning in CI.

### 13.4 Workstreams — scope, deliverables, acceptance

#### WS1 — Canonical trip state & wizard rewrite (finish leftover)
- Scope: wizard renders/edits canonical `TripState` through a JS store bridge only; remove dual writes; define currency per trip; normalize dates/nights; direct patch preview in wizard; migrate existing saved trips and localStorage/URL snapshots.
- Deliverables: canonical state adapter API, rewritten 10 wizard screens, migration tests for old snapshots, demo consolidation to ONE visible demo, screenshot refresh.
- Acceptance: creating/editing/saving a new trip produces identical canonical state and budget from wizard and Manage tools; no legacy fields needed; all existing trip tests + guardrail pass; cross-city mismatch impossible (guard exists).

#### WS2 — Live prices, availability and provider links (first big 3.0 value)
- Scope: provider adapter layer + at least one flight and one hotel provider live if keys provided; attraction/car providers optional; quote cache TTL; price provenance & “fetched at” timestamps; refresh quotes per item; affiliate/deep-link URLs; fallback to clearly labelled estimates when no key/provider; provider settings/health in Settings.
- Deliverables: `ProviderQuote` schema, `provider_quotes` table/cache, endpoints `POST /api/trips/{id}/quotes/refresh`, `GET /api/trips/{id}/quotes`, normalized UI badges + “Check live price” action, `.env` provider keys, sample fixtures/mock provider for tests.
- Acceptance: with provider key, refresh stores live quote with provider/source/timestamp/url and UI shows live badge + price; without key/offline, estimates remain labelled estimates and nothing claims live; cached responses avoid duplicate costs; tests use recorded fixtures (no live network in pytest).

#### WS3 — Live trip companion
- Scope: flight status adapter (delay/gate/terminal) + manual confirmation fallback; weather/transit alerts beyond rain; calendar export + subscribe, optional Google/Outlook/Apple calendar OAuth read; email-forwarding/IMAP import of confirmations (with consent + redaction); push notifications (PWA Web Push / wrapper); offline vector maps fallback (schematic + cached tiles where licensed); day recovery remains patch/revision/undo.
- Deliverables: `flight_status` adapter, push subscription storage + sender, calendar sync connector (read-only), email ingestion worker, notification outbox with retry, Today modal timeline refresh.
- Acceptance: simulated flight delay creates labelled alert + recovery options; push subscription receives test notification; email forwarding parses confirmation with redaction; offline mode still shows saved trip and contacts; no duplicate alerts across restarts.

#### WS4 — Optional accounts, cloud sync and group trips
- Scope: opt-in account (email magic link or OAuth), encrypted auth sessions, cloud DB option (Postgres) or hosted SQLite for single-user; local→cloud migration wizard; sync protocol with revision conflict detection and offline queue; trip sharing by link (read-only existing) + invite collaborators; roles owner/editor/viewer; comments/activity; group voting on selected options/scenarios; shared expense ledger with split calculation (“who owes whom”), settle-up summary.
- Deliverables: `users`, `sessions`, `trip_members`, `trip_invites`, `trip_comments`, `trip_votes`, `expense_shares` tables; REST endpoints; UI in Manage trip → Share & people; local-mode unchanged when unauthenticated cloud is disabled.
- Acceptance: two test users co-edit one trip via invites with role enforcement; offline edits sync without lost updates (conflict surfaced); votes create revision only after owner/editor approval; expense split totals match; local user can export/delete cloud data.

#### WS5 — Mobile / desktop packaging
- Scope: PWA install polish (offline shell, update prompt, iOS safe areas), Web Push, then Capacitor/Tauri wrapper for app stores/desktop with native notifications, share-target, document scanner (camera→OCR), local calendar/contacts permissions; offline map tiles optional.
- Deliverables: wrapper project or build scripts, store metadata/privacy policy, deep links, crash reporting; keep browser version first-class.
- Acceptance: installable app passes smoke flow: plan/demo load offline, scan confirmation with OCR, push alert, reopen state; browser tests/guardrail remain green.

#### WS6 — Booking & payments (later phase)
- Scope: affiliate/deep-link handoff for flights/hotels/cars/tickets; optional partner checkout only after legal/tax/PCI review; booking confirmation ingestion reconciliation; refunds/cancellation links; no storage of full card data (tokenized PSP only).
- Deliverables: provider deep links, affiliate tracking config, audit of external purchases, legal pages, PSP integration design doc (Stripe/partner), support runbook.
- Acceptance: deep link opens provider with selected dates/guests; user-marked “booked” reconciliation updates trip; no card data stored in TripWise; compliance checklist signed.

#### WS7 — Localization, accessibility, multi-currency, units
- Scope: i18n framework (EN + RU + ES + HE/RTL next), locale-aware dates/number/currency/timezones, metric/imperial, localized content phrases, accessibility audit (WCAG 2.1 AA: keyboard, focus, contrast, screen readers, 44px targets), translated provider/error messages, trip currency conversion display.
- Deliverables: translation catalogues, locale switch in Settings, RTL CSS support, automated a11y checks (axe/Playwright), multi-currency canonical fields + display rates.
- Acceptance: full core flow in two languages with no clipped/overflow at 390px and 1440px; keyboard-only journey passes; zero critical axe violations; currency totals reconcile per currency.

#### WS8 — Planning quality, optimization, personalization, evals
- Scope: deterministic schedule/route feasibility solver (opening hours, travel times from provider/routing, day length limits), budget optimizer under constraints, multi-city/open-jaw sequencing, seasonality/crowds guidance, carbon estimate, personalized ranking from opt-in memory, explainable diff rationale, benchmark eval set + regression scores, user feedback loop.
- Deliverables: `optimizer_service`, eval dataset + scoring dashboard/CSV, prompt/schema versions, confidence/evidence in UI.
- Acceptance: benchmark suite runs offline deterministic; optimizer improves or preserves feasibility on fixture trips; every AI suggestion validated; eval metrics tracked per release.

#### WS9 — Travel coverage content
- Scope: entry/visa/passport validity checklist (source-linked, disclaimer), travel advisories & emergency contacts (embassy/local emergency numbers in offline pack), insurance reminders, accessibility/dietary/medical constraints, taxes/fees breakdown, trains/buses/ferries, multi-city and one-way trips, pet travel basics.
- Deliverables: content sources/adapters with last-checked dates and disclaimer, UI sections in trip details/offline pack, tests for provenance labels.
- Acceptance: destination-specific info shown only for matching destination/country; all external facts carry source + checked date; warnings clearly say “check official sources”.

#### WS10 — Privacy, security, compliance
- Scope: full data export/delete (local + cloud), consent flows for email/calendar/provider connections, OAuth scope minimization, DPIA-style data map, encryption at rest for secrets (keychain/env; cloud KMS), PII redaction extended to passports/addresses/phones, audit log for cloud actions, rate limiting, vulnerability disclosure, dependency/container scanning, backups with restore test.
- Deliverables: privacy policy/terms, security checklist, export/delete endpoints, consent records, backup/restore tests.
- Acceptance: user can export and delete all data; secrets not stored plaintext in cloud; security scan passes; restore drill succeeds; share links revocable/expirable.

#### WS11 — Reliability, observability, operations
- Scope: structured logs with request IDs, error tracking env hook, provider health/timeout/retry/circuit breaker, graceful degraded UI, outbox retries, background job single-leader lock, status/health details (public minimal), cost/token ledger, backup cron/snapshot docs, incident runbook.
- Deliverables: logging/metrics helper, health watchdog tests, degradation tests with mocked failing providers, restore drill script.
- Acceptance: provider outage shows clear fallback and recovers without crash; no duplicate notifications on restart; logs/metrics identify failing provider; backup restore verified.

#### WS12 — Business model, distribution, growth and support
- Scope: open-source license + hosted plan definition, pricing page/quota enforcement, BYO-key vs managed key, affiliate revenue tracking, onboarding/templates, email-forwarding address, browser clipper/extension, import/export compatibility, in-app feedback, docs/help, support runbook.
- Deliverables: business model doc, licensing file, quota middleware for hosted mode, onboarding seeds/templates, feedback capture, support docs.
- Acceptance: free local mode has no account/paywall; hosted limits enforced cleanly with clear messaging; new user completes first trip from a template in <5 minutes; support can reproduce issues from redacted diagnostics.

### 13.5 Data model additions (schema v3)
- `TripState` v3: `currency`, `timezone`, `quotes[]` references, `members` (cloud only), `sourceMode`, `schemaVersion`; keep compatibility fields while legacy import supported.
- New tables: `provider_quotes(id, trip_id, item_ref, provider, source_type, price, currency, quote_id, deep_link, fetched_at, expires_at, raw_json)`; `users`, `sessions`, `trip_members`, `trip_invites`, `trip_comments`, `trip_votes`, `expense_shares`, `push_subscriptions`, `notification_outbox`, `audit_log`, `cost_ledger`, `sync_changes` (cloud).
- Migrations: idempotent SQL migrations keyed by `schema_meta.schema_version`; automatic backup before migration; tests for upgrade from v2 DB fixture.

### 13.6 Milestones, estimates and exit criteria
| Phase | Weeks | Contents | Exit criteria |
|---|---|---|---|
| P0 Hardening (mostly done) | 1 | cross-city hotel guard + repair, auth gate, Docker/compose/GHCR/Render, docs, tests 93 pass | deployable container with login + persistent volume |
| P1 Finish core leftovers | 2–4 | canonical wizard state, one demo, guardrail green, screenshots/README refresh, security baseline (CORS/rate limits/secrets) | no legacy S writes; guardrail 0 failures; one demo |
| P2 Live prices | 5–9 | provider abstraction, 1 flight + 1 hotel provider, quotes cache/TTL, live badges, fixtures, Settings provider health | live quotes labelled + persisted + tested with fixtures |
| P3 Live companion | 10–15 | flight status, push, calendar/email ingestion, outbox retries, offline maps fallback | alerts + recovery + forwarding tested; offline still works |
| P4 Accounts/cloud/groups | 16–23 | auth, sync, invites/roles, comments, voting, expense split, migration local→cloud | 2-user collaboration acceptance passes; local mode intact |
| P5 Packaging/localization/a11y | 24–29 | wrapper builds, i18n EN+RU+ES, a11y audit, multi-currency/units | 2 locales + keyboard/screen-reader checks pass |
| P6 Booking/affiliate + travel coverage | 30–36 | deep links/affiliate, entry/advisory content, trains/transit, optimizer/evals | affiliate links live; travel info source-linked; eval baseline |

### 13.7 Risks and mitigations
- Provider access/cost/ToS uncertainty → start with affiliate/deep links and cached low-call APIs; keep provider interface pluggable; sample fixtures.
- AI hallucinations/cost → strict schemas, patch validation, quote data only from providers, token budgets, evals, deterministic fallbacks.
- Cloud complexity/security → opt-in sync, reuse local export/import, phase after live value; security audit before public accounts.
- Scope explosion → each phase ships independently; local-first remains shippable at every point.
- Legal/regulatory (payments, privacy, travel advice) → affiliate first, disclaimers + source links, privacy/terms before hosted accounts, legal review before payments.

### 13.8 Non-functional requirements
- Performance: first trip view <2s cached, check <2s deterministic, SSE first token <1s; provider refresh async with timeout <=10s each.
- Reliability: core local flows work offline; provider failure degrades to labelled estimates; backups restorable.
- Accessibility: WCAG 2.1 AA target, mobile 390px no overflow, 44px touch targets.
- Privacy: no trip data sent to AI/provider without configured key/consent; payment data never stored.
- Portability: Docker + volume; export/import JSON; DB migration automatic with backup.
- Cost: per-trip AI/provider cost tracked; hard caps configurable.

### 13.9 Definition of Done for 3.0
- Every workstream has backend/data contract, tests (pytest + fixtures), UI states with plain labels, docs, migration path, and no fake live claims.
- Full pytest + UX guardrail + container smoke test + migration test in CI are green.
- Local-first mode without accounts/key still works end-to-end for sample/estimates/offline.
- Public hosted mode has login, persistent data, secret handling, privacy export/delete and documented deploy/rollback.
- README, deployment docs, screenshots and in-app help updated; plan/spec statuses synced.

### 13.10 Status tracker
- [x] P0 hardening: cross-city hotel guard + repair; optional Basic auth; Docker/compose/GHCR/Render; DEPLOYMENT.md; tests 93 pass (commit 65d6b9f). Free Render demo option: `render-free.yaml` (plan free, no disk, no paid resources) and `docs/RENDER-FREE.md` manual Web Service steps with honest ephemeral-data limits; paid persistent `render.yaml` kept separate; static tests (tests 173 pass).
- [x] P1-6 security baseline: same-origin CORS default with `TRIPWISE_CORS_ORIGINS` allowlist, minimal public `/health` + protected `/api/health/detail`, in-memory rate limiting (`TRIPWISE_RATE_LIMIT_PER_MIN`, stricter sensitive buckets), security headers + optional HSTS; tests 94 pass.
- [x] P2-1/P2-2/P2-5 (foundation): pluggable provider adapter registry, `Quote` normalization (live-only, valid http(s) deep link, expiry TTL), `provider_quotes` table/cache, `GET /api/trips/{id}/quotes` + `POST /api/trips/{id}/quotes/refresh` with `provider_not_configured` honest errors and failure-preserves-last-live behavior; fixture tests (tests 97 pass, no live network). Real vendor adapters/keys remain for P2-3/P2-4.
- [x] P1-4 demo consolidation: welcome `Preview a finished trip` now opens the rich 5-day Barcelona & Costa Brava demo (`previewFinishedTrip` -> `loadRichDemoTrip`); My Trips Load 5-day demo opens the same single rich dataset; 2-day sample engine kept only as deterministic test/settings sample mode. Guardrail wizard flows call `startInstantPreview()` directly; Playwright smoke confirms welcome CTA lands on rich Overview with zero errors.
- [x] P1-1 canonical JS `TripStore` API: `capture/get/set/validate/subscribe/ensureBackend/previewPatch/applyPatch/undo`; client-side canonical validation (dates, budget, travelers, duplicate item ids, negative prices, cross-city Barcelona hotel/coords guard); cached server trip hydrated on restore; guardrail verifies validate/set/subscribe/cross-city rejection and preview patch. Playwright smoke: preview returns `status:"preview"`, zero console errors.
- [~] P1-2 canonical write path (in progress): Change My Trip now creates backend trips and applies/undoes validated patches through `TripStore` (`ensureBackend`/`applyPatch`/`undo`); Playwright smoke verified apply revision 2 (+$1 onsite) and undo revision 3 restoring original total, zero console errors.
- [~] P1-2 first wizard screens (input draft): `TripStore.getInput/syncInputFromLegacy/updateInput/updateFromBind` holds canonical Travelers/Budget/Preferences draft (travelers, origin, childAges, specialNeeds, budget total/currency/dates/flexibility, preferences interests/style/priority), mirrors to legacy `S` for existing summary/context code, and survives sample/restore sync. Travelers, Budget and Preferences renderers now read from `TripStore.getInput()`; input bindings, interest/style/priority/flexibility handlers write through `TripStore`. Playwright verified input -> TripStore update -> legacy mirror with zero console errors.
- [~] P1-2 result selections: `TripStore.getSelections/setSelection/syncSelectionsFromLegacy` now holds canonical destination/flight/hotel/car/attraction selections with range validation; Destinations, Flights, Hotels, Car Rental and Attractions renderers read selections from TripStore and select via `selectDestination/selectFlight/selectHotel/selectCar/toggleAttraction` helpers (write-through + legacy mirror). Playwright wizard flow verified destination 0, flight 0, hotel 0, car 0, attraction [0] in both TripStore and legacy S with zero console errors. Remaining: option-list data arrays and Your Trip/Itinerary renderers still read legacy S; then remove dual writes.
- [x] P1-5a full UX guardrail green: desktop + mobile + skip + settings + v2 tools + rich demo flows = 0 failures (97.6s); fixed Travelers sample reset (blur change event race) and made Claim Ledger honest for legacy Instant Preview (2 attraction claims -> 5 rows; sample_v2 keeps 6/1 verified).
- [x] P1-5b README screenshots refreshed: recaptured current-UI Instant Preview desktop+mobile views of Overview map/budget, Daily itinerary + bookings/Trip health, Good to know + phrases, and refreshed destinations/itinerary screenshots; README cache-bust `?v=6`/`?v=2`; old Summary chips/old UI no longer shown.
- [~] P4-1 account auth foundation (backend): `users`, `magic_links`, `sessions` tables; `POST /api/auth/magic-link` (email validated, 15-min one-time token, sent via configured SMTP or local dev token), `POST /api/auth/verify` (HttpOnly SameSite cookie, 30 days), `GET /api/auth/me`, `POST /api/auth/logout`, `DELETE /api/auth/account`; tests cover one-time link, expiry, validation, SMTP delivery without token leak, logout and account delete (tests 99 pass).
- [x] P4-1 account UI: Settings now has an optional Account section: email field, Send sign-in link, sign-in code field, Sign in, signed-in state with Sign out / Delete account; local mode shows the one-time code right in Settings when email is not configured. Playwright verified full flow (send link -> code prefilled -> signed in as ui-test@example.com -> delete account) with zero console errors. Remaining P4: optional require-login enforcement, cloud sync/Postgres, comments/voting, expense splitting.
- [~] P4-5 invites/roles backend: `trip_members` + `trip_invites` tables; owner/editor/viewer roles; signed-in user creates 7-day email invite (email via SMTP when configured, otherwise local one-time code), invited email accepts, owner changes role/removes member; first inviter becomes owner for local trips; permission checks tested (non-owner 403, wrong email 403, expired/reused 404, owner cannot be removed, role owner rejected). UI for members/invites next (tests 101 pass).
- [x] P4-5 trip group UI: Settings now has a Trip group section: members with roles, Invite email + Can edit/Can view, Invite to this trip (shows local one-time code when SMTP not configured), pending invites, Invite code + Accept invite, owner role change/remove. Playwright verified owner signs in -> invites friend -> friend signs in with code -> joins as editor, member list shows both, zero console errors. Remaining P4: shared cloud sync/Postgres, comments/voting, expense splitting.
- [~] P4-7 shared expense splitting: expenses gain `paidBy` + `splitWith` (migration adds columns to existing DB); `GET /api/trips/{id}/expenses/split` computes per-person balances and minimal settle-up suggestions in USD from trip members + shared expenses; expense create/update accepts payer/split list with validation; Spend Tracker modal shows "Shared expenses — who owes whom" with amount/note/paid-by/split checkboxes, Add & split, balances and "X pays Y: $N" lines. Test covers 3-person math (alice +60, bob -15, carol -45 -> carol pays alice 45, bob pays alice 15), personal update removal, validation (tests 102 pass). Remaining: voting/comments, cloud sync/Postgres, currency snapshot per expense UI.
- [x] P4-6 comments & group voting: `trip_comments` + `trip_votes` tables; members can post comments, delete own (owner can delete any), see activity; one vote per person per topic updates on change, results show counts, unique leader or tie; Settings Trip group now shows Comments and Group vote panels (topic, choice, Save vote, live list/leader/tie). Backend tests + Playwright flow verified owner comment/vote, friend joins, sees comment, votes opposite => tie; zero console errors, tests 104 pass.
- [x] P4-6 vote -> plan action: first signed-in participant on a trip with no members yet becomes owner when commenting/voting (same local-first rule as invites). If a unique winning vote topic is `plan`/`scenario`/`which plan` and choice is Value/Balanced/Experience, owner/editor sees "Apply winning plan: X" button; applying uses Scenario Compare Patch Engine revision, refreshes Overview and group message. Playwright verified vote plan Balanced -> apply -> hotel Hotel Arts becomes Casa Fuster with zero console errors.
- [~] P4-4 sync protocol backend: `GET /api/trips/{id}/sync?sinceSeq=N` returns current revision + change list since N + member role; `POST /api/trips/{id}/sync` {baseRevisionSeq, state} saves new revision or returns 409 `sync_conflict` with server revision/state; signed-in owner/editor required, first sync bootstraps owner, viewers forbidden; tests cover pull, push, stale conflict, retry, invalid state, viewer 403 (tests 105 pass).
- [x] P4-4 sync UI + offline queue: Settings now has "Sync between devices": shows current version, Sync now; network failure queues state in localStorage and auto-uploads on `online`; conflict (another device changed first) shows clear message + "Load latest version (vN)" button that restores server state and revision. Playwright verified sync -> v2, simulated other-device edit -> conflict notice + Load latest -> v3, zero unexpected console errors. Remaining: Postgres repository/cloud deployment, real-time push sync.
- [~] P2-6 Live prices card UI: Manage trip now shows a "Live prices" card with Refresh live prices button and honest states: with no provider keys it says "Live prices are not configured yet — showing estimates only..." and keeps estimates; cached live quotes (when a provider is configured later) show item/provider/Live price/currency amount; provider failure keeps estimates. Playwright verified not-configured state with zero console errors. Remaining P2-3/P2-4 real flight/hotel adapters (need provider keys), Settings provider health/cost counters.
- [~] P3-1 manual flight status fallback: `flight_status` table + GET/PUT `/api/trips/{id}/flight-status` (status on_time/delayed/cancelled/gate_changed, delay 0–1440, gate, terminal, note, source manual, updatedAt); changing status logs an in-app notification (clearly entered by you, not airline feed). Today modal now has Flight status card: current status line, status/delay/gate/terminal inputs, Save flight status. Backend test + Playwright verified delayed 45 min / Gate B12 saved with zero console errors (tests 106 pass). Remaining P3: live flight-status provider adapter, email forwarding, calendar OAuth, push subscriptions, offline map tiles.
- [x] P3-2 notification outbox: `notification_outbox` table; email/webhook deliveries queued with dedupe key per trip/event/channel and retried with backoff 60s/5m/30m/2h max 4 attempts; in-app stays immediate; success/failure notification rows logged per attempt; watch poller processes due retries. Test covers failure -> pending, not-due skip, duplicate event dedupe, retry success -> sent + attempts, independent events (tests 107 pass). Also hardened with single-leader DB lease lock (`worker_locks`, atomic acquire/expiry/release), per-row delivery claims (`claimed_by`/`claimed_until` lease 120s, cleared on completion, expired claims recovered after worker crash, unexpected worker errors release claim for later retry), and `process_outbox` returns [] while another leader holds the lock; tests cover lock blocking/expiry/owner-safe release, leader skip + release after processing, crashed-worker claim recovery without duplicates, foreign claim skip (tests 151 pass).
- [~] P6-2 Before you go checklist (general, source-linked): Overview "Good to know" now includes a Before you go card (destination name in title) with general checklist: passport/visa (IATA Travel Centre), travel advisories (UK FCDO), health (CDC Travelers' Health), insurance/emergency + 112 reminder; no invented country facts, explicit "confirm with official sources" disclaimer. Offline Pack HTML includes same checklist. Playwright verified card appears on rich demo Overview with zero console errors; offline pack tests pass. Remaining P6-2: destination-specific entry/advisory content via official adapters with checked dates, embassy contacts by country. Curated destination-specific official sources added: `services/travel_info_service.py` maps destinations to 16 countries with checked date (2026-12-15), official UK FCDO advisory, CDC Travelers' Health, official tourism board and IATA entry links plus local emergency numbers and embassy hint; unknown destinations get honest general-links fallback (no invented profile). GET `/api/travel-info?destination=...`; Before you go card loads destination-specific links async with offline fallback message; offline pack includes self-contained Official sources section (Spain/Hungary verified, unknown fallback). Tests cover Spain/Hungary/unknown + other countries, API response, offline pack links/no external subresources, UI hooks (tests 164 pass). Playwright verified Barcelona overview shows Official sources for Spain links/emergency, zero errors. Remaining: add more countries, embassy-specific pages instead of generic hint, periodic review reminders for curated URLs.
- [~] P3-5 inbound booking email: `trip_inbound_tokens` table; signed-in GET `/api/trips/{id}/inbound-token` (private per-trip token), rotate endpoint invalidates old code; unauthenticated-by-cookie POST `/api/inbound/email/{token}` ingests text and base64 attachments (PDF/EML/images) through Booking Inbox parser + redaction, logs "Confirmation email received" notification, rejects malformed email/unknown token. Settings Trip group shows private forwarding address, New forwarding code, paste-email textarea + Import forwarded email with parsed result. Backend + Playwright verified Hotel Arts HA-7Q4K2M $1745 parsed, zero console errors (tests 108 pass). Remaining: real inbound mail provider/SMTP-to-webhook bridge and auto-open parsed booking in Booking Inbox flow.
- [~] P3-3 Web Push: `push_subscriptions` table; per-trip subscribe/unsubscribe/status/test endpoints; auto-generated VAPID P-256 keys (or env `TRIPWISE_VAPID_PUBLIC_KEY`/`TRIPWISE_VAPID_PRIVATE_KEY`), ES256 VAPID JWT auth header, aes128gcm payload encryption per RFC 8291/8188; push channel added to notification outbox with dedupe/retry and expired 404/410 subscriptions removed automatically. Service worker `push` + `notificationclick` handlers. Settings Notifications now has Browser push notifications block (status line for this browser/permission/devices count, Enable browser push, Disable on this browser, Send test push); Today alerts line shows Browser push on/not configured. Tests verify VAPID signature + decrypted payload, subscribe/unsubscribe validation, 410 cleanup, outbox dedupe (tests 111 pass). Playwright verified status/subscribe/test failure messaging and honest browser-incognito denial; real push endpoint delivery needs HTTPS non-incognito browser + push service. Remaining: multi-device subscription management UI polish, Safari/iOS install guidance, VAPID key rotation.
- [~] P3-6 offline map fallback: Trip map now switches to an inline schematic route drawn from saved coordinates when offline, when Leaflet is unavailable, or after 5 tile load errors — with honest notice "Showing a schematic route from your saved coordinates — not live map tiles", per-day colored route lines + numbered pins, day chips/caption still filter the schematic, "Try live map again" button and "Open in OpenStreetMap when online" link; online/offline events re-init the map and no tile requests are attempted while offline (tiles are not bulk-cached, respecting OSM tile policy). Offline Pack schematic SVG now also connects each day's stops with route polylines. Playwright verified blocked tiles -> fallback, Day 2 filter (5 pins), offline note and zero new tile requests; offline pack test asserts no external tile URLs. Remaining: opt-in cached tiles via license-safe provider for true offline map tiles.
- [~] P3-4 calendar connector (local + read-only feed): `.ics` export now includes X-WR-CALNAME, X-WR-CALDESC, REFRESH-INTERVAL PT6H and X-PUBLISHED-TTL; per-trip unguessable read-only calendar link (`trip_calendar_tokens`, GET/POST rotate `/api/trips/{id}/calendar-token`, public token feed `/api/calendar/{token}.ics`, rotate revokes old link). Calendar sync modal in Trip Tools: paste/load `.ics`, parser unfolds lines, matches events to confirmed hotel/flight/car by confirmation or flight number, creates pending proposals (`calendar_matches`) showing current → proposed times (hotel check-in/out, flight depart/arrive/return, car pickup/return), nothing edits the trip until Apply; Apply checks base revision, saves canonical selection times with revision diff, marks match applied (no double-apply); Dismiss leaves trip unchanged; identical re-imports don't duplicate pending rows. UI also shows/copies read-only link and "New link". Tests cover feed token/headers/rotate, matching/apply/stale/edit isolation/folded lines/no-change (tests 114 pass); Playwright verified Flight AF-1244 08:30→09:45 & 10:20→11:30 applied, server state updated, zero console errors. Remaining: read-only Google/Outlook OAuth adapters (need provider credentials), auto-refreshing external calendar import, calendar connection list UI. Calendar connections added: `trip_calendar_connections` table; GET/POST/DELETE `/trips/{id}/calendar/connections` and POST `.../{conn_id}/sync`; read-only .ics URL validation blocks non-http(s), localhost/loopback/private/link-local/.local/.internal addresses unless `TRIPWISE_CALENDAR_ALLOW_LOCAL=1`; feed fetch (8s timeout, redirects, 1 MB cap, User-Agent) -> import_ics matched proposals; connection records name, autoRefresh, lastFetchedAt, lastStatus ok/error, lastError, lastEvents, lastMatches; failures stored without crashing; `sync_due_connections(max_age_minutes=360)` refreshes stale auto-refresh feeds and is called by the watch poller. Calendar sync modal now has Calendar connections (list with last check/events/new matches, Sync now, Remove, name/URL/auto-refresh Add & fetch, result line; form values preserved across reload). Tests cover add/sync/list/delete, URL/private-address blocking + opt-in local, fetch failure recording/retry, due-only auto refresh, UI hooks (tests 159 pass). Playwright verified add connection -> row, Sync now, Remove with mocked fetch responses, zero console errors. Remaining: read-only Google/Outlook OAuth adapters (need provider credentials), and scheduled cloud polling for serverless deployments.
- [x] P3-7 Today/companion integration: saved manual flight status now drives the day re-plan — delayed 45 min shows a delay banner with "Re-plan this day" button and the flight-delay proposal shifts next stops by the saved minutes (default still ~2 hours; explicit delay override and invalid fallback tested), cancelled shows recovery wording. Transit note per day (`trip_day_notes`, PUT `/api/trips/{id}/today/note`, max 500 chars, returned in Today payload) editable in Today modal; Apply day change / Apply recovery show an Undo banner that calls `/trips/{id}/undo` and restores plan/times. Tests: flight delay minutes + wording + explicit/invalid overrides, per-day transit note save/update/cap/validation, alert -> recovery apply -> undo restores plan, day-replan apply -> undo (tests 117 pass); Playwright verified desktop flow (note saved, delayed 45 banner, proposal ~45 minutes, apply -> times changed, undo -> times restored) and mobile 390px no overflow in Today modal, zero console errors.
- [x] P6-1 booking handoff + affiliate config: Manage trip "Book with provider" card lists selected hotel/flight/car with prefilled search/deep links (hotel dates/guests/children/rooms/currency; flight route/date/return/travelers/flight number; car pickup/dates) and click endpoints `/api/trips/{id}/booking-links/{kind}/go` redirect (302, no-store, handoff id header) after writing local audit row (`booking_handoffs`, search params only, no card fields). Settings → Booking partner tags (`affiliate_hotel_tag`/`affiliate_flight_tag`/`affiliate_car_tag`, env override supported) append partner tags (Booking aid, flight utm_campaign) and switch disclosure to "may earn a commission"; blank shows honest "not adding a partner tracking tag". Legal/ops checklist in docs/AFFILIATE-CHECKLIST.md. Tests cover links/params, tags via settings and env override, blank clearing, redirects + audit no-card-data, unknown/missing selection 404 (tests 121 pass). Playwright verified 3 rows, saved hotel tag → aid in URL + commission disclosure, provider popup opened and audit row logged, mobile 390 no overflow, zero console errors.
- [~] P5-3 i18n framework: `static/js/i18n.js` with English base + Русский, עברית (RTL) and 简体中文 catalogs (owner-locked languages; Spanish not included), `t(key, fallback)`, localStorage locale persistence, document lang/dir + RTL class/CSS scaffold, static `data-i18n`/`data-i18n-title` translation, `setLocale()` live switch without reload (re-renders current screen and Settings), Intl helpers `formatLocaleDate`/`formatLocaleNumber`/`formatLocaleCurrency`. Settings → Language selector + live date/number/currency format preview. Translated core flows so far: header/chrome, stepper phase labels, Travelers welcome step, Overview/Manage trip tabs + Manage heading/back button, Settings title + Language/Account/Notifications/Data/Trip group/partner tags/units headings, feedback button/modal labels, Trip Tools card title/sub and all tool buttons, Today modal titles/chips/travel legs/transit note/flight status/undo-discard, Optimize plan modal heading/intro/buttons, Multi-city modal heading/intro/labels/type options/feasible badge/estimate card titles, Book with provider card title/sub/CTA, Live prices heading/refresh button. Static coverage test added for catalogs/helpers (tests 145 pass). Playwright verified en→ru→he(rtl)→zh live switch, persistence after reload, Russian demo flow (tabs/manage heading) and locale formatting, zero console errors. Further coverage: Budget step and Preferences step headings/fields/fx note/buttons are translated; AI prompt builder accepts optional language (ru/he/zh) and instructs user-facing text values to be written in that language while keeping JSON keys (routers/travel.py TravelRequest.language -> build_system_prompt); translated README files README-RU.md / README-HE.md / README-ZH.md with language links and real locale screenshots in docs/screenshots/locale-ru.png, locale-he.png, locale-zh.png were added; static test checks translated READMEs/language links/real PNG screenshots (tests 171 pass). Remaining: some detailed help/error/toast strings, summary card labels and AI sample-mode text may still be English; full RTL visual pass. Also translated Overview navigation/card headings (Map, Itinerary, Budget, Good to know, Bookings, Your bookings, Trip map, Budget breakdown, Trip health, tools strip labels) and full Before you go card content (intro, 4 bullets with links, loading, official sources prefix, emergency label, offline fallback) in RU/HE/ZH; static and Playwright checks updated (tests 174 pass).
- [x] P5-6 localized Help center + translated docs: header Help button opens Help center modal with 7 plain-language sections (start, Today, offline, calendar/booking/prices, safe plan changes, languages/currency/units, accounts/privacy) and language chips (English/Русский/עברית/中文) that switch locale + re-render help immediately; RTL works for Hebrew; accessible modal title/focus/Escape; added to offline shell CACHE and i18n keys for help button/title. Translated docs/HELP.md, HELP-RU.md, HELP-HE.md, HELP-ZH.md each with 7 sections and cross-links. Static tests check 28 help sections (7?4 locales), docs headings/links, SW/i18n wiring (tests 147 pass). Playwright verified Help button, 7 sections, language chip switching en?ru?he(rtl)?zh with translated titles/headings/header button, mobile 390 no overflow, Escape closes, zero console errors. Remaining: translated README/help screenshots and locale guardrail screenshot pass. Completed with translated READMEs (README-RU.md, README-HE.md, README-ZH.md with language switcher links from main README) and real UI screenshots in docs/screenshots/locale-ru.png, locale-he.png, locale-zh.png embedded in each translated README.
- [x] P6-5 offline eval benchmark + local feedback: deterministic `services/benchmark_service.py` with 9 pure fixture cases (budget reconcile, destination hotel safety, rain replan determinism, flight-delay minutes shift, payment redaction, live-quote normalization rejecting estimates, .ics parse, offline schematic no external tiles, i18n locales+RTL) producing JSON + CSV; CLI `scripts/eval_benchmark.py` with `--baseline docs/EVAL-BASELINE.json`, `--min-score`, `--update-baseline`, exit 2 on score/ case regression; committed baseline score 100. Local feedback table `user_feedback` + POST/GET/DELETE `/api/feedback` (rating useful/not_useful, message capped 2000, optional trip, local summary usefulRate, trip delete clears reference); Manage trip Trip Tools "Send feedback" modal with translated labels (EN/RU/HE/ZH), stores only locally. Tests cover benchmark determinism/baseline pass/CSV, regression detection + CLI exit codes, feedback validation/summary/delete/trip-delete behavior (tests 124 pass); Playwright verified modal send -> saved count 1, Russian button/title, zero console errors. Docs in docs/EVALS.md.
- [x] P5-4 accessibility pass: added localized Skip to main content link targeting `#mainContent` (tabindex -1), global `:focus-visible` outline, `prefers-reduced-motion` CSS + confetti guard, footer links 44px touch height, mobile/coarse-pointer 44px min-height for buttons/tabs/chips, descriptive alt text on summary flight/hotel/car/activity thumbnails, aria-label on Today transit note textarea. Verified modal focus trap (Tab stays inside after 25 tabs), Escape closes and returns focus to opener, skip link receives first Tab and jumps focus to main content. Playwright DOM audit across welcome/overview/manage/settings/today/feedback: zero unnamed controls (Leaflet map tiles are decorative third-party alt="" images); mobile 390 Manage has 0 flagged small targets and no overflow. Static invariants test added (tests 127 pass). Remaining: wire axe-core automated check into CI, manual screen-reader pass, contrast audit of all cards/themes. Completed with vendored axe-core 4.10.2 + `scripts/a11y_audit.py` (Playwright, offline, 11 screens: welcome, demo overview/manage, Today, Calendar sync, Feedback, Optimizer, Multi-city, Settings, Help, mobile 390 Manage; WCAG 2.1 A/AA tags; fails on serious+ by default). Fixed the only two serious findings: budget progressbar now has aria-label/aria-valuetext; itinerary list row no longer nests interactive buttons inside role=button ? the map badge is now a real focusable button with aria-label (row keeps click convenience). Audit now reports 0 violations across all 11 screens at minor+ impact; static test covers script/vendor/fixes (tests 152 pass). Wired into automated checks: `.github/workflows/quality-gate.yml` runs pytest, offline benchmark gate, Playwright axe audit (`--max-impact moderate`), two-user E2E and load sanity; local `scripts/release_check.py [--browser]` runs the same sequence. Manual screen-reader checklist added to `docs/ACCESSIBILITY.md`; locale switch announces the new language through an aria-live sr-only region. Remaining optional: actual manual screen-reader walkthrough on NVDA/VoiceOver/TalkBack.
- [x] P5-1 PWA polish: service worker no longer force-activates mid-session; `SKIP_WAITING` message + waiting-worker detection shows "A new version of TripWise is ready. Refresh?" banner whose Refresh button activates the waiting worker and reloads on controllerchange. Install flow: captures `beforeinstallprompt`, shows header "Install app" button (hidden until browser offers install), calls prompt/userChoice, hides + toast on appinstalled. Offline shell CORE expanded with i18n/price quotes/before-you-go/booking links/feedback/phase renderers (install also discovers all cache-busted assets from index; Playwright cache showed 112 entries incl. pwa.js/i18n.js). Safe-area insets for app/header/footer/offline/update banners. Verified offline: open demo -> active snapshot saved -> go offline & reload -> cached shell restores last trip summary with offline banner and zero page errors; simulated install prompt shows button + call; update banner rendered. Static PWA tests added (tests 129 pass). Remaining: Lighthouse PWA score run, iOS Add-to-Home-Screen guidance copy.
- [x] P6-4 route-order + budget optimizer: `services/optimizer_service.py` deterministic previews. Route optimizer finds contiguous flexible blocks (sight/activity/food, unlocked & unbooked, with coordinates), brute-forces <=6 stops / greedy otherwise with deterministic id tie-break, reorders stops among unchanged time windows using new `reorder_items` patch op, explains before ? after sequence + estimated km saved, labels distance as straight-line estimate, respects locked days/items/booked stops. Budget optimizer finds overage from checker budget summary, greedily removes optional paid selected attractions (highest cost first, skipping attractions whose matching itinerary stop is locked/booked) using new `remove_attraction` patch op, reports savings and new remaining, returns no_change when within budget or not enough optional stops. Both validate via patch_engine.preview_patch, apply through existing `/patches/apply`, are undoable, and show in Trip Tools ? Optimize plan modal (day selector, Check route order, Check budget trims, explainable before/after rows with chips, Apply change / Discard, Apply result). Tests: deterministic route proposal + preview/apply/undo + time-window preservation + distance non-increase, locked day/locked item rejection, budget trim savings/fit/undo, no-change within budget/all optional locked, remove_attraction missing (tests 133 pass). Playwright verified Day 2 route proposal saved 2.58 km ? applied (order changed, time windows same), budget trimmed Sagrada + Camp Nou saving USD 196 ? applied, remaining attractions correct, zero console errors.
- [~] P6-3 routing/transit adapter layer: `services/routing_service.py` with live adapter registry (`register_adapter`, `clear_adapters`, `list_adapters`), modes walk/transit/bus/rail/ferry/drive, labelled straight-line fallback estimates (`sourceType: estimate`, `sourceLabel: "Estimate (straight-line distance)"`, note not live traffic/schedules), live route validation/normalization (`sourceType: live`, provider, checkedAt, `Live route via <name>`), adapter exceptions fall back to estimate with `fallbackReason`. `checker.travel_minutes` now uses routing adapter; SCHEDULE-OVERLAP detail/evidence labels live travel (`live_api`) vs estimate (`estimate`). `today_service.get_today` includes day legs (mode defaults to driving when car selected else transit); `GET /api/routing/status` reports liveConfigured/providers/supportedModes. Today modal shows "Getting around today" with each leg (from ? to, km, ~min, mode, Live/Estimate badge), total, and honest estimates-only caption. Tests: estimate modes/labels/today legs, live fixture adapter used + schedule warning live_api evidence + cleared fallback, broken adapter fallback (tests 136 pass). Playwright verified Day 2 Today shows 4 legs with Estimate badges, mobile 390 no overflow, zero console errors. Remaining: wire a real OSRM/public-transit/rail/ferry provider to the adapter and add timetable-aware schedule warnings.
- [~] P5-5 multi-currency + units: `services/currency_service.py` offline reference FX snapshot (USD base, EUR/GBP/ILS/JPY/CNY/INR/KRW/SGD/AED, asOf 2026-12-01, explicitly labelled not live FX), display-string code normalization (`EUR (?)` ? EUR), convert(); `GET /api/currency/snapshot`. `checker.compute_budget_summary` now normalizes each provider amount (flight/hotel/car/attraction currency) to the trip budget currency using the snapshot, accepts display-string currencies, and reconciles totalBudget/allIn/remaining in trip currency (sample USD unchanged; EUR and mixed-currency tests). `spend_service` uses the full snapshot rate table and parses JPY/EUR/USD/etc codes (expense base remains USD for shared splits). Settings ? Distance units (Metric km / Imperial mi) persists `unit_system` via settings PUT and localStorage; `formatDistanceKm` used in Today legs and optimizer distance chips; Budget step shows honest offline FX snapshot note. Tests: snapshot/normalization/convert, EUR + mixed currency budget reconcile, spend full rates, settings persistence + UI hooks (tests 140 pass). Playwright verified budget FX note, Today legs switch 2.18 km ? 1.35 mi after choosing Imperial, unit saved, zero errors. Client-side normalization added: helpers.js mirrors the same offline FX snapshot (`FX_SNAPSHOT`, `_normalizeCcy`, `_convertCcy`); `computeBudget()` converts flight/hotel/car/attraction/itinerary provider amounts (and rich-budget components via rb.currency) into the trip budget currency; `trip_store.js` canonical mapping now derives `tripCcy` from the selected budget currency instead of hardcoding USD in selections/state (tests 152 pass). Expenses now use the trip's budget/base currency (`amount_base` converted from the expense currency to trip currency using the active snapshot; split_summary returns that currency; CSV header `amount_base_<currency>`; Spend Tracker cards/shared section display via fmtMoney with trip currency). Optional live FX refresh: `POST /api/currency/refresh` fetches the free currency-api USD feed, saves timestamped snapshot in settings (`fx_snapshot`, asOf, live flag); failures/incomplete feeds keep the saved/offline snapshot; snapshot endpoint serves saved live or offline; helpers.js `applyFxSnapshot` + Settings ? Exchange rates Refresh button update client conversion and show source/date. Tests cover EUR-base expenses/update/split/CSV, mocked live refresh + conversion + failure fallback, UI hooks (tests 155 pass). Remaining: live FX refresh with timestamp, expense base currency per trip (shared split math still USD), and converting every client-side budget card/price badge to the normalized trip-currency view.
- [~] P6-6 multi-city / open-jaw / one-way planner: `services/multicity_service.py` deterministic feasibility checks (origin, trip type round_trip/open_jaw/one_way, open-jaw requires differing return city, 2?8 city stays, valid ascending dates, no overlaps, consecutive city change, ?60 days) with clear per-field issues; transport legs estimated from built-in city coordinates + straight-line factor (rail <600 km else flight, labelled Estimate, timings rough), unknown city leg labelled "Estimate unavailable" instead of invented data; seasonality/crowds buckets by month (Peak summer/Holiday peak/Shoulder/Lower season) with rough-estimate notes; carbon total/perTraveler/breakdown using average emission factors labelled Estimate. Saved plans table `trip_multicity`; endpoints POST `/api/multicity/plan`, GET/POST/DELETE `/api/trips/{id}/multicity` (infeasible save 422 with issues, unknown trip 404). Trip Tools ? Multi-city plan modal: origin/trip type/return city, 2?8 city stay rows with add/remove, Check plan, feasible badge or issue list, transport legs with Estimate badges, Seasonality/Crowds/Carbon estimate cards, Save plan to trip (reopening loads saved plan). Tests: feasible fixture + deterministic estimates/labels, open-jaw/one-way variants, overlap/range/same-city/too-few/missing-origin/bad-type/unknown-city fixtures, hot/shoulder season buckets, API preview/save/load/delete (tests 143 pass). Playwright verified default Barcelona?Girona plan feasible (3 legs, 6 Estimate badges), saved + reloaded, open-jaw Girona?Rome last leg, missing city shows issue, mobile 390 no overflow, zero console errors. Remaining: integrate multi-city segments into the main wizard flight/hotel/itinerary generation and booking flow. Integrated with the main app: `build_trip_state(plan)` creates a valid draft canonical state (multi-city title, origin/destination, dates, traveler counts, empty selections so no sample hotel/flight leaks, draft 3000 USD budget, 4 itinerary days for Barcelona/Girona with estimated travel legs, check-in/choose-hotel and daily placeholders, return departure note, all coordinates/costs empty, locks off) with a legacy snapshot so it opens in the normal summary UI; POST `/api/multicity/create-trip` creates the trip, links the saved plan in `trip_multicity`, returns legacy view; Multi-city modal has Create trip from this plan button that creates + opens the new trip; infeasible plans 422 without creating anything. Tests cover created trip fields/days/transport/no-leaks/legacy snapshot/My Trips listing/plan link/404 after delete + infeasible + UI hooks (tests 166 pass). Playwright verified Check plan ? Create trip opens new multi-city trip with 4 days and Barcelona/Girona text, zero console errors. Remaining: connect real flight/hotel search providers to fill draft placeholders and allow booking from the created trip.
- [~] P1-2 itinerary & results: `TripStore.getResults/getItinerary/setResults/setItinerary/syncResultsFromLegacy` hold option lists, itinerary, skipped flags and list/timeline view; `task_launchers` write generated results/itinerary through TripStore; Itinerary screen, timeline view and Overview daily itinerary read TripStore data; `setItineraryView` writes canonical view. Playwright verified 2-day plan loaded (TripStore 2 days = S 2 days, 2 destinations) and timeline toggle persists; zero console errors.
- [~] P1-2 Your Trip booking cards: Overview flight/hotel/car/attractions cards and hotel dates now read selections/results/input from TripStore (instead of legacy S); Playwright rich demo verified 4 booking cards (Air France, Hotel Arts Barcelona, Europcar, 4 attractions) and 5 itinerary days, zero console errors.
- [~] P1-2 budget/health/map: `computeBudget`, currency code, traveler count, trip health activities and map points/hotel/destination now read TripStore input/selections/results/itinerary; rich-demo refresh after undo syncs TripStore again. Full UX guardrail green again: 0 failures (100.9s).
- [~] P1-2 Good to know & hero: summary hero (destination/origin/dates), live clocks, weather fetch/card destination+dates+origin, exchange-rate card and useful-phrases card now read TripStore input/selections/results; Playwright rich demo shows hero/Good to know/map/4 cards/5 days with zero errors; full UX guardrail 0 failures (99.0s).
- [~] P1-2 single source for saved state: `canonicalStateFromLegacy` now builds saved canonical state from TripStore input/selections/results drafts first (profile/travelers, budget/dates, preferences, chosen destination/items, itinerary) instead of reading the legacy S mirror; legacy S stays only as render compatibility layer for yet-unmigrated widgets. Full UX guardrail 0 failures (98.8s). Remaining: remove legacy S mirror writes and refresh README screenshots; then P1-3 legacy data migration cleanup.
- [ ] P1 canonical wizard rewrite + single demo + guardrail/screenshot refresh + CORS/rate-limit hardening.
- [ ] P2 provider abstraction + live flight/hotel quotes with cache/TTL and fixtures.
- [ ] P3 flight status/push/calendar/email ingestion/outbox.
- [ ] P4 accounts/cloud sync/groups/voting/expense split.
- [ ] P5 wrappers/localization/accessibility/multi-currency.
- [ ] P6 affiliate booking links/travel coverage/optimizer evals.

---

## 14. TripWise 3.0 — Task-level full delivery plan (final, 2026-12-15)

### 14.1 Delivery assumptions
- **Team model for estimates:** 1 full-stack engineer + 0.5 designer/QA; times are dev-days for one engineer. Solo execution means same order, calendar time ~2x.
- **Defaults unless owner changes:** solo/couple/family traveller first; open-source local app + optional paid hosted tier; responsive web/PWA first; local-first with opt-in accounts/sync; English first then Russian + Spanish; provider layer with BYO keys, affiliate/deep links before checkout.
- **Rule:** each task ends with tests, plain-language UI copy, docs update and demo check; no task ships with fake live claims.

### 14.2 Phase P1 — Finish core leftovers (weeks 2–4, ~18 dev-days)
| ID | Task | Days | Depends | Acceptance |
|---|---|---|---|---|
| P1-1 | Canonical JS store API (`TripStore.get/apply/preview/undo`, subscriptions) | 3 | — | wizard and Manage tools read/write only canonical state; unit tests via node/Playwright |
| P1-2 | Wizard screens 3–10 rewritten to read/write canonical fields (destinations, flights, hotels, cars, attractions, itinerary, your trip) | 6 | P1-1 | creating trip yields same budget/itinerary in wizard, library and Check trip; no `S` writes for new trips |
| P1-3 | Legacy migration: import old localStorage/URL/saved-trip snapshots once; drop `legacySnapshot` dependency for new saves | 2 | P1-1 | old saved trips still open; new saves store only canonical + optional legacy view for old imports |
| P1-4 | Single demo consolidation: Instant Preview loads the ONE selected demo trip (or remove duplicate card from My Trips) | 2 | P1-2 | one visible demo entry; tests/guardrail updated; README/help consistent |
| P1-5 | Regression pack: pytest, UX guardrail desktop+mobile, screenshots refresh, README link check | 3 | P1-2..4 | 0 guardrail failures, screenshots current labels, tests >=100 |
| P1-6 | Security baseline: `TRIPWISE_CORS_ORIGINS` default same-origin, `/health` minimal public + protected detail, rate limits on `/api`/login | 2 | — | tests for CORS/rate limit/minimal health; local open mode unchanged |

### 14.3 Phase P2 — Live prices, availability, provider links (weeks 5–9, ~24 dev-days)
| ID | Task | Days | Depends | Acceptance |
|---|---|---|---|---|
| P2-1 | Provider framework: `Quote` model, adapter interface, timeout/retry/circuit breaker, config/env registry | 3 | P1 | fake adapter unit tests; disabled in sample mode; no network in tests |
| P2-2 | Quote cache + TTL (`provider_quotes`), refresh endpoints, upgrade migration v3 | 3 | P2-1 | cache hit avoids provider call; expiry rules tested; migration rollback test |
| P2-3 | Flight provider adapter #1 (e.g. Amadeus Self-Service or Kiwi/Tequila; final choice after ToS/key check) + fixture recordings | 4 | P2-1 | normalized live quotes with price/currency/deepLink/fetchedAt; fixture tests pass |
| P2-4 | Hotel provider adapter #1 (e.g. Amadeus/Booking/Hotelbeds/Travelpayouts affiliate; final choice after ToS) + fixtures | 4 | P2-1 | same contract; availability/room/price mapping; fixture tests |
| P2-5 | REST API: `POST /api/trips/{id}/quotes/refresh`, `GET /api/trips/{id}/quotes`, per-item refresh; errors/429/timeout normalized | 2 | P2-2..4 | API tests incl. provider failure fallback to estimate/unavailable |
| P2-6 | UI: live/estimate badges with provider + checked time + deep link, “Check live price” per component, expiry refresh; plain wording | 4 | P2-5 | Playwright test: live badge only when live quote present; no badge on sample/estimate |
| P2-7 | Settings: provider keys, provider test/health button, cost/usage counter, BYO-key messaging | 2 | P2-1 | masked keys; test connection uses mock in tests; usage visible per trip |
| P2-8 | Cost controls + eval fixtures: per-trip call counter/limit, recorded fixtures for all tests | 2 | P2-3..5 | exceeding limit blocks refresh with clear message; CI offline tests green |

### 14.4 Phase P3 — Live trip companion (weeks 10–15, ~26 dev-days)
| ID | Task | Days | Depends | Acceptance |
|---|---|---|---|---|
| P3-1 | Flight-status adapter + normalized schema; manual flight override | 4 | P2-1 | fixture test: delayed/gate change creates normalized status; manual override stored |
| P3-2 | Notification outbox table + worker with exponential backoff, dedupe keys, max attempts, single-leader DB lock | 3 | — | retry/dedupe/restart tests; no duplicate alerts; single leader enforced |
| P3-3 | Web Push subscriptions + VAPID sender + Settings test push; PWA notification permission flow | 4 | P3-2 | subscribe/unsubscribe/test push endpoint tests; browser flow in Playwright (mocked push endpoint) |
| P3-4 | Calendar connector: read-only OAuth (Google/Outlook), event matching by confirmation/flight number; `.ics` subscribe improvements | 4 | — | scope minimization documented; mocked OAuth test; matched booking updates check-in times only after confirm |
| P3-5 | Email forwarding address + inbound parse webhook (signed token), reuse booking parser + redaction; optional IMAP connector | 4 | P3-2 | signed webhook test parses/redacts/reconciles; invalid token 401; no raw card stored |
| P3-6 | Offline maps fallback: cache selected tiles/schematic route between saved points, offline notice; license-safe provider | 3 | — | offline pack/map renders route without network; no blocked tile fetching; guardrail |
| P3-7 | Today/companion UX integration + tests: flight delay, rain, transit note, recovery options/undo | 4 | P3-1..3 | scenario tests create alert -> recovery patch -> undo; plain copy; mobile 390px clean |

### 14.5 Phase P4 — Accounts, cloud sync, group trips (weeks 16–23, ~36 dev-days)
| ID | Task | Days | Depends | Acceptance |
|---|---|---|---|---|
| P4-1 | Account auth: email magic link, signed HttpOnly session cookie, CSRF, logout/delete, optional OAuth | 4 | — | auth tests; no password storage; local mode unaffected when cloud disabled |
| P4-2 | Repository abstraction + Postgres schema/migrations (trips JSONB, users, members, comments, votes, expenses, sync changes) | 5 | — | same trip tests run on SQLite and Postgres; migration/rollback test |
| P4-3 | Local→cloud migration wizard + full export/delete | 3 | P4-1..2 | migrating local trip preserves state/revisions; export complete; delete removes user data |
| P4-4 | Sync protocol + offline queue + optimistic concurrency conflict flow | 5 | P4-2..3 | offline edit queue syncs; conflict returns 409 with diff and UI resolves; no lost updates in test |
| P4-5 | Sharing: invite links/tokens hashed+expiring, roles owner/editor/viewer, member management UI | 4 | P4-1..2 | role enforcement tests; revoke invite; viewer read-only |
| P4-6 | Comments/activity feed + group voting on options/scenarios | 4 | P4-5 | comments ordered; vote majority suggestion applies only via owner/editor patch; tests |
| P4-7 | Shared budget + expense splitting + settle-up summary; currency snapshot per expense | 4 | P4-5 | split math tests (equal/custom/shares), CSV export, no rounding drift |
| P4-8 | Security/privacy hardening for cloud: audit log, rate limits, KMS/env secret encryption, account export/delete, policy docs | 4 | P4-1..7 | audit/export/delete tests; security checklist; no secret leakage |
| P4-9 | End-to-end 2-user Playwright flow + load sanity | 3 | P4-4..8 | invite -> co-edit -> vote -> expense split -> delete data passes desktop+mobile |

### 14.6 Phase P5 — Packaging, localization, accessibility, multi-currency (weeks 24–29, ~22 dev-days)
| ID | Task | Days | Depends | Acceptance |
|---|---|---|---|---|
| P5-1 | PWA polish: update prompt, offline shell completeness, safe areas, install flow | 2 | — | Lighthouse PWA checks; offline reopen trip |
| P5-2 | Capacitor/Tauri wrapper spike + builds, native notifications, camera/OCR share target (choose one wrapper) | 5 | P5-1 | wrapper smoke tests: open, offline, scan confirmation, push permission |
| P5-3 | i18n framework + EN/RU/ES catalogs, locale switch, date/number/currency formats, RTL scaffold | 5 | — | switch locale updates UI without reload; no hardcoded visible strings in core flows |
| P5-4 | Accessibility audit & fixes: keyboard journey, focus trap, labels, contrast, 44px targets, screen-reader notes | 4 | — | Playwright axe checks no critical violations; keyboard-only flow passes |
| P5-5 | Multi-currency & units: trip currency, FX display, metric/imperial, provider currency normalization | 4 | — | budget totals reconcile with rate snapshot; tests per currency; no USD assumption |
| P5-6 | Translated docs/help copy + locale guardrail screenshots | 2 | P5-3..4 | README/help screenshots and key flows in 2+ languages |

### 14.7 Phase P6 — Affiliate/booking links, travel coverage, optimizer & evals (weeks 30–36, ~28 dev-days)
| ID | Task | Days | Depends | Acceptance |
|---|---|---|---|---|
| P6-1 | Affiliate/deep-link tracking config + “Book with provider” handoff + external purchase audit log (no card data) | 3 | P2 | link opens with dates/guests/room; tracking tags configurable; tests/legal checklist |
| P6-2 | Travel coverage content: entry/visa/passport checklist, advisories, emergency/embassy contacts, disclaimers + sources + checked dates | 4 | — | destination-matched content only; source+date badges; offline pack includes contacts |
| P6-3 | Transit/train/bus/ferry & routing adapter (e.g. public transit + OSRM-like routing) integrated into itinerary timing | 5 | P2-1 | routing fixture tests; schedule warnings use real travel times when live, fallback estimate labelled |
| P6-4 | Scheduling/route optimizer + budget optimizer under constraints; explainable diffs | 5 | — | fixture trips: feasibility preserved/improved; deterministic tests; explainability text |
| P6-5 | Eval benchmark dataset + scoring report/CSV + release gate; user feedback capture | 4 | P6-4 | benchmark runs offline deterministic; score regression blocks release; feedback stored locally |
| P6-6 | Multi-city/open-jaw/one-way planning flow + seasonality/crowds/carbon estimate | 4 | P6-3..4 | fixture multi-city plan feasible; badges labelled estimates |
| P6-7 | Partner checkout/payment design only (no implementation without legal approval): PSP choice, PCI scope, refunds/support runbook | 3 | P2/P4 | signed design doc + legal/privacy checklist; code not enabled by default |

### 14.8 UX screen inventory & plain-copy rules
| Screen | Key plain copy / rule |
|---|---|
| Quote badge | `Live price · <Provider> · checked HH:MM` (tap opens provider); `Estimate only — check with the provider before booking` |
| Check live price | `Refresh live prices` / `Live prices need a provider key in Settings` (never fake success) |
| Account | `Sign in with email` / `Continue without account (this computer only)` |
| Group trip | `Invite people` / roles `Can edit`, `Can view`, `Owner`; voting `Vote for a plan`; expenses `Who paid what` / `Settle up` |
| Notifications | `Tell me about delays and rain` toggles per channel; test button says exactly what was sent |
| Errors/degraded | `Live prices are unavailable right now — showing estimates` (honest, no internal jargon) |
| Localization | no text in images only; all strings in catalogues; no "Stress-test"/"Summary"/old terms |

### 14.9 Detailed test matrix
- **Pytest fixtures/mocks:** provider fixtures per adapter, failing/timeout/429 adapters, migration v1/v2→v3 DB fixture, auth/session/CSRF, sync conflict, expense split math, flight status, outbox retry/dedupe, push subscribe, email webhook signing, transit routing fixtures.
- **Playwright guardrail:** existing desktop+mobile flows updated + live badge (mock provider), settings provider test, push permission mock, group invite/vote/split (two contexts), locale switch EN/RU, keyboard/a11y, offline reopen, check trip labels.
- **Security CI:** dependency audit, container scan (Trivy), secret grep (no keys committed), Basic auth/cloud auth tests.
- **Performance budgets:** cached trip view <2s, deterministic check <2s, SSE first token <1s, mobile no overflow, provider refresh timeout <=10s, outbox worker no duplicate.
- **Release gate:** pytest >= all green; guardrail 0 failures; container smoke test with persistent volume; migration backup+upgrade+rollback test; docs/README link check.

### 14.10 Legal, privacy & operations checklist
- Privacy policy + terms of service; data map (what is stored/sent to AI/providers, retention, processors).
- Export/delete endpoints and UI (local + cloud); consent records for email/calendar/provider connections; OAuth scope list.
- Redaction extended: passport numbers, addresses, phone, payment data; logs redact tokens/keys.
- Backup/restore docs + restore drill; status/health docs; incident runbook; vulnerability disclosure contact.
- Affiliate disclosure and travel-advice disclaimer (verify official sources); payment/PCI design review before any checkout.
- Support runbook + feedback channel; account deletion and local→cloud migration docs.

### 14.11 Product metrics & KPIs
- Activation: first completed trip / first check / first saved trip; time to first plan <5 min with key/template.
- Quality: eval benchmark accuracy, % findings fixed, undo rate, user feedback score.
- Live value: % trips with live quotes, provider success rate, price refresh latency, affiliate click-through.
- Collaboration: invite acceptance, group trips created, votes resolved, expense splits settled.
- Reliability/cost: crash-free sessions, p95 latency, provider error rate, AI/provider cost per trip, offline pack usage.

### 14.12 Open decisions requiring owner sign-off (defaults apply if silent)
1. Primary persona & launch language/market.
2. Business model/pricing and whether repo stays open-source.
3. First provider vendors + API budget (Amadeus/Kiwi/Booking/Tiqets etc; contracts/ToS).
4. Wrapper choice for mobile/desktop (Capacitor vs Tauri vs PWA-only) and app-store accounts.
5. Cloud backend (managed Postgres vs hosted SQLite single-user) and domain/hosting provider.
6. Whether email/calendar OAuth integrations are in 3.0 or 3.1.

### 14.13 Release/rollback procedure
- Feature flags/env for providers, sync, push, payments; default off until tested.
- Before migration: automatic DB backup file; on startup migration failure keep old DB and surface clear server log.
- Deploy via tagged GHCR image; smoke `/health`, login, demo trip, check; rollback to previous image tag + DB backup if smoke fails.

### 14.14 Final status of planning docs
- This document + `docs/PRODUCT-WOW-ENGINEERING-SPEC.md` (sections 23–25) now cover product, UX, architecture, data, API, tasks, estimates, tests, security, legal, deployment and release. Ready to execute P1 immediately and P2+ as provider/account decisions are confirmed.

---

## 15. Completeness pass — remaining items needed for a truly full 3.0 plan (2026-12-15)

Sections 13–14 cover product, workstreams, tasks, acceptance, data and delivery. The following gaps are now explicitly planned so nothing is left implicit. Items marked **[INPUT]** cannot be invented by engineering and need owner/vendor decisions.

### 15.1 Vendor evaluation matrix (decide before P2)
| Area | Candidates to evaluate | Evaluation criteria | Fallback |
|---|---|---|---|
| Flights | Amadeus Self-Service, Duffel, Kiwi/Tequila, Travelpayouts | coverage, price/availability accuracy, test sandbox, rate limits, ToS/affiliate terms, cost per search | deep links only + estimates |
| Hotels | Amadeus, Hotelbeds, Booking.com Demand/affiliate, Expedia Rapid | inventory, taxes/fees, cancellation terms, deeplink rights, cost | affiliate deep links only |
| Cars | Amadeus/Rentalcars affiliate, local aggregators | pickup coverage, currency, cancellation | affiliate deep links |
| Attractions/tickets | Tiqets, Viator, GetYourGuide partner APIs | catalog, live availability, commission | provider links + curated snapshots |
| Maps/geocoding | OpenStreetMap/Leaflet (current), Mapbox, Google Maps, Open-Meteo geocoding | tile ToS, rate limits, offline caching rights, cost | OSM + public geocoding |
| Routing/transit | OpenRouteService/OSRM, Transitland, Google Routes | walking/driving/transit times, cost, coverage | haversine estimates labelled estimate |
| Weather | Open-Meteo (current) | 15-day forecast, air quality, timezone | cached snapshot labelled estimate |
| FX | Frankfurter/currencyapi (current) | currencies, freshness | cached rate labelled estimate |
| Email/push | SMTP provider (Postmark/SendGrid/Mailgun), Web Push VAPID, ntfy/Pushover webhook | deliverability, cost, signing | SMTP env + webhook already supported |
| Auth/cloud | Supabase/Auth0/Clerk or self-hosted magic-link + Postgres | data residency, cost, export, lock-in | self-hosted magic-link + Postgres |

Expected cost model (fill with vendor quotes before P2):
- AI: ~1 planning run = 6 model calls + optional review/scenario calls; track tokens/trip, set `TRIPWISE_AI_BUDGET_USD_PER_TRIP`.
- Providers: cost per search/refresh; cache TTL 30 min; per-trip refresh cap; only refresh on explicit user action.
- Hosting: container + managed Postgres + object/volume storage + email + domain + map tiles; compare Render/Fly/Railway/Azure/VPS in a table with monthly estimates.
- Unit economics: free local mode = $0 server; hosted tier price must cover AI+provider+hosting+payment fees with target gross margin defined by owner **[INPUT]**.

### 15.2 Security threat model & hardening checklist
- Threat model assets: local SQLite DB, uploaded confirmations, API keys/SMTP tokens, cloud sessions, share links, inbound email webhook, provider deep links, model prompts.
- Threats/mitigations:
  - XSS/HTML injection from provider/model/upload text -> escape all renders, CSP header `default-src 'self'` with explicit allowances (inline styles/scripts needed by current SPA reviewed), sanitize share/offline pack HTML.
  - CSRF/session theft (cloud) -> SameSite cookies, CSRF tokens, HTTPS-only cookies, session rotation, logout all devices.
  - SSRF/webhooks -> allowlist provider hosts, validate webhook signatures, no user-controlled fetch URLs.
  - Malicious uploads (PDF/image bombs, embedded JS) -> size limits (5MB current; per-type limits), page caps, parser timeouts, reject encrypted/executable files, never execute PDF JS; optional queue worker sandbox later.
  - Prompt injection via uploaded text/emails -> treat documents as untrusted data, strip instructions before model context, model output strictly schema-validated and never grants permissions/actions.
  - Secret leakage -> never log keys/tokens, redact logs, encrypt cloud secrets (KMS), mask settings UI (already), secret scan in CI.
  - Abuse/rate limit -> limits per IP/session on auth magic link, test-connection, notifications test, quotes refresh, inbound email; share links token entropy >=128 bits, revocation/expiry.
  - Dependency/supply chain -> pinned versions, pip-audit, Dependabot/Renovate, container Trivy scan, signed images optional.
  - Headers: `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: DENY`, `Permissions-Policy` minimal, HSTS on HTTPS host, CSP report-only rollout then enforce.
  - Data protection: encrypted backups for cloud, secure delete semantics documented, local DB file permissions.

### 15.3 SLOs, capacity and disaster recovery
- SLOs (hosted): availability 99.5% monthly for app/login; `/health` p95 <200ms; API p95 <800ms excluding streaming; deterministic trip check p95 <2s; error rate <1%; RPO <=24h local export/cloud backup; RTO <=4h documented restore.
- Capacity assumptions: target 100 concurrent users / 1k trips initial hosted tier; SQLite suitable for single-user/local; cloud uses Postgres; SSE connections limited per instance (uvicorn + reverse proxy timeout config documented); background worker separate or leader lock.
- Backup: automatic pre-migration DB copy; daily cloud DB snapshot + weekly restore test; local "Download backup" encourages; documented restore steps and test fixture.
- Load test plan: k6/Locust script for `/health`, `/api/config`, trip GET, check stream, quote refresh mock; run before hosted launch; results recorded.

### 15.4 Data lifecycle, privacy & legal documents
- Retention: trips kept until user deletes; uploaded documents redacted excerpts kept until trip/document delete; notifications/logs configurable retention (e.g. 90 days); cloud backups 30 days; analytics events aggregated/opt-in.
- Data map: list every processor (model provider, provider APIs, SMTP/push, hosting/DB, map tiles, error tracking) with purpose, data categories, region; DPAs required for cloud vendors before launch **[INPUT legal/company details]**.
- Documents to draft before hosted accounts: Privacy Policy, Terms of Service, Cookie Policy (minimal/no tracking by default), DPIA/internal data map, subprocessor list, security contact/vulnerability disclosure, refund/cancellation policy if paid tiers, affiliate disclosure, travel-information disclaimer, account deletion/export help page.
- Consent records: email/calendar OAuth, marketing emails (none by default), analytics opt-in; export/delete endpoints tested.
- Age/region requirements documented before hosting.

### 15.5 AI safety & quality governance
- Prompt/version registry; evaluation rubric for plan quality, evidence use, hallucination/contradiction rate, budget accuracy; golden fixtures for destinations/flights/hotels/itinerary/review/scenarios.
- Model routing: default model, fallback model, timeout/retry, token caps, cost ledger, per-trip AI budget; BYO-key vs managed key clearly labelled.
- PII policy: minimize trip context sent to model (names optional, no passport/payment data ever); redact uploaded docs before model use; document provider data retention settings.
- Safety: dietary/medical/visa advice always shown as checklist/info with source and “check official source” disclaimer; no guarantee of availability/price; user confirmation required before plan-changing suggestions.
- Feedback loop: thumbs up/down on plan steps/fixes (local or opt-in), eval regression gate in CI.

### 15.6 Multi-timezone, multi-city & currency correctness rules
- Flights: store departure/arrival local times + IANA timezone IDs; derive arrival/departure instants for duration/DST checks; never assume home timezone for local reminders.
- Itinerary items: store local time + timezone; day boundaries stay in trip local time; multi-city moves shift timezone explicitly; overnight flights handled separately from day blocks.
- Currency: each price has currency + optional FX snapshot rate/time/source; trip display currency converts for UI only; expense splits lock rate snapshot at entry; never mix currencies silently.
- DST transitions tested with fixtures (spring/fall, overnight flights, date-line crossing warning).

### 15.7 UX research, beta and analytics plan
- Usability tests (5–8 users) on paper/clickable prototype: first-run plan, Check trip, Booking Inbox upload, group invite, wording comprehension (“On the ground”/“Summary”/“Stress-test” lessons already applied).
- Beta cohorts: local alpha (friends), hosted private beta (10–30 users with provider keys), staged rollout with feature flags.
- Analytics event taxonomy (opt-in, no PII): `trip_created`, `plan_step_completed`, `check_run`, `fix_applied`, `quote_refreshed`, `booking_uploaded`, `offline_pack_downloaded`, `share_link_created`, `invite_accepted`, `vote_cast`, `expense_added`, `push_enabled`, `locale_changed`, error codes; privacy policy covers it.
- In-app feedback button + weekly review; success targets per phase (e.g. 70% of beta users finish first trip; 50% use Check trip; provider success >95%).
- Include usability test script and feedback triage template in docs.

### 15.8 Team, roles, budget and calendar
- Roles: product owner (decisions/sign-off), full-stack engineer, designer/UX writer (0.5), QA/automation (0.5), legal/privacy advisor (as needed), security reviewer before hosted beta.
- Calendar (assumes start 2027-01-04; adjust if start date differs): P1 Jan 4–22; P2 Jan 25–Feb 26; P3 Mar 1–Apr 9; P4 Apr 12–May 28; P5 Jun 1–Jul 9; P6 Jul 12–Aug 20; hosted beta 2 weeks after P4; 3.0 public launch after P6 exit + privacy/legal sign-off.
- Budget lines **[INPUT actual quotes]**: hosting/DB, provider API/search credits, AI tokens, email/push, maps/tiles, domain/SSL, app-store accounts, design/legal, contingency 15–20%.
- Staffing risk: if solo, halve weekly throughput or extend calendar; sequence P2/P3 provider work after P1 hardening.

### 15.9 Open-source governance & release engineering
- LICENSE: **MIT** (decided 2026-12-15, see `LICENSE`); CONTRIBUTING, CODE_OF_CONDUCT, SECURITY.md, issue/PR templates, changelog, semantic versioning.
- PR checklist: tests added, guardrail green, docs updated, no secrets, plain UI copy, mobile 390px checked, migration tested if schema touched.
- Branch protection + required CI checks; release tags produce GHCR image + release notes; local update guidance for `start.bat`/`start.ps1` venv refresh.
- Public API/ecosystem (later): versioned `/api/v1`, API keys hashed, per-key quotas, webhook signing, OpenAPI docs, import/export compatibility with TripIt/Google Maps lists/CSV.

### 15.10 Support, SLAs and abuse moderation
- Support channels: GitHub issues + in-app feedback; hosted tier email support with response target (e.g. 2 business days) defined by owner.
- Account recovery via magic link; cannot recover local-only data — documented clearly; backup reminders.
- User-generated content (comments, invite messages) moderation/reporting/blocking; rate limits/spam protection on invites and inbound email tokens.
- Runbooks: provider outage, SMTP failures, DB restore, auth lockout, secret rotation, incident communication template.

### 15.11 Explicit cut line / non-goals for 3.0
- No in-app card checkout until legal/PSP review passes (P6 is design + affiliate only).
- No native offline voice navigation or turn-by-turn GPS guidance in 3.0 (offline maps are read-only/schematic + cached tiles where permitted).
- No visa application/processing service; entry rules are checklists with source links.
- No corporate travel policy/billing engine; no social network features.
- Kill criteria: if provider costs/ToS block live prices in P2, ship deep-link + estimate experience and defer live quotes; if group sync slips >3 weeks, ship accounts/sync single-user and defer voting/expenses to 3.1.

### 15.12 Plan governance
- Owner reviews status tracker weekly; scope changes documented with date; each phase starts with a refreshed task-level plan + updated spec; Definition of Ready: clear user story, acceptance criteria, testable data contract, UX copy, dependencies/keys available.
- This section plus sections 13–14 and spec 24–26 is the complete 3.0 planning baseline; remaining unknowns are owner/vendor inputs explicitly marked **[INPUT]**, not missing plan sections.

- [x] P4-9 two-user end-to-end + load sanity: `scripts/e2e_two_users.py` drives two Playwright browser contexts through isolated trip creation, both users signing in (magic link), invite + accept, sync pull/push with revision check, comments, group votes, shared expense split, signed-in Settings UI check, account deletion, trip deletion and verification of 404/unauth cleanup (run against local server: 22 steps PASS, temp e2e users removed). `scripts/load_sanity.py` sends 60 concurrent mixed requests (concurrency 8: health, home, trips, routing, FX snapshot, static JS, Today, multicity plan) with p50/p95/p99 latency and error threshold (run: 60/60 ok, 0 errors, p95 67.6 ms). Both wired into release_check.py and quality-gate workflow.
- [~] P1-3 legacy data migrations + cleanup: `store._migrate_legacy_data()` runs idempotently on init_db: normalizes display-string currency labels (e.g. `EUR (?)` ? `EUR`) on trip budget/currency and provider item currencies, recomputes legacy expense `amount_base` rows into the trip's base currency using the active FX snapshot, and records a visible "Migrated legacy data format" revision only when something changes; clean/USD rows untouched; defensive try/except so a bad row cannot block startup. Tests cover EUR legacy trip normalization + recomputed expenses + new-expense consistency + budget actuals, idempotent second run, clean USD no-op, display-string fix (tests 169 pass). Remaining: the legacy browser `S` mirror / `legacySnapshot` bridge is still required by older renderers ? a full renderer rewrite to drop it is a separate larger refactor (server data itself is migrated/consistent).
- [x] Fix: model API key/model/base URL saved from Settings UI are now read by openJiuwen Native planning (`_saved_setting`, `_resolve_api_key`, `_resolve_model_config`; saved key wins over env, blank falls back to `OPENJIUWEN_API_KEY`/`ANTHROPIC_API_KEY`/`DEEPSEEK_API_KEY`; saved model/base override defaults). Test connection now shows hint to click Save connections so planning uses it. Tests cover saved key resolution, env fallback, masked key response, test-connection from saved settings, UI hint (tests 176 pass).
- [x] Fix: Render free 502 page replaced with friendly localized message + Try Again (never shows raw proxy HTML); covers restart/wake, network loss, 429/401, interrupted stream; `docs/RENDER-FREE.md` explains 502 causes and Instant Preview fallback. Before-you-go curated sources expanded to 30+ countries with 180-day stale-link re-check reminder; PWA Lighthouse score 100/100 (`pwa: 1`). Tests 178 pass.
- [x] P5-3 i18n follow-up: 124 toast messages translated (ru/he/zh) via `static/js/i18n_toasts.js` + `translateToast` in `showToast`; sample-mode loader strings and Settings planning/engine descriptions translated; Deep/Quick Planning server errors now carry codes (`gateway_unavailable`, `missing_key`, `sdk_missing`, `planning_timeout`) and show plain localized guidance instead of raw gateway/API errors. Tests 181 pass.
- [x] P5-3 i18n follow-up 2: Settings modal fully localized via `translateDom` + dictionary (account, trip group, sync, notifications/push, distance units, FX, partner tags, data/privacy, status messages); 180+ settings strings translated (ru/he/zh). Measured openJiuwen Native memory locally: ~245 MB after SDK import and ~290 MB after creating the agent before any model call ? Render free 512 MB is tight; Instant Preview remains the reliable free-demo path. Tests 182 pass.
- [x] Quick Planning lite for Render free 512 MB: `TRIPWISE_QUICK_LITE` (auto-on when `RENDER`/`RENDER_SERVICE_ID` present, explicit 1/0 overrides; set in `render-free.yaml` and `docs/RENDER-FREE.md`) streams directly from Anthropic-messages or OpenAI-compatible model endpoints via httpx (SSE parser, error codes `bad_key`, `rate_limited`, `network_error`, `provider_error`, `missing_key`, `planning_timeout`), no openJiuwen SDK/agent import. Local measurement: full SDK path ~290 MB before model call; lite path ~121 MB total on Windows and `openjiuwen` stays unloaded. Test-connection URL builder fixed for bases ending `/v1`. 4 new tests; 186 pass.
- [x] P5-3 i18n follow-up 3: main app chrome localized (ru/he/zh): events pane/sample note/footer, Overview trip actions/weather/currency cards/map controls/daily itinerary/budget donut/trip health/memory strip/phrases header/countdown/live clocks/before-you-go note; `translateDom` for modals and app, locale-aware `fmtDate`, translated currency-FX label. Playwright Russian audit: profile 0 English UI lines; remaining English is mostly trip/sample content and official source names. Tests 187 pass.
- [x] P5-3 i18n follow-up 4: modal localization via MutationObserver in `openModal` + dictionary/rules; Today modal, Spend, Calendar sync, Travel Memory, History, Saved trips, Packing List (all items/categories/day view), Booking Inbox/Optimizer/Multi-city descriptions and Insights modal chrome translated (ru/he/zh); live_trip source pipes legs/flight/watch labels through uiText. Playwright modal audit: packing/history/calendar/feedback/debrief 0 English UI lines; Today/Spend/Memory/Insights only technical IDs/content/brand names remain. Tests 187 pass.
- [x] Release check rerun after i18n/lite/i18n-chrome work (`scripts/release_check.py --browser`): 187 tests pass, offline benchmark 9/9 score 100, axe accessibility 11 screens 0 moderate+ violations, two-user E2E 22 steps pass, load sanity 60 requests 0 errors p95 ~41 ms. Render free `/health` returns ok.
- [x] P5-3 i18n follow-up 5: wizard/step screens localized (ru/he/zh): budget flexibility + check-out hint, interest/style/priority labels (stored values stay English), Destinations, Flights, Hotels, Car Rental, Attractions, Itinerary headings/buttons/score/price units, Manage view tool-card labels and explanations. Playwright screen audit: preferences/destinations/attractions 0 English UI lines; remaining English in itinerary/hotels/cars is sample trip content (activity notes, hotel amenities, car specs). Tests 187 pass.
- [x] P5-3 i18n follow-up 6: sample trip content notes/amenities/car features localized at display time; mobile 390px overflow audit across ru/he/zh phases + Overview + Settings/Packing/Today/Saved modals: page scrollWidth = viewport (no horizontal page overflow), 0 page errors; only Leaflet tiles/markers clipped inside the map container. Tests 187 pass.
- [~] Legacy browser state mirror removal: assessed `S.*` direct usage (~1331 references across 57 JS files) and `legacySnapshot` bridge (28 references across 9 files, plus 221 TripStore references). Full removal requires migrating all renderers/actions to TripStore first and is deferred as a high-risk refactor; app and tests remain on the documented dual-store bridge. Automated keyboard/focus/ARIA walkthrough passed (skip link, header names, Settings focus trap + Escape restore, wizard labels, budget progressbar, Today controls, Hebrew RTL lang/dir, map labels, image alts); documented in docs/ACCESSIBILITY.md. Real NVDA/VoiceOver listening pass still needs a person.
- [x] P5-3 translation leftovers: scenario labels Value/Balanced/Experience localized (ids unchanged), Travel Memory modal shows human labels instead of technical ids with localized confidence/On/Off/Delete, 42 country names localized, official source labels (UK FCDV/CDC/IATA/tourism board) localized, Before-you-go country + link labels translated at render, destination "City, Country" country suffix localized. Tests pass.
- [x] UX: moved Manage trip out of Your Trip tabs into an 11th distinct dashed "extra card" button at the end of the stepper after Your Trip (#stepManage, styled like an extra utility card, not a regular mandatory step); no card/tab inside the overview. Your Trip overview is now a clean viewing screen (no tabs, no tools panels); Manage opens as its own view with back-to-trip button and focus management (heading on open, entry card on return). Updated ux_guardrail, a11y_audit, help texts (en/ru/he/zh). Made #stepper keyboard-focusable (tabindex=0, role=navigation) so axe scrollable-region check passes with 11 steps.
- [x] UX polish: 11th button renamed to short action Редактировать / Edit / עריכה / 编辑 (pencil icon, full aria-label/title "Редактировать поездку"); Edit screen heading "Редактировать поездку". Stepper visually grouped with separators: steps 1-3 user inputs (teal tint), steps 4-9 AI picks, step 10 Your Trip final solid, step 11 optional dashed gold Edit extra card. Help/docs/README updated. Verified ru/he/zh 390px: 3 separators, 3/6/1/1 group classes, no overflow, 0 errors; 17 targeted tests pass.
- [x] Edit screen redesign (after subagent critique): removed duplicated Your Trip hero/action bar from Edit; added compact one-row edit header (small h1 Edit trip + trip/dates context, no large title/subtitle, no extra Back button ? stepper step 10 Your Trip is clickable via #stepSummary); only one tool panel mounted at a time; last active tool preserved across Back/re-entry; pencil icon/compact header. Replaced competing tool strip/muted line/stacked panels with single Edit workspace: left tool cards with icons + plain descriptions (8 actions) and right active panel only; Change trip default; tool switching with aria-pressed, hidden non-active panels, focus moved to relevant action (replanInput/reviewRunBtn/etc). Booking Inbox tool opens panel with inbox + live prices + provider handoffs; Today & Watch / Plan Arena / Check trip / Offline & Spend show their own panels; Tradeoffs/Insights still open modals. Help/README/guardrail/a11y updated. 17 targeted tests pass; axe 11 screens 0 violations; verified ru/he/zh 390px no overflow.
- [x] Onboarding clarity: Step 1 Travelers keeps only the trip form (removed invasive "Preview a finished trip" button/hint; demo lives in My Trips ? Load 5-day demo; help/docs updated). Travel Memory banner replaced by a quiet single-line note "Saved travel preferences are applied automatically ? nothing for you to do" with small "Edit preferences" link; prominent teal card removed. Tests/guardrail/a11y updated.
- [x] 3-stage navigation: top stepper now shows 3 stages (Trip details / Choose options / Your trip) + Edit extra card; Brief contains 3 compact substeps with progress dots (Who & from where; Dates & budget with dates first then budget; Preferences); Plan stage shows 6 section subtabs (Destinations, Flights, Hotels, Car, Attractions, Itinerary) with only the active phase content, done checks and auto-centering on mobile; internal phase indices and APIs unchanged. Step eyebrows no longer say Step 4/5/6/7/8/9. Verified ru/he/zh 390px: 3 stages, 3 brief dots, 6 plan subtabs, correct titles, no overflow, 0 errors; axe 11 screens 0 violations; 24 targeted tests pass.
- [x] Stage nav styling fix: active stage no longer receives disabled class (cream/black on orange accent, not washed-out brown); upcoming Plan/Your trip stages have full-contrast titles + gold icons instead of opacity .5; Edit extra card dims only slightly (.82) before a trip exists; brief dots moved next to label; quiet memory note + Edit preferences link grouped together.
- [x] Brief step layout fix: Budget step sections When/Budget placed side-by-side on desktop (stack on <=900px), and brief-stage action row made sticky at viewport bottom so Continue is visible without scrolling at 1440x900, 1280x800 and 390x844 (no overflow). Verified with Playwright.
- [x] Plan stage layout fix: removed bulky horizontal subtab row from content top; on desktop 6 plan sections now live in a compact sticky left rail beside the active section, on <=900px as a single slim horizontal strip; top 3-stage cards slimmed (no subtitles, 44px, 69px stepper height); wizard action row made sticky for all phases <=8, so Next button stays visible at 1440x900, 1280x800 and 390x844 without scrolling (verified Playwright, no overflow/errors).
- [x] Unified substep navigation: Trip details now uses the same compact side rail as Choose options (3 items: Who & from where / Dates & budget / Preferences with active + done check; vertical sticky rail on desktop, single horizontal strip on <=900px), replacing the old horizontal dots row. Verified 1440x900, 1280x800, 390x844: rail direction column/row consistent, Continue buttons visible without scroll, 0 overflow/errors; 15 tests pass.
- [x] Visual hierarchy polish: reduced orange slabs (active top stage and active rail item now soft warm tint + accent border/left bar; primary CTA remains the only solid orange); completed Trip details stage clearly teal with check icon + "Done/Готово" note; upcoming stages normal contrast; wizard container widened to 1320px on large screens and top stage cards capped at ~310px centered to use space and avoid huge bars; English wording simplified to "Trip details" and "Choose options" (RU — Детали поездки/Выбор вариантов, HE — פרטי הטיול/בחירת אפשרויות, ZH — 行程详情/选择选项). Verified 1920/1440/390: no overflow, 0 errors; axe 12 screens 0 violations; 17 tests pass.
- [x] Top stage bar in context: replaced wide floating stage cards with compact numbered breadcrumb steps (1 Trip details / 2 Choose options / 3 Your trip + Edit extra card) inside a 1320px bar aligned to the content container left edge via .stepper-bar padding calc (108px at 1920, 28px at 1440), full-width border; active step soft warm pill with orange border, completed step teal check + Done label, upcoming plain muted; mobile fits in one compact row (dom step count 3 + edit).
- [x] Edit button visibility: the Edit extra card is now rendered only when a trip exists / Your trip is reachable (phase 9 or itinerary present); hidden during fresh Trip details and Choose options stages, never shown disabled. Verified fresh/budget: hidden; after demo/overview/edit: visible and enabled, 0 errors, no overflow.
- [x] Edit->Manage clarification: utility button renamed back to Manage trip (RU Управление поездкой, HE ניהול הטיול, ZH 管理旅行) with gear icon, moved to the far right of the top bar (margin-inline-start:auto), plain outlined pill (no dashed gold card/star), only visible when trip exists; screen heading Manage trip. Avoids confusion with editing trip details/dates/travelers. Help/README updated. Verified 1440/390: fresh hidden, overview right-aligned endpoint 1348/374, manage active, no overflow/errors; axe 12 screens 0 violations; 17 tests pass.
- [x] New IA ? two peer places for a finished trip (after subagent rethink): planning stepper is strictly 3 stages with no extra Edit/Manage button; once a trip exists, a compact trip masthead under the stepper holds trip identity + View trip / Work on trip switch; Work on trip is a full separate screen (stepper and context bar hidden) with heading Work on your trip and 4 grouped tool groups (Change the plan; Check & book; On the day; Understand your trip) containing all 8 tools; active panel unchanged; switch preserves active tool; focus moves to heading/switch; View trip stays clean. Help/README/guardrail/a11y updated. Verified 1440/390: fresh no masthead, view masthead+switch clean, work hides stepper/context bar, 4 groups/8 tools, back restores view and focus, no overflow/errors; axe 12 screens 0 violations; 17 tests pass.
- [x] Work on trip stays connected to trip context: kept the shared planning stepper + trip context bar (route/dates/travelers/budget/flight/hotel/car/attractions + live budget meter) visible above the masthead on the Work screen too, matching View trip framing; switching only changes content below the masthead. Guardrail now asserts request bar + stepper + context bar stay visible on Work. Cache bust v116 / SW v89.
- [x] Stepper numerals consistent: completed stages keep number 1/2 in the teal circle with Done label instead of swapping to a checkmark while stage 3 shows number; avoids mixed ? ? 3 row. Cache bust v117 / SW v90.
- [x] Removed redundant visible Work on your trip heading + subline on Work screen (masthead switch already labels it); kept sr-only h1 for screen readers/aria-labelledby and focus on switch. Work screen now goes straight from masthead to grouped tools/panel. Guardrail asserts no duplicate visible work-head. Cache bust v118 / SW v91.
- [x] Work panel consistency: Tradeoffs and Insights now open inline in the same right-hand tool panel as other work tools (no popups on Work screen); modals retained only as legacy fallback. Added Tradeoffs/Insights to editable tool ids, inline renderers, translated inline titles, and guardrail asserts no modal overlay. Fixed Offline & Spend / any tool selected while scrolled: setEditTool now scrolls the active panel into view (scroll-margin below sticky header, mobile-safe) so short panels like Trip Tools are never above the viewport. Cache bust v119 / SW v92.
- [x] Honest preview copy for free text & Plan Arena: Change My Trip in sample/preview mode now states no AI model is connected, names supported preset phrases, uses sample placeholder, and shows a clearer sample error explaining preset-only edits + where to change flights/hotels/dates. Plan Arena subtitle/button/note explicitly say it is a replayed/recorded benchmark of saved results (no live Deep agents), and the work-card description matches. New strings localized RU/HE/ZH.
- [x] Work-panel localization polish: fixed mojibake in Plan Arena workflow summaries (CDG?BCN, ?4, Park G?ell, ?, ?); localized Plan Arena workflow title, agent names/statuses/summaries, metric labels/badges, replay badge, deep-win sentence and Merge button; localized Tradeoffs UI + scripted gate prompts/options/notes/history/done lines/dynamic rules in RU/HE/ZH. Cache bust v121 / SW v94.
- [x] Plan Arena is now live per-trip: /api/travel/arena/stream requires tripId, runs the same itinerary brief for the current trip through real Quick (openJiuwen Native, model key needed) and Deep (local JiuwenSwarm gateway) in parallel, parses each engine's actual response, reports real elapsed time, reported tokens/cost, tool calls, three explicit checks (valid JSON / covers all trip days / within budget) and actual result previews; if an engine is unavailable (no key / gateway unreachable) it is labelled Unavailable with action guidance and NO fixture/replay data; completed real runs recorded as source=live for Evals; legacy replay removed from GET /arena; test_arena updated (live success, unavailable/no-fake-data, API); cache bust v122 / SW v95.
- [x] Plan Arena progress + stop: live progress shows ticking elapsed timer, per-engine status (working/done/failed/unavailable with actual elapsed), guidance with typical durations, and a Stop button. Stop aborts the fetch; backend cancels running Quick/Deep tasks on client disconnect/cancel and emits no arena result/records; leaving Arena (switching tool/View/stepper/pagehide) auto-cancels too; cancelled state explains no results saved. Gateway queue-full mapped to friendly busy message. Cache bust v123 / SW v96.
- [x] Settings + Help 2026 redesign (after two design critiques): Settings is now a Control Room two-pane sheet (256px grouped rail + focused pane, 1080x800 desktop; full-screen list?detail drill-in on ?860px) with 6 panes (Planning & AI; Account & sync; Trip group; Language & region; Notifications; Privacy & data), settings search, custom language/unit choice tiles, stepper counts, disclosures for AI connection/SMTP/webhook/partner tags, guarded delete account, per-card notification save, RTL + mobile 44px targets; all existing handlers/IDs preserved. Help center is now a 1080x780 field guide with searchable category rail, home quick-start tiles + FAQ accordions, 6 accurate rewritten guides (first trip, Today, offline, tools, privacy, FAQ), no Help-only language selector (follows app language, footer links to Settings ? Language), full-screen mobile drill-in, RTL. Guardrail/a11y/e2e updated; cache bust v124 / style.css settings/help / SW v97.
- [x] Simplified Change the plan group per owner decision: removed the separate Tradeoffs demo card from Work on trip (and from editable tool ids); Change trip remains the single place for plan changes, with previews and lock-conflict alternatives shown contextually inside it. Tradeoff backend/demo code kept for future contextual use; Work guide/README updated; guardrail asserts no Tradeoffs card; cache bust v125 / SW v98.
- [x] Trip check partial apply: each fixable finding now has an 'Include this safe fix' checkbox (all checked by default), header shows 'N of M selected' and the Apply button updates to 'Apply N safe fixes' (disabled at 0); Apply sends only selected findingIds to the existing review/apply endpoint, so users can apply just one or a few fixes and undo; score/remaining findings reflect the subset. Cache bust v126 / SW v99.
- [x] Higher-contrast surfaces for Settings & Help after owner feedback (black-on-black): lighter stage/cards (#191C26 stage / #222634 cards / #1B1F2B inputs & tiles), stronger 1px borders (rgba .14-.27), inset highlights + deeper modal shadow, brighter secondary/tertiary text, clearer active nav/card states; Help close/back labels localized. Cache bust v127 / settings.css/help.css v127 / SW v100.
- [x] Today & Insights declutter after owner feedback: Today & Watch now loads inline inside the Work panel (no popup; auto-load, Refresh Today button, day/time controls, legs, flight status, transit note, Something changed, Trip Watch all in the panel). Insights split into 4 focused tabs (Compare plans / Test a day / Facts & sources / Share & details) with one panel at a time; technical run metrics folded under Share & details; claim fields renamed to plain labels (Flight price, Hotel price, Mercat del Born hours, Day 2 weather); friendly headings/subcopy localized RU/HE/ZH. Guardrail/a11y updated; cache bust v128 / style.css settings+help v128 / SW v101.
- [x] Offline & Spend declutter: replaced the flat pile of 9 pill buttons with grouped action tiles and plain descriptions ? Offline & files (Offline Pack, Add to Calendar, Calendar sync), Spending & planning (Spend Tracker, Optimize plan), Memory & feedback (For You ? Memory, Save a memory, Send feedback), Multi-city (Multi-city plan). All IDs/handlers intact; group titles/descriptions localized RU/HE/ZH. Cache bust v129 / SW v102.
- [x] My Trips redesign (after Offline/Insights contrast feedback): dedicated high-contrast trips sheet (same 2026 surface tokens as Settings/Help: #191C26 stage, #1B1F2B cards, .16 borders, brighter text, deeper shadow), dark header with icon tile/title/subtitle, outlined search, distinct demo card with sparkle tile, trip cards with icon tile + Open label + delete confirm, empty states; full-screen mobile sheet with 44px targets; preserved all IDs/selectors/handlers; cache bust v130 / trips.css v130 / SW v103.
- [x] My Trips mode badges: every trip row now clearly shows its planning mode ? Deep Planning (orange), Quick Planning (teal), Instant Preview (gold), or Mode not recorded for legacy entries without a stored m
- [x] Work tools flattening: Work on trip now uses a flat rail of 9 trip jobs in 4 groups (Plan, Book, On the day, Understand your trip); removed the nested Trip Tools grid; Optimize plan lives in Change trip; Spending and Multi-city are inline panels; Offline & calendar is a 3-action panel; Memory, trip debrief and Feedback moved to Settings > Privacy & data.
- [x] Header/footer declutter: removed the permanent "Powered by openJiuwen" header chip, the footer branding/meta strip and duplicate page-footer branding; an About sheet in the header now explains estimates, Wikimedia photos, OpenStreetMap and links to TripWise on GitHub plus openJiuwen/ GitHub/ GitCode (localized in EN/RU/HE/ZH). Summary credit no longer repeats the engine name.
- [x] Wizard navigation declutter: removed duplicated section eyebrows that repeated the active rail/subtab label; removed the tutorial-like "Saved travel preferences..." row from planning steps (preferences still load silently and remain editable in Settings > Privacy & data).
- [x] Consistent wizard actions beside each step title: Next is the same primary control in the same top-right header position on every planner screen, Back is a quiet icon-only arrow (hidden on step 1), optional Skip sits next to them; the old per-screen Back/Continue/Discover/Find/Generate buttons and sticky bottom bar are gone.
- [x] My Trips "Quiet Index" rebuild: fixed header + count, Next-trip hero, grouped Upcoming / Drafts / Past list, search with clear, filter chips, duplicate disclosure, real row buttons (no nested click targets), accessible in-place delete confirmation with Esc-to-cancel/Keep focus, fixed sample strip; rows no longer show chevrons; layered slate surfaces replace flat black-on-black; localized date tiles, relative times and counts in all 4 languages.
- [x] Sample naming clarity: the permanent My Trips demo strip now says "Try a sample trip" with an "Open sample" button (no "demo" wording), distinguishing the pre-built 5-day Barcelona sample from Instant Preview mode badges; Help/docs updated.
- [x] Current verification: 190 pytest tests pass; axe audit 15 screens 0 serious+ violations; UX guardrail desktop + mobile + tools + rich sample flow 0 failures; cache-bust v132 / SW tripwise-shell-v105.
- [x] Three-zone workspace (after owner feedback against the reference app): below the stepper the app is now a true 3-column grid — left navigation sidebar (#navRail, 252px, raised slate with header + step/work tool rail), center trip workspace (context bar + active step/panel), right Agent Activity context panel (#sideCol, 340px, separate background + full-height card). Agent Activity is open by default on desktop (collapses via header) and remains a bottom sheet on mobile; left rail becomes horizontal tabs on mobile. View trip overview keeps its wide layout without side rails.
- [x] Trip context bar is part of the center content column now (lives inside #contentArea grid column 2, own raised background, shown from the first step) so it no longer floats as a separate strip; Next/Back stay in the same top-right position across steps with no vertical jump. Cache-bust v133 / SW tripwise-shell-v106.
- [x] Context bar honesty + declutter: on the first step it shows only what is known (origin, travelers) plus "Dates & budget — next step" and a neutral cost-estimate hint (no premature dates/budget); the real budget meter appears only once a real estimate exists, while bar height stays constant so Next never jumps. Removed the duplicate sidebar "Trip planner / Trip details" header (top brand + stepper already name the app/stage). Localized the context bar strings (from, of/over/left, cost hint, mobile Trip details toggle). Cache-bust v135 / SW tripwise-shell-v108.
- [x] Renamed user-facing "overview" wording to the product's existing names: edit banner now says "Editing your trip — changes appear in your trip." with "← Back to your trip"; region/aria labels say "Your trip"; no hidden third place called Overview.
- [x] Work on trip stepper fix (owner feedback): top 3-stage stepper now highlights stage 3 "Your trip" in Work on trip (stage 2 shows Done, never current); guardrail asserts active stage is trip and plan is done.
- [x] View trip / Work on trip sibling structure + no Agent Activity on trip screens (owner feedback): Agent Activity now appears only in planning steps where agents actually run; both Work on trip and View trip hide the right column. View trip stays airy and full-width as before (horizontal section pills under the hero, no sidebar menu); Work on trip keeps the left work-tools rail with a wide center panel; both share the same trip masthead and View/Work switch component and the same context bar/masthead placement logic.
- [x] Context bar confirmation logic (owner feedback): fresh first step shows only "Your trip summary will appear here as you fill in the steps." (no pre-filled Paris/2 travelers); after profile is confirmed the budget step shows From + travelers and "Dates & budget — not confirmed yet"; dates/budget appear only after the budget step is confirmed, and the budget meter appears only when an estimate exists.
- [x] View trip declutter: the top trip context bar is hidden on View trip because the trip masthead, hero chips and section nav already show route, dates, travelers and budget; it remains on Work on trip and all planning steps.
- [x] View trip pane separation: the trip masthead now sits in a full-width raised pane-header band directly under the stepper (same surface language as the wizard context strip, with bottom border), while the hero/map/budget content flows below on the main surface in a centered 1300px body — clear, calm separation from the top bar without duplicating trip facts.
- [x] View trip cohesive dark pane + restored destination hero photos (owner feedback): the lighter blue inset sheet was reverted because dark chips/cards clashed on it; View trip is again one cohesive dark surface ("everything together") separated from the top bar by a hairline and a quiet masthead band. Restored trips now sync TripStore before fetching hero/destination photos (fixes missing Seville photo on saved/server trips) and the hero image is isolated in its own stacking context so the pane background never covers it. Final View trip look: rounded #11141C pane framed on the darker canvas (margin 14px 18px, subtle border/shadow, same dark palette inside so chips/cards stay cohesive), masthead band on the same palette; hero photo layers use non-negative z-index (no isolation) so the mobile fixed action bar stays clickable. Weather forecast region is keyboard-focusable (tabindex=0, localized aria-label). Cache-bust v146 / SW tripwise-shell-v119.
- [x] Header critique decision (owner asked to think, not rush): after weighing compactness vs zone separation and long RU/HE labels, the 3-stage stepper stays on its own second line under the header (clear separation between app chrome and trip workspace, no crowding); header action order improved to frequency order: My Trips, Settings, Help, About.
- [x] Work on trip made a true sibling of View trip (View unchanged): same rounded trip sheet frame on the dark canvas, same masthead band + View/Work switch at identical coordinates, same centered body width/padding, same dark palette; Work no longer uses an outer full-height app sidebar or duplicated top context strip — the 9 tools live in an internal sticky rail card inside the sheet beside a wider tool panel. On mobile the tool rail becomes a compact scrollable 2-column panel inside the sheet.
- [x] Multi-city builder redesign (owner feedback): modern rounded form inside Work on trip — scope banner ("Planning for this trip: <name> — linked to your current trip; nothing changes until you save"), Route setup fields, numbered Stay cards (City/From/To), clear action block: "+ Add another stay" with hint "Adds one more city stop to your route" and primary "Check route & estimates" with hint that it checks dates/city order and shows transport/season/crowds/CO₂ without booking or changing the trip. Result actions renamed/clarified: "Save route to this trip" vs "Create a separate new trip" with explanation. EN/RU/HE/ZH.
- [x] About split: TripWise and openJiuwen are now separate cards; TripWise card links to TripWise GitHub, openJiuwen card links to openJiuwen website + GitHub only (GitCode removed).
- [x] Settings cleanup (owner feedback): Account & sync nav item now stacks label + email summary with ellipsis (no clipped email, no sidebar horizontal scrollbar); language order is English, 简体中文, Русский, עברית everywhere (settings picker + locale list); "Language & region" renamed to "Language & format" with a note that date/number/currency formatting follows the selected language (no fake region selector).
- [x] Trip group moved out of Settings into the trip context: removed from Settings nav/search/pane; new "Plan together" action in View trip hero opens a per-trip Trip group modal (invite, roles, comments, votes, forwarded confirmations) with copy stating it only affects the current trip.
- [x] View trip booking details are open by default: flight, hotel, car and attractions cards in "Your bookings" no longer start collapsed behind "Show details"; full times/amenities/rental/attraction details are visible immediately and can still be hidden with "Hide details".
- [x] Settings declutter: Travel memory has its own "Travel memory" pane under Plan (personalization, not Privacy & data); Privacy & data now only holds backup/restore/export + partner tags; Send feedback moved into Help center footer; Trip debrief moved to View trip actions (More); currency test isolated in temp DB.
- [x] View trip action bar hierarchy/grouping: only Save Trip is coral primary; Share Link + Plan together are soft secondary; WhatsApp/Email quiet share actions; divider; Packing List / Read Aloud / Print PDF; Copy, History and Trip debrief live under More. Desktop More opens an anchored popover menu (row height stays one line; no 2-row reflow); mobile More expands the fixed bottom action sheet.
- [x] Trip group auth refresh: opening Plan together now waits for /auth/me + group state (with a short "Checking who is in this trip…" status) before rendering, so signed-in users no longer see the sign-in prompt.
- [x] Share vs Copy disambiguation: "Share trip link" creates and copies a read-only URL to the trip (feedback "Link copied!"); "Copy itinerary" in More copies the day-by-day text itinerary (feedback "Itinerary copied!"). Labels/feedback localized in EN/RU/HE/ZH.
- [x] View trip section nav is now mobile-only: desktop View trip hides the Map/Itinerary/Budget/Good to know/Bookings jump bar (visible section headings + right rail are enough); mobile keeps the horizontal jump bar for the long page.
- [x] New trip one-click access: header now shows a New trip button whenever the current trip has progress (hidden on fresh start and on first step); it opens a confirmation dialog and starts a clean trip. My Trips keeps the same action next to the title. New trip sits left of My Trips in the header so My Trips / Settings / Help / About keep their positions. Mobile header switches to 3 columns when the button is present. Cache-bust v168 / SW tripwise-shell-v141.
- [x] New trip action in My Trips: button appears only when the current trip has progress (advanced past the first step, loaded a saved/shared/sample trip or has selections/itinerary); fresh landing has no button. Clicking asks for confirmation (saved trips stay, unsaved changes lost), then resets only the trip state (keeps language, planning mode and travel memory), clears offline snapshot and returns to step 1. Cache-bust v167 / SW tripwise-shell-v140.
- [x] Facts & what-ifs dissolved by user job: Plan styles is its own Work tool (Value/Balanced/Experience); Check trip has Issues + Facts & sources tabs; Today & alerts has Today & alerts + Test a day tabs; Details/run metrics removed from Work rail; Compare ways to plan renamed Quick vs Deep; Understand your trip group gone; legacy insights modal removed. Cache-bust v166 / SW tripwise-shell-v139.
- [x] Settings & Good to know fixes: Settings panes are mode-aware: AI connection is shown only for Quick Planning (with Key saved + model, or API key needed); Deep Planning shows Chat mode + Results per step; Instant Preview shows only the Planning mode card (AI connection and Results per step are hidden as unused); the Settings `Good to know` grid was fixed so Before you go spans full width in two columns and no longer stretches Exchange rate or leaves empty card areas. Cache-bust v174 / SW tripwise-shell-v147 (adds TW 4.0 planning advisory strip; includes mode-aware Settings panes, Before you go `&` fix, mobile bottom wizard bar and tap-to-open Agent Activity).
- [x] One canonical share link: removed the duplicate server "Share a read-only link" UI from Work on trip ? Facts & what-ifs ? Details (was Share & details); View trip "Share trip link" is the single share action. Details tab now shows technical run metrics only; server /s/<token> API kept for compatibility. Cache-bust v165 / SW tripwise-shell-v138.
- [x] View trip / Work on trip tools split (owner feedback): Download Offline Pack and Add to Calendar (.ics) moved into View trip ? More; Work on trip's "Offline & calendar" tile panel replaced by an inline Calendar sync panel (no popup/modal): main .ics check first, optional calendar links & connections folded under a details section. Legacy openCalendarSync() now jumps to the inline panel. Cache-bust v164 / SW tripwise-shell-v137.
- [x] Stepper clarity: completed stages that remain clickable now say "Edit" (RU Редактировать, HE עריכה, ZH 编辑) instead of "Done", with tooltip "Edit: <stage>". Cache-bust v163 / SW tripwise-shell-v136.
- [x] Context bar height stability: collapsed trip context bar is now a fixed two-row summary ? the facts line stays single-line (no wrap), fades at the edge plus a "Trip details" toggle appears only when content overflows (same pattern as mobile); the budget meter row has fixed height. Next/Back stay in the step header (not moved into the context row). Cache-bust v162 / SW tripwise-shell-v135.
- [x] Help cleanup: removed the Help sidebar footer language/settings block (Help follows the app language; changing language belongs in Settings ? Language & format); the single Feedback action moved to the Help top bar so it stays reachable on mobile too. Feedback wording is now honest about local storage: "Feedback" + "Save feedback" (EN/RU/HE/ZH) instead of "Send feedback". Cache-bust v161 / SW tripwise-shell-v134.
- [x] Removed the redundant Settings rail footer ("All changes saved" + "Interface language: English ? Change in Settings"): language already has its own Language & format pane in the rail, and the global saved badge was misleading for sections with explicit Save buttons. Cache-bust v160 / SW tripwise-shell-v133.
- [x] Removed the meaningless "Personal" chip from Settings ? Travel memory and the duplicated card title/helper copy (the pane header already names it, and every preference is personal).
- [x] Save Trip honesty pass: repeated Save (including after opening a trip from My Trips) updates the same local snapshot/entry instead of appending duplicates; the Save button is disabled while a save is in flight; My Trips shows the current unsaved trip as an explicit draft card ("Not saved yet" + "Save to My Trips") that disappears once saved. `tripwise_active_trip` snapshot now remembers the local entry id for offline restore. Cache-bust v159 / SW tripwise-shell-v132.
- [x] Settings ? Travel memory is now fully inline: the memory list with On/Off toggles, delete, applied-to-new-plans chips and add-memory input renders directly inside the pane; the intermediate "Open Travel Memory" button and the legacy `#memoryModal` popup were removed. `openMemoryModal()` now routes to Settings ? Travel memory for old callers. Cache-bust v158 / SW tripwise-shell-v131.
- [x] Trip group "Trip Room" redesign (subagent critique + owner request): new `.tg-modal` 880x760 sheet with Playfair header, kicker/subtitle, tabs People / Discussion / Votes / Confirmations, card layouts, member avatars/roles/pending invites, owner-only invite card with local invite code + copy, composer + comment feed, vote bars + apply-winner, forwarding address + copy/reset + paste/import confirmation, gate states (signed out with Account & sync CTA, unsaved trip with Save trip CTA, load error with retry, non-member join by code), 44px controls, mobile full-screen layout, dedicated static/css/group.css, loading/auth refresh on open. Cache-bust v157 / SW tripwise-shell-v130.ode. New saves record top-level mode; canonical/server state persists planningMode (fallback legacySnapshot serverMode/sm + sample demoVariant); search also matches mode names; My Trips count/labels unchanged. Cache bust v131 / SW v104.
