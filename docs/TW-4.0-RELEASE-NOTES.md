# TripWise 4.0 — implementation notes (safe agentic companion)

This file describes what is implemented in the repository for TW 4.0 and what is intentionally not included yet. It is written to be honest about scope and operator defaults. Threat model, access model and residual risks are documented in [`docs/TW-4.0-SECURITY.md`](TW-4.0-SECURITY.md).

## What ships

### 4.0-alpha — safe agent that plans and edits
- **Deterministic planning/editing proposals** through `patch_engine` and `services/agent/*`:
  - `plan_trip`, `edit_trip`, `reflow_day` (rain, delay, closed, skip walking, cut cost), `calendar_update`, `watch_trip_event` (manual flight delay / manual event), `watch_weather` (live forecast window), `today_briefing`.
  - Every mutation is a pending proposal with server-minted evidence, deterministic diff/impact/why, `previewHash`, `baseRevisionSeq`, and expiry.
  - Approve is explicit, re-verified, atomic and idempotent; stale/undo conflicts return 409. No auto-apply and no auto-spend/booking in 4.0.
- **Read-only tool catalog** with timeouts/cache/honest unavailable states; no arbitrary URL fetch and no model apply tool.
- **Agent sheet**: brief editor with Save/Reset, proposals with deterministic before→after diff rows (Apply/Dismiss/Undo), missions with last/next check, Pause/Resume, rate-limited Check now and scheduled while-open/interval execution, Today briefing card, Shadow watches badge, Activity tab with durable event feed, keyboard tab navigation and SSE + polling fallback. Quick Watch weather creates a `while_open` hourly mission; quick Check booking runs deterministic `booking_mismatch` and Check calendar runs `calendar_update`; alerts with an event link open the Agent sheet (or Today fallback).
- **Proactive planning advisories** in wizard option steps 3–7 (budget, hotel nights, pace/attractions), dismissible, max 2 visible, no mutation.
- **Access hardening**: account mode enforces trip membership/roles, workspace admin settings/backups/imports/evals/feedback/memory mutations/currency refresh/health diagnostics, scoped trip lists, owner assignment, body-based travel/replan/simulation route checks, default-deny for unmapped anonymous API routes, and CSRF double-submit protection for cookie-authenticated browser mutations (including auth logout/delete and agent routes); local-first anonymous mode and shared-password Basic mode remain supported.
- **Quotas**: per-trip daily mission-run quota (`TRIPWISE_AGENT_RUNS_PER_DAY`, default 100, `429 quota_exceeded`).
- **Brief & capabilities**: per-trip brief with quiet hours/timezone, autonomy levels 0/1, limits and capability matrix; free-host agent/scheduler off by default.

### 4.0-beta — honest watching + on-trip companion
- **One scheduler** (`services/agent/scheduler.py`) over `agent_jobs`: atomic leases, crash recovery, retry/backoff, quiet-hours deferral (timezone/DST), single-worker lock, old watch poller disabled when scheduler is on; active `while_open`/`interval` missions are scheduled when due (pause clears the slot; resume schedules the next one), and legacy weather polling skips trips with an active `watch_weather` mission.
- **Legacy watch migration**: active watches → `watch_weather` missions; open weather alerts → verified `day_reflow` proposals; idempotent markers, dedupe, backup before change, rollback helper.
- **Weather watch cooldown/dedupe** (`TRIPWISE_AGENT_WATCH_COOLDOWN_SEC`, default 6h; `force` bypass).
- **Shadow mode** (`TRIPWISE_AGENT_SHADOW_WATCHES=1`): logs `shadow.would_notify` without external notifications; quiet hours suppress email/webhook/push while keeping in-app record.
- **Today briefing card** in Agent sheet showing next stop, budget, weather, getting-around estimate, transit note, booking refs and open alerts.
- **Offline wallet** in the self-contained Offline Pack: trip brief, booking refs/addresses, emergency reminder, privacy note, 5 MB cap.
- **Offline local queue**: local capture of day notes, expense drafts and watch dismissals; pending/synced/failed UI; idempotent replay API; external actions never queued; online auto-sync.
- **Calendar update proposals** linked to calendar matches with apply/reject/undo state sync and stale-match rejection.

### Hardening & tooling
- Schema v3 migration runner + backup, 9 agent tables, evidence/proposal/run/schema files.
- Bounded agent event retention with monotonic replay cursors.
- Deterministic agent eval baseline (`scripts/eval_agent.py`, `docs/AGENT-EVAL-BASELINE.json`, 9/9).
- Agent UX guardrail (`scripts/agent_ux_guardrail.py`, desktop + mobile) and axe audit including Agent sheet surfaces.
- Localized Agent UI strings in EN/RU/HE/ZH; cache-busted static assets and service worker.

## Operator flags
- `TRIPWISE_AGENT_ENABLED` — explicit agent on/off; hosted/free defaults off.
- `TRIPWISE_AGENT_SCHEDULER` — enable scheduler worker (default off; requires agent enabled).
- `TRIPWISE_AGENT_SHADOW_WATCHES` — shadow would-notify mode (default on when agent enabled; set `0` to send notifications).
- `TRIPWISE_AGENT_WATCH_COOLDOWN_SEC` — weather watch cooldown (default 21600).
- `TRIPWISE_AGENT_MANUAL_CHECK_COOLDOWN_SEC` — UI Check now throttle (default 30).
- `TRIPWISE_AGENT_EVENT_RETENTION` — retained agent events per trip (default 500).
- `TRIPWISE_AGENT_JOB_MAX_ATTEMPTS` / `TRIPWISE_AGENT_JOB_BACKOFF_SEC` — scheduler retry policy.
- `TRIPWISE_AGENT_RUNS_PER_DAY` — per-trip daily mission-run quota (default 100; over quota returns `429 quota_exceeded`).
- `TRIPWISE_AGENT_PROPOSALS_PER_DAY` — per-trip daily proposal-creation quota (default 200; over quota returns `429 quota_exceeded`).

## Not included yet / deferred
- Mutating auto-apply rules and autonomy level 2 (deferred to 4.1).
- `memory_proposal` model workflow (capability stays disabled without a model key and run returns `not_implemented`).
- Live price/flight-status/routing provider adapters, live flight watches, arbitrary webpage fetch.
- Group negotiation agent, post-trip debrief learning loop, region offline map packs.
- Full per-route audit of every remaining legacy helper endpoint and CSRF token enforcement for non-browser clients without `Origin`/`Referer` (browser cookie mutations and guarded API paths are covered).
- Some generated trip content, legacy AI answers and Offline Pack text remain English; core UI chrome and Agent sheet are localized.

## Verification
- `pytest -q`
- `scripts/eval_agent.py --baseline docs/AGENT-EVAL-BASELINE.json`
- `scripts/agent_ux_guardrail.py` (needs running server; `TRIPWISE_URL`)
- `scripts/ux_guardrail.py`
- `scripts/a11y_audit.py --url <server>`
