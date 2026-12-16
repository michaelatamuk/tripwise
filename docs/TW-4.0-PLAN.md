# TripWise 4.0 — Agentic Trip Companion (Working Plan v4)

> **Status:** v4 — v3 execution spec + proactive planning guardrails before Your trip; ready for owner approval  
> **Baseline:** `main` after `33ef866` (TripWise 3.x local-first app)  
> **Date:** 2026-12-16  
> **Version note:** v2 narrowed 4.0 to a safer, buildable agentic core (auto-apply, group negotiation, post-trip learning, offline maps and live price/flight adapters moved to 4.1). v3 adds the remaining execution artifacts: canonical JSON schemas, full endpoint authorization matrix, mode × mission capability matrix, wireframes and state inventory, error/retry/timeout/retention catalog, and staffing/sequence/sign-off plan. v4 adds proactive planning guardrails during option steps 3–7 so the agent gives useful proactive advice before the trip exists, not only after Your trip.

> **Implementation status (repository):** checklists below are updated for 4.0: every M0–M5 task is checked except **M2.1a** (agent-led planning from step 0 before “Your trip”, not included in 4.0). See [`docs/TW-4.0-RELEASE-NOTES.md`](TW-4.0-RELEASE-NOTES.md) for what is implemented, operator flags, shadow-mode sign-off, verification commands and honest limits/4.1 deferrals.

**Core idea:** TripWise becomes a proactive travel agent with brakes: it holds the trip brief, watches the trip while TripWise is running and reachable, uses approved tools, notices problems, proposes verified changes, and applies them only with traveler approval.

---

## 0. Product contract and operating model

### 0.1 What 4.0 is

- **A deterministic mission engine with constrained AI**, not an open-ended model tool loop.
- **A proposal system**: every change is a verified proposal with server-minted evidence, plain impact summary, diff, expiry, approval and undo/conflict handling.
- **Proactive but honest watching**: weather and manual/imported trip events in 4.0; live price, flight-status and routing adapters are provider-dependent and scoped separately.
- **Agent-led planning from step 0**: the brief/command input is available before the wizard is finished; `plan_trip` can ask at most 3 high-impact questions, run the existing planning flow, fill wizard options within the brief, and let the traveler either accept the verified plan in one step or review the wizard steps before reaching **Your trip**.
- **Proactive planning guardrails (steps 3–7)**: while choosing options, quiet deterministic hints warn about budget overrun, pace/walking, date/booking mismatches, tight transfers, closures and weather risk in the forecast window — with a fix action or alternative, dismiss/cooldown and no modal spam; works without a model key.
- **Phone-friendly trip companion**: Today briefing, offline wallet and queued local captures; offline is read/capture, not agent execution or approval.
- **Local-first and free-host safe**: no account/paid cloud required; clear access modes and lite behavior.

### 0.2 What 4.0 is not

- No automatic payments, bookings, cancellations or external messages.
- No model-accessible `apply` tool; only the server approval endpoint can apply a verified patch.
- No arbitrary webpage fetching tool in 4.0 (curated official links remain links).
- No mutating auto-apply in 4.0: the only autonomy levels are **Suggest only** and **Ask before changing**.
- No second planner: the agent uses existing wizard/planning engines, `patch_engine`, `checker`, `evidence`, `review_service`, `today_service`, `simulator_service`.
- No group negotiation agent, post-trip learning loop, offline map packs or live price/flight provider integration in 4.0 (4.1 backlog).
- No claim of live data, offline execution or background monitoring when the server is asleep/offline/unreachable.

### 0.3 Operating model (must be reflected in all UI copy)

| Mode | Where it runs | What works | Agent policy |
|---|---|---|---|
| **Local single-user** | User's computer, loopback (`127.0.0.1:3025`) | Everything local; predictions/watches while app is running and online | Agent allowed; anonymous local owner is trusted on that machine |
| **Hosted / self-hosted** | VPS/Docker/Render with Basic auth or optional accounts | Full app when online; scheduler only while service is awake | Agent requires authenticated owner/editor; settings/model base URL admin-only; per-trip membership enforced |
| **Free Render demo** | Shared ephemeral service, no disk | Showcase/sample, sample trips | `TRIPWISE_AGENT_ENABLED=0` and scheduler off by default; if explicitly enabled, require Basic auth and warn data/agent traces are ephemeral; no personal data promise |
| **Phone during trip** | Same Wi-Fi/tunnel to own server | Full app while reachable | Agent sheet works only when server reachable |
| **Offline** | PWA/offline pack | Reading trip, wallet, day notes/checklists, queued local captures | No agent runs, no proposal approval, no external action queued |

**Watching truth:** mission cards say **“Checks while TripWise is open”** unless a hosted scheduler is deliberately enabled; show `Last checked` and `Paused while server was asleep` state.

---

## 1. Release scope and effort (after critique)

### 1.1 4.0 scope (only what ships in this release)

| Slice | Goal | Work packages | Exit criteria |
|---|---|---|---|
| **4.0-alpha** | Safe agent that plans and edits | M0, M1, M2 | Brief + deterministic missions; server-verified proposals; Agent sheet/panel; approve/undo/conflict; security & migration tests |
| **4.0-beta** | Honest watching + on-trip companion | M3, M4 | One scheduler replaces old watch poller; weather + manual/booking/flight event watches; shadow mode; Today briefing; offline wallet + local queue |
| **4.0-GA** | Hardening, i18n/a11y, docs, rollout | M5 | Full gates, docs/help, flags, migration rehearsal, RC |

### 1.2 Explicitly deferred to 4.1

- Mutating auto-apply safe rules and level-2 autonomy.
- Group negotiation agent (existing Trip Room polls/comments remain).
- Post-trip debrief learning loop (keep existing explicit memory add).
- Region offline map packs (keep current schematic offline pack + offline wallet).
- Live price watch and live flight status/tracking adapters until named providers/credentials exist.
- Arbitrary web fetch/extraction tools.
- Free-form model-driven tool-calling planner.

### 1.3 Realistic effort estimate (dev-days, one to two developers; includes design, i18n/RTL, tests, docs, 20% buffer)

| Workstream | Estimate | Notes |
|---|---:|---|
| M0 Baseline, migration runner, flags, threat model | 6–8 d | real versioned migration + backup + access matrix |
| M1 Access, evidence, policy, deterministic runtime, proposals | 19–25 d | largest safety core; includes full hosted auth/ownership hardening |
| M2 Agentic plan/edit flows (from step 0) + proactive planning guardrails + Agent panel/sheet + brief UI | 20–25 d | deterministic workflows + constrained model |
| M3 Scheduler consolidation, watches, notifications, shadow mode | 12–16 d | weather/manual events; no live provider assumptions |
| M4 Today briefing, offline wallet, local queue, calendar proposals | 9–12 d | no offline maps in 4.0 |
| M5 QA, i18n/RTL, a11y, guardrail, eval, docs, rollout | 11–15 d | cross-slice hardening |
| **Total 4.0** | **77–101 d** | ~8–10 weeks with 2 devs; 4.1 items add 35–50 d |

Estimates are planning ranges, not promises; provider contracts, security review and live-model tuning are separate dependencies.

---

## 2. Architecture, access model and contracts

### 2.1 Modules

**Backend new package `services/agent/`:**
- `brief.py` — brief schema/defaults from trip + approved Travel memory; hard limits.
- `access.py` — actor/auth mode resolution, trip role checks, admin checks, CSRF/ownership helpers.
- `policy.py` — Suggest / Ask levels, permission matrix, lock/no-spend/no-auto-apply checks, re-verify at apply.
- `catalog.py` — read-only server tool catalog over existing services with typed schemas, timeouts, cache, redaction, server-minted evidence IDs.
- `missions.py` — deterministic mission workflows (`plan_trip`, `edit_trip`, `watch_weather`, `watch_trip_event`, `today_briefing`, `reflow_day`, `calendar_update`, `memory_proposal`), bounded model use for interpretation/narrative only.
- `verifier.py` — wraps `patch_engine`, `checker`, `evidence`; validates patch, locks, dates, budget, conflicts, hours, walking, source honesty, no-op, base revision.
- `proposals.py` — create/dedupe/supersede/expire; deterministic impact/why from verified patch + server evidence; approve/reject/adjust; inverse-patch undo with conflict handling.
- `scheduler.py` — one SQLite job queue/worker replacing/absorbing `_watch_poller_loop`; leases, retries, backoff, quiet hours, shadow mode.
- `inbox.py` — proposal/mission/event queries, SSE cursor + state resync, polling fallback.
- `planning_guard.py` — deterministic pre-trip advisory checks over draft planning state (budget, pace, dates, transfers, weather window, closures), debounced, ephemeral, no DB mutation.
- `evals.py` — deterministic fake-model/provider tests and local smoke scenarios.

**Existing modules reused/extended:** `patch_engine.py`, `checker.py`, `evidence.py`, `review_service.py`, `replan_service.py`, `simulator_service.py`, `today_service.py`, `watch_service.py` (migrate into scheduler), `notify_service.py`, `push_service.py`, `providers.py` (provider adapters remain gated), `flight_status_service.py` (manual only), `booking_service.py`, `inbound_service.py`, `calendar_service.py`, `spend_service.py`, `memory_service.py`, `offline_pack_service.py`, `collab_service.py`, `store.py`, `auth_service.py`, `routers/trips.py`, `routers/travel.py`, new `routers/agent.py`.

**Frontend new/extended:** `static/js/agent.js`, `agent_offline.js`; extend `api_call.js`, `state.js`, `trip_store.js`, `navigation.js`, `main_renderer.js`, `events` markup in `index.html`, `responsive.css`/`events.css` or new `agent.css`, `sw.js`, `i18n.js`/`i18n_toasts.js`.

### 2.2 Access model and threat model (blocker from critique)

**Modes and rules:**
- **Local anonymous:** server bound to loopback by default; local trust model; no multi-user claims. If bound to `0.0.0.0`, require password or explicit warning.
- **Hosted Basic auth:** one shared workspace behind `TRIPWISE_ACCESS_PASSWORD`; admin only for global settings/model endpoint/keys; agent settings admin/owner-only.
- **Optional accounts:** every trip has explicit owner/members (`trip_members`); agent brief/missions/proposals/traces readable/writable only by members; viewers read-only, editors propose/approve within role, owner controls brief hard limits, autonomy, budgets, deletion. Existing anonymous/legacy trips: claim owner on first authenticated mutation, record `auth_mode=local_anonymous|shared_password|account`.
- **Global settings protection:** `PUT /api/settings` (model base URL/key/endpoints) requires owner/admin in hosted modes; anonymous local only in loopback mode.
- **Free Render default:** agent disabled + scheduler off unless explicitly enabled with Basic auth; docs clearly state shared ephemeral database; no personal-data promise.
- **CSRF & abuse:** cookie-authenticated state-changing endpoints require CSRF token + SameSite; per-user/trip quotas + existing IP rate limits for run-now/approve/watch creation.
- **Audit fields:** every mission/run/proposal/approval stores `actor_user_id`, `actor_role`, `auth_mode`.

### 2.3 Autonomy (4.0)

