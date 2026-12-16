# TripWise 4.1a — safe local-first companion expansion

This document records the first 4.1 slice. It keeps the TW 4.0 safety contract:
no auto-apply, no auto-spend or booking, no arbitrary webpage fetch, and every
trip change goes through `patch_engine` with `previewHash + baseRevisionSeq`,
explicit approval and undo.

## What ships in 4.1a

### Provider adapter hub (honest live-data boundary)
- `services/provider_hub.py` aggregates one capability view across:
  - quotes (`services/providers.py`: flights / hotels / cars / attractions adapters),
  - routing (`services/routing_service.py` adapters with labelled estimates fallback),
  - flight status (`services/flight_status_service.py` live adapter hook + manual fallback),
  - offline maps (`services/map_pack_service.py` manifest/license metadata).
- `GET /api/trips/{trip_id}/providers` returns `schemaVersion: "4.1a"`,
  per-area `configured`, `sourceType` (`none`/`estimate`/`manual`/`schematic`
  unless an adapter is configured) and honest limits. It also reports the
  built-in Open-Meteo live weather provider with its 15-day window limit.
  No credentials are exposed and no live data is invented without a registered
  adapter.
- `POST /api/trips/{trip_id}/flight-status/refresh` asks registered live
  flight-status adapters (`fetch_status(flight, state)` returning
  `sourceType: "live"`). With no adapter it returns `provider_not_configured`
  and keeps the manual note; invalid/provider-error output also leaves the
  manual row untouched. Valid live output stores `source: "live:<provider>"`
  and the Today UI shows `Live status via <provider>` + a quiet refresh button.
- Adapter contracts are fixture-tested in `tests/test_tw41_safe_local.py`.
  Real provider implementations still need chosen providers + credentials.

### Group negotiation assistant (approval-only group_choice)
- `GET /api/trips/{trip_id}/group/negotiation` (trip group member) returns a
  deterministic summary of existing votes/comments: per-topic counts, winner or
  tie, participation, recommendation, open questions. Read-only.
- `POST /api/trips/{trip_id}/group/negotiation/propose` (owner/editor) creates a
  pending `group_choice` proposal through `patch_engine` op
  `record_group_choice` (stored in `TripState.groupChoices`) with server-minted
  vote-summary evidence, `previewHash`, `baseRevisionSeq`; approval/undo use the
  standard proposal lifecycle. Nothing changes until approval.
- Trip Group → Votes panel shows the Assistant summary card and a quiet
  `Record as proposal` action for a topic with a unique winner. Existing plan
  vote application remains separate.
- Capability `group_consensus` is now `enabled` (`local`) when the agent is on.

### Post-trip debrief + learning loop
- `services/post_trip_debrief.py` builds a deterministic debrief from saved trip
  state and logged spending: isPast flag, day/item/booking/expense counts,
  planned vs actual spend, highlights and suggested preferences (budget buffer,
  pace, dietary, generic review reminder). No model key required.
- `GET /api/trips/{trip_id}/debrief` returns the debrief; suggestions already
  saved/enabled in Travel Memory are omitted.
- `POST /api/trips/{trip_id}/debrief/memory` with `{key}` creates a pending
  `memory_proposal` via the normal proposal service; it is written to Travel
  Memory only after explicit approval and undo removes it.
- Capability `post_trip_debrief` is `enabled` (`local`) when the agent is on.
- View trip → More → **Trip debrief** now opens the deterministic summary with
  highlights and suggestion cards; each suggestion has a quiet `Propose to
  remember` button that creates a pending proposal (approval in Assistant →
  Proposals; nothing is written directly). The existing free-text opt-in memory
  note stays available below.

### Region offline map pack manifest
- `services/map_pack_service.py` builds `tripwise-region-manifest-v1`:
  region label, padded bounds, center, saved stops (day/time/activity/location/
  coordinates), map provider/license status, honest note that tiles are not
  bundled without a licensed provider.
- `GET /api/trips/{trip_id}/offline-map-pack?language=...` returns the manifest.
- View trip → More → **Region map manifest (JSON)** downloads the manifest; the
  self-contained Offline Pack HTML also embeds the same manifest as
  `<script id="tripwise-region-manifest" type="application/json">`; no external
  tiles or requests are added.
- Optional operator metadata env: `TRIPWISE_MAP_TILE_PROVIDER` and
  `TRIPWISE_MAP_TILE_LICENSE` mark a tile provider/license as configured.
