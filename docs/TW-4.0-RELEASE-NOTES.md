# TripWise 4.0 — implementation notes (safe agentic companion)

This file describes what is implemented in the repository for TW 4.0 and what is intentionally not included yet. It is written to be honest about scope and operator defaults. Threat model, access model and residual risks are documented in [`docs/TW-4.0-SECURITY.md`](TW-4.0-SECURITY.md).

## What ships

### 4.0-alpha — safe agent that plans and edits
- **Deterministic planning/editing proposals** through `patch_engine` and `services/agent/*`:
  - `plan_trip`, `edit_trip`, `reflow_day` (rain, delay, closed, skip walking, cut cost), `calendar_update`, `watch_trip_event` (manual flight delay / manual event), `watch_weather` (live forecast window), `today_briefing`, `memory_proposal`.
  - Every mutation is a pending proposal with server-minted evidence, deterministic diff/impact/why, `previewHash`, `baseRevisionSeq`, and expiry.
  - Approve is explicit, re-verified, atomic and idempotent; stale/undo conflicts return 409. No auto-apply and no auto-spend/booking in 4.0.
  - `memory_proposal` is opt-in: a pending proposal with server evidence; it is written to Travel Memory only after explicit approval and undo removes it.
- **Read-only tool catalog** with timeouts/cache/honest unavailable states; no arbitrary URL fetch and no model apply tool.
- **Assistant sheet** (renamed from Agent in the UI): Proposals, Missions, Preferences (brief editor), Activity. Proposals have deterministic before→after diff rows (Apply/Dismiss/Undo). Missions are grouped so duplicate quick checks do not pile up; extra copies can be removed in one click; Pause/Resume and rate-limited Check now; scheduled while-open/interval execution. Quick actions reuse an existing matching task; the Day briefing card labels future-trip previews with the real date and “not today”. Shadow watches badge, keyboard tab navigation and SSE + polling fallback are included.
- **Assistant planning composer (M2.1a)** on the landing/Trip details screens and inside planning steps 0–8: describe the trip in plain words, answer up to 3 quick clarifying questions (origin, priority, pace; skippable), and the Assistant runs the existing planner steps (destinations → flights → hotels → car → attractions → itinerary) in memory, picks options respecting the goal, budget hints and trip locks, and shows a draft summary with **Accept plan → Your trip** or **Review steps**. Per-step **Ask Assistant to pick** fills the active step from its loaded options (or fetches them first) and explains the pick. Nothing is saved to the server until the user accepts/saves or explicitly clicks **Save draft & open Assistant** (available as soon as the itinerary exists at phase 8, so weather/trip-event watches are no longer blocked until Your trip). The manual wizard is unchanged. The `plan_trip` agent mission also supports `goal: {endToEnd: true}` / `mode: "end_to_end"`: it builds a complete deterministic Instant Preview draft over the same steps and returns one approval-only `apply_plan` proposal (lock-aware, previewHash/revision-bound, undoable).
- **Proactive planning advisories** in wizard option steps 3–7 (budget, hotel nights, pace/attractions), dismissible, max 2 visible, no mutation.
- **Access hardening**: account mode enforces trip membership/roles, workspace admin settings/backups/imports/evals/feedback/memory mutations/currency refresh/health diagnostics, scoped trip lists, owner assignment (including `/api/multicity/create-trip`), body-based travel/replan/simulation route checks, default-deny for unmapped anonymous API routes, and per-route audit coverage (`tests/test_access_route_audit.py`). CSRF double-submit protection covers every cookie-authenticated mutation — including non-browser clients without `Origin`/`Referer` — plus same-origin verification when those headers are present; Bearer-token and local-first modes are unchanged. Local-first anonymous mode and shared-password Basic mode remain supported.
- **Quotas**: per-trip daily mission-run quota (`TRIPWISE_AGENT_RUNS_PER_DAY`, default 100, `429 quota_exceeded`).
- **Brief & capabilities**: per-trip brief with quiet hours/timezone, autonomy levels 0/1, limits and capability matrix; free-host agent/scheduler off by default.
- **Localization**: core UI and Assistant sheet in EN/RU/HE/ZH; the planner request sends the active UI language so new generated trip text follows it; Re-plan Copilot / Review Board / Scenario AI proposers receive the language too; Offline Pack chrome, wallet, checklist and privacy text are localized EN/RU/HE/ZH (Hebrew is RTL). Existing saved trips keep the language they were generated in.

