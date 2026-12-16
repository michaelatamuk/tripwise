# TripWise code & GUI consistency critique (2026-12)

Deep review of the whole app: GUI at 1440px and 390px across all planning steps and
modals, plus frontend state/persistence, i18n/accessibility, CSS/HTML and the
Python API/services. Findings are grouped by what users see and what the code
does. Items marked **Fixed** are part of the consistency-audit slice; the rest
are recommended follow-ups with concrete file references.

## 1. GUI: wrong, missing or duplicated information

### Fixed
- **More menu stayed open above modals.** Clicking *Packing List* opened the
  modal but left the floating menu (z-index 3000) on top of it. Menu items now
  dismiss the menu, and `.trip-more-menu` sits below modal overlays (1900).
  (`static/js/weather_fetch.js`, `static/css/workspace.css`)
- **Mobile Trip draft drawer showed "Trip draft — Trip draft".** Before any
  priced pick the summary repeated the title. It now shows the current step
  ("Choose a destination", "Choose a flight or skip", ...), localized in all
  four languages. (`static/js/trip_rail.js`, `static/js/i18n.js`)
- **Context bar claimed "Trip cost estimate appears after you choose options"
  while already on option steps.** It now says "Pick options to see a running
  total" on phases 3–8. (`static/js/context_bar.js`)
- **Saved-trip counts disagreed.** "Upcoming 8" pill vs "UPCOMING · 7" section
  (the featured next-trip card was excluded from the section count). The section
  count now includes the hero trip. (`static/js/save_load_trips.js`)
- **Summary wording mismatch.** Masthead said "2 people" while the hero/context
  bar said "2 travelers". All three now use the same localized traveler helper.
  (`static/js/phase_renderer_summary.js`)
- **"Forecast: Forecast available within 15 days..."** repeated the label in
  the Day-1 rail card; value is now just "Available within 15 days of
  departure." (`static/js/trip_rail.js`, `static/js/i18n.js`)
