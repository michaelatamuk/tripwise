# TripWise 2.0 — Implementation-Ready Engineering Spec

> Companion to `docs/PRODUCT-WOW-PLAN.md`. Where the plan is high-level, this document is canonical: exact DDL, field types, API examples, errors, deterministic fixtures, prompts, UI states, edge cases, NFRs, task backlog, and test matrix.
> Rule: deterministic Sample/Preview paths must work with no API key, gateway, or network. Live AI paths use the same schemas/validators and degrade gracefully.

---

## 12. Canonical SQLite DDL & migrations

Run on startup in one transaction per migration; `PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON;`. IDs are UUID4 strings; timestamps are ISO-8601 UTC strings (`YYYY-MM-DDTHH:MM:SSZ`).

```sql
CREATE TABLE IF NOT EXISTS schema_meta (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trips (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','upcoming','active','past')),
  origin TEXT NOT NULL DEFAULT '',
  destination TEXT NOT NULL DEFAULT '',
  date_from TEXT,
  date_to TEXT,
  state_json TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_trips_status_updated ON trips(status, updated_at DESC);

CREATE TABLE IF NOT EXISTS trip_revisions (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  seq INTEGER NOT NULL,
  label TEXT NOT NULL,
  source TEXT NOT NULL CHECK (source IN ('sample','manual','ai','replan','review','booking','watch','scenario','simulator','day-replan','import')),
  state_json TEXT NOT NULL,
  diff_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  UNIQUE(trip_id, seq)
);
CREATE INDEX IF NOT EXISTS idx_revisions_trip_seq ON trip_revisions(trip_id, seq DESC);

CREATE TABLE IF NOT EXISTS trip_documents (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  filename TEXT NOT NULL,
  mime TEXT NOT NULL,
  size INTEGER NOT NULL CHECK (size >= 0),
  text_excerpt TEXT NOT NULL DEFAULT '',
  stored_path TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_docs_trip ON trip_documents(trip_id, created_at DESC);

CREATE TABLE IF NOT EXISTS bookings (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  type TEXT NOT NULL CHECK (type IN ('flight','hotel','car','attraction')),
  provider TEXT NOT NULL DEFAULT '',
  confirmation TEXT NOT NULL DEFAULT '',
  location TEXT NOT NULL DEFAULT '',
  check_in TEXT,
  check_out TEXT,
  depart_at TEXT,
  return_at TEXT,
  price REAL NOT NULL DEFAULT 0 CHECK (price >= 0),
  currency TEXT NOT NULL DEFAULT 'USD',
  status TEXT NOT NULL DEFAULT 'selected' CHECK (status IN ('selected','confirmed')),
  source_document_id TEXT REFERENCES trip_documents(id) ON DELETE SET NULL,
  confidence REAL NOT NULL DEFAULT 1.0 CHECK (confidence >= 0 AND confidence <= 1),
  raw_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_bookings_trip ON bookings(trip_id);

CREATE TABLE IF NOT EXISTS watches (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL UNIQUE REFERENCES trips(id) ON DELETE CASCADE,
  active INTEGER NOT NULL DEFAULT 0 CHECK (active IN (0,1)),
  settings_json TEXT NOT NULL DEFAULT '{}',
  last_checked_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trip_events (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  type TEXT NOT NULL,
  severity TEXT NOT NULL DEFAULT 'warning' CHECK (severity IN ('info','warning','blocker')),
  title TEXT NOT NULL,
  detail_json TEXT NOT NULL DEFAULT '{}',
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','resolved','dismissed')),
  created_at TEXT NOT NULL,
  resolved_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_events_trip_status ON trip_events(trip_id, status, created_at DESC);

CREATE TABLE IF NOT EXISTS expenses (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  amount REAL NOT NULL CHECK (amount >= 0),
  currency TEXT NOT NULL,
  amount_base REAL NOT NULL CHECK (amount_base >= 0),
  category TEXT NOT NULL DEFAULT 'other',
  note TEXT NOT NULL DEFAULT '',
  spent_at TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_expenses_trip ON expenses(trip_id, spent_at);

CREATE TABLE IF NOT EXISTS profile_memories (
  id TEXT PRIMARY KEY,
  key TEXT NOT NULL UNIQUE,
  value TEXT NOT NULL,
  source_trip_id TEXT,
  confidence REAL NOT NULL DEFAULT 0.7 CHECK (confidence >= 0 AND confidence <= 1),
  user_edited INTEGER NOT NULL DEFAULT 0 CHECK (user_edited IN (0,1)),
  enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0,1)),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS claims (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  field TEXT NOT NULL,
  value TEXT NOT NULL,
  source_type TEXT NOT NULL CHECK (source_type IN ('live','official','estimate','unknown')),
  source_url TEXT,
  checked_at TEXT,
  method TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL,
  UNIQUE(trip_id, field)
);

CREATE TABLE IF NOT EXISTS runs (
  id TEXT PRIMARY KEY,
  trip_id TEXT,
  mode TEXT NOT NULL CHECK (mode IN ('deep','quick','sample')),
  source TEXT NOT NULL CHECK (source IN ('live','replayed','sample')),
  metrics_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_runs_created ON runs(created_at DESC);

CREATE TABLE IF NOT EXISTS shares (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  token TEXT NOT NULL UNIQUE,
  revoke_at TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS app_settings (
  key TEXT PRIMARY KEY,
  value_json TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
```

**Migration rules**
- `schema_meta('schema_version')`; migration functions `m001_initial(conn)`, `m002_...` idempotent, wrapped in transaction; on failure rollback and refuse to start with clear log.
- Test DB path `TRIPWISE_DB`; uploads dir `TRIPWISE_UPLOADS`; both default under `data/`; ensure `.gitignore` excludes `data/`.
- `store.tx()` context manager; `store.get_trip`, `save_trip(trip, revision_meta)`, `list_revisions`, `restore_revision`, `import_export`.

---

## 13. Canonical JSON / Pydantic models

Use Pydantic v2 models in `models/schemas.py`; frontend mirrors same field names. All response models `extra="forbid"` on inputs; server strips unknown fields. Money in USD base numeric with 2 decimal rounding; timestamps ISO strings.

### 13.1 TripState
```python
class Travelers(BaseModel):
    adults: int = Field(ge=1, le=20)
    children: int = Field(default=0, ge=0, le=20)

class Budget(BaseModel):
    total: float = Field(gt=0)
    currency: str = "USD"
    city_tax: float = Field(default=0, ge=0)
    onsite: float = Field(default=0, ge=0)
    notes: str = ""

class ActivityItem(BaseModel):
    id: str
    time: str  # HH:MM destination local
    endTime: str | None = None
    durationMin: int | None = Field(default=None, ge=0)
    activity: str
    location: str = ""
    lat: float | None = None
    lng: float | None = None
    cost: float = Field(default=0, ge=0)
    kind: Literal["sight","food","stay","transport","activity","free"] = "sight"
    tags: list[Literal["outdoor","indoor","kid-friendly","vegetarian","paid","free","walking"]] = []
    notes: str = ""
    locked: bool = False
    booked: bool = False
    doneAt: str | None = None
    source: str = "sample_v2"

class Day(BaseModel):
    date: str  # YYYY-MM-DD
    title: str
    startTime: str = "08:30"
    items: list[ActivityItem] = []

class Locks(BaseModel):
    flights: bool = True
    hotel: bool = False
    car: bool = False
    items: list[str] = []
    days: list[int] = []

class TripState(BaseModel):
    version: int = 2
    id: str
    title: str
    status: Literal["draft","upcoming","active","past"] = "upcoming"
    origin: str
    destination: str
    dateFrom: str
    dateTo: str
    travelers: Travelers
    currency: str = "USD"
    budget: Budget
    selections: dict  # flight/hotel/car/attractions structured per existing state + amounts
    itinerary: dict  # {"days":[Day,...]}
    locks: Locks = Locks()
    bookings: list[dict] = []
    documents: list[dict] = []
    claims: list[dict] = []
    expenses: list[dict] = []
    memoriesApplied: list[str] = []
    demoClock: dict | None = None  # {"date":"YYYY-MM-DD","time":"HH:MM"} labeled demo
    createdAt: str
    updatedAt: str
```

### 13.2 Patch / validation results
```python
class PatchOp(BaseModel):
    op: Literal["swap_hotel","update_hotel","swap_flight","update_flight","swap_car","update_car",
                "add_item","update_item","remove_item","move_item","add_day","update_day",
                "update_budget","update_dates"]
    dayIndex: int | None = None
    itemId: str | None = None
    fields: dict = {}
    value: dict | None = None

class Patch(BaseModel):
    id: str
    tripId: str
    label: str
    source: Literal["sample","ai","review","booking","watch","manual","day-replan","scenario","simulator"]
    ops: list[PatchOp] = Field(min_length=1)
    changes: list[dict] = []
    summary: str
    deltas: dict = {"money": 0, "time": 0, "walkingKm": 0}
    warnings: list[str] = []
    requiresConfirmation: bool = False
    unresolved: list[dict] = []

class PatchResult(BaseModel):
    status: Literal["applied","conflict","invalid","unsupported","noop"]
    revisionId: str | None = None
    trip: TripState | None = None
    diff: dict = {}
    findingsChanged: list[dict] = []
    alternatives: list[dict] = []
    message: str = ""
```

### 13.3 Findings / Evidence / Claims
```python
class Evidence(BaseModel):
    label: str
    value: str | float | int
    source: Literal["deterministic","curated_official","live_api","estimate","user_input","simulated"]
    sourceUrl: str | None = None
    checkedAt: str | None = None

class Finding(BaseModel):
    id: str
    ruleId: str  # e.g. BUDGET-MATH, SCHEDULE-OVERLAP, WEATHER-RISK, OPENING-HOURS, FIT-CONSTRAINT, EVIDENCE, BOOKING-SYNC
    lane: Literal["budget","logistics","weather","fit","evidence"]
    severity: Literal["blocker","warning","info"]
    title: str
    detail: str
    evidence: list[Evidence] = Field(min_length=1)
    affectedItemIds: list[str] = []
    fixable: bool = False
    fixPatch: Patch | None = None
    disabledReason: str | None = None
```