### 4.0-beta — honest watching + on-trip companion
- **One scheduler** (`services/agent/scheduler.py`) over `agent_jobs`: atomic leases, crash recovery, retry/backoff, quiet-hours deferral (timezone/DST), single-worker lock, old watch poller disabled when scheduler is on; active `while_open`/`interval` missions are scheduled when due (pause clears the slot; resume schedules the next one), and legacy weather polling skips trips with an active `watch_weather` mission.
- **Legacy watch migration**: active watches → `watch_weather` missions; open weather alerts → verified `day_reflow` proposals; idempotent markers, dedupe, backup before change, rollback helper.
- **Weather watch cooldown/dedupe** (`TRIPWISE_AGENT_WATCH_COOLDOWN_SEC`, default 6h; `force` bypass).
- **Shadow mode** (`TRIPWISE_AGENT_SHADOW_WATCHES=1`): logs `shadow.would_notify` without external notifications; quiet hours suppress email/webhook/push while keeping an in-app record.
- **Day briefing card** in Assistant sheet showing next/first stop, budget, weather, getting-around estimate, transit note, booking refs and open alerts. Saved trips whose day is not today show a preview note with the day date.
- **Offline wallet** in the self-contained Offline Pack: trip brief, booking refs/addresses, emergency reminder, privacy note, 5 MB cap, localized chrome.
- **Offline local queue**: local capture of day notes, expense drafts and watch dismissals; pending/synced/failed UI; idempotent replay API; external actions never queued; online auto-sync.
- **Calendar update proposals** linked to calendar matches with apply/reject/undo state sync and stale-match rejection.

### M3.6 shadow-mode sign-off (2026-12-16)
- **Decision:** 4.0 keeps external notifications **off by default** for proactive watches. Shadow would-notify logging stays the default when the agent is enabled (`TRIPWISE_AGENT_SHADOW_WATCHES` unset/true). Sending email/webhook/push from watches requires the explicit operator opt-in `TRIPWISE_AGENT_SHADOW_WATCHES=0`.
- **Evidence:** shadow/no-duplicate/quiet-hours tests and deterministic `scripts/eval_agent.py --baseline docs/AGENT-EVAL-BASELINE.json` pass; the Assistant Activity feed shows preview-only watch alerts without sending.
- **Rollback:** set `TRIPWISE_AGENT_SHADOW_WATCHES=1` (default) to return to shadow-only logging; no data migration required.

### Hardening & tooling
- Schema v3 migration runner + backup, 9 agent tables, evidence/proposal/run/schema files.
- Bounded agent event retention with monotonic replay cursors.
- Deterministic agent eval baseline (`scripts/eval_agent.py`, `docs/AGENT-EVAL-BASELINE.json`, 9/9).
- Agent UX guardrail (`scripts/agent_ux_guardrail.py`, desktop + mobile + RTL + planning composer E2E: clarifying questions, draft summary, no hidden save, per-step pick, review/accept) and axe audit including Agent sheet surfaces.
- Localized Agent UI strings in EN/RU/HE/ZH; cache-busted static assets and service worker.
- JSON reply repair client- and server-side (unescaped quotes, raw control chars, trailing commas, truncated tail) with a friendly “Try Again” error when a model reply is unreadable.

## Operator flags
- `TRIPWISE_AGENT_ENABLED` — explicit agent on/off; hosted/free defaults off.
- `TRIPWISE_AGENT_SCHEDULER` — enable scheduler worker (default off; requires agent enabled).
- `TRIPWISE_AGENT_SHADOW_WATCHES` — shadow would-notify mode (default on when agent enabled; set `0` as explicit sign-off to send watch notifications).
- `TRIPWISE_AGENT_WATCH_COOLDOWN_SEC` — weather watch cooldown (default 21600).
- `TRIPWISE_AGENT_MANUAL_CHECK_COOLDOWN_SEC` — UI Check now throttle (default 30).
- `TRIPWISE_AGENT_EVENT_RETENTION` — retained agent events per trip (default 500).
- `TRIPWISE_AGENT_JOB_MAX_ATTEMPTS` / `TRIPWISE_AGENT_JOB_BACKOFF_SEC` — scheduler retry policy.
- `TRIPWISE_AGENT_RUNS_PER_DAY` — per-trip daily mission-run quota (default 100; over quota returns `429 quota_exceeded`).
- `TRIPWISE_AGENT_PROPOSALS_PER_DAY` — per-trip daily proposal-creation quota (default 200; over quota returns `429 quota_exceeded`).

## Not included yet / deferred
### Deferred to 4.1 (outside 4.0 scope)
- Mutating auto-apply rules and autonomy level 2.
- Live price/flight-status/routing provider adapters, live flight watches, arbitrary webpage fetch.
- Group negotiation agent, post-trip debrief learning loop, region offline map packs.

## Honest 4.0 limits
- Watchers/scheduler run only while the TripWise server is awake; on free Render storage is ephemeral and the instance sleeps — agent and scheduler default off there.
- Live weather forecast is limited to the provider's ~15-day window; outside it the weather watch reports `outside the 15-day live forecast window` in plain language instead of inventing data.
- Existing saved trips and content generated before the language change stay in the language they were generated in; only new runs follow the selected UI language.
- The Assistant planning composer builds a draft over the existing planner modes (live model or Instant Preview); in Instant Preview the deterministic sample data is Barcelona-based while a live model follows the chosen destination and goal. The backend `plan_trip` end-to-end mission likewise uses the deterministic Instant Preview planner data.

## Verification
- `pytest -q`
- `scripts/eval_agent.py --baseline docs/AGENT-EVAL-BASELINE.json`
- `scripts/agent_ux_guardrail.py` (needs running server; `TRIPWISE_URL`)
- `scripts/ux_guardrail.py`
- `scripts/a11y_audit.py --url <server>`