| Level | Name | Allowed |
|---|---|---|
| 0 | **Suggest only** | Create proposals/notes; no writes |
| 1 | **Ask before changing** (default and maximum in 4.0) | Create verified proposals; apply only after explicit Apply, re-verified against current revision |

No mutating auto-apply in 4.0. Non-mutating maintenance (refresh cache, rebuild offline pack, mark notification read) runs without approval but is audit-logged.

### 2.4 Evidence and approval integrity

- **Server-minted evidence:** every tool result that can appear in a proposal gets a server-generated `evidence_id` with provider, canonical URL (or source label), fetchedAt, method, raw value, unit and freshness. Proposals reference `evidence_id`s only; the model cannot author proof strings or URLs.
- **Deterministic explanation:** `title`, `summary`, `why`, `impact` chips (money/time/walking/locks) and before/after diff are generated server-side from the verified patch + evidence. Optional model narrative is stored separately and clearly labeled.
- **Preview hash:** `preview_hash = sha256(canonical({proposalKind, baseRevisionSeq, patch, evidenceIds, impacts, policyVersion}))`. Any change to patch/evidence/impact/base revision invalidates it.
- **Approval binding:** `POST /api/agent/proposals/{id}/approve` requires `{previewHash, baseRevisionSeq, idempotencyKey}`. Server checks status pending, hash match, trip revision equals `baseRevisionSeq`, locks and policy at apply time; atomically applies through `patch_engine` and writes a new revision. Stale/expired → 409 `stale_proposal` with refresh/resubmit path; duplicate idempotency key returns same revision.
- **Undo semantics:** if the agent-applied revision is still current, Undo applies an inverse patch/revision (not blind restore). If the user edited the trip afterwards, undo returns `conflict` and offers a review diff; never silently discards later user edits.
- **No-op / dedupe:** identical patch+base hash supersedes older pending proposal; rejected proposals have per-event cooldown.

### 2.5 SQLite schema additions (real constraints, indexes, retention)

```sql
CREATE TABLE IF NOT EXISTS trip_agent_briefs (
  trip_id TEXT PRIMARY KEY REFERENCES trips(id) ON DELETE CASCADE,
  autonomy_level INTEGER NOT NULL DEFAULT 1 CHECK (autonomy_level BETWEEN 0 AND 1),
  brief_json TEXT NOT NULL DEFAULT '{}',
  quiet_hours_json TEXT NOT NULL DEFAULT '{}',   -- {"timezone":"Europe/Berlin","start":"22:00","end":"07:00"}
  limits_json TEXT NOT NULL DEFAULT '{}',        -- maxSteps,maxToolCalls,maxSeconds,modelCallQuota
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS agent_missions (
  id TEXT PRIMARY KEY, trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  kind TEXT NOT NULL, title TEXT NOT NULL, status TEXT NOT NULL,
  goal_json TEXT NOT NULL, schedule_json TEXT NOT NULL DEFAULT '{}',
  budget_json TEXT NOT NULL DEFAULT '{}',
  created_by TEXT, created_auth_mode TEXT, updated_by TEXT,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL, last_run_at TEXT, next_run_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_agent_missions_trip_status ON agent_missions(trip_id, status);

CREATE TABLE IF NOT EXISTS agent_runs (
  id TEXT PRIMARY KEY, mission_id TEXT REFERENCES agent_missions(id) ON DELETE SET NULL,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  actor_user_id TEXT, actor_role TEXT, auth_mode TEXT,
  trigger TEXT NOT NULL, status TEXT NOT NULL, workflow TEXT NOT NULL,
  mode TEXT, model TEXT, started_at TEXT NOT NULL, finished_at TEXT,
  steps INTEGER NOT NULL DEFAULT 0, tool_calls INTEGER NOT NULL DEFAULT 0,
  tokens_in INTEGER, tokens_out INTEGER, cost_usd REAL, cost_reported INTEGER NOT NULL DEFAULT 0,
  error_code TEXT, error_message TEXT, trace_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_agent_runs_trip_time ON agent_runs(trip_id, started_at);

CREATE TABLE IF NOT EXISTS agent_tool_calls (
  id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  tool_name TEXT NOT NULL, permission TEXT NOT NULL, status TEXT NOT NULL,
  args_redacted_json TEXT, evidence_id TEXT, result_summary TEXT,
  duration_ms INTEGER, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_agent_tool_calls_run ON agent_tool_calls(run_id);

CREATE TABLE IF NOT EXISTS agent_evidence (
  id TEXT PRIMARY KEY, trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  run_id TEXT REFERENCES agent_runs(id) ON DELETE SET NULL,
  provider TEXT NOT NULL, source_type TEXT NOT NULL CHECK (source_type IN ('live','official','estimate','unknown')),
  source_url TEXT, fetched_at TEXT NOT NULL, method TEXT NOT NULL,
  raw_json TEXT NOT NULL, freshness_seconds INTEGER, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_agent_evidence_trip ON agent_evidence(trip_id, created_at);

CREATE TABLE IF NOT EXISTS agent_proposals (
  id TEXT PRIMARY KEY, trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  mission_id TEXT REFERENCES agent_missions(id) ON DELETE SET NULL,
  run_id TEXT REFERENCES agent_runs(id) ON DELETE SET NULL,
  status TEXT NOT NULL, kind TEXT NOT NULL,
  title TEXT NOT NULL, summary TEXT NOT NULL, why TEXT NOT NULL,
  confidence TEXT NOT NULL, evidence_ids_json TEXT NOT NULL DEFAULT '[]',
  patch_json TEXT NOT NULL, impacts_json TEXT NOT NULL DEFAULT '{}',
  preview_hash TEXT NOT NULL, base_revision_seq INTEGER NOT NULL,
  expires_at TEXT, created_by TEXT, created_auth_mode TEXT,
  created_at TEXT NOT NULL, resolved_at TEXT, resolved_by TEXT,
  applied_revision_id TEXT, reject_reason TEXT
);
CREATE INDEX IF NOT EXISTS idx_agent_proposals_trip_status ON agent_proposals(trip_id, status);
CREATE INDEX IF NOT EXISTS idx_agent_proposals_hash ON agent_proposals(trip_id, preview_hash);

CREATE TABLE IF NOT EXISTS agent_jobs (
  id TEXT PRIMARY KEY, trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  kind TEXT NOT NULL, dedupe_key TEXT, due_at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'queued', attempts INTEGER NOT NULL DEFAULT 0,
  lease_until TEXT, locked_by TEXT, payload_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
  UNIQUE(trip_id, kind, dedupe_key, due_at)
);
CREATE INDEX IF NOT EXISTS idx_agent_jobs_due ON agent_jobs(status, due_at);
CREATE INDEX IF NOT EXISTS idx_agent_jobs_trip ON agent_jobs(trip_id);

CREATE TABLE IF NOT EXISTS agent_watch_state (
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  watch_key TEXT NOT NULL, last_checked_at TEXT, last_value_json TEXT,
  last_notified_at TEXT, cooldown_until TEXT,
  PRIMARY KEY (trip_id, watch_key)
);
CREATE TABLE IF NOT EXISTS agent_events (
  id TEXT PRIMARY KEY, trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  seq INTEGER NOT NULL, type TEXT NOT NULL, payload_json TEXT NOT NULL,
  created_at TEXT NOT NULL, UNIQUE(trip_id, seq)
);
CREATE INDEX IF NOT EXISTS idx_agent_events_trip_seq ON agent_events(trip_id, seq);
```

**Rules:** every new table included in export/import, backup/restore, delete, duplicate, share privacy policy; retention cleanup (e.g., runs/tool args/traces 30 days/500 per trip by default; proposals resolved 90 days; jobs completed 7 days; configurable; evidence referenced by pending proposals retained until resolved/expired). No write transaction held while waiting on model/provider/network.

### 2.6 Migration runner (must be built in M0)

`store.init_db()` currently executes DDL and writes schema_version. M0 replaces this with a versioned migration runner:
1. Detect current `schema_version` (handle legacy DBs with no version).
2. Create a backup copy via SQLite backup API before migrating (unless `TRIPWISE_FAST_MIGRATE` in tests).
3. Run numbered migrations each in a transaction; update `schema_version` only on success.
4. On failure restore backup / leave DB untouched and surface clear error.
5. Tests start from a populated v3 database fixture containing trips/revisions/bookings/shares/expenses/watches/comments and verify data + new tables + export/import.

### 2.7 Actual tool catalog for 4.0 (real capabilities only)

| Tool | Existing source | Data state in 4.0 |
|---|---|---|
| `get_trip`, `get_revision`, `get_locks` | TripStore/trips | local |
| `get_weather` | weather/Open-Meteo service | live when online, cached with timestamp; otherwise unavailable |
| `get_quotes` | provider_quotes/providers | **provider-dependent**; if no adapter/key, unavailable (no fake prices) |
| `get_flight_status` | flight_status_service | **manual/user-entered status only** in 4.0 |
| `get_routing` | routing_service | straight-line/estimated or provider when available; label estimate |
| `get_official_sources` | travel_info_service | curated official links (link-only, no page fetch) |
| `get_bookings`, `get_booking_matches` | booking_service/inbound/calendar | local |
| `get_spend` | spend_service | local |
| `get_travel_memory` | memory_service | local, approved memories only |
| `get_group` | collab_service | local/shared if member |
| `propose_patch`, `propose_reflow`, `propose_calendar_update`, `propose_memory` | new propose-only tools | create proposals; never mutate |

No arbitrary URL fetch tool; no model tool loop. Model is used for intent parsing from brief/command and optional labeled narrative, with strict schema and timeout; deterministic workflows do the planning/checking and option selection.

### 2.8 Runtime: deterministic mission workflows + bounded model use

- Each mission kind has an explicit server workflow function (e.g., `watch_weather` = load trip → fetch weather evidence → detect outdoor conflicts → call simulator/replan/patch engine candidates → verify candidate → proposal). No open-ended step loop.
- Optional model call is one or two bounded steps for: parsing free-text command into structured intent, choosing among precomputed options by stated preference, or drafting non-authoritative narrative. Model cannot call apply or fetch URLs.
- **Enforceable budgets:** max steps (default 6, max 10), max tool calls (default 8), max wall time (default 30s for Quick/Lite; Deep has explicit separate budget and watchdog), max input/output tokens where supported, `modelCallQuota` per trip/day and global kill switch. Cost cap enforced only if a server-side model price table exists; otherwise UI shows tokens/time and `cost —`; no false promise of USD cap.
- **Two-stage watches:** deterministic poll first; threshold/cooldown/quiet-hours check; only then optional model call if event is high-signal and user opted in. No model call on every poll by default.
- Cancellation aborts cooperative steps; provider requests use timeouts; in-flight provider cost may already occur (documented; UI says “stops further steps”).
- No planning/apply while server is asleep/offline; missions show paused/last-checked state.

### 2.9 Scheduler consolidation (no duplicate alerts)

- One scheduler/worker owns all background checks. When `TRIPWISE_AGENT_SCHEDULER=1`, existing `_watch_poller_loop()` is disabled; its weather poll logic is called by the scheduler adapter.
- Migrate existing `watches` and open `trip_events` into agent missions/events via idempotent backfill; old weather alerts become `trip_event`/proposal adapters pointing to the same Agent proposals surface.
- Existing Today & alerts / Test a day / Check trip / Review Board stay in their places; they create proposals/events in the same store where they propose a trip change. One Apply/Undo path (`patch_engine`).
- Tests prove old+new enabled does not create duplicate notification/proposal; shadow mode runs detectors without notifying, logs would-notify outcomes for false-positive review.