- **Optional licensed tile pack ZIP:** `GET /api/trips/{trip_id}/offline-map-pack/tiles`
  builds a small ZIP (`manifest.json` + `tiles/{z}/{x}/{y}.png`) only when
  `TRIPWISE_MAP_TILE_PROVIDER`, `TRIPWISE_MAP_TILE_LICENSE` and an HTTPS
  `TRIPWISE_MAP_TILE_URL_TEMPLATE` with `{z}/{x}/{y}` are configured; optional
  `TRIPWISE_MAP_TILE_API_KEY` is appended as `key=` to tile requests only and is
  never stored in the ZIP manifest. Zoom is reduced until tile count fits
  `TRIPWISE_MAP_TILE_MAX_TILES` (default 24, max 64); each tile ≤2 MB, pack ≤5 MB.
  Without configuration the endpoint returns honest `409 tile_provider_not_configured`;
  missing mapped stops returns `422 no_map_coordinates`. No external tiles are
  bundled in the default Offline Pack; attribution/license stay in the tile manifest.

## Optional live provider env / contracts
- No adapter is included by default; `watch_prices` capability turns on only
  when a quote adapter is registered.
- **Concrete real adapters (`services/live_providers.py`, registered at startup
  only when env keys exist):**
  - `TRIPWISE_ORS_API_KEY` → OpenRouteService live directions for `drive`
    (`driving-car`) and `walk` (`foot-walking`); unsupported modes such as
    `transit` fall back to the labelled estimate. Fixed host:
    `https://api.openrouteservice.org`.
  - `TRIPWISE_AVIATIONSTACK_API_KEY` → AviationStack live flight status
    (`flight_iata`, optional `flight_date`); `scheduled/active/landed` map to
    `on_time`, `delayed` keeps provider delay (default 30 if missing),
    `cancelled` maps to `cancelled`. Fixed host:
    `https://api.aviationstack.com/v1`.
  - `TRIPWISE_AMADEUS_CLIENT_ID` + `TRIPWISE_AMADEUS_CLIENT_SECRET` →
    Amadeus Self-Service flight offers search for `flight` quote refs
    (`originLocationCode`/`destinationLocationCode` from the selected flight or
    `originCode`/`destinationCode`, trip start date, adults, currency). OAuth
    token is cached in memory until shortly before expiry. Test host by default,
    `TRIPWISE_AMADEUS_ENV=production` switches to `https://api.amadeus.com`.
    Hotels/cars/attractions remain on separate/quote adapters.
  - `TRIPWISE_LIVE_PROVIDER_TIMEOUT_SEC` (default 10, clamped 1–30).
  - Adapter hosts are fixed constants (callers cannot supply URLs); env keys are
    sent only to the provider and are never exposed in capabilities/evidence.
- Quote adapter hook: `services.providers.register_adapter(area, adapter)`
  (`fetch_quote(state, item_ref)` -> live quote fields).
- Routing hook: `services.routing_service.register_adapter(adapter)` with
  `route(prev, nxt, mode)` -> live distance/minutes.
- Flight status hook: `services.flight_status_service.register_live_adapter(adapter)`
  with `fetch_status(flight, state)` -> `{sourceType:"live", provider, status,
  delayMin, gate, terminal}`.

### Agent missions and read-only tools
- Mission kinds `group_consensus` and `post_trip_debrief` are wired into
  `services/agent/missions.py` and deterministic workflows:
  - `group_consensus`: reads the trip group via the read-only `get_group` tool,
    summarizes votes, and creates one approval-only `group_choice` proposal for
    the first ready topic (or `goal.optionRef` / `goal.choice`); no mutation
    before approval.
  - `post_trip_debrief`: builds the debrief, and with `goal.key` or
    `goal.suggestMemory: true` creates one pending `memory_proposal` for a
    suggestion; empty goal returns a no-proposal summary with counts.
- New read-only catalog tools: `get_debrief` (deterministic debrief data) and
  `get_providers` (provider capability status); catalog remains read-only.
- Assistant sheet quick actions add `Summarize group` (runs `group_consensus`)
  and `Trip debrief` (runs `post_trip_debrief` with `suggestMemory: true`) when
  their capabilities are enabled. Both remain approval-only and emit normal
  proposal cards.