### 13.4 Booking / Document / Extraction
```python
class Booking(BaseModel):
    id: str
    tripId: str
    type: Literal["flight","hotel","car","attraction"]
    provider: str
    confirmation: str = ""
    location: str = ""
    checkIn: str | None = None
    checkOut: str | None = None
    departAt: str | None = None
    returnAt: str | None = None
    price: float = Field(ge=0)
    currency: str = "USD"
    status: Literal["selected","confirmed"] = "confirmed"
    sourceDocumentId: str | None = None
    confidence: float = Field(ge=0, le=1, default=1)
    raw: dict = {}

class BookingExtraction(BaseModel):
    booking: Booking
    warnings: list[str] = []
```

### 13.5 Expense / Memory / Scenario / Claim / Decision / Watch / Metrics
```python
class Expense(BaseModel):
    id: str
    tripId: str
    amount: float = Field(ge=0)
    currency: str
    amountBase: float = Field(ge=0)
    category: Literal["food","transport","lodging","activities","shopping","other"] = "other"
    note: str = ""
    spentAt: str

class Memory(BaseModel):
    id: str
    key: str
    value: str
    sourceTripId: str | None = None
    confidence: float = Field(ge=0, le=1)
    userEdited: bool = False
    enabled: bool = True

class ScenarioVariant(BaseModel):
    variantId: Literal["value","balanced","experience"]
    label: str
    allInCost: float
    budgetDelta: float
    pace: Literal["relaxed","moderate","active"]
    hotelClass: str
    highlights: list[str]
    healthScore: int = Field(ge=0, le=100)
    patch: Patch

class Claim(BaseModel):
    id: str
    tripId: str
    field: str
    value: str
    sourceType: Literal["live","official","estimate","unknown"]
    sourceUrl: str | None = None
    checkedAt: str | None = None
    method: str = ""

class DecisionOption(BaseModel):
    id: str
    label: str
    impacts: dict = {}  # {"money": 240, "timeMin": -300, "walkingKm": 0, "note": "..."}

class DecisionRequest(BaseModel):
    id: str
    tripId: str
    prompt: str
    options: list[DecisionOption] = Field(min_length=2, max_length=3)
    timeoutSec: int = 30
    defaultOptionId: str
    status: Literal["pending","resolved","timed_out","cancelled"] = "pending"

class WorkflowEvent(BaseModel):
    stepId: str
    parentId: str | None = None
    agentId: str
    agentName: str
    role: str
    status: Literal["queued","running","done","rejected","approved"]
    summary: str = ""
    tools: list[str] = []
    elapsedMs: int | None = None
    tokens: int | None = None
    output: dict | None = None

class RunMetrics(BaseModel):
    id: str
    tripId: str | None = None
    mode: Literal["deep","quick","sample"]
    source: Literal["live","replayed","sample"]
    agents: list[str] = []
    toolsCount: int = 0
    elapsedMs: int
    tokensIn: int | None = None
    tokensOut: int | None = None
    costUsd: float | None = None
    tokensReported: bool = False
    costReported: bool = False
    criticRevisions: int = 0
    jsonValid: bool = True
    constraintsMet: dict = {}
    schemaVersion: int = 2
    createdAt: str
```

**Invariant:** any `sourceType="live"|"official"` claim must have http(s) `sourceUrl` AND `checkedAt`; `evidence.kernel.validate_claim()` demotes invalid claims to `estimate`/`unknown` and logs a warning (never trusts client).

---

## 14. API contract catalog

All JSON APIs under `/api`; SSE endpoints `text/event-stream`, one JSON object per `data:` line, terminated by `done` or `error`. Standard errors: `{ "error": { "code": "...", "message": "...", "details": {...} } }` with HTTP 400/404/409/413/415/422/423/429/500/502 as applicable.

| Area | Method & Path | Request | Response / SSE | Errors |
|---|---|---|---|---|
| Trips | `GET /api/trips?status=` | — | `{trips:[TripSummary]}` | — |
| Trips | `POST /api/trips` | `{title, origin, destination, state?}` | `201 {trip}` | 422 invalid |
| Trips | `GET /api/trips/{id}` | — | `{trip, revisionsCount}` | 404 |
| Trips | `PUT /api/trips/{id}` | `{state, baseRevisionSeq?, label?}` | `{trip, revision}` | 404, 409 `stale_revision`, 422 |
| Trips | `DELETE /api/trips/{id}` | — | `204` | 404 |
| Trips | `POST /api/trips/{id}/duplicate` | `{title?}` | `201 {trip}` | 404 |
| Revisions | `GET /api/trips/{id}/revisions` | — | `{revisions:[{id,seq,label,source,createdAt,diff}]}` | 404 |
| Revisions | `POST /api/trips/{id}/restore/{revisionId}` | `{baseRevisionSeq?}` | `{trip, revision, diff}` | 404, 409 |
| Revisions | `POST /api/trips/{id}/undo` | — | `{trip, revision, diff}` | 404, 409 `nothing_to_undo` |
| Export | `GET /api/trips/{id}/export` | — | JSON file attachment | 404 |
| Import | `POST /api/trips/import` | exported JSON | `201 {trip, warnings}` | 422 `invalid_export` |
| Backup | `GET /api/backup` / `POST /api/restore` | backup JSON | backup / `{restored}` | 422 |
| Settings | `GET/PUT /api/settings` | settings object (no raw key returned) | sanitized settings | 422 |
| Settings | `POST /api/settings/test-connection` | `{mode}` | `{ok, latencyMs, message, reportedModel?}` | 502 |
| Replan | `POST /api/travel/replan/stream` | `{tripId, tripState, instruction, mode?}` | SSE `step` → `proposal {patch, summary, alternatives?}` → `done` | SSE `invalid_patch`, `locked_conflict`, `unsupported_instruction`, `llm_invalid_json`, `llm_unavailable` |
| Replan | `POST /api/trips/{id}/patches/apply` | `{patch, baseRevisionSeq?}` | `{status, trip, revision, diff, findingsChanged}` | 404, 409 `locked_conflict`/`stale_revision`, 422 `invalid_patch`/`noop` |
| Replan | `POST /api/trips/{id}/patches/conflict-resolve` | `{patchId, choiceId}` | `{status, patch, alternatives?}` | 409 |
| Review | `POST /api/travel/review/stream` | `{tripId, tripState, mode?}` | SSE `step`, `workflow`, `findings {lanes, findings, scoreBefore, applyableCount}`, `done` | SSE `llm_unavailable` (sample always works) |
| Review | `POST /api/trips/{id}/review/apply` | `{findingIds, baseRevisionSeq?}` | `{trip, revision, diff, applied, skipped}` | 409 locked/stale, 422 none selected |
| Arena | `POST /api/travel/arena/stream` | `{tripId?, tripState?, brief, modes}` | SSE `step`, `arena {runs, scorecard, deepWin}`, `done` | 422, SSE `gateway_unavailable` |
| Arena | `GET /api/trips/{id}/arena` | — | `{runs}` | 404 |
| Arena | `POST /api/trips/{id}/arena/merge` | `{baseRunId, pickByDay}` | `{trip, revision, diff}` | 409/422 |
| Documents | `POST /api/trips/{id}/documents` | multipart file or `{text, filename}` | `201 {document, redactions, booking?}` | 404, 413 `too_large`, 415 `unsupported_type`, 422 `unrecognized_booking` |
| Documents | `GET /api/trips/{id}/documents` / `DELETE .../{docId}` | — | list / `204` | 404 |
| Bookings | `POST /api/trips/{id}/bookings/reconcile` | `{bookingId?, booking?, baseRevisionSeq?}` | `{conflicts, proposedPatch, trip?}` | 404, 409, 422 |
| Bookings | `POST /api/trips/{id}/bookings/apply` | `{bookingId, patch, baseRevisionSeq?}` | `{trip, booking, revision, diff}` | 409/422 |
| Today | `GET /api/trips/{id}/today?at=&demoDay=` | — | `{nowLocal, timezone, dayIndex, now, next, items, bookingCodes, remainingBudget, weatherSummary, demoClock?}` | 404 |
| Day replan | `POST /api/travel/replan-day/stream` | `{tripId, dayIndex, reason, instruction?}` | SSE `step`, `proposal {patch, why}`, `done` | SSE unsupported/locked |
| Watch | `GET/PUT /api/trips/{id}/watch` | `{active, settings}` | watch status + nextCheck | 404/422 |
| Watch | `POST /api/trips/{id}/watch/simulate` | `{dayIndex, type:"rain"}` | `{event}` labeled `simulated` | 404, 409 `simulate_not_allowed` |
| Events | `GET /api/trips/{id}/events?status=` | — | `{events}` | 404 |
| Events | `POST /api/trips/{id}/events/{eventId}/apply` | `{optionId, baseRevisionSeq?}` | `{trip, event, revision, diff}` | 409/422 |
| Events | `POST /api/trips/{id}/events/{eventId}/dismiss` | — | `{event}` | 404 |
| Offline | `POST /api/trips/{id}/offline-pack` | — | `text/html` attachment | 404 |
| Calendar | `GET /api/trips/{id}/calendar.ics` | — | `text/calendar` | 404 |
| Expenses | `GET/POST /api/trips/{id}/expenses` | expense fields | list / `201 {expense, budgetSummary}` | 422 |
| Expenses | `PATCH/DELETE /api/trips/{id}/expenses/{expenseId}` | fields | updated / `204` | 404/422 |
| Expenses | `POST /api/trips/{id}/expenses/quick-add` | `{text, spentAt?}` | `{expenses, unparsed?, budgetSummary}` | 422 `empty_expense` |
| Expenses | `GET /api/trips/{id}/expenses.csv` | — | CSV attachment | 404 |
| Memories | `GET/POST /api/memories`, `PATCH/DELETE /api/memories/{id}` | fields | CRUD | 404/422 |
| Scenarios | `POST /api/travel/scenarios` | `{tripId, tripState}` | `{variants:[ScenarioVariant], optimizer:{...}}` | 422 |
| Scenarios | `POST /api/trips/{id}/scenarios/choose` | `{variantId, baseRevisionSeq?}` | `{trip, revision, diff}` | 409/422 |
| Claims | `GET /api/trips/{id}/claims` | — | `{claims, coverage:{verified, total, percent}}` | 404 |
| Claims | `POST /api/trips/{id}/claims/recheck` | — | `{claims, updated, coverage}` | 502 partial fallback |
| Simulator | `POST /api/travel/simulate-day` | `{tripId, tripState, dayIndex}` | `{timeline, conflicts, estimates}` | 422 |
| Simulator | `POST /api/trips/{id}/simulate-day/fix` | `{dayIndex, findingIds, baseRevisionSeq?}` | `{trip, revision, diff}` | 409/422 |
| Share | `POST /api/trips/{id}/share` / `DELETE .../{token}` / `GET /s/{token}` | — | `{url, token}` / `204` / read-only HTML | 404/410 |
| Evals | `GET /api/evals?mode=&limit=` / `GET /api/evals.csv` | — | `{runs, summary}` / CSV | — |
| Decision | `POST /api/travel/decision` | `{id, choiceId}` | `{ok:true}` (stream resumes) | 404 `unknown_decision`, 409 `already_resolved` |