### 2.10 API contracts (revised)

| Method + path | Rules |
|---|---|
| `GET/PUT /api/trips/{id}/agent/brief` | owner/editor; owner for autonomy hard limits; validation errors plain |
| `POST/GET /api/trips/{id}/agent/missions` | editor create; list member-readable; owner delete; capability check rejects unavailable missions up front |
| `POST /api/agent/missions/{id}/run` | editor; rate-limited; 409 busy; only while reachable; manifest of budget |
| `POST /api/agent/missions/{id}/pause` · `/resume` | editor/owner |
| `GET /api/trips/{id}/agent/proposals` | member-readable; filters status; counts |
| `POST /api/agent/proposals/{id}/approve` | body `{previewHash, baseRevisionSeq, idempotencyKey}`; editor; atomic re-verify; CSRF in cookie modes |
| `POST /api/agent/proposals/{id}/adjust` | editor; returns editable patch/manual controls; re-verify on submit |
| `POST /api/agent/proposals/{id}/reject` | editor; optional reason; cooldown |
| `POST /api/agent/proposals/{id}/undo` | body `{revisionId, idempotencyKey}`; undo only if current revision matches; conflict 409 with review diff |
| `GET /api/agent/runs/{id}` | member-readable redacted trace; cost `—` when unreported |
| `GET /api/trips/{id}/agent/events/stream` | SSE with per-trip monotonic `seq`; reconnect via `Last-Event-ID`; fallback polling `/api/trips/{id}/agent/events?afterSeq=` |
| `POST /api/trips/{id}/agent/offline-queue` | accepts local-safe items only (notes, checklist ticks, dismissals, queue-safe capture); never queued external actions |
| `POST /api/travel/planning-advisories` | draft-state checks for steps 3–7; no persistence/mutation; returns advisory ids, severity, plain message, evidence/source freshness, optional fix action/alternative; works deterministic/sample without model; rate-limited/debounced; honours dismissals by draft hash + step |

SSE events persisted in `agent_events`; client resyncs on reconnect; no duplicate apply from event replay (idempotency keys). Polling fallback on mobile/background/proxy failure.

---

## 3. UX specification (revised)

- **Naming:** use **Agent** in planning column (tabs `Proposals` / `Activity`); on View/Work open a compact **Agent** sheet (button with tiny dot when proposals need attention; no numeric red badge on View trip; count shown inside panel). No “Agent Inbox” duplicate label.
- **Planning right column:** `Proposals` tab lists pending proposals/missions; `Activity` preserves existing live agent log. Mobile stays collapsed by default and opens only on tap.
- **View trip airiness invariants:** no permanent sidebar, no banner, no new section, no layout shift, no animated badge; sheet closed by default; small masthead Agent button is the only entry point. Work on trip keeps its grouped tools and agent entry in masthead/sheet.
- **Proposal card:** deterministic title/summary/why/impact generated server-side; evidence rows with Live/Estimate/Official/Unknown badges + source/time; expandable diff; Apply / Adjust / Dismiss; Undo toast; stale/error/expired/applying states; confidence labels defined by rule (e.g., high = verified live/official evidence + no warnings; medium = estimate/cached; low = incomplete provider info; never model self-score).
- **No focus stealing:** background proposal arrival uses polite `aria-live` and a dot; focus moves only after user opens the panel/proposal. Escape closes sheet; focus trap; scroll lock; 44px controls; RTL.
- **Brief & autonomy UI:** default Ask before changing; Suggest only option; hard limits locked/plain; quiet hours with per-user timezone selector; model/tool quota text simple.
- **Disabled up front:** capabilities API drives chip/button states before mission creation (`Needs model key`, `Live prices need a provider`, `Watches only while TripWise is open`) instead of failing after.
- **SSE/polling states:** reconnect toast quietly; offline banner; run trace drawer shows steps/tools/time/tokens with `—` where unreported.
### 3.4 Proactive planning guardrails (steps 3–7)

**Where:** a quiet inline advisory strip/card under the step header (and mirrored in planning Agent panel **Proposals** tab as `Planning hint` items) on steps **Destinations, Flights, Hotels, Car Rental, Attractions** (and Itinerary preview); never modal, never blocking navigation except real validation errors.

**Checks (deterministic, server/checker-derived; no model required):**
- **Budget guard:** selected/estimated flight+hotel+car+attractions + planned daily spend vs trip budget; warning when forecast exceeds total/remaining; shows delta and `Find cheaper options` / `Adjust budget` action.
- **Date & nights sanity:** hotel nights vs trip dates, outbound/return date alignment, car rental pickup/dropoff vs trip window, one-night/same-day turnaround warnings.
- **Fit & pace:** too many attractions for available days, walking/time estimate over brief limits, too many early starts/unrealistic day.
- **Transfers & closures:** tight airport-to-hotel/flight transfer estimates, arrival/departure time conflicts, selected attractions closed/seasonal or unavailable in dates (when source exists; otherwise no claim).
- **Weather risk (only within forecast horizon):** selected outdoor-heavy days with rain/extreme heat; suggests reorder/preview; if outside horizon show `Forecast later` not a fake prediction.
- **Consistency:** home city/origin mismatch, duplicate picks, missing required selection.

**Rules / anti-noise:**
- Debounce 400 ms after selection/budget change; compute locally/deterministically; max **2 visible hints** per step (highest severity first; more under “+N more” / panel).
- One hint per rule key + material state hash; dismissing a hint remembers `dismissedKey = hash(step, ruleId, relevant selection/budget)`; it reappears only if the relevant state changes materially. Do not re-show on every render.
- Severity: `warning` (needs attention) or `tip`; no blocker unless existing validation error. Polite `aria-live` announcement; no focus stealing; keyboard accessible; mobile inline below context/above options; RTL.
- `Apply fix` only performs the suggested normal user action/opens preview (`Select alternative`, `Open Flights`, `Reorder preview` → existing patch/selection flow); no background mutation; user click required. If an alternative option is suggested, show why/cost/time and let user choose; never auto-replace.
- Works in sample/no-key/offline planning state from local calculations; weather needs online Open-Meteo; unavailable provider → omit that check with no fake reason.
- Advisory output includes deterministic source/evidence label (`Estimate from selections`, `Forecast · Open-Meteo`, `Opening hours` etc.), timestamp/freshness when live; no agent run/trace required; not stored in `agent_proposals` unless user turns a suggestion into a full saved-trip change after Your trip.

### 3.5 Feature flags & settings

- **Feature flags:** `TRIPWISE_AGENT_ENABLED`, `TRIPWISE_AGENT_SCHEDULER`, `TRIPWISE_AGENT_SHADOW_WATCHES`, `TRIPWISE_AGENT_MAX_STEPS`, `TRIPWISE_AGENT_MAX_SECONDS`, `TRIPWISE_AGENT_MODEL_QUOTA_PER_DAY`, `TRIPWISE_AGENT_RETENTION_DAYS`. Safe defaults: off on free/ephemeral hosted config, on for local dev/demo after M0.
- **i18n/a11y:** all new copy EN/RU/HE/ZH, plural/date/currency, RTL, axe zero serious+ across new surfaces; 390px no overflow.

---

## 4. Detailed work breakdown (revised)

### M0 — Baseline, access audit, migration runner, flags (6–8 d)

- [x] **M0.1 Baseline & threat model document (1.5 d)** — write access/auth matrix for local/hosted/free-Render/accounts; audit existing trip routes/settings endpoints; record existing gaps; define free-host policy. *Accept:* owner signs off matrix; security notes stored in plan/docs.
- [x] **M0.2 Migration runner + backup (2 d)** — versioned migrations, SQLite backup before migration, transaction per migration, legacy DB upgrade, export/import/backup/restore hooks. *Accept:* populated v3 DB fixture upgrades without data loss; failure restores backup; restart idempotent.
- [x] **M0.3 Flags, capabilities endpoint, lite/free config (1.5 d)** — env/config flags, `GET /api/agent/capabilities`, Render-free defaults (agent off/scheduler off unless explicit Basic auth + flag). *Accept:* tests for defaults, disabled reasons, no secret leaks.
- [x] **M0.4 Deterministic eval harness (1–1.5 d)** — fake model/provider/clock, offline `scripts/eval_agent.py` scaffold with fake trace assertions. *Accept:* runs in CI with zero network; baseline file created.
- [x] **M0.5 Baseline checks** — existing pytest/guardrail/a11y green before changes; record command outputs. *Accept:* baseline report.

### M1 — Access, evidence, policy, deterministic runtime, proposals (18–24 d)

- [x] **M1.1 Access & ownership hardening — ALL existing trip/settings routes + new agent routes (5 d)** — implement `services/agent/access.py` + shared route dependencies from Appendix D: enforce trip membership/owner checks on all existing `/api/trips` read/write/delete/export/duplicate/share/backup routes in hosted/account modes (with documented local-loopback anonymous trust mode); owner/admin-only global settings, model endpoint/key, restore/import; agent brief/missions/proposals/traces membership+role checks; CSRF for cookie auth; per-user/trip quotas; actor/auth_mode audit columns. *Accept:* full endpoint authorization matrix tests (Appendix D) across anonymous local/shared password/accounts/share guests; non-member cannot read any trip, docs, brief, traces, proposals; viewer read-only; editor propose/approve; owner/admin settings; CSRF rejection; legacy trips claimed safely on first authenticated mutation.
- [x] **M1.2 Brief + store + APIs (2 d)** — brief schema/defaults, autonomy 0/1, quiet hours with timezone, limits, export/import/delete. *Accept:* validation/persistence tests; no-save-before-explicit; timezone/DST tests for quiet hours.
- [x] **M1.3 Evidence store + server-minted evidence (2 d)** — `agent_evidence`; tool wrappers mint evidence IDs; sourceType rules (`live` requires provider response/timestamp; manual flight status = official/manual or estimate; no fabricated URLs); retention. *Accept:* fabricated/missing evidence cannot become `live`; tests for source badges; redaction.
- [x] **M1.4 Tool catalog (3 d)** — real tools from §2.7 only, typed schemas, timeouts, cache TTL, unavailable states, no URL fetch, no apply tool; tests per tool with fixtures. *Accept:* contract tests; flight status manual; price/routing unavailable without adapters; no secret leakage.
- [x] **M1.5 Deterministic mission workflows + bounded model use (4 d)** — workflow handlers for `plan_trip` (brief → existing planner run → verified proposal), `edit_trip` (command → parse intent → candidate patch), `watch_weather`, `watch_trip_event`, `today_briefing`, `reflow_day`, `calendar_update`, `memory_proposal`; one/two bounded model calls only for intent/option selection/narrative; budgets & cancellation; separate Deep budget/watchdog. *Accept:* fake tests for happy/malformed/timeout/cancel/quota/budget; no network; model cannot mutate; run trace cost `—` when unreported.
- [x] **M1.6 Verifier + proposal integrity (3 d)** — wrapper over patch/checker/evidence; deterministic summary/why/impact/diff; preview_hash; evidence ID binding; no-op/dedupe/expiry; locks/no-spend. *Accept:* golden reject/accept cases; model narrative cannot alter verified explanation; unsafe/fabricated patch rejected.
- [x] **M1.7 Proposal lifecycle, apply/undo, concurrency (3 d)** — proposals create/supersede/expire; approve binding (`previewHash`, `baseRevisionSeq`, `idempotencyKey`); atomic re-check; inverse-patch undo or conflict diff; DELETE/duplicate/export handling; idempotent concurrent approvals. *Accept:* race tests approve vs edit vs double click; undo after later user edit returns conflict; no silent loss; expired/stale 409.
- [x] **M1.8 Events/SSE + polling fallback + retention (1.5 d)** — `agent_events` seq cursor; stream reconnect replay; polling endpoint; retention cleanup job. *Accept:* disconnect/replay/duplicate tests; no duplicate applies; retention deletes old traces safely.
- [x] **M1.9 Security suite (1.5 d)** — prompt injection/persisted untrusted content, trip isolation, CSRF, quotas, no-spend, settings protection, redaction. *Accept:* security tests green; documented residual risks.

