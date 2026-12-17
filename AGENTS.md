# AGENTS.md — guidance for AI coding agents

This file helps AI coding agents work safely in the TripWise repository. It follows the open AGENTS.md convention for repository-level agent instructions.

## Project in one line

TripWise is an open-source, personal trip planner with memory and a safety-first, approval-only agent layer (Python/FastAPI backend in `main.py`, `routers/`, `services/`; vanilla JS/CSS frontend in `static/`; SQLite store in `services/store.py`).

## Safety invariants (do not break)

- Agent suggestions are **proposals only**. Never auto-apply a trip change, and never add automatic booking, payment or spending.
- Approval must require explicit user action and verified `previewHash` + `baseRevisionSeq`; support undo; reject no-op/locked/stale patches.
- Model-generated text is untrusted input. Keep deterministic verification, evidence and labelled estimates between model output and applied changes.
- Preserve access controls: local-loopback/shared-password/account modes, trip membership roles, CSRF double-submit protection and default-deny API routing.
- Do not commit secrets (`.env`, API keys), local `data/`, logs or generated reports.
- Keep user-facing copy plain and localized across English, Russian, Hebrew (RTL) and Chinese.

## Common commands

```bash
uv sync
uv run main.py                          # http://localhost:3025
uv run pytest -q                        # full test suite
uv run python scripts/eval_benchmark.py --baseline docs/EVAL-BASELINE.json
uv run python scripts/eval_agent.py --baseline docs/AGENT-EVAL-BASELINE.json
python scripts/bump_assets.py           # REQUIRED after editing anything under static/
python scripts/bump_assets.py --check
```

With the local server on `:3025` and Playwright Chromium installed:

```bash
python scripts/a11y_audit.py --url http://localhost:3025 --max-impact moderate
TRIPWISE_URL=http://127.0.0.1:3025 python scripts/agent_ux_guardrail.py
python scripts/e2e_two_users.py
python scripts/load_sanity.py
```

## Working rules

1. **Read before editing.** Check `README.md`, `CONTRIBUTING.md`, `GOVERNANCE.md` and `SECURITY.md`; the Agent code lives in `services/agent/`, `routers/agent.py` and `static/js/agent_panel.js`.
2. **Static assets are cache-busted by `scripts/bump_assets.py`.** It updates `static/index.html`, `static/sw.js` and asset-contract tests. Never hand-edit `?v=` versions; run the script after static edits.
3. **No build step.** Edit vanilla JS/CSS directly. Keep mobile 390px flows without horizontal overflow.
4. **Tests for behavior changes.** Add or update pytest tests. For UI/Assistant changes, update and run `scripts/agent_ux_guardrail.py` and `scripts/a11y_audit.py`.
5. **i18n.** UI strings live in `static/js/i18n.js` (EN inline fallback + RU/HE/ZH dictionaries). Add keys to all three translated dictionaries when adding user-facing text.
6. **Approval UI.** Assistant proposals are rendered in the chat thread; Quick checks fill the composer instead of sending directly; Checks are reusable watches and History is the audit log. One-off chat edits use `POST /api/trips/{id}/agent/chat` and must not create missions.
7. **Global Assistant preferences** live in `GET/PUT/DELETE /api/agent/preferences` and Settings → Plan → Assistant preferences; they apply across trips.
8. **Docs.** Update `README.md`, `CHANGELOG.md` and relevant docs (`docs/AAIF-THESIS.md`, `THIRD_PARTY_NOTICES.md`) when behavior or dependencies change.
9. **Commit sign-off.** Use `git commit -s` (Developer Certificate of Origin).
10. **Security reports** must not be filed as public issues; see `SECURITY.md`.