### 14.1 SSE examples
Replan:
```text
event data: {"type":"step","eventId":"e1","ts":"...","name":"Understanding request","status":"running"}
data: {"type":"proposal","eventId":"e2","ts":"...","patch":{...},"summary":"Swap Hotel Arts to Casa Fuster","alternatives":[]}
data: {"type":"done","eventId":"e3","ts":"...","status":"proposal_ready"}
```
Apply response:
```json
{"status":"applied","revisionId":"rev_...","diff":{"hotel":{"before":"Hotel Arts Barcelona","after":"Casa Fuster Hotel"},"budget":{"before":3580,"after":3260}},"findingsChanged":[{"ruleId":"BUDGET-MATH","before":"over","after":"under"}]}
```
Error event:
```json
{"type":"error","code":"locked_conflict","message":"Hotel is locked and cannot be changed","details":{"locked":"hotel"},"retryable":false}
```

### 14.2 Error code catalog
- `400 bad_request`; `404 not_found`; `409 stale_revision` (body `baseRevisionSeq` ≠ current seq); `409 locked_conflict` (`details.affected = hotel|flight|car|item|day`); `413 too_large` (document >5 MB or offline pack >limit); `415 unsupported_type`; `422 invalid_patch|invalid_schema|invalid_export|noop|unrecognized_booking|simulate_not_allowed_outside_preview|outside_forecast_window`; `429 rate_limited` (external geocode/weather); `500 internal_error`; `502 llm_invalid_json|llm_unavailable|gateway_unavailable|upstream_failed`.
- All SSE `error` events carry `{code,message,details,retryable}`; stream closes immediately after error. Client maps errors to inline banners; no silent failure.

---

## 15. Complete demo fixture — `sample_barcelona_costa_brava` (canonical)

**Trip:** id `sample_bca_5d`, title `Barcelona & Costa Brava`, origin Paris CDG, destination Barcelona, 2 adults, 5 days / 4 nights, dates `D0 = first Saturday at least 5 days ahead` .. `D4 = D0+4` (always Sat-Wed; keeps within 15-day forecast window; tests freeze `TRIPWISE_FAKE_NOW=2027-06-05T10:00:00Z` → dates 2027-06-12..2027-06-16, Day 3 = Monday). Budget `{total:3400, currency:"USD", city_tax:60, onsite:700}`.

**Selections/costs (exact):**
- Flight out: Air France `AF-1244`, CDG→BCN, 08:30–10:20, 2 travelers, `$320`; Flight return `AF-1251`, BCN→CDG, 18:45–20:55, `$320`. Total `$640`.
- Hotel: Hotel Arts Barcelona, 4 nights × `$420` = `$1,680`, coords `(41.3860, 2.1975)`, confirmation selected `HA-7Q4K2M` when reconciled.
- Car: Europcar Volkswagen Golf, `$60/day × 4 = $240`, pickup BCN T1 (41.2974, 2.0833), 10:30 D0 → 14:30 D4.
- Attractions: Sagrada Família `$104` (2×$52), Park Güell `$40` (2×$20), Camp Nou Experience `$92` (2×$46), Girona Cathedral & Jewish Quarter `$24` (2×$12) → total `$260`.
- On-site estimate `$700` (meals `$420`, local transport/parking/tolls `$110`, extra activities/entries `$170`).
- Selected subtotal `$3,520`; `cityTax $60` **not yet included** in current estimate → all-in `$3,580`, over `$180`.

**Itinerary items (IDs, times, coords, costs, tags, locked=false unless stated):**
- **Day 1 (D0, Sat) — "Arrival & Gothic Quarter":** `d1-arr` 10:20–11:00 `Flight AF-1244 arrives BCN T1` (transport, booked, locked=true; 41.2974,2.0833); `d1-car` 11:30–12:00 `Pick up Europcar Golf` (transport, cost $240 booked; 41.2974,2.0833); `d1-checkin` 15:00–15:30 `Check in Hotel Arts Barcelona` (stay; 41.3860,2.1975); `d1-gothic` 16:30–18:30 `Gothic Quarter walking tour` (sight, outdoor, walking, $60, 41.3833,2.1764); `d1-dinner` 20:30–22:00 `Dinner at Barceloneta waterfront` (food, vegetarian, notes, 41.3784,2.1925).
- **Day 2 (D1, Sun) — "Gaudí Day":** `d2-sagrada` 09:00–10:30 `Sagrada Família timed visit` (sight, indoor, paid $104, tags paid, id in attractions; 41.4036,2.1744); `d2-park` 10:15–12:00 `Park Güell Monumental Zone timed entry` (sight, outdoor, walking, paid $40; 41.4145,2.1527); `d2-lunch` 12:30–13:30 `Lunch at Gràcia neighbourhood` (food, $28, vegetarian, 41.4028,2.1569); `d2-beach` 15:00–17:00 `Barceloneta Beach` (activity, outdoor, free; 41.3784,2.1925); `d2-dinner` 20:00–21:30 `Dinner at El Born` (food, $55, 41.3855,2.1836).
- **Day 3 (D2, Mon) — "Montjuïc & Old City":** `d3-montjuic` 09:30–11:30 `Museu Nacional d'Art de Catalunya` (sight, indoor, $24, 41.3687,2.1520); `d3-lunch` 12:30–13:30 `Lunch at Poble Sec` (food, $30, vegetarian, 41.3730,2.1610); `d3-born` 14:30–16:00 `Mercat del Born visit` (sight, indoor, free, 41.3855,2.1836; **closed Monday**); `d3-picasso` 16:30–18:00 `Picasso Museum` (sight, indoor, $26, 41.3851,2.1809); `d3-dinner` 20:00–21:30 `Dinner at steakhouse in Eixample` (food, $75, no vegetarian main; 41.3910,2.1650).
- **Day 4 (D3, Tue) — "Girona & Costa Brava":** `d4-drive` 08:30–09:50 `Drive to Girona` (transport, 41.9875,2.8260); `d4-girona` 10:00–11:30 `Girona Cathedral & Jewish Quarter` (sight, outdoor, walking, paid $24; 41.9875,2.8260); `d4-lunch` 12:30–13:30 `Lunch in Girona old town` (food, $32, vegetarian, 41.9850,2.8250); `d4-tossa` 15:45–17:30 `Tossa de Mar coastal walk` (activity, outdoor, walking, free; 41.7200,2.9310); `d4-dinner` 20:15–21:45 `Dinner in Girona` (food, $60, 41.9860,2.8240).
- **Day 5 (D4, Wed) — "Camp Nou & Departure":** `d5-campnou` 10:00–12:00 `Camp Nou Experience` (sight, indoor/outdoor? tags kid-friendly, indoor, paid $92; 41.3809,2.1228); `d5-lunch` 12:30–13:30 `Lunch near Les Corts` (food, $28, 41.3809,2.1228); `d5-carreturn` 14:30–15:00 `Return car at BCN T1` (transport, 41.2974,2.0833); `d5-flight` 18:45–20:55 `Flight AF-1251 BCN→CDG` (transport, booked, locked=true; 41.2974,2.0833).

**Rules / expected deterministic outputs:**
- `BUDGET-MATH`: all-in = $3,580; over = $180; severity `blocker`; fix builder `swap_hotel(casa_fuster)` → all-in $3,260 (under $140); alternatives: trim car / drop Picasso.
- `SCHEDULE-OVERLAP` Day 2: Sagrada ends 10:30; Sagrada→Park Güell haversine 2.18 km, city drive 18 km/h (7 min) + parking 15 + buffer 10 = 32 min → depart 10:30 arrive ~11:02 vs Park entry 10:15 → missed slot by ~47 min. Evidence shows exact distance/speed/buffer/arrival. Canonical fix: update `d2-park` 12:00–13:30, `d2-lunch` 14:00–15:00, `d2-beach` 16:00–18:00 (feasible chain, no further conflicts).
- `SCHEDULE-OVERLAP` Day 4: Tossa de Mar 15:00 return to Girona dinner 19:30 ok; car drive 40 min; no conflict.
- `OPENING-HOURS` Day 3: Mercat del Born closed Monday per curated snapshot `{placeKey:"mercat_del_born", closedWeekdays:[1], sourceUrl:"https://www.barcelonaturisme.com/...", checkedAt:"2026-11-01"}`; fix `swap item to Santa Maria del Mar (free, indoor, 41.3835,2.1819)`.
- `FIT-CONSTRAINT` Day 2: walking total ~9.4 km (Gothic Quarter path + Park Güell + beach) > moderate limit 7 km; `DIET` Day 3 dinner lacks vegetarian tag; `EVIDENCE` prices flagged estimate.
- `WEATHER-RISK`: simulated alert Day 2 09:00–12:00, 70% rain, outdoor item `d2-park`. Canonical recovery option A: `swap d2-park → Casa Batlló` (indoor, kid-friendly, $35, coords 41.3917,2.1649, walkingKm 0.6; delta −$5, timed 11:15–12:30; move lunch 13:00–14:00). Option B (watch/day-replan): reschedule `d2-park` to 15:00–16:30 and remove `d2-beach` (after rain window, delta $0, ticket rebook note). Applying via Patch Engine resolves the event.
- **Re-plan intents expected:**
  - `swap hotel to Casa Fuster`: hotel fields change to Casa Fuster Hotel, `$340/night`, total hotel −$320; all-in $3,260; deltas `{money:-320}`; hotel lock respected; flights locked unchanged.
  - `cut budget by 15%`: all-in $3,580 → target ≤$3,043. Canonical patch: swap hotel → Casa Fuster (`$340/night`, −$320), car compact `$45/day` (−$60), remove `d3-picasso` and trim extras (`onsite` `700→543`, −$157 incl. −$26 Picasso and −$131 meal/transport trims); total delta −$537 → all-in `$3,043`. Alternatives returned if any locked component blocks; no silent lock break.
  - `kid-friendly Day 2, less walking`: swap `d2-park` → Casa Batlló (indoor, kid-friendly, $35, `41.3917,2.1649`; −$5, walking 3.4→0.6 = −2.8 km) and `d2-beach` → Barcelona Aquarium (indoor, kid-friendly, $34, `41.3767,2.1866`; +$34, walking 3.2→1.5 = −1.7 km); net +$29, Day 2 walking 9.4→4.9 km, keep timed Sagrada; if either item locked → conflict alternatives. Weather fix uses the same `d2-park → Casa Batlló` op + lunch 13:00–14:00.
  - `add one day in Girona`: extend `dateTo` +1, update return flight +1 day (+$80 change fee), car 5 days (+$60), add Day 6 "Girona overnight" with hotel $210 + meals $90, city tax +$15 → all-in delta +$455. If `flights` locked (default) return conflict alternatives: cancel add-day / unlock + change return flight (+$80) / new one-way return (+$180); no partial date change.
  - `add one day in Girona`: extend `dateTo` +1 day, hotel +1 night $420, add day with Girona old town/free walk/lunch $45, city tax +$15? all-in +$480; lock-aware; if car return/flight locked conflict alternatives.