### M2 — Agent planning/editing workflows + Agent UI (17–22 d) — **4.0-alpha**

- [x] **M2.1 `plan_trip` / `edit_trip` missions (3 d)** — connect brief → existing wizard planning flow (no second funnel): agent pre-fills/finishes plan options and produces a proposal for the trip sheet; free-text command → deterministic patch proposals using presets/fake tests; asks ≤3 high-impact missing questions; sample mode uses deterministic script. *Accept:* fake scenarios; no duplicate planner UI; questions ≤3.
- [ ] **M2.1a Agent-led planning from step 0 before Your trip (3 d)** — **4.0 status: not included** (see `docs/TW-4.0-RELEASE-NOTES.md`; planning guidance starts with advisories in steps 3–7 and the Assistant sheet after the plan exists). — put the Brief/command composer on the landing/Trip details screen and inside planning; `plan_trip` can run end-to-end over the existing planner workflow (destinations → flights → hotels → car → attractions → itinerary), filling selections only within brief/locks/limits, showing live progress in Agent panel, and ending with a verified plan summary: **Accept plan → Your trip** or **Review steps** (wizard pre-filled, editable). Per-step optional “Ask agent to pick” is a thin command scoped to the active section, still verified by the same rules and presented as a pre-selection summary before moving on. Starting from step 0 must not require the user to click every option first; weather/trip-event watches become available as soon as the itinerary exists (phase 8) and are not blocked until Your trip. *Accept:* E2E test: brief at step 0 → ≤3 questions → full plan reaches verified summary without manual option clicks; “Review steps” leaves all wizard values editable; per-step pick respects locks/budget; no hidden saves; sample deterministic; existing manual wizard unchanged when agent entry unused.
- [x] **M2.1b Proactive planning guardrails, steps 3–7 (3 d)** — implement `planning_guard.py` + `POST /api/travel/planning-advisories` and the inline advisory strip/planning Proposals hints per §3.4; deterministic checks for budget, dates/nights, pace, transfers/closures, weather forecast window, consistency; debounce/dedupe/dismiss hash/max 2 visible; optional fix action opens normal user selection/preview; sample/no-key works; no model required. *Accept:* service tests per rule (trigger/no-trigger/stale/dismiss/resurface on material change/provider-offline); guardrail checks desktop+mobile inline strip, no modal/focus steal/overflow/spam; E2E budget overrun after hotel selection suggests cheaper hotel without auto-changing; dismissed hint stays dismissed until state changes; advisory never writes trip state.
- [x] **M2.2 Proposal card + deterministic diff (2.5 d)** — implement §3.2; evidence badges, impact chips, diff expand, Apply/Adjust/Dismiss, Undo, stale/error/applying states; no focus stealing. *Accept:* component + axe + keyboard tests; guardrail check.
- [x] **M2.3 Agent panel in planning column + masthead sheet (2.5 d)** — Proposals/Activity tabs, mission cards with pause/resume/run now, run trace drawer, mobile bottom sheet collapsed by default; View trip no badge/layout shift; Escape/focus trap. *Accept:* guardrail desktop/mobile; existing Activity log preserved; no overflow.
- [x] **M2.4 Brief editor & autonomy UI (2 d)** — brief fields, quiet hours timezone, hard limits, Suggest/Ask only, model/tool quota display; localized. *Accept:* round-trip tests; RTL; validation errors plain.
- [x] **M2.5 Capabilities/disabled/no-key states (1.5 d)** — up-front disabled chips/reasons; lite sample works; free-host disabled state; SSE/polling/offline banners; stale proposal flow. *Accept:* guardrail + integration for each state.
- [x] **M2.6 Alpha demo & docs preview (1.5 d)** — deterministic Instant Preview scenario (brief → plan → weather proposal → apply/undo conflict) with no model; optional Quick live smoke local; owner review. *Accept:* headless CI demo passes; manual Quick smoke notes.

### M3 — Scheduler consolidation, watches, notifications, shadow mode (12–16 d) — **4.0-beta**

- [x] **M3.1 Scheduler + job queue (3 d)** — `agent_jobs` queue, atomic lease claim, worker loop, retry/backoff, single-worker guard, graceful shutdown, crash recovery; disable old `_watch_poller_loop` when agent scheduler on. *Accept:* concurrency/lease/crash/old+new no-double tests.
- [x] **M3.2 Migrate existing watches/events (2 d)** — idempotent backfill of `watches`/open `trip_events` into missions/proposals; weather poller adapter; one notification path. *Accept:* populated fixture migration; no duplicate weather alert; rollback/backup test.
- [x] **M3.3 Weather/calendar/booking/manual-flight watch workflows (3 d)** — deterministic detectors + evidence; thresholds/cooldowns; quiet hours per user timezone/DST; grouped notifications; no live provider claims (price/flight live watches disabled with reason in 4.0). *Accept:* trigger/no-trigger/dedupe/cooldown/DST fixtures; weather and manual events end-to-end.
- [x] **M3.4 Shadow mode + notification controls (2 d)** — `TRIPWISE_AGENT_SHADOW_WATCHES=1` logs would-notify without sending; compare counts; quiet hours; notification click opens Agent panel/proposal; push/email adapters stay optional. *Accept:* shadow logs; opt-in notification tests; no secrets; free-host scheduler off.
- [x] **M3.5 Watch/mission UI + last-checked/paused states (1.5 d)** — Active missions, next/last check, paused because server asleep, manual Check now rate-limited. *Accept:* guardrail + localization.
- [x] **M3.6 Stabilization buffer (0.5–1 d)** — fix shadow observations before enabling notifications by default. *Accept:* owner sign-off to leave shadow mode.

### M4 — Today briefing, offline wallet, local queue (9–12 d) — **4.0-beta**

- [x] **M4.1 Today briefing (2 d)** — deterministic day summary (next stop, travel estimate, weather, booking refs, alerts) from cached/local data; no model required; phone-first card. *Accept:* fixture tests; guardrail mobile.
- [x] **M4.2 Disruption reflow workflow (2.5 d)** — delay/rain/closed/manual day reflow via simulator/replan/patch engine; time/cost/walking deltas; locks preserved; proposal + approval/undo. *Accept:* fake tests for rain/delay/closed; lock/budget checks.
- [x] **M4.3 Offline wallet in Offline Pack (2 d)** — include brief, confirmed bookings/ticket refs, addresses, day plan, emergency/source links, phrases; offline-open test; size cap <5 MB; clear privacy note. *Accept:* Playwright offline open; no external requests; no secrets.
- [x] **M4.4 Offline local queue (1.5 d)** — queue local notes/checklist/dismissals/expense drafts; pending/synced/failed UI; idempotent replay; never queue external actions. *Accept:* offline→online replay tests, cap, duplicate prevention.
- [x] **M4.5 Calendar update proposals (1 d)** — proposed calendar changes from flight/hotel/time edits reuse existing `.ics` apply flow; explicit approval only. *Accept:* tests with fake matches; stale event handling.

### M5 — QA, i18n, accessibility, eval, docs, rollout (11–15 d across slices)

- [x] **M5.1 i18n/RTL pass (2 d)** — EN/RU/HE/ZH coverage, plural/date/currency, RTL guardrail. *Accept:* coverage test; no clipped RTL.
- [x] **M5.2 Accessibility (1.5 d)** — axe on all new surfaces, keyboard/focus, no focus stealing, aria-live, 44px, reduced motion. *Accept:* 0 serious+; keyboard e2e.
- [x] **M5.3 UX guardrail extension (2 d)** — flows: brief, mission, proposal stale/apply/undo, conflict undo, Agent sheet mobile/desktop, shadow badge, capability disabled, offline queue, free-host disabled. *Accept:* guardrail 0 failures.
- [x] **M5.4 Test hardening (2.5 d)** — concurrency (approve vs edit vs double approve), SSE replay/polling, migration from populated v3, worker crash after model call, provider failure/malformed data, quiet-hours timezone/DST, quota/unreported cost, retention/export/delete/duplicate/share privacy; planning advisory rule/dedupe/dismiss/provider-offline tests. *Accept:* full suite green, no network.
- [x] **M5.5 Agent eval baseline (1.5 d)** — deterministic scenarios (brief→plan, rain reflow, stale proposal, conflict undo, manual flight delay, injection rejection, no-key lite, offline replay, duplicate notification) + local optional live smoke script not in CI. *Accept:* `eval_agent.py` gate passes; baseline committed.
- [x] **M5.6 Docs/help/README/screenshots (2 d)** — update Help EN/RU/HE/ZH, README tables/caveats/env vars/free Render/privacy/no-auto-spend, simple-reading style, refresh media only where behavior changed. *Accept:* README locale/render tests pass; links valid.
- [x] **M5.7 Rollout rehearsal (1 d)** — copy populated v3 DB, run migration + backup/restore, backup export/import with new tables, feature flags, Render-free check, rollback steps. *Accept:* rehearsal recorded; checklist complete.

---

## 5. Safety, security, privacy and honesty (revised)

1. **Auth is prerequisite:** agent endpoints and traces enforce trip membership/roles; settings/model endpoint admin-only in hosted modes; CSRF for cookie auth; local loopback mode explicit; free Render demo agent disabled by default and documented ephemeral.
2. **No surprise mutation:** server-only apply through `patch_engine`; approval bound to previewHash + baseRevisionSeq + idempotency key; re-verify atomically; inverse-patch undo with conflict handling.
3. **No spending/booking:** no payment/booking write APIs; no external email/SMS sending; booking links only open provider pages.
4. **Evidence integrity:** server-minted evidence IDs; live requires provider proof; model narrative non-authoritative; deterministic explanations.
5. **No arbitrary fetch, no open tool loop:** curated links only; parsing untrusted booking/OCR/comments text is data to structured parsers, never model instructions; no URL fetch tool in 4.0.
6. **Budget & loop safety:** enforced max steps/tool calls/time/tokens; quota per trip/day; global kill switch; cost cap only if price table exists; two-stage watches; no model on each poll by default; Deep separate budget.
7. **One worker:** one scheduler with SQLite lease; single replica; no write transaction during network/model wait; retention cleanup.
8. **Privacy:** local-first; approved memory only; redacted traces; export/delete/duplicate/backup include agent tables; no telemetry out; share links exclude traces.
9. **Honest states:** no fake live data; unavailable provider/model shown up front; watches only while reachable; free-host limits explicit; `—` for unreported costs/tokens.
10. **Accessibility/i18n:** four languages, RTL, keyboard/screen reader, no focus stealing, no color-only status.

