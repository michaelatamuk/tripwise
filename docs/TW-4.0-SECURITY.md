# TripWise 4.0 — threat model, access model and residual risks

This document records the practical security model implemented with TW 4.0. It complements the detailed endpoint matrix in `docs/TW-4.0-PLAN.md` (Appendix D) and the implementation notes in `docs/TW-4.0-RELEASE-NOTES.md`.

## Assets
- Trip state, revisions, bookings/documents, expenses, notes, travel memory and preferences.
- Agent brief, missions, runs/traces, server-minted evidence, proposals and agent events.
- Account sessions/cookies, workspace settings, model API keys/provider endpoints, notification secrets and backup payloads.
- Local device data: browser localStorage (offline queue/state), downloaded Offline Pack HTML and optional backups.

## Trust boundaries and modes
- **Local-first (no accounts):** loopback anonymous trust for one user; trips live in local SQLite + browser copy. `/s/{token}` share snapshots, calendar feed tokens and inbound tokens remain capability URLs.
- **Shared password:** HTTP Basic guard (`TRIPWISE_ACCESS_PASSWORD`) validates workspace access; no per-trip accounts.
- **Account mode:** activated by a real magic-link sign-in (`account_mode` flag). Trip membership roles: `owner`, `editor`, `viewer`; workspace admin is the first account. Legacy unowned trips are claimed by the first authenticated user who accesses them.
- **Free Render/free host defaults:** agent and scheduler are off unless explicitly enabled; ephemeral storage is documented; no personal-data promise.
- **Browser vs non-browser:** every cookie-authenticated mutation must carry `X-CSRF-Token` matching the `tw_csrf` cookie — including non-browser clients that omit `Origin`/`Referer`. When `Origin`/`Referer` is present it must also be same-origin. Bearer-token clients do not use cookies and are outside CSRF scope.

## Implemented controls
- **Authorization:** account mode enforces membership/roles on `/api/trips/{id}` read/write/delete/export/duplicate/share routes, owner-only delete/member/invite/share mutations, workspace-admin settings/backup/restore/import/evals/feedback/memory mutations/currency refresh/health diagnostics, body-based travel/replan/review/arena/scenario/simulate/feedback trip checks, owner assignment for `/api/multicity/create-trip`, and default-deny for unmapped anonymous `/api/*` routes with a small explicit public allowlist. `tests/test_access_route_audit.py` enumerates every FastAPI `/api` route and verifies anonymous default-deny and non-member denial on all path-scoped trip routes.
- **CSRF:** `tw_session` is HttpOnly + SameSite=Lax; `tw_csrf` is readable by same-origin JS; `csrf.js` adds `X-CSRF-Token` to state-changing fetches; `_csrf_guard` requires the double-submit token on every cookie-authenticated mutation (including non-browser clients without `Origin`/`Referer`, auth logout/delete and agent mutations) and rejects cross-origin headers when present.
- **Agent mutation safety:** no auto-apply, no auto-spend/booking, no model apply tool; all trip changes go through `patch_engine` and require verified `previewHash + baseRevisionSeq`; approve is atomic/idempotent; stale/undo conflicts return 409; no-op/locked patches rejected; calendar match state is linked to proposal lifecycle. `memory_proposal` is opt-in: it saves to Travel Memory only after explicit approval, dedupes pending suggestions, and undo removes the saved memory. End-to-end planning drafts (`apply_plan`) and saved-text translations (`translate_content`) are likewise pending proposals only: lock-aware/structured fields untouched by translation, previewHash + baseRevisionSeq bound, approval-only and undoable.
- **Evidence honesty:** evidence is server-minted; `live` requires provider URL + method; manual entries cannot claim live; tool outputs redact payment fields (card/CVV/password/secret) from bookings.
- **Tool boundary:** read-only catalog only; no arbitrary URL fetch; unsupported tools/arguments rejected; wall-clock/cost fields are reported honestly (`costReported=false` when unreported).
- **Runtime controls:** per-trip daily run quota (`TRIPWISE_AGENT_RUNS_PER_DAY`), manual Check now throttle, weather watch cooldown, bounded event retention, scheduler lease/single-worker lock/retry caps, quiet hours with timezone/DST, shadow would-notify mode, legacy watch migration with backup + rollback.
- **Privacy lifecycle:** trip deletion cascades all agent tables; duplicate/export/share do not leak internal agent briefs/proposals/evidence/events; admin backup/restore roundtrips agent tables only for restored trips; Offline Pack has a privacy note and 5 MB cap; offline queue stores only local captures and rejects external action types; no secrets intentionally written to logs/export snapshots.
- **Boundaries in UI:** Agent UI localizes capability-disabled/shadow/sample-only states; free-host disabled state hides Agent entry while keeping offline queue usable.

## Residual risks / explicit limits
- Local anonymous loopback mode trusts the local machine; protect the host and database file.
- Public capability URLs (`/s/{token}`, `/api/inbound/email/{token}`, `/api/calendar/{token}.ics`) are bearer secrets by design; rotate tokens if leaked.
- Offline queue and Offline Pack data (`localStorage` / downloaded HTML) remain on the device until replayed/cleared; shared-device users should clear browser storage and delete exported files when no longer needed.
- Offline Pack static chrome is localized EN/RU/HE/ZH; organization brand names in official source labels remain proper names, and existing saved trips keep their original generated language until the user approves a translation proposal (which requires a model key and model output is still untrusted text verified only for schema/keys).
- Live provider adapters (prices, flight status, routing, offline maps) are intentionally not included in 4.0; no claim of live flight/price/route data is made.
- Free Render storage is ephemeral and the instance sleeps; watchers/scheduler run only while the server is awake. Do not put real personal documents or API keys in the free demo.
- Model-generated narrative (when a model key is configured) is treated as untrusted text and never controls verification/approval; deterministic explanations remain authoritative.
- Planner/AI JSON replies are best-effort repaired; if unreadable, the UI asks the user to press Try Again instead of applying partial data.

## Verification
- `pytest -q` (includes `test_access_hardening.py`, `test_access_route_audit.py`, `test_csrf.py`, `test_agent_security_privacy.py`, `test_agent_proposals.py` concurrency/stale tests, `test_agent_events_retention.py`, `test_agent_tools.py` redaction/read-only invariants).
- `scripts/eval_agent.py --baseline docs/AGENT-EVAL-BASELINE.json`
- `scripts/agent_ux_guardrail.py` and `scripts/ux_guardrail.py`
- `scripts/a11y_audit.py --url <server>`
- `scripts/e2e_two_users.py` and `scripts/load_sanity.py`