- **Booking fixtures:**
  - `fixtures/booking_hotel_arts.txt`: `HOTEL ARTS BARCELONA — CONFIRMATION HA-7Q4K2M; Guest: 2 adults; Check-in: 13 June (D1), Check-out: 16 June (D4), 3 nights; Room: Deluxe Sea View; Rate: $495/night; Total: $1,745 incl. city tax & fees; Status: Confirmed.` Plan has D0 check-in, 4 nights, $1,680; conflicts: check-in +1 day, missing night D0, nights 4→3, price +$65. Reconciled patch sets hotel dates/prices to confirmation, adds warning that arrival night D0 needs separate booking, all-in $3,645? compute; booking status confirmed, confirmation `HA-7Q4K2M`.
  - `fixtures/booking_flight_af.txt`: matches both AF flights/$640; confirm status only.
  - `fixtures/booking_malformed.txt`: random text; expect 422 `unrecognized_booking`.
- **Watch fixture:** simulated rain event Day 2 (`detail.window="09:00-12:00"`, `probability=0.7`, `source="simulated"`, `label="Simulated alert (demo)"`), options as above; live Open-Meteo polling disabled/eligible only if D0..D4 within 15 days of `clock.now()`; test freeze dates.
- **Arena fixtures:** `fixtures/arena_deep_run.json` / `arena_quick_run.json` recorded real runs (label `replayed`, no invented tokens if absent), schema-valid with 5-day trip; scorecard fields required.
- **Offline fixture:** pack generated from final demo state after review/booking/replan fixes; test opens offline and checks booking code `HA-7Q4K2M`, spend quick-add, remaining budget, schematic SVG.

---

## 16. AI prompts, parsing, retries, fallback contracts

- [ ] **16.1 Common LLM wrapper:** `services/llm.py` `call_structured(mode, task, system, user, schema, max_retries=1, timeout_s=45)`; returns `{ok, data, raw, usage:{tokensIn?,tokensOut?,costUsd?}, elapsedMs, error?}`; if backend doesn't report usage set `tokensReported=false`; never invent numbers. Log prompt id + hash + latency, not secrets.
- [ ] **16.2 Repair policy:** parse JSON strictly; on parse/schema error, send one repair message containing validator errors + original response; if still invalid return SSE `llm_invalid_json` / HTTP 502 with `retryable:false`; never partially apply.
- [ ] **16.3 Re-plan prompt contract (live):**
  - System: "You edit an existing trip via JSON Patch ops only. Never output prose outside JSON. Respect locks; never invent prices/availability; preserve untouched items; if over-constrained return conflict alternatives."
  - User: compact trip state (fields: id, title, dates, travelers, budget, selections, itinerary items with ids/times/costs/locks, locks, allowed ops), user instruction, output schema `{"summary":str,"ops":[...],"warnings":[...],"unresolved":[...]}`; max 1 booking change; temperature 0.1.
  - Server validates with Patch Engine/Checker; rule fallback used if live unavailable, labeled `rule-based edit`; Sample path uses deterministic intent router.
- [ ] **16.4 Review prompt contract (live):** specialists receive kernel findings JSON + trip context; each returns `{lane, narrative, priorities:[findingId], topRisk}`; judge returns ordered `{lanes:{...}, rankedFindingIds}`; server merges by ruleId; cannot add finding without kernel rule/evidence; cached sample narratives stored in `fixtures/review_narratives.json`, label `Local checks + cached review`.
- [ ] **16.5 Booking extraction prompt contract:** input redacted document text (≤8k chars) + schema BookingExtraction; instruct exact JSON, unknown fields null, confidence 0..1; temperature 0; server validates dates/price/currency; deterministic parsers first for bundled templates; fallback to LLM only if text arbitrary and mode available; if no LLM → 422 `unrecognized_booking` with hint.
- [ ] **16.6 Scenario prompt contract:** input compact trip state + variant definitions; output 3 ScenarioVariant objects each with ops (must validate via Patch Engine); Sample uses deterministic builders in `services/scenario_service.py`; map/health computed server-side, not trusted from model.
- [ ] **16.7 Day re-plan/Tradeoff prompts:** model returns patch + `why` / decision request; server enforces max 2 decisions per run; unknown/timeout uses default option; gateway interactive events mapped if supported else TripWise layer.
- [ ] **16.8 Prompt fixtures/tests:** `tests/test_prompts.py` asserts schema validation/repair/loop cap; mocked LLM adapter in tests; no real network in pytest.

---

## 17. UI specification — components, states, copy, selectors, a11y/mobile

Use existing design tokens/classes; no frameworks/build. Add `data-testid` for guardrail. Each new view has states: `idle | loading | empty | success | error | conflict/locked`. All async buttons show spinner + disable; errors inline with `role="alert"`; success toast `role="status"`; modals `role="dialog" aria-modal="true"` focus-trap + Esc close; keyboard focus visible; min tap target 44px; text ≥12px; mobile 390×844 no horizontal overflow; reduced-motion respected for canvas/marker animations.

| Feature | Files (new/touch) | Key elements & copy | States / behavior | Selectors for guardrail |
|---|---|---|---|---|
| Trip Library | `trip_store.js`; landing header `My Trips` | sections Upcoming/Drafts/Past; buttons `New trip`, `Preview a finished trip`, `Rename`, `Duplicate`, `Delete`; saved indicator | empty state "No saved trips yet"; delete confirm modal; offline fallback banner | `[data-testid=trip-library]`, `trip-item`, `trip-delete-confirm` |
| Editable plan/locks | `itinerary.js`/renderers, `phase_renderer_summary.js` | inline edit pencil, day/item lock buttons `Lock`/`Unlock`; history drawer `Undo last change`, `Restore` | edited item saved toast; locked badge `Locked`; history empty | `edit-item-btn`, `lock-hotel-btn`, `lock-item-{id}`, `revision-history`, `undo-btn` |
| Re-plan Copilot | new `replan_copilot.js`; summary/itinerary mount; `agent_status.js` | command input placeholder `Ask TripWise to change this trip…`; chips `Cheaper`, `Swap hotel`, `Kid-friendly Day 2`, `Add Girona day`, `Less walking`; proposal card `Apply changes` / `Discard` | streaming step list; diff rows with delta badges; conflict card `Locked: Hotel Arts — choose an alternative`; apply toast `Trip updated · Undo` | `replan-input`, `replan-chip-{key}`, `replan-proposal`, `replan-apply`, `replan-discard`, `replan-undo`, `replan-conflict` |
| Review Board | `review_board.js`; summary button `Stress-test my trip` | lanes Budget/Logistics/Weather/Fit/Evidence, finding cards with rule badge/evidence rows, `Apply N safe fixes`, `Apply selected` | loading skeleton lanes; empty "No issues found"; disabled fix with reason; score before→after; error retry | `review-open`, `review-lane-{lane}`, `finding-{ruleId}`, `review-apply-safe`, `review-score` |
| Orchestration canvas | `orchestration_canvas.js`; `agent_status.js` | nodes/edges, status chips, collapse strip `5 agents · 1 critic revision · 38s`; node detail panel; toggle `Show canvas` | fallback Activity log when no workflow events; mobile vertical stack | `workflow-canvas`, `workflow-node-{stepId}`, `workflow-collapse`, `critic-reject` |
| Plan Arena | `arena_panel.js`; summary/results | mode cards Quick vs Deep, badges `Replayed benchmark`/`Sample`; scorecard columns time/tokens/constraints/cost; per-day radio merge + `Merge chosen days` | missing metrics `—`; gateway error fallback to replay; loading skeletons | `arena-panel`, `arena-run-{mode}`, `arena-merge`, `arena-replay-badge` |
| Booking Inbox | `booking_inbox.js` | `Booking Inbox` tab/modal; dropzone + textarea + `Parse confirmation`; doc list; parsed fields editable; conflict banner `Check-in differs by 1 day · +$65`; `Reconcile` | loading; redaction badge `Payment details removed`; unrecognized error alert; matching booking `Confirmed` | `booking-inbox-open`, `booking-dropzone`, `booking-paste`, `booking-parse`, `booking-reconcile`, `booking-conflict` |
| Today / Live | `today_view.js`; summary button `Today` | clock `Barcelona 14:05`; `Now` / `Next` card; day chips; checkboxes; `Something changed?` chips; `Demo clock` badge if override | past trip read-only; no items today empty; demoDay override; print card | `today-view`, `today-next`, `today-check-{itemId}`, `today-day-{i}`, `something-changed` |
| Disruption re-plan | inside `replan_copilot.js`/`today_view.js` | chips `Rain`, `Flight delay`, `Skip walking`, `Cut today's cost`; diff + why panel | same proposal states | `day-replan-chip-{reason}`, `day-replan-proposal` |
| Trip Watch | `watch_alerts.js`; Today/Summary bell | toggle `Watch this trip`; alert card source/time + `Simulated alert (demo)` badge; two recovery option cards with impacts; `Apply`/`Dismiss`; history | watch on/off; outside forecast window notice; no alerts empty state | `watch-toggle`, `watch-alert-card`, `watch-option-{id}`, `watch-apply`, `watch-dismiss` |
| Offline Pack | `offline_pack.js`; today/summary | `Download Offline Pack`, `Add to Calendar (.ics)`; pack preview; offline banner in PWA `Offline — showing saved trip` | generating spinner; no backend error toast; mobile button in More | `offline-download`, `ics-download`, `offline-banner` |
| Spend Tracker | `spend_tracker.js`; summary/today | quick-add input placeholder `e.g. Dinner €48, taxi €14`; expense list edit/delete; bars `Planned vs Actual`, `Remaining today`, `Forecast`, `Export CSV`; suggestion card Apply | parse result chips; empty state; unparsed text hint; FX fallback label | `spend-input`, `spend-add`, `spend-row`, `spend-budget-strip`, `spend-csv` |
| Travel Memory | `travel_memory.js`; settings/library | "For you" list; each memory toggle/edit/delete; source label; `Add from trip debrief` confirm modal | empty state; disabled state; applied chips in wizard | `memory-panel`, `memory-toggle-{key}`, `memory-delete-{key}`, `memory-chip` |
| Tradeoff Interrupts | `tradeoff_modal.js`; stream handler | decision card title/prompt; option cards with `+$240 / −5h`; `Choose`; countdown badge | paused/loading; timeout selects default with notice; conflict-free resume; max 2 | `decision-card`, `decision-option-{id}`, `decision-timer` |
| Scenario Compare | `scenario_compare.js`; summary | 3 variant cards Value/Balanced/Experience with cost/pace/hotel/highlights/health; `Choose this`; budget slider + toggles; suggested swaps | loading; choose revision toast; range clamp; mobile snap scroll | `scenario-panel`, `scenario-card-{variant}`, `scenario-choose-{variant}`, `budget-slider` |
| Claim Ledger | `claim_ledger.js`; cards "Why this?" | drawer list claims; filters `All`, `Grounded numbers only`, `Estimates`; coverage `Verified 4/9 · 44%`; source links/new tab; `Re-check` | no verified without URL/time; offline snapshot; recheck spinner | `claim-ledger-open`, `claim-row-{field}`, `claim-filter`, `claim-coverage`, `why-this-btn` |
| Trip Simulator | `trip_simulator.js`; itinerary | `Run trip` button; day selector; play/pause/scrub/speed; animated map marker/polyline; conflict cards; `Fix Day` | loading; estimated transit label; no map fallback list; conflict disabled if locked | `simulate-open`, `sim-day-{i}`, `sim-play`, `sim-scrub`, `sim-conflict`, `sim-fix` |
| Decisions/tradeoffs | see above | history entries labeled `Decision: ...` | persisted in revision diff metadata | `decision-history-item` |
| Share | `share_trip_url.js` extension | `Create read-only link`, copy, `Revoke` | offline error; revoked 404 | `share-create`, `share-revoke` |
| Evals | `evals_strip.js`; settings/internal | table mode/run/time/tokens/critic/json/constraints; `Export CSV` | empty; sample/replay labels; missing `—` | `evals-table`, `evals-csv` |