## Whole-app UX critique fixes (P0 / P1 / P2)
- **P0 (done):** first-run smart mode default from `/api/config` (`modes` /
  `default_server_mode`), plain-language error recovery actions
  (`Continue with Instant Preview`, `Open Settings → Planning & AI`), welcome
  note (the sample trip entry lives in My Trips, not as a competing CTA in the
  first-step wizard), and a fixed, pointer-clickable View trip More menu.
- **P1 (done):** cleaner mobile first screen (folded duplicate chrome/subtabs,
  no floating Assistant overlay on inputs); mobile View trip compacted with
  collapsed booking details, one fixed action bar, one orange Save primary,
  Share/quiet actions inside More, raised toast, full-width Good-to-know
  sections and a short hero action row; mobile Work on trip is a grouped
  accordion instead of a clipped scroll box; one Assistant launcher per stage
  with synced save wording; explicit Select affordance, disabled-Next reason,
  and prices near card titles; final wizard CTA `View your trip`; unified
  plurals and bidi-safe money/date formatting; Trip health uses the same
  deterministic Check trip score and surfaces blockers on View trip; Hebrew
  Today/Trip Watch, Settings search RTL padding, counts/hint labels, and
  shared input/select/textarea styling fixed.
- **P2 (done):** Bookings & prices uses secondary actions (no extra orange
  primaries); Multi-city Return city is locked for round-trip/one-way with
  explanatory hints; one canonical trip title across hero/masthead/library;
  Save Trip keeps honest `Save Trip` / `Save changes` / `Saved` state; Help and
  About are labelled buttons; chevrons are inline SVG; starting example values
  are labelled; developer jargon (`Shadow watches`, raw DB path, demo wording)
  removed from user UI; upcoming-trip debrief is a meaningful preview and
  memory stays approval-only through one path; anonymous sample shows a local
  group-negotiation preview; mobile stepper short labels and five-day weather
  fit without truncation; Today tab/title duplication removed.
- **Assistant draft rail:** stays open across planning steps instead of
  auto-closing on Choose options; the Assistant button is available on every
  step. The free-text *Plan with Assistant* composer works from Trip details
  (step 0) through Attractions (step 7), so users can plan without clicking
  Next; on desktop it opens inside the rail Assistant view, on phones it stays
  inline and collapsed. The right rail on Trip details no longer repeats the
  left step checklist.