---

## 6. Testing and evaluation matrix

| Gate | Covers | Where |
|---|---|---|
| Unit/service | brief, access, policy, evidence, tools, workflows, verifier, proposals, undo, scheduler, queue, retention | `pytest` |
| Security | auth/trip isolation/CSRF/settings admin, prompt injection fixtures, no-spend, redaction | `tests/test_agent_security.py` |
| Migration/backup | populated v3 DB → migration, failure backup restore, export/import, restart idempotent | `tests/test_migrations.py` + new |
| Concurrency | approve vs edit vs second approve, job lease race, worker crash, undo conflict | new agent tests |
| SSE/offline | event replay cursor, polling fallback, duplicate delivery, offline queue replay | new agent/offline tests |
| Agent eval | deterministic scenario baseline, zero network; local optional live smoke | `scripts/eval_agent.py` + `docs/AGENT-EVAL-BASELINE.json` |
| Existing eval | current benchmark gate | `scripts/eval_benchmark.py` |
| UX guardrail | desktop/mobile flows, no overflow/console/4xx, focus/no-focus-steal | `scripts/ux_guardrail.py` |
| Accessibility | axe-core old+new screens | `scripts/a11y_audit.py` |
| Free-host config | agent/scheduler off by default, capabilities/disabled reasons | `tests/test_render_free.py` + config tests |
| Shadow watch | detectors run without notifications; would-notify log; no duplicate alerts | fixtures + owner review |

**Minimum deterministic agent eval scenarios:** brief→plan; planning advisory budget overrun after hotel pick; too-many-attractions pace warning; hotel nights/date mismatch; advisory dismiss+resurface only on material change; advisory max-2/no spam on re-render/provider offline; rain reflow; cheaper edit impossible budget; manual flight delay; weather watch trigger/no-trigger/dedupe/quiet hours/DST; stale proposal; undo conflict after user edit; concurrent approve; injection rejection; no-key lite; offline queue replay; old+new scheduler no duplicate.

---

## 7. Rollout, metrics, observability

**Rollout:**
1. M0/M1 local behind flags off; security+isolation gates pass.
2. Internal alpha with deterministic sample; existing flows unchanged when flags off.
3. 4.0-alpha local + demo: planning/editing proposals, Agent panel/sheet.
4. 4.0-beta local/full host: scheduler shadow mode first, review false positives, then notifications enabled opt-in; free Render stays agent/scheduler off by default.
5. 4.0-GA hardening/docs/README/media; bump SW/cache version; owner release checklist.

**Local-only metrics:** proposals created/approved/rejected/stale/expired; undo/conflict rates; run steps/tools/time/tokens and cost when reported; shadow would-notify counts; offline queue replay failures; guardrail/a11y/eval outputs. No external telemetry.

**Observability:** redacted structured logs; `/api/health/detail` (auth-protected) queue depth/last poll; run trace drawer; plain error codes (`agent_disabled`, `busy`, `capability_unavailable`, `permission_denied`, `stale_proposal`, `preview_mismatch`, `quota_exceeded`, `budget_exceeded`, `undo_conflict`).

---

## 8. Risks and mitigations (revised)

| Risk | Mitigation |
|---|---|
| Existing app lacks per-trip auth | M1.1 access/ownership hardening is a gate before agent endpoints ship; free-host agent off by default; security tests |
| Model fabricates evidence/explanation | server-minted evidence IDs; deterministic explanation/impact; model narrative labeled only; preview hash |
| Open tool loop/cost runaway | deterministic workflows; bounded one/two model calls; step/time/token/quota caps; two-stage watches; cancel |
| Duplicate alerts with old watch poller | one scheduler; disable old poller when new on; backfill/migration; no-double tests; shadow mode |
| Provider capabilities missing | capability flags/up-front disabled states; only weather live in 4.0; price/flight live adapters deferred |
| SQLite concurrency/migration loss | versioned migration + backup + transaction; WAL; atomic leases; concurrency/crash tests |
| Free Render ephemeral/sleep/auth | agent off/scheduler off by default, Basic auth required to enable, clear ephemeral warnings, single replica |
| Undo discards later edits | inverse-patch only if current revision; conflict diff; tests |
| UX pressure on View trip | sheet closed by default, no count badge, no layout shift, no focus stealing, guardrail invariants |
| Scope creep | 4.1 backlog table; explicit out-of-scope; realistic 77–101 dev-day estimate with buffer |
| Advisory spam / noisy hints while picking options | max 2 visible per step, severity order, debounce, dismiss hash, resurface only on material change, no modal/focus steal, tests and guardrail invariants |

---

## 9. Decisions / open questions (proposed defaults; need owner sign-off before M1)

1. **Free Render default:** agent disabled + scheduler off unless `TRIPWISE_ACCESS_PASSWORD` and env flags set; ephemeral warning shown. (Recommended default.)
2. **Hosted access mode:** Basic auth admin workspace for single-user hosted; accounts + `trip_members` for shared trips; agent write/approve roles owner/editor, viewer read-only.
3. **4.0 scope:** deterministic mission engine + verified proposals + weather/manual-event watches + Today briefing + offline wallet/queue; defer 4.1 table above.
4. **Model budget defaults:** max 6 steps, 8 tool calls, 30 s Quick/Lite; no model calls on poll without high-signal event; per-trip model quota configurable; Deep separate budget/watchdog.
5. **Agent placement:** planning column tabs Proposals/Activity; View/Work compact Agent button + sheet; no badge count on View trip.
6. **Quiet hours timezone:** per-trip owner timezone stored on brief (default traveler home timezone; explicit selector); group members inherit trip timezone in 4.0.
7. **Live provider work:** separate 4.1 packages with named providers/keys/terms; not a 4.0 dependency.
8. **Offline maps / group agent / learning loop:** 4.1 backlog; not 4.0 promises.

---

## 10. 4.1 backlog (cut from 4.0)

- Mutating auto-apply safe rules + real-world acceptance data; level-2 autonomy.
- Group negotiation agent (consensus proposals/polls in Trip Room) with ownership/consent rules.
- Post-trip debrief learning loop and memory suggestions at scale.
- Region offline map packs with tile licensing/eviction.
- Live price watch + live flight status/tracking adapters and provider terms.
- Optional encrypted multi-device sync.
- Arbitrary web research tool with hardened fetch/SSRF design only if justified.

---

## 11. Definition of done for 4.0

- [ ] M0–M5 tasks checked with acceptance evidence **except M2.1a** (agent-led planning from step 0 before “Your trip” is not included in 4.0; see `docs/TW-4.0-RELEASE-NOTES.md`); 4.0 scope limited to this document.
- [x] Access model and authorization matrix implemented and tested (local/hosted/accounts/free Render); agent endpoints enforce roles; settings protected; CSRF/quota tests pass.
- [x] Every agent mutation is server-verified, evidence-backed, preview-hash-bound, revision-tracked, undoable/conflict-safe, audit-logged; no auto-apply.
- [x] One scheduler, migrated old watches, deterministic weather/manual-event watches; shadow mode and no duplicate alert test.
- [x] Agent works without key in deterministic lite/sample; all unavailable provider/mode states honest up front.
- [x] Today briefing, offline wallet and local queue work offline; no external actions queued.
- [x] Proactive planning guardrails work during steps 3–7: budget/pace/date/transfer/weather checks, quiet inline hints, dismiss/dedupe, deterministic/sample, no auto-change.
- [x] Full `pytest`, `eval_agent.py`, existing eval baseline, UX guardrail, a11y audit pass.
- [x] README/Help/docs updated in easy reading style, EN/RU/HE/ZH + RTL, cache/SW bumped, migration/rehearsal complete.

---

## 12. Critique record (why v2 changed)

Independent subagent critique flagged: false auth/isolation assumptions; model-authored evidence/approval risk; non-existent live tool/provider capabilities; duplicate watch systems; offline/local-first contradiction with background watching; unenforceable cost caps; schema/SSE/migration holes; premature auto-apply; optimistic estimates; UX risks (focus stealing, badge on View trip, naming, quiet-hours timezone); and missing concurrency/rollback evals.

v2 resolves by: adding access/threat model and M1.1 gate; server-minted evidence + deterministic explanations + bound approve/undo; deterministic workflows with constrained model use; one scheduler replacing old poller; explicit operating model and free-host defaults; enforceable caps; real schema/events/migration runner; removing mutating auto-apply; deferring maps/group/learning/live providers; realistic estimate now 74–98 dev-days after adding step-0 agentic planning; UX fixes; expanded tests/shadow mode.

v3 completes the execution package with Appendix C (canonical JSON schemas), Appendix D (complete endpoint authorization matrix + all existing trip/settings routes), Appendix E (mode × mission capability matrix with UI reasons), Appendix F (wireframes and full UI state inventory), Appendix G (error catalog, timeouts/retries, retention, fixtures) and Appendix H (staffing, 10-week sequence, gates and sign-off owners).

v4 adds proactive planning guardrails for option steps 3–7 (budget, dates/nights, pace, transfers/closures, weather window, consistency) with quiet inline hints, deterministic sample/no-key behavior, dismiss/dedupe rules and tests, so the agent gives useful proactive advice before the trip exists — without modal spam or auto-changing the plan.

## Appendix A — 4.0 mission kinds

| Kind | Trigger | Approval | Data honesty |
|---|---|---|---|
| `plan_trip` | User creates/asks to finish plan | Ask | Existing engine mode labeled; sample deterministic |
| `edit_trip` | User command | Ask | Patch verifier + evidence |
| `watch_weather` | Scheduler while app/server reachable | Ask proposal | Open-Meteo live when online, cached timestamp |
| `watch_trip_event` | Manual flight status, booking mismatch, calendar conflict, poll deadline | Ask proposal | Manual/official/local labels |
| `today_briefing` | Day view/app open | Read-only | Local cached facts |
| `reflow_day` | Weather/delay/closed/manual | Ask | Simulator/replan estimates labeled |
| `calendar_update` | Time/plan change | Ask | Existing calendar match evidence |
| `memory_proposal` | Post-trip/explicit | Ask | Approved memory consent required |

## Appendix B — Example approval/undo flow

1. Scheduler detects rain risk → deterministic workflow fetches weather evidence (server-minted ID), computes candidate reflow over outdoor Day 2 item, verifier confirms locks/cost/time/walking/opening hours.
2. Proposal persisted with `baseRevisionSeq=12`, deterministic `why/impact`, preview hash; SSE `proposal.created`.
3. User opens Agent sheet → sees evidence badge Live/Open-Meteo/time + diff → clicks Apply.
4. Server validates previewHash/baseRevisionSeq/locks/policy atomically; applies patch through `patch_engine`; creates revision 13; returns undo token; toast Undo.
5. If user edits trip before Undo → Undo returns `undo_conflict` with review diff, never overwrites newer edit.