**Copy/style:** avoid internal jargon in user path ("Instant Preview" honest labels allowed by existing system); simulated/replayed/estimate badges always visible; no Instant Preview upsell banners/buttons; light OSM map; keep warm dark palette; single chevron per expanded activity event; `Expand all` / `Collapse all`.

**A11y checks:** all icon buttons `aria-label`; focus trap/return for modals; live regions for toasts/errors; keyboard operation for chips/options; color contrast >=4.5:1 text; charts have text summaries; no motion-only meaning (conflict has text).

---

## 18. Edge cases & business rules (must have tests)

- **Dates/nights:** hotel nights = `date(dateOut) - date(dateIn)`; check-out day is departure; `update_dates` must keep itinerary day count/nights consistent or reject; date range invalid/end<start → 422; DST: all itinerary times are destination-local; UI clock uses IANA timezone from geocode; stored timestamps UTC.
- **Money:** USD base; round half-up to 2 decimals only at display/save boundary; city tax per trip config; all-in = selections + onsite + cityTax; expenses convert to base using FX snapshot `{rate, fetchedAt, source}`; if FX unavailable use cached rate labeled; `amount_base` computed server-side, reject mismatch or recompute; CSV amounts numeric with 2 decimals.
- **Flights/car:** overnight flight arrival date handled explicitly (depart/arrive datetimes); car days inclusive pickup/return days; price/nights validators non-negative, max sane 365 days; swapping hotel dates without hotel city match rejected.
- **Locks/conflicts:** precedence item > day > category; multiple locks conflict returns `alternatives` with each option listing which lock would be released; never auto-unlock; Apply returns 409 and no partial mutation.
- **Revisions/concurrency:** each save/apply sends `baseRevisionSeq`; mismatch → 409 `stale_revision` with current trip summary; UI offers Reload; idempotent apply by patchId (re-applying same patchId returns prior result or `noop`); undo across generation/replan/review/booking/watch/scenario/simulator works; undo at revision 0 → 409 `nothing_to_undo`.
- **AI/fallback:** missing key/gateway → deterministic Sample/rule path if in Preview/Sample; in live modes show clear error with retry; never mix unlabeled deterministic fallback with live output; repair retry exactly 1; timeout 45s abort SSE and cleanup.
- **Uploads/security:** allow `.txt,.md,.eml,.pdf` <=5MB; sanitize filename to basename + UUID; store outside static web root; never serve raw uploads publicly; redact card numbers/CVV/password before DB excerpt and before LLM; clean upload files on trip delete/clear data; XSS escape all doc text/Booking fields in UI and offline HTML (inline JSON escaped `<`/`</script>`).
- **Offline pack:** no external URLs required for render/JS/CSS/fonts/tiles; only optional `<a>` links; localStorage key includes trip id; file works with JS enabled offline; PWA not registered on `file://`; SW scope root and cache version matches static `?v=`; old caches deleted on activate; offline banner only when navigator.onLine false/fetch failed; never show stale live weather/FX as current.
- **Watch/scheduler:** forecast window check uses trip start/end within `clock.now()`..+15 days inclusive; outside → no live alert; simulated endpoint only when trip is sample or Preview mode (`409 simulate_not_allowed` otherwise? plan says allowed only sample/preview); scheduler tasks cancelled on app shutdown; test mode disables scheduler; dedupe key `(tripId, eventType, dayIndex, window)`; do not call weather more than every 30 min per trip; failures logged not user-alerted.
- **Spend accounting:** `planned = selections + onsite + cityTax`; `prepaid` not subtracted twice from remaining; `actual` sums expenses; `remaining = budget.total - actual - unpaidPlannedRemaining` defined explicitly in service + UI legend; quick-add supports `€, $, £, USD, EUR, GBP`; `for two` note not multiplier unless explicit `each`; negative/zero rejected; text with no amount → 422? return `{expenses:[], unparsed:"..."}` 200 and UI hint.
- **Memory/privacy:** never auto-create from arbitrary text; only user-confirmed debrief or manual add; disabled/deleted memory not sent to prompts; seed memories map to existing keys only; no sensitive attributes (health/religion/etc) inferred; clear data deletes memories.
- **Guardrails/limits:** max 2 decision gates; max 1 booking change per replan v1; max patch ops 20; max document 5MB; max 10 stored docs/trip (oldest warn); offline pack 2MB target soft / 4MB hard limit (413 with hint); SSE max duration 120s; rate limit external `/api/geocode` 1 req/sec with client backoff.
- **Sample clock/demo labels:** dynamic dates today+7; tests freeze via env; demo day/time override shows `Demo clock` badge; simulated/replayed/estimate labels cannot be hidden by CSS/guardrail.

---

## 19. Non-functional requirements & operations

- **Performance budgets (local dev, warm):** deterministic GET trip <150ms; Patch apply/budget recompute <250ms; sample preview destinations first data <300ms + full images not blocking; SSE first event <200ms; syntax/replan deterministic proposal <400ms; review deterministic all lanes <800ms; offline pack generation <1s for 5-day trip; ICS <100ms; initial map render does not block UI; guardrail full run <120s; pytest suite <30s (mocked external).
- **Reliability:** store transactions; no partial state on errors; SSE cleanup on disconnect; scheduler exception isolation; app starts with existing DB and runs migrations; corrupt JSON in one trip doesn't crash list (skip with warning).
- **Observability:** structured logger `log_event(event, tripId, code, elapsedMs, meta)`; keep last 500 events in memory; `/api/health` returns `{ok, db, schemaVersion, scheduler, mode}`; no API keys in logs/responses.
- **Security/privacy:** bind localhost by default? existing runs 0.0.0.0 but document local; API key stored server-side in settings file; mask; uploads sanitized; share tokens 32-byte urlsafe random, no mutation; CSP not required but escape all user strings; `.gitignore` data/.
- **Dependencies:** only stdlib sqlite3 + existing FastAPI/pydantic/httpx/Pillow; add `pypdf` only if available else text-only extraction with clear error; no frontend build tools; optional `icalendar` not required (generate/parse in tests with small parser or dependency added to requirements if desired).
- **Testing contract:** deterministic `clock.now()`; mock external HTTP via `respx` or monkeypatch; fixture files under `services/fixtures/`; test DB temp file per test; no tests rely on real network/time; current 16 tests remain green.
- **Docs/media:** README mobile/desktop responsive picture rules; all media new versioned filenames/query; plan/spec docs stay local untracked or remove before public release.

---

## 20. Engineering backlog, milestones, estimates

Estimates are ideal dev-days for one engineer familiar with repo (design included); parallelizable by feature once M0 lands. `★` = demo-critical (do not cut); `○` = supporting.