- **Single menu + one Trip draft:** on desktop, planning uses one unified left
  menu with numbered topics and sub-options (*Trip details* → Who & from where
  / Dates & budget / Preferences; *Choose options* → Destinations / Flights /
  Hotels / Car rental / Attractions / Itinerary; *Your trip*). The duplicate top
  stepper is hidden during desktop planning (kept on phones and on the finished
  trip view). The center context bar was removed: the right *Trip draft* rail
  owns trip facts, cost breakdown, progress and Assistant activity. Step 0
  shows a calm empty draft hint instead of budget math computed from prefilled
  defaults; the first-step welcome block was removed, the hint is a single
  "Prefilled example — change any field." line, and Accessibility & mobility
  needs sits in an optional collapsed row. Right-rail trip facts are stage-gated:
  the *Dates & budget* step shows only the previous step's facts (From +
  Travelers) and hides budget math until the user moves on; every wizard step
  uses one short warm, personal heading (one line on desktop, no duplicated
  subtitle) instead of repeating the menu label ("Tell us who's traveling",
  "When would you like to go?", "What do you love on a trip?", "Where would
  you love to wake up?", "How would you like to fly?", "Where would you love
  to stay?", "How would you like to explore?", "What's on your must-see
  list?", "Does this feel like your trip?"); no separate hint row is shown on
  wizard steps (Select/Skip and disabled Next are self-explanatory; the reason
  stays in Next's accessible title) so content never jumps; menu topic numbers
  are removed; skipped options show a neutral dash + "Skipped" tag instead of a
  green done check (in the left menu and mobile rail progress); the desktop
  right rail no longer repeats Trip draft progress already owned by the left
  menu (progress grid kept only in the mobile Trip draft drawer); wizard
  content sits inside its own framed panel below the title row for clear
  separation; the same "Prefilled example — change any field." hint appears
  inside the panel on all three Trip details steps; selected pills use quiet
  teal; destination cards and Cost breakdown show no guessed flight/hotel
  prices before options are compared; money/date strings contain no invisible
  bidi control characters outside Hebrew RTL (and use plain ≈ wording instead
  of ~). Right-rail naming/behaviour: **Your choices** holds trip facts only;
  **Budget & costs** holds only numbers: Total budget, confirmed previous-step
  rows and a golden-highlighted pending row for the current-step selection; the
  progress bar appears only when something is confirmed; no "Budget math",
  "confirmed so far", "unpriced costs" or "Press Next…" explanations. Left
  sections are renamed **Trip setup** and **Trip options**.
  instead of filled orange so Next/Save remains the only primary; desktop
  center content top-aligns with the left menu and right rail (no top gap).
  The Who & from where step orders Departing From first, then Adults/Children
  in a single compact row (stacked on phones), with optional accessibility
  collapsed below. Shows live destination cost estimates after a pick (replaced by exact
  picks later), a compact 2-column Trip draft progress checklist, and the
  Assistant activity log. On desktop the inline Plan with Assistant composer
  lives inside the Assistant rail view (single Assistant entry); on phones it
  stays inline in the center column. Internal status chatter
  (`Final answer ready`, `Finished thinking`, `Assistant finished this step`)
  is filtered out, while durable step summaries (destinations, flights,
  hotels, car, attractions, itinerary) survive between planning calls.

- **Opt-in Assistant debug logger:** the compact "Assistant activity" card is
  removed from the Trip draft rail (it repeated decisions already shown in each
  step and added no new information). Settings → Privacy & data now has an
  off-by-default **Assistant logger** toggle (`assistantDebugLog` persisted in
  local settings). When enabled, a second **Assistant log** tab appears in the
  right rail and streams the full running SSE event log (time, event type,
  text, expandable raw payloads) across planning calls and Assistant actions,
  with a Clear button and no chatter filtering. Turning the toggle off removes
  the tab and returns the rail to Trip draft. Mobile keeps the existing calm
  Assistant summary sheet.

- **"Your trip" left-menu presentation:** kept in title case (only group
  headings `Trip setup` / `Trip options` are uppercase) and styled as the
  result destination outside the wizard: a light bordered footer row after the
  divider, teal map-icon tile, and a right chevron when reachable; muted with a
  tooltip until Itinerary is ready; orange highlight when active; no
  check/skipped markers.

- **Right rail on Itinerary (phase 8) trimmed to budget only:** removed the
  duplicate Day 1 preview card (already fully shown in the center) and the
  green "Everything fits your budget so far." pill (the total, bar and rows
  already communicate it; only real warnings such as over-budget remain).
  `Food & local` is estimated from the current Itinerary step, so it is shown
  as a gold pending row (not confirmed) until the user moves on to Your trip;
  preview only, no guessed cost before Itinerary is generated.

- **Itinerary step legend cleanup:** removed the "Map colors / Numbers
  match the map pins" legend from the Itinerary wizard step because that screen
  has no map (the map lives on Your trip). Day headers already carry a colored
  dot + day label, and stop badges keep their day color and order number; the
  map legend/note stays only in the overview where the map is visible.

- **Over-budget display:** removed the separate warning box with the ambiguous
  "Open" link. Over-budget is now a red row **Over budget by / amount** inside
  **Budget & costs**, using the same label + amount row format as the other
  cost lines.

- **Loading screen + mode naming:** the pre-planning loader now shows only the
  progress title and the mode name (`Deep Planning` / `Quick Planning` /
  `Instant Preview`); internal engine names (openJiuwen Native, JiuwenSwarm)
  and the outdated "Watch planning progress — milestones appear as the agent
  works." hint are removed from loaders, badges, summary captions, error
  messages, arena messages and the Settings chat hint. The central "Selections
  go over budget" advisory banner is no longer rendered in the wizard because
  over-budget is already shown as a red row inside the right-rail **Budget &
  costs** card. Budget row labels now match the menu categories: `Flights`,
  `Hotels`, `Car Rental`, `Attractions`, `Food & local transport`.

- **List / Timeline toggle moved into content:** no longer sits in the
  Itinerary title row next to View your trip. It now lives at the top of the
  itinerary card (and uses the same quiet segmented style in the overview) with
  a subtle active state instead of filled orange, so the primary next action
  stays the only strong CTA.

- **Assistant cleanup (one planner in wizard, one workspace on Your trip):**
  removed the desktop floating Assistant chip, the intermediate rail Assistant
  panel/tab, its empty status card and the duplicated "Save draft & open
  Assistant"/"Open Assistant" paths. Steps 0-7 keep a single compact collapsed
  **Plan with Assistant** card inside the framed content panel (textarea + Plan
  my trip + Ask Assistant to pick; no Open Assistant link or long note). The
  full approval-only Assistant (Proposals / Missions / Preferences) is now
  opened only from the **Your trip** masthead button; saving happens there via
  the existing draft save. Right rail stays Trip draft (+ opt-in Assistant
  debug log tab). Updated RU/HE/ZH strings for the planner copy.

- **Planner separated from the form:** the Plan with Assistant card is a
  slim one-line disclosure (no subtitle) sitting between the step title and
  the framed form panel, not inside the form; expanding it shows the textarea,
  Plan my trip / Ask Assistant to pick and draft progress in its own card.

- **Assistant-first entry before step 0:** a new trip opens directly on the
  dedicated **Plan with Assistant** screen (no form fields, no Next/Back, no
  navigator/rail), with one switch **Plan it myself** to enter the manual
  step-by-step wizard. Manual wizard steps never show an Assistant planner
  card. New trips reset to the Assistant entry. Full approval Assistant still
  opens only from the Your trip masthead.

## Deferred beyond 4.1a
- Real live price/flight-status/routing provider implementations and credentials.
- Licensed offline tile packs (adapter/tile storage beyond the manifest).
- Mutating auto-apply rules / autonomy level 2 and arbitrary webpage fetch —
  deliberately not enabled; these change the 4.0 safety model and need an
  explicit policy decision.

## Verification
- `tests/test_tw41_safe_local.py` (provider hub, flight live adapter honesty,
  map manifest + offline pack embed, group negotiation approval/undo, debrief
  memory proposal approval/undo, UI hooks/i18n).
- Existing route access audit covers all new trip-scoped endpoints.
- `scripts/e2e_two_users.py` additionally covers the group negotiation summary,
  approval-only `group_choice` proposal creation (no mutation before approval),
  provider capability endpoint and post-trip debrief endpoint in account mode.
- `python scripts/test_fast.py`, `python scripts/test_all.py`,
  `python scripts/release_check.py --browser --url <server>`.

## Consistency & GUI audit slice
Full findings and remaining follow-ups live in `docs/CODE-CRITIQUE.md`.
Summary of what changed in this slice:
- **GUI truthfulness / duplicates:** More menu closes on item click and sits
  below modals; mobile Trip draft drawer shows the current step instead of
  "Trip draft — Trip draft"; context bar options hint no longer says cost
  estimates appear "after you choose options"; saved-trip group count includes
  the featured next trip; masthead/hero/context use the same travelers wording;
  Day-1 forecast no longer repeats its label; profile hint says "Starting
  defaults"; expanded mobile actions wrap long labels; Settings copy is plain
  language; voice readout uses "Stop reading".
- **State consistency:** destination changes sync results into `TripStore`;
  restore always resets per-trip UI and syncs store caches even without a
  destination; new/sample trips clear server/local identity, title, locks and
  lazily-created per-trip UI slices; replan/day-replan/recovery persist local
  snapshots only after server success and resync store caches on rollback;
  day re-plan resets `busy` in `finally` and checks `res.ok`; inline Plan with
  Assistant backs up/restores existing results on failure; compact share/save
  keeps selected-attraction coordinates; store defaults match UI defaults.
- **i18n/a11y/CSS:** fail-open `_esc` copies hardened; missing catalog keys
  added for all locales; dynamic panels re-run `translateDom`; `<main>`
  landmark and `data-i18n-aria-label` fixed; mobile sheets use `width:100%`;
  duplicate `:root` override and dead header block removed; `bump_assets.py`
  heals all static `?v=` stamps (the three stale `v=90` CSS imports are fixed).
- **Backend safety:** missing `json` import in `routers/trips.py` fixed;
  VAPID private key masked in `/api/settings`; access/CSRF middleware fails
  closed; default host is `127.0.0.1`; dev sign-in tokens and invites are
  restricted to local/dev opt-in; account/invite emails target the real
  recipient and STARTTLS failures no longer downgrade to plaintext; decision
  resolution checks trip access and sanitizes patch errors.
- **Tests:** `tests/test_ux_fixes.py` covers the new GUI/state/backend
  contracts plus dev-auth gating and VAPID masking; `test_i18n_coverage.py`
  and the full `test_all.py` / UX guardrails verify no regressions.