---

## Appendix C — Canonical JSON schemas (v1)

All schemas carry `"schemaVersion": "1.0"`; implementation writes JSON Schema files in `schemas/agent/*.schema.json` during M0.4 and validates both API input and server output. Unknown fields are rejected on write; timestamps are UTC ISO-8601 (`Z`); ids are opaque strings; money values use integer minor units where possible plus original currency string; never parse localized numbers from model output.

### C.1 `TripBrief`
```json
{
  "schemaVersion": "1.0",
  "tripId": "trip_...",
  "autonomyLevel": 1,
  "goal": "6 relaxed days in Japan for two, food and hikes, under EUR 2500",
  "origin": "Berlin, Germany",
  "dates": {"from": "2027-04-10", "to": "2027-04-16", "flexible": "none|3d|1w|month"},
  "travelers": {"adults": 2, "children": 0, "specialNeeds": []},
  "budget": {"total": 2500000, "currency": "EUR", "hardCap": true},
  "pace": "relaxed|balanced|full",
  "walkingLimitKmPerDay": 6,
  "interests": ["food", "hiking"],
  "mustSee": ["Kyoto"],
  "avoid": ["early starts"],
  "lockedItemIds": ["item_..."],
  "lockedDays": ["2027-04-13"],
  "quietHours": {"timezone": "Europe/Berlin", "start": "22:00", "end": "07:00"},
  "limits": {"maxSteps": 6, "maxToolCalls": 8, "maxSeconds": 30, "modelCallQuotaPerDay": 8},
  "memoryIds": ["mem_..."],
  "updatedAt": "2026-12-16T10:00:00Z"
}
```
**Validation rules:** `tripId` exists and actor has access; `autonomyLevel` ∈ {0,1} in 4.0; `dates.to >= dates.from`; `budget.total >= 0`; `hardCap` cannot be loosened by editor when owner set it; `walkingLimitKmPerDay` 0.5–50; quiet hours valid `HH:MM` + IANA timezone (default owner/traveler home timezone; invalid timezone rejected); `lockedItemIds` must exist in trip or be rejected; limits clamped to server maximums (cannot raise above admin caps); `memoryIds` only approved memories. Store adds `createdAt`, `updatedAt`, `createdBy`, `authMode`. PUT is replace-all with optimistic `If-Match`/`expectedUpdatedAt` (409 on conflict).

### C.2 `AgentMission`
```json
{
  "schemaVersion": "1.0",
  "id": "msn_...",
  "tripId": "trip_...",
  "kind": "plan_trip|edit_trip|watch_weather|watch_trip_event|today_briefing|reflow_day|calendar_update|memory_proposal",
  "title": "Watch weather for Day 2",
  "status": "active|paused|done|failed|disabled",
  "goal": {"text": "Warn me if Day 2 outdoor stops conflict with rain"},
  "schedule": {"mode": "manual|while_open|interval", "everySeconds": 3600, "window": {"from": "2027-04-08", "to": "2027-04-16"}},
  "budget": {"maxSteps": 6, "maxToolCalls": 8, "maxSeconds": 30, "maxModelCalls": 1, "watchMaxModelCalls": 1},
  "capabilityKey": "weather_watch_v1",
  "createdBy": "user_...", "createdAuthMode": "account|shared_password|local_anonymous",
  "lastRunAt": null, "nextRunAt": null,
  "createdAt": "2026-12-16T10:00:00Z", "updatedAt": "2026-12-16T10:00:00Z"
}
```
**Rules:** mission creation validates capability matrix (Appendix E) and returns 409 `capability_unavailable` with reason if not allowed; `everySeconds` minimum server-enforced (default 1800 for weather, 300 for manual triggers); one active mission of the same `(tripId, kind, dedupeTarget)` by default (409 `mission_exists` unless user confirms replace); `maxSteps/maxToolCalls/maxSeconds/maxModelCalls` clamped to server caps; free-host/scheduler-off returns `watching_disabled_here`.

### C.3 `AgentEvidence`
```json
{
  "schemaVersion": "1.0",
  "id": "evd_...",
  "tripId": "trip_...",
  "runId": "run_...",
  "provider": "open-meteo|provider_quote_adapter|manual_user|local_trip_store|official_links",
  "sourceType": "live|official|estimate|unknown",
  "sourceUrl": "https://api.open-meteo.com/... (optional)",
  "label": "Forecast — Barcelona",
  "value": "70% rain, 14°C",
  "raw": {"maxRainProbPct": 70, "tempC": 14},
  "method": "provider_fetch|manual_entry|local_computation|curated_link",
  "fetchedAt": "2026-12-16T08:00:00Z",
  "freshnessSeconds": 10800,
  "expiresAt": "2026-12-16T11:00:00Z"
}
```
**Rules:** evidence is always created server-side by a tool wrapper; `sourceType="live"` only when a real provider response includes provider id + timestamp and passes freshness; manual flight status is `official`/`manual_user` with enteredBy/time, never `live`; model cannot create/alter evidence; proposals store IDs; deleted evidence referenced by pending proposal is blocked (retention rule).

### C.4 `AgentProposal`
```json
{
  "schemaVersion": "1.0",
  "id": "prp_...",
  "tripId": "trip_...",
  "missionId": "msn_...|null",
  "runId": "run_...|null",
  "status": "pending|applying|approved|rejected|expired|superseded|stale|error",
  "kind": "plan_edit|day_reflow|calendar_update|memory_proposal",
  "title": "Move Day 2 outdoor stop indoors for rain",
  "summary": "Moves Park Güell to Day 4 and keeps Sagrada Família on Day 2.",
  "why": "Day 2 has 70% rain probability; Day 4 is dry and has a free 14:00 slot.",
  "confidence": "high|medium|low",
  "evidenceIds": ["evd_..."],
  "patch": {"summary": "swap two day items", "ops": [{"op": "move_item", "itemId": "item_...", "toDay": "2027-04-14"}], "warnings": []},
  "impact": {
    "moneyDeltaMinor": 0, "currency": "EUR",
    "timeDeltaMin": 15, "walkingDeltaKm": -0.8,
    "lockedItemsTouched": [], "daysChanged": ["2027-04-11", "2027-04-13"],
    "requiresApproval": true
  },
  "diff": {"before": [], "after": []},
  "previewHash": "sha256:...",
  "baseRevisionSeq": 12,
  "policyVersion": "2026-12",
  "expiresAt": "2026-12-16T12:00:00Z",
  "createdAt": "2026-12-16T10:05:00Z",
  "resolvedAt": null, "resolvedBy": null,
  "appliedRevisionId": null
}
```
**Rules:** `title/summary/why/confidence/patch/impact/diff/previewHash` are server-derived from verified patch + evidence + deterministic rules; optional `modelNarrative` field is separate, length-capped, labeled “AI note”; `confidence=high` requires live/official fresh evidence + verifier zero warnings; medium = estimate/cached/one warning; low = missing provider/incomplete evidence; revision base required; stale detection compares current `revisionSeq`; `previewHash` canonical JSON with sorted keys; approval request body `{previewHash, baseRevisionSeq, idempotencyKey}`; duplicate idempotency returns same result; expiry default 24h (shorter for price/watch events: 2h; configurable).

### C.5 `RunTrace` and error envelope
```json
{
  "schemaVersion": "1.0",
  "runId": "run_...",
  "missionId": "msn_...",
  "workflow": "watch_weather_v1|edit_trip_v1|plan_trip_v1|reflow_day_v1|today_briefing_v1",
  "status": "running|done|failed|cancelled|blocked",
  "startedAt": "2026-12-16T10:00:00Z",
  "finishedAt": "2026-12-16T10:00:04Z",
  "steps": 3, "toolCalls": 4,
  "tokensIn": null, "tokensOut": null, "costUsd": null, "costReported": false,
  "toolCallsList": [{"tool": "get_weather", "status": "ok", "durationMs": 240, "evidenceId": "evd_..."}],
  "result": {"proposalIds": ["prp_..."], "noProposalReason": null},
  "error": null
}
```
```json
{"error": {"code": "stale_proposal", "message": "This plan changed. Review the updated proposal.", "details": {"currentRevisionSeq": 13, "expectedRevisionSeq": 12}, "retryable": false}}
```
### C.6 SSE event types
Envelope: `{schemaVersion:"1.0", eventId:"evt_...", tripId, seq:42, type, ts, payload}`.
- `proposal.created` / `proposal.updated` / `proposal.resolved` → payload `{proposalId, status, kind, previewHash}`
- `mission.updated` → `{missionId, status, lastRunAt, nextRunAt, pausedReason}`
- `run.step` → `{runId, stepIndex, label}` (progress only; UI may throttle; not required for correctness)
- `run.done` / `run.failed` → `{runId, status, errorCode?}`
- `notification.created` → `{notificationId, proposalId?, kind, title}`
- `heartbeat` every 15s; `resync.required` if client cursor older than retained events.
Polling fallback: `GET /api/trips/{id}/agent/events?afterSeq=42` returns ordered events + `latestSeq`; client dedupes by `eventId`.

### C.7 Capability response
```json
{
  "schemaVersion": "1.0",
  "authMode": "local_anonymous|shared_password|account",
  "agentEnabled": true,
  "schedulerEnabled": false,
  "shadowWatches": true,
  "capabilities": {
    "plan_trip": {"state": "enabled", "modes": ["sample", "quick"], "reason": null},
    "watch_weather": {"state": "disabled", "modes": [], "reason": "Watches only while TripWise is open", "reasonKey": "agent.reason.watchesNeedOpenApp"},
    "watch_prices": {"state": "unavailable", "reason": "Live prices need a provider key", "reasonKey": "agent.reason.providerNeeded"}
  }
}
```

---

## Appendix D — Complete endpoint authorization matrix (target for M1.1)

**Roles:** `LA` local anonymous loopback (trusted single user), `SP` shared-password admin workspace (Basic auth), `AO` account owner, `AE` account editor/member, `AV` account viewer (read-only member), `SG` share guest via `/s/{token}`, `PUB` public. **Hosted anonymous/no-auth is never allowed except `/health`, static shell and share token snapshots.** Unmapped routes default deny in hosted modes. All state-changing routes require CSRF token when authenticated by cookie/session; Basic/local loopback exempt only if documented. Every handler records actor/role/auth_mode in audit on agent-related writes.