### M0 — Foundation & engines (must finish before flagships) — ~7–9 days
| ID | Task | Files / artifacts | Depends | Est | Acceptance |
|---|---|---|---|---|---|
| FND-01 ★ | SQLite store, migrations, settings/env paths | `services/store.py`, `data/.gitkeep`, `.gitignore` | — | 1.0 | migration test, CRUD, cascade/delete, corrupt row skip |
| FND-02 ★ | `clock.py` + demo clock override + tests | `services/clock.py` | — | 0.3 | frozen now env; timezone helpers |
| FND-03 ★ | Pydantic schemas/models §13 | `models/schemas.py` | — | 0.7 | schema validation tests/examples |
| FND-04 ★ | Trip API CRUD/revisions/restore/undo/export/import/backup | `routers/trips.py`, `store.py` | FND-01/03 | 1.2 | API tests incl 409 stale/locked; export roundtrip |
| FND-05 ★ | Trip Library UI + autosave + legacy migration + offline fallback | `trip_store.js`, `save_load_trips.js`, landing modals | FND-04 | 1.2 | guardrail open/rename/delete/reload persistence |
| FND-06 ★ | Editable plan + locks + live recompute + history drawer | `phase_renderer_itinerary.js`, `phase_renderer_summary.js`, `itinerary.js`, CSS | FND-04 | 1.5 | edit/lock/undo tests; budget/map update |
| FND-07 ★ | Trip Patch Engine all ops/validators/apply/undo/conflict | `services/patch_engine.py` | FND-03/04/06 | 1.5 | unit tests every op/lock/noop/transaction/undo |
| FND-08 ★ | Checker/Evidence Kernel rules + claims + tests | `services/checker.py`, `services/evidence.py` | FND-03/07 | 1.5 | each rule seeded/clean; claims verified guard |
| FND-09 ★ | Rich sample v2 dataset + fixtures (JSON/booking/watch/arena) | `services/sample_v2.py`, `services/fixtures/*` | FND-02/03 | 1.0 | snapshot matches §15 numbers; all features can load |
| FND-10 ★ | AI wrapper/schema repair/grounding/provenance chips | `services/llm.py`, `static/js/...`, `/api/geocode` use | FND-03 | 1.0 | mocked repair/invalid URL/coords tests |
| FND-11 ○ | Settings connections/defaults/data controls | `routers/features.py` or settings, `settings_modal.js` | FND-01 | 0.8 | masked key/test connection/clear files |

### M1 — Flagships (core demo) — ~12–15 days
| ID | Task | Files | Depends | Est | Acceptance |
|---|---|---|---|---|---|
| REP-01 ★ | Re-plan backend SSE + deterministic intents + live prompt/repair + patch apply | `services/replan_service.py`, `routers/features.py` | FND-07/08/09/10 | 2.0 | intent tests/deltas/locks/unsupported; proposal not applied; apply/undo |
| REP-02 ★ | Re-plan UI command bar, chips, diff card, locks, toast undo, streaming | `replan_copilot.js`, `agent_status.js`, CSS | REP-01, FND-06 | 1.5 | guardrail desktop+mobile all chips/apply/discard/undo/conflict |
| REV-01 ★ | Review backend kernel lanes/narratives/apply safe fixes | `services/review_service.py`, router | FND-07/08/09 | 1.5 | 7 seeded findings + fixes + score; clean fixture |
| REV-02 ★ | Review Board UI lanes/finding cards/evidence/apply controls | `review_board.js`, CSS | REV-01 | 1.2 | guardrail lanes/fix/disabled/locked/mobile |
| ORC-01 ★ | Workflow events schema/sample script + JiuwenSwarm adapter | `services/workflow.py`, adapter | FND-09 | 1.0 | fixture replay reject→revise→approve; fallback |
| ORC-02 ★ | Canvas + "How this trip was planned" UI | `orchestration_canvas.js`, summary panel | ORC-01 | 1.2 | node click/collapse/mobile no overflow |
| MET-01 ★ | Run metrics capture/store + run strip | `services/eval_service.py`, `runs`, UI strip | FND-04/08 | 0.8 | missing `—`; no invented tokens; store rows |
| MET-02 ○ | Plan Arena stream/replay/scorecard/merge + UI | `arena_service.py`, `arena_panel.js`, fixtures | MET-01/ORC-01/FND-07 | 1.6 | replay label; merge revision/undo; offline fallback |
| BOK-01 ★ | Documents API/redaction/deterministic+LLM extraction | `services/booking_service.py`, `routers/documents.py` | FND-01/03/10 | 1.5 | fixtures parsed, payment redacted, malformed 422 |
| BOK-02 ★ | Reconciliation engine/apply booking confirm/update budget | `booking_service.py`, `patch_engine.py` | BOK-01/FND-07 | 1.0 | hotel conflicts +$65/date; flight match; undo |
| BOK-03 ★ | Booking Inbox UI dropzone/paste/fields/conflict/Reconcile | `booking_inbox.js`, CSS | BOK-01/02 | 1.2 | guardrail paste/parse/reconcile/error/mobile |

### M2 — Live trip survival & supporting — ~12–15 days
| ID | Task | Files | Depends | Est | Acceptance |
|---|---|---|---|---|---|
| DAY-01 ★ | Today API + view + check-offs/demo clock/print/mobile | `services/today_service.py`, `today_view.js`, CSS print | FND-04/05 | 1.5 | clock/check-off persist/day switch/print |
| DAY-02 ★ | Disruption replan API rules + UI proposal/diff/apply/undo | `services/replan_service.py` day handler, `today_view.js` | FND-07/08/09, DAY-01 | 1.3 | rain/flight/skip/cost tests; locked conflict |
| WAT-01 ★ | Trip Watch tables/scheduler/forecast guard/dedupe/live poll | `services/watch_service.py` | FND-01/02/08 | 1.3 | window guard/dedupe/scheduler off tests |
| WAT-02 ★ | Mobile alerts UI + recovery options/apply/dismiss/history + simulated endpoint | `watch_alerts.js`, router | WAT-01, FND-07 | 1.3 | simulated alert→apply→resolved; mobile no overflow |
| OFF-01 ★ | Offline pack HTML generator (inline CSS/JS/state/SVG map/spend/checklist) | `services/offline_pack_service.py` | FND-04 | 1.5 | offline file playbook test; zero external requests |
| OFF-02 ★ | `.ics` + packing per-trip + PWA manifest/SW/offline banner | service, `manifest`, `sw.js`, `offline_pack.js` | OFF-01 | 1.2 | ICS parse; PWA offline guardrail |
| SPD-01 ○ | Expenses DB/API/quick-add/FX/accounting/CSV | `services/spend_service.py`, router | FND-01/03 | 1.2 | parser variants/FX fallback/no double count/CSV |
| SPD-02 ○ | Spend UI + suggestions via Patch Engine + offline integration | `spend_tracker.js`, CSS | SPD-01, FND-07, OFF-01 | 1.0 | guardrail quick-add/suggest apply/offline spend |
| MEM-01 ○ | Memory store/API/seed/rules application/debrief confirm | `services/memory_service.py`, `travel_memory.js` | FND-01/04 | 1.0 | apply/disable/delete/no auto-add |

### M3 — Supporting depth — ~10–12 days
| ID | Task | Files | Depends | Est | Acceptance |
|---|---|---|---|---|---|
| TRD-01 ○ | Decision registry + SSE resume/timeout/default + endpoint | `services/decisions.py`, replan/review integration | REP-01 | 1.0 | pause/resume/timeout/concurrency/cap tests |
| TRD-02 ○ | Tradeoff modal UI + sample gates + history | `tradeoff_modal.js`, CSS | TRD-01, REP-02 | 0.8 | guardrail choose/default/timeout/mobile |
| SCN-01 ○ | Scenario builders/API/optimizer rules + choose | `services/scenario_service.py`, router | FND-07/08/09 | 1.2 | 3 variants valid/locked/choose/undo/slider |
| SCN-02 ○ | Scenario compare/slider UI | `scenario_compare.js`, CSS | SCN-01 | 1.0 | guardrail choose/scroll/mobile |
| CLM-01 ○ | Claims API/recheck/coverage + provenance popover + ledger UI | `claim_ledger.js`, `services/evidence.py` | FND-08 | 1.0 | verified guard/coverage/recheck/filters |
| SIM-01 ○ | Simulator service timeline/conflicts/fix + leaflet animation UI | `services/simulator_service.py`, `trip_simulator.js` | FND-08/07, DAY-01 | 1.6 | seeded conflict/fix/undo/labels/play controls |
| SHR-01 ○ | Read-only share token/page/revoke | `routers/share.py`, template | FND-04 | 0.7 | read-only/no secrets/revoke/mobile |
| EVL-01 ○ | Eval strip API/CSV/dashboard/seeded fixtures | `eval_service.py`, `evals_strip.js` | MET-01 | 0.8 | calc/missing/CSV/labels |

### M4 — Demo, docs, QA — ~6–8 days
| ID | Task | Depends | Est | Acceptance |
|---|---|---|---|---|
| DEM-01 ★ | Full demo script rehearsal + backup path + fresh DB/seed preload | all core | 1.5 | 4-min timed dry runs desktop/mobile; offline/key-off |
| TST-01 ★ | Pytest matrix + fixtures + mocked external | all backend | 2.0 | all tests green, no network |
| GRD-01 ★ | Guardrail new flows desktop+mobile + screenshots | all UI | 2.0 | 0 failures, 0 console/4xx-5xx, screenshots |
| DOC-01 ○ | README new features + media capture (both desktop, mobile full tour) + plan doc status | core | 1.2 | links valid, cache-busted, layout preserved |
| VER-01 ★ | Final cache-bust `?v=`, network-off fallback, clean tree/commits | all | 0.5 | release checklist signed |

**Total estimate:** ~47–60 ideal dev-days (≈10–12 weeks solo, faster parallel across engines/flagships). **Critical path:** FND-01/03/07/08/09 → REP-01/02 → REV-01/02 → BOK-01/02/03 → DAY-01/02 → WAT-01/02 → OFF-01 → demo/tests.

**Cut line (if schedule slips):** never cut FND-07/08/09, REP-01/02, REV-01/02, BOK-01/02/03, OFF-01, TST-01, GRD-01. Cut in order: SHR-01, EVL-01, SCN-02, MEM-01, SIM-01, TRD-02, SCN-01, MET-02, SPD-02, PWA optional part of OFF-02 (keep offline HTML + ICS).

---

## 21. Test & guardrail matrix (exact files/cases)

