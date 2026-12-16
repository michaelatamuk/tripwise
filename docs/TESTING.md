# Testing workflow (fast by default, full before push)

## Commands

| Goal | Command |
| --- | --- |
| After each coherent edit | `python scripts/test_fast.py` |
| Only the ~15 critical invariants | `python scripts/test_fast.py --smoke-only` |
| All non-slow tests (`unit` / `api` / `ui`) | `python scripts/test_fast.py --all-fast` |
| Show what `test_fast` would run | `python scripts/test_fast.py --list` |
| Full pytest before commit/push | `python scripts/test_all.py` |
| Full pytest + eval gates + browser checks | `python scripts/test_all.py --browser --url http://127.0.0.1:3025` |
| Bump static cache versions safely | `python scripts/bump_assets.py` |
| Verify cache versions + tests in sync | `python scripts/bump_assets.py --check` |
| Preview a cache bump without writing | `python scripts/bump_assets.py --dry-run` |

`test_fast.py` always runs the smoke set and adds whole test modules mapped from
`git status --porcelain` changed files (UI/static changes add i18n/a11y/asset
tests; agent/backend changes add workflow/proposal/translation tests). It prints
any changed files with no mapping so they are not forgotten before `test_all.py`.

## Pytest markers

Markers are assigned automatically in `tests/conftest.py` by test module:

- `unit` — pure/service-level tests without HTTP TestClient.
- `api` — FastAPI TestClient/database/API workflow tests.
- `ui` — static HTML/CSS/JS, i18n, accessibility, docs and asset-contract checks.
- `slow` — heavier integration/audit tests, skipped by `test_fast.py --all-fast`
  and `pytest -q -m "not slow"`.

Useful targeted selections:
`pytest -q -m ui`, `pytest -q -m "unit or ui"`, `pytest -q -m "not slow"`.

## Batching and cache versions

- Make a coherent slice of edits first (e.g. rail JS + i18n + CSS + docs), then
  run `test_fast.py`, then the full suite / browser guardrails once before commit.
- Static assets use a single `?v=N` query version in `static/index.html` and
  `static/css/style.css`, and the service worker uses
  `tripwise-shell-vN` in `static/sw.js`. Contract tests assert these exact
  values. Do not bump them down to trick a test into passing; use
  `python scripts/bump_assets.py` so every reference swaps atomically, and
  `python scripts/bump_assets.py --check` to verify.
- Browser guardrails (`scripts/ux_guardrail.py`, `scripts/agent_ux_guardrail.py`,
  `scripts/a11y_audit.py`) need a running server (`TRIPWISE_URL`, e.g.
  `http://127.0.0.1:3029`). Run them when UI/planning flows changed and before
  push, not after each line edit.
- Keep browser checks serialized (one Playwright run at a time) to avoid
  viewport/screenshot races, and start them from a fresh temp DB when the flow
  saves/deletes trips.