| Route group | LA | SP | AO | AE | AV | SG |
|---|---|---|---|---|---|---|
| `/health` | yes | yes | yes | yes | yes | yes |
| Static app shell, `/sw.js`, manifest, icons | yes | yes | yes | yes | yes | yes |
| `/api/health/detail` | yes | admin | owner/admin | no | no | no |
| `/api/config` UI defaults | yes | yes (sanitized) | yes | yes | yes | yes (public snapshot only) |
| `POST /api/travel/*` planning/plan/edit/review/arena/scenarios/simulate/decisions | yes | yes (admin workspace) | owner | editor | **no** | **no** |
| `GET /api/trips` list | local trips | workspace trips | owned/member trips | member trips | member trips | no |
| `POST /api/trips` create | yes | yes | yes | yes | no | no |
| `GET /api/trips/{id}`, export/read/backup snapshot | yes | yes | owner | member | member | no (only `/s/{token}`) |
| `PATCH/PUT/DELETE /api/trips/{id}` | yes | yes | owner; delete owner only | edit allowed; delete no | no | no |
| `POST /api/trips/{id}/patch`, review/apply, arena/merge, scenarios, simulate-day/fix, replan | yes | yes | owner | editor | no | no |
| `POST /api/trips/{id}/documents`, `/reconcile`, booking imports (`inbound`), confirmations | yes | yes | owner | editor | no | no |
| `GET /api/trips/{id}/today`, watch list, calendar matches, expenses, claims, evals (read) | yes | yes | owner | member | member | no |
| Watch create/update/check/simulate, expenses writes, calendar apply/dismiss/connections, claims recheck | yes | yes | owner | editor | no | no |
| `POST /api/trips/{id}/offline-pack`, `GET .../calendar.ics` | yes | yes | owner | editor | member read? export only editor | no |
| `GET/POST /api/trips/{id}/members`, roles, invites, inbound token rotate/reset | yes | admin workspace | owner | no | no | no |
| Trip Room comments/votes (read) | yes | yes | owner | member | member | no |
| Trip Room comments/votes create/update own, join by valid invite | yes | yes | owner | editor/member as allowed | viewer no writes | no |
| `POST /api/trips/{id}/share` create/revoke, `/s/{token}` GET | create: owner/editor; GET public | same + admin | owner | editor | no | token only |
| `/api/trips/{id}/export`/import/restore/backup, duplicate | yes | admin | owner | no | no | no |
| `GET/PUT /api/settings`, settings test-connection, model key/base URL, notifications config, SMTP/webhook, partner tags | yes | admin only | owner/admin only | no | no | no |
| `POST /api/feedback`, GET/DELETE local feedback | local create/read | admin manage | own/local (owner admin manage) | own submit | own submit | no |
| `/api/memories` read/write/delete | local | workspace admin | owner scope | editor read, no hard settings | no | no |
| `/api/auth/*`, account/session endpoints | loopback pass-through | session only | own account; admin delete only via guarded flow | own account | own account | no |
| `/api/agent/capabilities`, brief GET | yes | yes | owner/member | member | member read | no |
| Agent brief PUT, autonomy, quiet hours, limits | yes | admin workspace | owner only | no (can suggest goals only) | no | no |
| Agent missions create/run/pause/resume | yes | workspace admin | owner | editor | no | no |
| Agent missions delete | yes | workspace admin | owner | no | no | no |
| Agent proposals list/read/run trace | yes | yes | owner | member | member (read-only) | no |
| Agent proposals approve/adjust/reject/undo | yes | workspace admin | owner | editor (subject to owner hard limits) | no | no |
| Agent SSE/events polling, offline queue accepted safe local items | yes | yes | owner | editor | read events only | no |
| `/s/{token}` snapshot | public | public | public | public | public | yes (sanitized; no agent traces, brief, docs, expenses private, member list) |

**Implementation note:** audit every route in `routers/trips.py`, `routers/travel.py`, `routers/agent.py` against this table in M0.1; add missing auth dependencies in M1.1; add a table-driven pytest matrix (Appendix H fixtures) asserting 403/401 for each denied cell and no cross-trip leak on IDs.

---

## Appendix E — Capability matrix: modes × mission kinds

**States:** `enabled` (works), `enabled_setup` (works after user sets key/provider), `sample_only` (pre-built deterministic demo), `shadow` (detector runs/logs, no user notification/proposal shown until enabled), `disabled` (button/chip hidden or disabled up front with reason). **No mission is created first and fails later.**

| Mission / capability | Local no-key/lite | Local Quick key | Local Deep gateway | Hosted full (with model) | Free Render demo default | Offline PWA |
|---|---|---|---|---|---|---|
| `plan_trip` | sample_only (deterministic demo) | enabled (Quick + verifier) | enabled (Deep budget + watchdog; minutes per step) | enabled when model configured; sample always | disabled (`agent_disabled_on_demo`) / sample UI only | disabled (read-only) |
| `planning_advisories` (steps 3–7) | **enabled** (deterministic local checks; weather if online) | enabled | enabled | enabled | enabled (sample planning only) | disabled (read-only) |
| `edit_trip` command | sample_only (preset deterministic edits) | enabled (intent parse + patch verifier) | enabled if configured; fallback ask | enabled when model configured | disabled | disabled |
| `watch_weather` | enabled (live Open-Meteo while app open; no model needed) | enabled | enabled | enabled while service reachable | disabled (scheduler off; reason: demo sleeps) | disabled |
| `watch_trip_event` (manual flight, booking mismatch, calendar conflict) | enabled while app/server reachable | enabled | enabled | enabled while reachable | disabled | disabled |
| `today_briefing` | enabled (local facts, no model) | enabled | enabled | enabled | enabled (read-only sample briefing only) | enabled (cached snapshot) |
| `reflow_day` | sample_only / deterministic simulator presets | enabled (model-assisted candidate selection + verifier) | enabled | enabled | disabled | disabled |
| `calendar_update` proposal | enabled | enabled | enabled | enabled | disabled | disabled (no external write) |
| `memory_proposal` | disabled (manual memory only) | enabled (consent required) | enabled | enabled | disabled | disabled |
| `watch_prices` (4.1) | disabled (`provider_needed`) | disabled unless live quote adapter key configured | same | enabled only with adapter+key | disabled | disabled |
| `group_consensus` (4.1) | disabled (`coming_in_4_1`) | disabled | disabled | disabled in 4.0 | disabled | disabled |

**Required UI copy/disabled reasons (EN source; localize all):**
- `agent.reason.watchesNeedOpenApp` = “Watches run only while TripWise is open.” (free/hosted asleep: “Paused while the server is asleep.”)
- `agent.reason.demoAgentOff` = “The agent is off on the free demo.”
- `agent.reason.providerNeeded` = “Live prices need a provider key.”
- `agent.reason.modelNeeded` = “Needs Quick Planning with a model key.”
- `agent.reason.deepBudget` = “Deep Planning can take several minutes.”
- `agent.reason.offlineReadOnly` = “Offline — you can read and take notes; changes wait until you’re back online.”
- `agent.reason.comingIn41` = “Planned for 4.1.”
- `agent.autonomy.suggest` / `.ask` = “Suggest only” / “Ask before changing”.
- Buttons/chips for unavailable missions are disabled with tooltip/subtext explaining why **before** creation; capability matrix drives this via `/api/agent/capabilities`.

---

## Appendix F — Wireframes and UI state inventory

### F.1 Desktop planning column (right side, 340 px; existing width token)
```text
┌─ Agent ───────────────────────────────┐
│ [Proposals 2] [Activity]   ⚙ Ask ▾   │  ← autonomy chip opens Brief
│ Ask the agent… [Make it cheaper     ] │  ← command input (optional)
│ Tip: only this trip; nothing changes  │
│ without your approval.                │
│                                       │
│ NEEDS YOU (2)                         │
│ ┌───────────────────────────────────┐ │
│ │ Move Day 2 stop indoors for rain  │ │
│ │ Why: 70% rain …  [Live · Open-Meteo]│ │
│ │ +€0  −15 min  −0.8 km  No locks    │ │
│ │ [See changes ▾]                   │ │
│ │ [Apply] [Adjust] [Dismiss]        │ │
│ └───────────────────────────────────┘ │
│ ACTIVE (1)                            │
│ Watch weather · checks while app open │
│ Last checked 08:00 · [Pause] [Run now]│
│ History ›                             │
└───────────────────────────────────────┘
```
- Width/position unchanged in planning; no layout jump when tabs/content change; panel remains collapsible with existing chevron. Existing Activity log preserved under **Activity** tab.
- Empty state: “Nothing needs your decision.” + one quiet line “Ask for a change or create a watch.”

### F.2 Desktop View trip / Work on trip — compact masthead entry + slide-over
```text
Trip masthead: [View trip | Work on trip]           [Agent ·]  ← small quiet button; no numeric badge, no banner
```
- `Agent` button opens right slide-over (width 430px, overlay scrim, Escape/close, focus trap, background inert) with same Proposals/Activity tabs; closed by default; no geometry shift of trip content; no agent section added to View trip body.
- Work on trip: Agent button same location; existing tool rail unchanged.
- No animated badge; a tiny 6px dot (non-color-only: accessible label “Agent — 2 proposals need you”) appears only if pending; dot also inside sheet title; counts in text only inside panel.

### F.3 Mobile Agent sheet (390×844)
- Collapsed **Agent** chip/card stays where Agent Activity currently sits; never auto-expands (existing rule from 3.x preserved on phones).
- Tap opens bottom sheet: height `min(92dvh, 760px)`, rounded top, drag/close, scroll inside; sticky bottom action row inside proposal card with 44px+ Apply/Dismiss.
- Plan panel remains reachable with existing fixed bottom wizard bar; Agent sheet overlays it and closing restores focus to trigger. No horizontal overflow; RTL mirrored paddings; safe-area bottom padding.
- View/Work on mobile: Agent chip in trip area opens same bottom sheet; view trip top bar unchanged otherwise.

### F.4 Proposal card wireframe (same component desktop/mobile)
```text
[icon] Title (plain, ≤70 chars)                  [High · Live badge]
Why: one/two sentences deterministic from verified evidence
Evidence rows: [Live] Open-Meteo · Forecast Barcelona · 08:00 · checked 2 min ago
Impact chips: [No price change] [−15 min] [−0.8 km walk] [No locked items]
[See changes ▾]  → before/after day/item lines; flight/hotel old→new cards; calendar events
[Apply]  [Adjust]  [Dismiss]
Expires in 22 h · Based on verification v1 · [Why this is safe? link]
```
- Confidence rules: High (fresh live/official evidence + zero verifier warnings), Medium (estimate/cached + no blockers), Low (incomplete provider info or warnings), “Estimate only” when no live source; never model self-confidence.
- After Apply: card moves to History with applied revision tag + Undo; Undo conflict opens conflict diff dialog (“Trip changed since this proposal — review changes”).
- Model narrative (if any) is a separate collapsed note labeled “AI note”, never inside evidence/impact fields.

### F.5 State inventory (must exist in UI + tests)

| Component | States | Behavior / accessibility |
|---|---|---|
| Agent panel/sheet | closed, open, loading, empty, error, disabled(capability), offline | closed by default on View/Work/mobile; focus trap on open; Escape closes; trigger `aria-expanded`; no auto-open while loading on mobile |
| Proposal | pending, applying, applied, rejected, expired, stale, error, superseded, conflict-undo | pending uses `role=article aria-labelledby`; background arrival polite aria-live only, **never moves focus**; Apply disabled while applying; stale shows “Refresh proposal”; expired collapsed in History |
| Mission | active, checking, paused, paused-server-sleep, done, failed, disabled | status text + icon (not color only); pause/resume/run-now; run-now disabled while busy/rate-limited; schedule says “while TripWise is open” |
| Brief editor | view, edit, saving, saved, error, validation | plain-language errors; hard-limit fields owner-only (read-only with lock icon for editors); confirm before widening scope? no silent save |
| Command input | idle, sending, disabled(no model/sample preset), error | disabled reason visible; Enter submits; sample preset chips labeled “Sample edit” |
| Evidence row | live, official, estimate, unknown, stale | badge text + timestamp + source; unknown never styled like live |
| SSE/connection | connected, reconnecting, polling fallback, offline | quiet inline badge; no modal; queued offline actions labeled “will sync when online” |
| Calendar/Offline/Apply toast | success, conflict, error | Undo action keyboard reachable; live region announcement; auto-dismiss only visual |