**Pytest files/coverage**
- `tests/test_store.py`: migrations idempotent, CRUD, cascade delete, export/import roundtrip, revision restore, corrupt row skip, stale revision 409.
- `tests/test_patch_engine.py`: every op valid/invalid, lock precedence (category/item/day), noop, unknown field, transaction rollback, conflict alternatives, undo across sources, apply idempotency.
- `tests/test_checker.py`: BUDGET-MATH numbers §15, SCHEDULE-OVERLAP Day2 arrival/missed, OPENING-HOURS Born Monday, WEATHER-RISK indoor/outdoor/forecast window, FIT pace/diet, EVIDENCE claim guard, clean fixture zero findings.
- `tests/test_replan.py`: chip intents expected ops/deltas/locks; unknown unsupported; proposal not applied; live mocked invalid JSON repair once/twice error; apply/undo; concurrency stale.
- `tests/test_review.py`: 7 seeded findings + lanes + score before/after; apply fixes updates budget/slot/closed; locked fix skipped; clean fixture; narrative fixture schema.
- `tests/test_workflow.py`: sample workflow event sequence reject→revise→approve; schema; canvas fallback; JiuwenSwarm adapter mapping fixture.
- `tests/test_bookings.py`: hotel fixture fields/conflicts/+$65/date; flight match; reconcile patch/budget/booking confirmed; malformed 422; card redaction never persisted; size/type errors; edit booking field.
- `tests/test_today_dayreplan.py`: clock states, check-off persist, demoDay, rain/flight delay/skip/cost rules, locks, undo.
- `tests/test_watch.py`: window boundary inclusive, outside no forecast, dedupe, simulate allowed only sample/preview, apply recovery/resolved, scheduler disabled in tests.
- `tests/test_offline.py`: HTML self-contained/no external URLs, contains state/booking code/spend/check-off/SVG map; ICS parse event count/dates; pack size; XSS escape.
- `tests/test_spend_memory.py`: quick-add variants/currency/FX fallback, accounting no double count, CSV, suggestion patch; memory apply/disable/delete/debounce confirm/no sensitive.
- `tests/test_scenarios_claims_sim.py`: 3 variants valid & costs, choose/undo, slider bounds; claim verified guard/coverage/recheck; simulator deterministic timeline/conflict/fix.
- `tests/test_decisions_share_evals.py`: decision wait/resume/timeout/default/404/409/concurrency/max2; share read-only/revoke; eval metrics missing `—`/CSV/replay label.
- `tests/test_llm_grounding.py`: Pydantic invalid repairs, fake URL/coords/negative costs rejected, usage-reported flags.
- `tests/test_prompts.py`: prompt fixture schemas/mocked calls, no real network; existing 16 tests untouched.

**Guardrail (`scripts/ux_guardrail.py`) new flows** (each desktop 1440×920 + mobile 390×844 where UI applicable; assert no overflow, zero console/page errors, zero 4xx/5xx except explicitly expected 422/409 handled):
1. `replan_flow`: open loaded sample v2 → chat chip swap hotel → proposal diff → lock hotel → chip conflict → unlock → apply → budget/map/toast undo → discard.
2. `review_flow`: stress-test → 5 lanes/findings with evidence → lock Sagrada → fix disabled/alternatives → unlock → Apply safe fixes → score up/budget under → undo.
3. `canvas_flow`: workflow reject→revision→approve visible, node click, collapse strip, fallback without events.
4. `booking_flow`: open inbox → paste hotel fixture → redaction badge → parse → conflict +$65/off-by-one → reconcile → Confirmed card/budget updated → undo; malformed error; flight match.
5. `today_watch_flow`: Today demo day 2 → check-off persists → rain chip replan apply/undo; watch toggle → simulate alert labeled demo → option apply → event resolved.
6. `offline_spend_flow`: download offline pack / open file offline (Playwright new page `file://`) → check-off/expense/remaining budget; `.ics` download; quick-add UI; CSV.
7. `memory_tradeoff_flow`: toggle memory → prefill new trip; delete stops; scripted decision choose + timeout default.
8. `scenario_claim_sim_flow`: variants choose/undo; claim ledger coverage/filter; simulator conflict/fix.
9. `arena_evals_flow`: replay badge/merge; evals table missing `—`/CSV.
10. `accessibility_mobile_flow`: focus trap/Esc/aria-labels for all new modals; 44px targets; no overflow; screenshots.

**CI/manual commands:** `pytest -q`; `TRIPWISE_FAKE_NOW=... uvicorn main:app --port 3025` then `python scripts/ux_guardrail.py <out>`; README link checker; network-off/key-off manual checklist.

---

## 22. 10/10 readiness checklist (definition of plan complete)
- [ ] Every feature has: exact schema/fields, API + errors, deterministic Sample rules, live/AI prompt/fallback, UI states/copy/test IDs, edge cases, tests/guardrail, estimate/dependency, demo moment.
- [ ] No "TBD"/"define later" in implementation sections; fixture/seed values are canonical in §15.
- [ ] Canonical model/DDL/API contracts match between backend/frontend/offline pack.
- [ ] All NFR budgets measurable; security/privacy/redaction rules explicit.
- [ ] Backlog order/milestones/cut line explicit; every task has acceptance criteria.
- [ ] Plan + this spec kept local/untracked until release decision; README/media contracts included.

---

## 23. Deployment, auth and CI specification (2026-12-15)

### 23.1 Access protection (optional, env-driven)
- Env: `TRIPWISE_ACCESS_USER` (default `tripwise`), `TRIPWISE_ACCESS_PASSWORD` (empty = local open mode, backward compatible).
- Middleware checks HTTP Basic auth on all routes except `/health` and read-only `/s/{token}` share links; returns 401 with `WWW-Authenticate: Basic realm="TripWise"`; API 401 body uses standard `{error:{code:"unauthorized", message, details}}`.
- Uses `hmac.compare_digest`; credentials read dynamically so tests/env reload work.

### 23.2 Container & CI
- `Dockerfile`: Python 3.11-slim, uv sync, `/app/data` volume, `/health` HEALTHCHECK, `main.py` reads HOST/PORT.
- `docker-compose.yml`: build ., port 3025:3025, env_file `.env`, named volume `tripwise-data:/app/data`, restart unless-stopped.
- `.github/workflows/docker-publish.yml`: on push main + tags + manual; buildx; login GHCR with `GITHUB_TOKEN`; push `ghcr.io/<owner>/tripwise:latest`, `:sha-<sha>`; permissions contents read, packages write.
- `render.yaml`: docker web service, `/health`, disk mounted `/app/data`, secret env vars `OPENJIUWEN_API_KEY` and `TRIPWISE_ACCESS_PASSWORD` (`sync: false`).
- `docs/DEPLOYMENT.md`: GitHub Pages limitation, Render/Fly/VPS steps, volume/backup, auth, secrets, timeouts, single replica note, local Docker smoke test.

### 23.3 Data repair & guard
- Patch Engine rejects `swap_hotel`/`update_hotel` for non-Barcelona trips if name matches bundled Barcelona sample hotels or coordinates fall in Barcelona box.
- `store.init_db()` runs idempotent repair for saved non-Barcelona trips carrying a bundled Barcelona hotel: find hotel from itinerary check-in item (name + nightly cost), rebuild canonical hotel selection (nights/total/currency, no wrong coords), patch compact legacySnapshot hotel entry, append revision `Fixed hotel for destination`.
- Tests: auth 401/200/health/share; repair migration + idempotency; patch guard rejection and Barcelona allow.

---

## 24. TripWise 3.0 technical contracts (2026-12-15)

### 24.1 Canonical state v3 (migration plan)
- Add `schemaVersion: 3`, `timezone`, `currency` display fields, optional `quotes` references; keep existing required fields unchanged for backwards compatibility.
- SQLite migration runner: read `schema_meta.schema_version`, copy DB to `data/backups/pre-v3-<ts>.db`, run idempotent migration statements, update version; failure rolls back and keeps backup.
- Frontend store: single `TripStore` wrapper exposing canonical get/patch/preview; wizard screens read canonical and dispatch patches; `legacySnapshot` only for import of old saved trips.

### 24.2 Provider adapter contract
```python
class Quote(BaseModel):
    provider: str
    sourceType: Literal["live", "estimate", "unavailable"]
    itemRef: str            # e.g. "flight", "hotel", "attraction:att-park"
    price: float | None
    currency: str
    fetchedAt: str
    expiresAt: str | None
    deepLink: str | None = None
    note: str = ""
```
- Adapter methods: `search_flights(...)`, `search_hotels(...)`, `search_cars(...)`, `search_attractions(...)`, `get_flight_status(...)`, each with timeout + normalized errors; provider keys from env/settings; no call in sample mode; tests use recorded JSON fixtures.
- Cache table `provider_quotes` with unique `(trip_id, item_ref, provider)`; refresh endpoint replaces quote only on success; UI badge shows type/provider/time/expiry and clickable deep link; estimates never promoted to live without provider fields.

### 24.3 Auth, sync, groups (Phase P4)
- Auth: email magic link -> signed HttpOnly SameSite=Lax cookie session; optional OAuth later; CSRF token for mutating cookie-auth requests.
- Sync: client holds `baseRevisionSeq`; `POST /api/sync` applies ordered changes with optimistic concurrency; conflict returns 409 with server state + diff; offline queue stored locally; tombstones for deletes.
- Roles: owner (share/delete/transfer), editor (edit/vote/apply approved changes), viewer (read-only); invite tokens hashed with expiry; comments/votes records; expense split computed in base currency using rate snapshot stored with expense.
- Cloud DB: Postgres with JSONB state + relational members/comments; SQLite local uses same repository interface; migration/export endpoints produce portable JSON.

### 24.4 Live companion contracts
- `flight_status(provider, flight_no, date)` -> normalized `{status, delayMin, gate, terminal, updatedAt, provider}`; manual override stored; alerts create `trip_events` + `notification_outbox`.
- Outbox worker: states pending/sending/sent/failed, exponential backoff, max attempts, dedupe key per event/channel; single process via DB lock row.
- Calendar: read-only OAuth scopes (`calendar.readonly`), event matching by confirmation code/flight number; no writes without explicit user action; import email via dedicated forwarding address + signed token, parse with existing booking parser + redaction before storage.
- Push: Web Push VAPID keys (env), `push_subscriptions` endpoints, test notification button; fallback in-app/SMTP/webhook unchanged.