- **Profile hint contradicted edited fields** ("We started with ... 2
  travelers" while the input showed 3). Copy now reads "Starting defaults: ..."
  in all locales. (`static/js/phase_renderer_profile.js`, `static/js/i18n.js`)
- **Mobile expanded action button overflowed.** "Region map manifest (JSON)"
  exceeded its column width; expanded buttons wrap within their grid cell.
  (`static/css/style.css`)
- **Settings used developer jargon** ("in-process", "gateway", "tokens",
  "openJiuwen Native"/"JiuwenSwarm" in mode cards). Mode descriptions and
  helper copy now use plain language in EN/RU/HE/ZH while keeping mode names.
  (`static/js/settings_modal.js`, `static/js/i18n.js`, `static/js/i18n_toasts.js`)
- **Wrong "Stop" translation for voice readout** (collided with the noun
  "Stop"/station). Voice button now uses "Stop reading" with dedicated RU/HE/ZH
  strings. (`static/js/weather_fetch.js`, `static/js/i18n_toasts.js`)

### Still worth a design pass (not changed here)
- On the summary view the masthead (`title · dates · travelers · View/Work on
  trip`) repeats the hero title/date/travelers immediately below it. It is
  intentional chrome for switching views, but on mobile it consumes roughly a
  third of the first screen before the trip cover.
- Mobile summary section nav (`Map / Itinerary / Budget / Good to know /
  Bookings`) scrolls horizontally; the last two labels are cut off at 390px
  without a fade/peek affordance.
- The expanded mobile "More" sheet keeps Save / Share / Plan together / More at
  the top and appends the menu below it; it works but is a tall sheet (~480px).
- Settings shows a focus ring on "Privacy & data" while "Planning & AI" is the
  active pane in screenshots; likely focus-visible from opening, worth verifying
  keyboard order.
- Some trip-insights/review/booking-inbox strings remain English-only in
  RU/HE/ZH because they are built dynamically and have no catalog keys (see §3).

## 2. Frontend state, persistence and safety consistency

### Fixed
- **Destination change desynchronized `TripStore` from `S`.** Clearing flights/
  hotels/etc. in `selectDestination()` did not sync `TripStore` results, so
  summary/budget/backend capture could mix the new destination with old results.
  Result sync now runs alongside selection sync. (`static/js/navigation.js`)
- **Restoring a draft without a destination returned before syncing the store.**
  `_afterTripRestore()` now always resets per-trip UI and syncs
  input/selections/results; only fetches are skipped when there is no
  destination. (`static/js/share_trip_url.js`)
- **Sample/new-trip paths leaked trip identity and per-trip UI slices.** New
  shared helpers `resetTripIdentity()` and `resetPerTripSessionState()` clear
  server/local ids, title, rich-demo flags, locks, replan/multicity/planning
  assistant/optimizer/live/review/arena/spend slice state. Used by new trip,
  Instant Preview and restore paths. (`static/js/navigation.js`,
  `static/js/save_load_trips.js`)
- **Local saved entries kept stale revision/date/name metadata** after replan
  patches, causing `stale_revision` forks on reload. Snapshot updates now
  refresh revisionSeq, serverId, title, dates and mode. (`static/js/replan_copilot.js`)
- **Optimistic local snapshot before server success.** Replan/day-replan/watch
  recovery wrote the saved snapshot before `applyPatch`; rollback restored `S`
  but left `TripStore` mutated. Snapshot now persists only after success, and
  rollback re-syncs store caches; replan apply has an `applying` double-click
  guard. (`static/js/replan_copilot.js`, `static/js/live_trip.js`)
- **Day re-plan left `busy` stuck** if `ensureBackend()` rejected and ignored
  non-2xx responses. `ensureBackend`/response check are inside `try`, `busy` is
  reset in `finally`, and error JSON is surfaced. (`static/js/live_trip.js`)
- **Inline Plan-with-Assistant wiped an existing trip before planning and
  claimed "nothing was saved" on failure.** It now snapshots results/selections
  and restores them (and store caches) if any step fails.
  (`static/js/planning_assistant.js`)
- **Saved/share snapshots stripped selected-attraction coordinates/details.**
  Selected attractions now keep description/lat/lng so reopened trips keep
  map pins and content. (`static/js/share_trip_url.js`)
- **Store defaults drifted from UI defaults** (1 adult / exact flexibility vs
  2 adults / ±1 week) and `createdAt` reset on every capture. Aligned defaults
  and preserved `createdAt`. (`static/js/trip_store.js`)

### Recommended follow-ups
- Unify `TripStore` mutations (`setInput`/`setSelection`/`setResults`) as the
  single writer and make `canonicalStateFromLegacy` derive from one source;
  `subscribe()`/`get()` are currently unused.
- `saveLegacyTripToBackend`, `syncCurrentTripToBackend`, `TripStore.ensureBackend`
  and `_ensureBackendTrip` still duplicate create/update logic with different
  validation/error behavior.
- `_updateSavedSnapshot` intentionally does not write `status` yet; local saved
  drafts vs canonical server `draft` classification can still differ.
- Summary booking price details (`fl.price`, `pricePerNight`, `pricePerDay`)
  render raw item amounts with `fmtMoney` while totals are converted/total; a
  shared `tripItemTotal()` helper would remove per-person/total ambiguity.

## 3. i18n, escaping and accessibility

### Fixed
- **14 fail-open `_esc` wrappers** (returned raw strings if `esc` was absent)
  now fall back to a real HTML escape; the canonical `esc()` remains in
  `helpers.js`.
- **7 missing catalog keys** were referenced in UI (`a11y.budgetUsed`,
  `feedback.pickRating`, `help.note`, `profile.childAgesPh`, `rail.itinerary`,
  `settings.memoryLoading`, plus new keys) and are now in RU/HE/ZH.
- **Dynamic panels skipped `translateDom`** in Trip check, Booking Inbox,
  Change-trip status, handoff links, price quotes and spend; they re-localize
  after re-render now.
- **HTML landmarks/ARIA:** `#mainContent` is now the page `<main>` (Help modal
  content is a `<section>`), and the offline-queue close button uses the
  supported `data-i18n-aria-label` attribute instead of the ignored
  `data-i18n-aria`.
- **Responsive sheets** use `width:100%` instead of `width:100vw` for About,
  Group, Help, Settings and My Trips to avoid scrollbar-width overflow on
  tablets.

### Recommended follow-ups
- Review board ("Check my trip"), Booking Inbox and Change-trip result states
  still contain hardcoded English strings / interpolated counters with no
  catalog keys; `translateDom` only covers strings already in the dictionary.
  Add `check.*`, `bookingInbox.*`, `replan.*` keys and use placeholders.
- Assistant activity sentences in `agent_status.js` are assembled in English
  (`pluralLite`/`"$"`) and stored as strings; store structured entries and
  localize at render time.
- `fmtMoney` uses `en-US` grouping; locale-aware formatters exist in `i18n.js`
  but are only used in Settings preview. Unify formatting and pluralization
  (`plural()` is English-only; RU/HE/ZH each have ad-hoc copies).
- Duplicate translation keys remain in `i18n.js` (8 per locale) and
  `i18n_toasts.js`; later definitions win. Add a duplicate-key CI check.
- Inline `onclick="fn('${esc(v)}')"` uses HTML escaping inside a JS string
  context (HTML entities decode before JS parsing); IDs containing apostrophes
  break handlers. Prefer `data-*` attributes + delegated listeners or
  `JSON.stringify` + `esc`.
- Stacked overlays: `agent_panel.js` has its own Escape/focus-trap in addition
  to `ui.js`; Escape closes both modal and sheet. The global `e`/`E` shortcut
  in `agent_status.js` is not guarded against open dialogs.

## 4. CSS/HTML architecture

### Fixed
- `style.css` re-declared `:root` color/border tokens after `theme.css`; values
  moved into `theme.css` and the downstream override deleted. Removed a dead
  duplicate desktop header media block.
- CSS `@import` references for `theme.css`, `events.css`, `itinerary.css`
  were stuck at `v=90`; `bump_assets.py` now rewrites all static `?v=` stamps
  and `--check` fails on any stale static reference. All stylesheets now match
  the current asset version.

### Recommended follow-ups
- Still 12 media-query thresholds (380–1024) and ~170 `!important`
  declarations; the 3-column workspace collapses at 820px while summary
  collapses at 1024px, so 821–1024px tablets can be cramped.
- 196 inline `style="..."` attributes in JS and ~117 dead CSS classes (legacy
  `.trip-group-modal`, `.edit-header*`, `.summary-view-tabs`, old rail budget
  classes) remain. Move static inline styles to classes and delete dead blocks.
- z-index values are scattered (toast 4000, banner 2100, modal 2000, agent
  1900, sheet 1600, bars 1200); add tokens and decide explicitly where banners
  and popovers sit relative to dialogs.

## 5. Backend/API consistency

### Fixed
- `GET /api/evals.csv` crashed with `NameError: json` (missing import); fixed in
  `routers/trips.py`.
- `GET /api/settings` exposed `vapid_private_key` unmasked; added to
  `SECRET_SETTING_KEYS` (also unused `MASKED_SETTING_KEYS` removed).
- Access/CSRF middleware failed open on unexpected exceptions; both guards now
  fail closed with a `guard_unavailable` 503 JSON error.
- Default bind address changed from `0.0.0.0` to `127.0.0.1` (Docker/Render
  already set `HOST=0.0.0.0` explicitly).
- Magic-link dev tokens are only returned for loopback/`TRIPWISE_DEV_AUTH`
  requests; non-local deployments without SMTP get a `delivery_unavailable`
  error instead of a sign-in token. Invites follow the same rule. Sign-in and
  invite emails now address the requesting email (instead of the global
  notification inbox), and STARTTLS failure no longer falls back to plaintext
  SMTP login.
- `POST /api/travel/decisions` now checks trip access using the decision's
  stored `tripId`, and failed decision patches return a sanitized error.

### Recommended follow-ups (higher-risk, not changed in this slice)
- Required optimistic concurrency: most mutation routes accept `baseRevisionSeq`
  as optional and `/sync` silently converts a missing value to `None`; enforce
  it centrally in account/collab mode.
- Booking apply is non-atomic (booking row committed before patch; double save).
- `export_backup()` exports raw secrets (`openjiuwen_api_key`, SMTP password,
  VAPID private key, etc.) and `/api/backup` is anonymous in local-first mode;
  backup should be passphrase-protected or redacted, and restore validated.
- Magic-link/invite endpoints need rate limiting/cooldowns; demo schema
  migrations v2→current lack additive migrations and `init_db()` runs on every
  request with swallowed errors.
- SSRF hardening for calendar feed URLs (DNS resolution + redirect
  re-validation) and Web Push endpoints (allowlisted push hosts, HTTPS only);
  `_validate_calendar_url`/`_validate_subscription` currently check literals only.
- `agent/config._has_model_key()` and `llm_proposer.model_name()` ignore keys
  saved through Settings; centralize model config resolution.
- `services/claude_service.py` prints full prompts/responses unconditionally;
  remove or route through the redacting logger.