**Mobile/RTL checklist:** 390px no horizontal scroll; touch targets ≥44px; sheet uses `100dvh` fallback; safe-area padding; logical CSS properties for RTL (`margin-inline`, `inset-inline`); arrows/icons mirrored; long RU/HE strings ellipsize/wrap without clipping; focus returns to trigger on close.

---

## Appendix G — Error catalog, timeouts/retry, retention and test fixtures

### G.1 Canonical error codes
| Code | HTTP | Retryable | Plain message (source) | UI behavior |
|---|---:|---|---|---|
| `agent_disabled` | 403 | no | “The agent is off here.” | hide/disable entry, no controls |
| `unauthorized` / `forbidden` | 401/403 | no | “You do not have access to this trip.” | login/read-only message |
| `capability_unavailable` | 409 | no | Capability-specific reason | disabled chip/button up front |
| `invalid_brief` | 422 | no | Field-specific validation | inline field errors |
| `mission_exists` | 409 | no | “This watch already exists.” | focus existing mission |
| `busy` | 409 | yes | “Already running — try again shortly.” | disable run-now with countdown |
| `rate_limited` | 429 | yes with Retry-After | “Too many requests. Wait a moment.” | backoff; no auto loop |
| `model_unavailable` / `provider_unavailable` | 503 | yes | “Service unavailable right now — estimates only.” | show disabled state + retry button |
| `provider_stale` | 409 | yes | “Live data is too old; refresh?” | stale badge; refresh action |
| `preview_mismatch` | 409 | no | “This proposal changed; review the updated one.” | mark stale, reload proposal |
| `stale_proposal` | 409 | no | “The trip changed since this proposal.” | refresh/regenerate proposal |
| `quota_exceeded` | 429 | yes after reset | “Daily agent limit reached.” | show quota reset time; no hidden retry |
| `budget_exceeded` | 409 | no for run | “Agent budget for this run is reached.” | partial trace shown; no mutation |
| `permission_denied` | 403 | no | “This needs the trip owner / model key / provider.” | hide or disable control |
| `duplicate_approval` | 200/409 idempotent | no | returns existing applied result | no double revision |
| `undo_conflict` | 409 | no | “Trip changed after this was applied.” | review diff dialog |
| `offline_only` | 409 | yes when online | “This needs a connection.” | queued local-safe items only; external actions disabled |
| `internal_error` | 500 | maybe | “Something went wrong. Nothing was changed.” | show trace id; no partial mutation |

### G.2 Timeouts, retries and concurrency
| Operation | Timeout | Retries |
|---|---|---|
| Read tool (local DB/travel info) | 2 s | 0; return unavailable |
| Weather/provider fetch | 6 s connect+read | 1 retry with jitter only for idempotent read; cache 30 min, freshness window per provider |
| Model call Quick/Lite intent/narrative | 20 s (hard 30 s default) | 1 retry only on malformed JSON/timeout if budget remains; max 2 attempts |
| Deep Planning workflow | existing WS timeout; explicit per-mission budget & watchdog; cancel stops further steps | no silent retries |
| Proposal apply transaction | no network inside; < 2 s | 0; idempotency key returns same result |
| Scheduler job lease | lease > max run time (min 60 s; weather 2 min) | max 3 attempts, backoff 5 min/30 min/2 h; poison job marked failed with trace |
| SSE | heartbeat 15 s | client reconnect with backend `Last-Event-ID`; polling fallback 10 s interval when visible; pause polling when hidden |
| SSE replay retention | events kept 14 d (configurable) | older cursor → `resync_required` then full inbox refetch |
| Offline queue replay | each item idempotency key | retry on next online with max attempts; failures stay visible |

### G.3 Retention defaults (configurable via env; included in export/delete/backup)
| Data | Default retention |
|---|---|
| Agent runs/tool calls/traces | 30 days or latest 500 per trip (whichever first) |
| Evidence | 14 days, except referenced by pending proposal (kept until resolved/expired) or 90 days for audit sanity |
| Pending proposals | expiresAt (default 24 h; watch price 2 h; configurable ≤7 d) |
| Resolved/rejected/expired proposals | 90 days |
| Mission history/events | missions: until deleted; events 14 days; completed jobs 7 days |
| Shadow watch log | 14 days |
| Uploaded booking docs | existing product policy (user deletion respected); agent traces only store redacted excerpt + hash |
| Export/delete/duplicate/backup | include all new tables; delete cascades; export excludes raw secrets/docs unless explicitly existing export rules allow |

### G.4 Canonical test fixtures under `tests/fixtures/agent/`
- `v3_populated.db` — real schema v3 with trips, revisions, bookings, docs, shares, expenses, watches, events, comments, calendar connections, users/members.
- `weather_rain_barcelona.json`, `weather_clear.json`, `weather_stale.json`, `weather_provider_down.json`.
- `manual_flight_delay_45.json`, `booking_mismatch_checkin.json`, `calendar_conflict.json`.
- `fake_model_scripts/` — valid JSON, malformed JSON, timeout, quota exceeded, fabricated evidence attempt, prompt injection in tool result, attempt to call apply/other trip, unreported cost/tokens.
- `providers/quotes_drop.json`, `quotes_expired.json`, `quotes_malformed.json`.
- `timezones/quiet_hours_berlin_dst_spring.json`, `fall.json`, `jerusalem.json`, `new_york.json`.
- `injection_docs/booking_instruction.txt`, `webpage_instruction.html`, `comment_instruction.txt`.
- `group_trip/people_roles_votes.json`, `legacy_anonymous_trip.json`, `shared_password_workspace.json`.
- UI snapshots/guardrail fixtures: 390×844 mobile Agent sheet, 1440×920 desktop planning panel, RTL (`ar`-like Hebrew strings), long Russian strings, offline banner.
- Migration/backup: `v3_populated.db + migration_failure_hook`, `backup_roundtrip_export.json`, `share_token_sanitized.json`.

---

## Appendix H — Staffing, sequencing and milestone sign-off

### H.1 Staffing assumptions
- **Dev A (backend/agent + security)** — owns M0 backend, M1, M3, backend parts of M4; security review partner.
- **Dev B (frontend/UX + QA automation)** — owns agent UI/UX, mobile/RTL/a11y, guardrail/eval UI scripts, parts of M2/M4/M5.
- **Owner (product/PO + final QA)** — sign-off gates, copy decisions, free-host policy, manual live-model smoke, release approval.
- **Optional support** — designer for wireframe polish (2–3 d), translator/RTL reviewer (1–2 d); without them add 15–20% buffer to UI/i18n estimates.
- Estimate ranges assume 2 developers pairing on contracts and one shared test environment; solo developer → roughly 2× calendar time.

### H.2 Sequence / Gantt (10 weeks, 2 devs; week numbers indicative)

| Week | Dev A (backend/agent/security) | Dev B (frontend/QA/docs) | Milestone gate |
|---|---|---|---|
| 1 | M0.1 threat/access matrix, M0.2 migration runner, M0.3 flags, M0.4 schemas/evals | M0 baseline checks, Agent UI state inventory, wireframe/design tokens | **G0** owner signs access/threat matrix, scope, migration plan |
| 2 | M1.1 access hardening all routes, M1.2 brief, M1.3 evidence | M1.2 brief UI shell, M2.2 proposal card component skeleton | Access matrix tests green |
| 3 | M1.4 tool catalog, M1.5 workflows, M1.6 verifier | M2.2 proposal card polish, M2.4 brief/autonomy UI | Evidence/verifier golden tests green |
| 4 | M1.7 proposal lifecycle/undo/concurrency, M1.8 events/SSE, M1.9 security | M2.3 Agent panel/sheet, M2.5 capabilities states, M2.6 demo | **G1** M1/M2 alpha security + owner demo sign-off |
| 5 | M3.1 scheduler/job queue, M3.2 watch migration | M2 i18n/RTL/polish, M3.5 mission UI, M5.1 i18n pass | Old poller + new scheduler no-double test green |
| 6 | M3.3 watch workflows, M3.4 shadow mode, M4.1 briefing | M4.1 briefing UI, M4.2 reflow UI, M5.3 guardrail extension | **G2** owner reviews shadow log before notifications |
| 7 | M3.6 stabilization, M4.2 reflow, M4.3 offline wallet | M4.3 offline pack UI/test, M4.4 offline queue UI | Offline pack opens with network blocked |
| 8 | M4.4 queue backend, M4.5 calendar proposals, M5.4 hardening | M5.2 accessibility, M5.3 guardrail mobile/RTL, M5.6 docs/README | Free-host/lite capability matrix verified |
| 9 | M5.4 concurrency/crash/migration tests, M5.5 eval baseline | M5.5 eval scenarios, M5.6 help/screenshots, bug fixes | Eval/guardrail/a11y/pytest gates green |
| 10 | M5.7 rollout rehearsal, buffer, security re-review | Buffer, final mobile/RTL checks, release checklist | **G3** owner final 4.0 release sign-off |

### H.3 Gates and sign-off owners (no silent bypass)

| Gate | Owner | Evidence required before moving on |
|---|---|---|
| **G0 Access & scope freeze** | Owner + Dev A | Signed access/threat matrix (Appendix D), free-host policy, 4.0 scope, versioned migration backup test, JSON schemas reviewed |
| **G1 Safe agent alpha** | Owner + Dev A + Dev B | All auth/isolation/security tests green, evidence/approval/undo tests green, deterministic alpha demo passes, no unapproved mutation |
| **G2 Shadow watches approved** | Owner | Shadow-mode log reviewed, false-positive counts acceptable, old+new scheduler no-double test, notification opt-in only |
| **G3 Release gate** | Owner | Full pytest, agent eval baseline, existing eval baseline, UX guardrail, a11y audit, migration rehearsal, README/help tests, no P0/P1 bugs open |

### H.4 Dependency / critical path
`M0.2 migration + M1.1 access` → `M1.2–M1.8 contracts/evidence/proposals` → `M2 UI/alpha` → `M3 scheduler/migrate watches` → `M3.4 shadow` → notifications opt-in → `M4 offline/today` → `M5 gates`.
Parallelizable after M1 contracts freeze: frontend proposal card/panel, CSS/i18n/a11y, eval fixtures. **Do not parallelize** changes to `patch_engine`, `store.py` migrations, scheduler/job queue, or access middleware across branches without pairing/rebase.

### H.5 Change control
- Any new request after G0 either replaces an equal-size item or moves to 4.1 backlog with owner approval.
- Provider/live-data additions (prices, flight status, routing) require their own mini-spec with named provider, credentials, terms, cost, failure behavior and eval tests; not slipped into 4.0.
- Estimates are revisited at G1 after M4–M2 reality check; if slip >15%, reduce 4.0 scope before extending calendar.