### 24.5 Security & ops requirements
- Rate limiting middleware (in-memory per IP/token sliding window; configurable env; tighter limits on auth/test-connection endpoints).
- CORS: default same-origin; `TRIPWISE_CORS_ORIGINS` comma list for explicit external clients.
- Secrets: env/keychain preferred; cloud KMS/encrypted DB column; never return raw in API/logs.
- CI additions: pytest job, Playwright guardrail job (headless server), Docker build scan (Trivy), dependency audit, migration fixture test.
- Observability hooks: request ID middleware, JSON logs option, provider call metrics, error-report DSN env, `/health` minimal public payload + detailed `/api/health/detail` protected.

---

## 25. TripWise 3.0 detailed technical contracts (task-execution reference)

### 25.1 JS canonical store API (P1-1)
- `TripStore.get()` -> canonical `TripState` snapshot.
- `TripStore.applyOps(ops, {label, source, baseRevisionSeq})` -> preview then `/api/trips/{id}/patches/apply`; returns revision.
- `TripStore.previewOps(ops)` -> `/patches/preview`; UI diff.
- `TripStore.undo()`/`restore(revisionId)`; subscriptions `subscribe(fn)` re-render views.
- No direct writes to legacy `S` for new trips; legacy adapter only for importing old snapshots.

### 25.2 Provider API contracts (P2)
- `POST /api/trips/{trip_id}/quotes/refresh` body `{itemRefs?: string[], force?: bool}` -> `{quotes: Quote[], errors: [{itemRef, code, message}]}` (200 even with partial provider failures; 401/403/404/429 standard errors).
- `GET /api/trips/{trip_id}/quotes` -> `{quotes: Quote[], providers: [{name, configured, healthy, lastCheckedAt}]}`.
- `Quote`: `{id, tripId, itemRef, provider, sourceType: "live"|"estimate"|"unavailable", price?: number, currency?: string, deepLink?: string, fetchedAt, expiresAt?, note?}`.
- Cache unique `(trip_id, item_ref, provider)`; expiry TTL default 30 min flights/hotels (configurable env); provider failures never overwrite a still-valid live quote with estimate.
- Adapter interface: `search_flights(query)`, `search_hotels(query)`, `search_cars(query)`, `search_attractions(query)`, `get_flight_status(flightNo, date)`; every adapter raises normalized `ProviderError(code, retryable)`; timeout default 10s; max 2 retries with backoff; circuit opens after 5 consecutive failures for 60s.

### 25.3 Auth/sync/group endpoints (P4)
- `POST /api/auth/magic-link {email}` -> 202 always (no account enumeration); `POST /api/auth/verify {token}` -> session cookie; `POST /api/auth/logout`; `DELETE /api/auth/account` (re-auth required).
- `POST /api/trips/{id}/invite {email?, role}` -> token; `POST /api/invites/accept {token}`; `DELETE /api/trips/{id}/members/{userId}`.
- `POST /api/trips/{id}/sync {baseRevisionSeq, changes[]}` -> `{revisionSeq, state}` or 409 `{error:{code:"sync_conflict", details:{serverRevisionSeq, serverState, diff}}}`.
- `POST /api/trips/{id}/comments`, `GET /api/trips/{id}/comments`; `POST /api/trips/{id}/votes {optionRef, choice}`; `GET /api/trips/{id}/expenses/split` -> per-member balances and suggested settlements.
- Role matrix: viewer read-only; editor patches/comments/votes/expenses; owner invite/remove/share/transfer/delete.

### 25.4 Notifications, flight status, calendar/email, push (P3)
- `flight_status` normalized `{provider, flightNo, date, status:"on_time"|"delayed"|"cancelled"|"gate_changed"|"unknown", delayMin, gate, terminal, updatedAt, sourceType:"live"|"manual"}`.
- `notification_outbox`: `{id, tripId, eventId, channel, dedupeKey UNIQUE, payloadJson, status pending|sending|sent|failed, attempts, nextAttemptAt, lastError, createdAt, sentAt}`; worker backoff 1m/5m/30m/2h max 4; DB lock table single leader.
- Web Push: `GET /api/push/key` (VAPID public), `POST /api/push/subscribe {endpoint, keys}`, `DELETE /api/push/unsubscribe`, `POST /api/notifications/push/test`.
- Calendar OAuth: `GET /api/calendar/connect` (state CSRF), callback stores encrypted refresh token; read-only scope; `POST /api/trips/{id}/calendar/sync` matches events by confirmation/ flight number.
- Email forwarding: `POST /api/inbound/email/{token}` signed token, extracts attachments/body, runs booking parser + redaction; returns 202; invalid/expired token 401/404; raw secret data not kept.

### 25.5 Schema v3 migration & tables
- Migration runner in `store.init_db`: `schema_meta.schema_version`; backup copy before migration; idempotent DDL + data backfill; failure leaves backup and logs error.
- New SQLite/Postgres tables: `provider_quotes`, `users`, `sessions`, `magic_links`, `trip_members`, `trip_invites`, `trip_comments`, `trip_votes`, `expense_shares`, `push_subscriptions`, `notification_outbox`, `calendar_connections`, `email_forward_tokens`, `audit_log`, `cost_ledger`, `sync_changes`.
- `TripState` v3 additive fields: `schemaVersion`, `timezone`, `quoteRefs: list[str]`, `currency`; default migration sets schemaVersion=3 and preserves all existing fields.

### 25.6 Env/config additions for 3.0
- `TRIPWISE_CORS_ORIGINS` (comma list; default empty=same-origin), `TRIPWISE_RATE_LIMIT_PER_MIN` (default 0 off local, recommended 120 hosted), `TRIPWISE_ACCESS_USER`, `TRIPWISE_ACCESS_PASSWORD`.
- Provider keys: `PROVIDER_FLIGHT_*`, `PROVIDER_HOTEL_*`, `PROVIDER_CAR_*`, `PROVIDER_ATTRACTION_*`; `TRIPWISE_QUOTE_TTL_SEC`.
- Cloud/push: `DATABASE_URL`, `TRIPWISE_SESSION_SECRET`, `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `GOOGLE_OAUTH_CLIENT_ID/SECRET`, `OUTLOOK_OAUTH_CLIENT_ID/SECRET`, `TRIPWISE_INBOUND_EMAIL_SECRET`, `SENTRY_DSN`.
- Cost: `TRIPWISE_QUOTE_CALL_LIMIT_PER_TRIP`, `TRIPWISE_AI_BUDGET_USD_PER_TRIP`.

### 25.7 CI pipeline (final)
1. `pytest -q` job with temp SQLite env + fixture adapters (no live network).
2. Guardrail job: start uvicorn, run Playwright desktop+mobile; upload screenshots/artifacts.
3. Docker job: build image, run container smoke `/health` + demo load, scan image (Trivy); push GHCR only on main/tags after tests pass.
4. Dependency/secret scan job (pip-audit/npm not needed; detect-secrets/grep keys).
5. Migration job: migrate v2 fixture DB to v3, verify row counts/trip state, rollback test.

---

## 26. Cross-cutting technical specs (2026-12-15)

### 26.1 Error catalog (API)
- `invalid_schema` 422, `not_found` 404, `stale_revision` 409, `locked_conflict` 409, `invalid_patch` 422, `unrecognized_booking` 422, `unsupported_type` 415, `too_large` 413, `ocr_not_installed` 415, `unauthorized` 401, `forbidden` 403, `rate_limited` 429 (with Retry-After), `provider_error` 502/504 mapped to safe message, `provider_unavailable` in quote response (partial), `sync_conflict` 409 with server state/diff, `payment_not_enabled` 403, `not_implemented` 501 for planned stubs.
- All API errors keep body shape `{error:{code, message, details}}`; message safe for direct UI display; internal details only in server logs.

### 26.2 Security headers & upload middleware
- Middleware adds: `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: DENY`, `Permissions-Policy: camera=(self), microphone=(), geolocation=(self)`, minimal CSP with explicit self + allowed map/image hosts (report-only first), HSTS when `TRIPWISE_HTTPS=1` behind proxy.
- Upload limits: max 5MB currently; per-type allowlist text/md/eml/pdf/png/jpg/jpeg; PDF pages cap 3 OCR, parser timeout; reject encrypted PDFs; never execute HTML/JS from uploads; OCR/parse runs in worker/time-bounded call; file names sanitized; stored under `data/uploads/<trip_id>/` with random names (already mostly); document text stored redacted.
- Rate limiter: in-memory sliding window keyed by IP/session; env `TRIPWISE_RATE_LIMIT_PER_MIN` (0=off local, recommended 120 hosted), stricter bucket for `/api/auth/*`, `/api/settings/test-connection`, `/api/notifications/test`, `/api/trips/*/quotes/refresh`, `/api/inbound/email/*`.

### 26.3 Timezone/currency canonical fields
- Flight selection: `departLocal`, `departTz`, `arriveLocal`, `arriveTz`, `departInstantUtc`, `arriveInstantUtc`.
- Day/item: `date`, `time` local to trip day timezone; `tz` optional override per day; reminders computed from local tz.
- Price object: `{amount, currency, fxRate?, fxSource?, fxAt?}`; expense stores base amount+rate snapshot.
- Validation: invalid IANA tz rejected; DST gap times flagged; budget totals reject mixed currency without FX snapshot.

### 26.4 Telemetry & analytics schema (opt-in)
- Event envelope: `{name, ts, sessionId(random), appVersion, locale, props}`; no emails/names/addresses/trip content; queue local, send only if `TRIPWISE_ANALYTICS_URL` configured and user consented.
- Event list fixed in plan 15.7; errors logged with code not payload.

### 26.5 OpenAPI & ecosystem
- FastAPI auto OpenAPI grouped with tags; public `/api/v1` contract frozen when external API offered; API keys hashed (`key_prefix + sha256`), scopes `trips:read`, `trips:write`, quotas; webhook payloads signed HMAC `X-TripWise-Signature`.

### 26.6 Testing expansions
- Migration fixture DBs v1/v2 stored in `tests/fixtures/db/`; CI runs upgrade + assertions + rollback.
- Provider fixture recordings in `tests/fixtures/providers/<vendor>/*.json`; nightly optional live smoke excluded from pytest default.
- Security tests: auth brute-force rate limit, invalid magic link token, webhook signature fail, XSS strings in trip/upload render escaped, CSP header present, upload limits.
- A11y: axe-core scan in Playwright core pages; keyboard tab order assertions; contrast checks.
- Load: k6 script optional job manual pre-launch; thresholds recorded in `docs/PERF.md` (to add when P4 starts).
