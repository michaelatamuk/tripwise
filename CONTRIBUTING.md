# Contributing to TripWise

Thanks for helping improve TripWise. The project is local-first, has no frontend build step, and values small, tested changes that keep the user in control.

By participating you agree to follow `CODE_OF_CONDUCT.md`. Security issues must follow `SECURITY.md` and must not be filed as public issues.

## Quick start (development)

Requirements: Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/michaelatamuk/tripwise.git
cd tripwise
cp .env.example .env
uv sync
uv run main.py
# open http://localhost:3025
```

The sample preview works without an AI key. To enable Quick Planning, add a model key to `.env` or configure it in Settings.

## Tests and checks

Run before opening a pull request:

```bash
uv run pytest -q
uv run python scripts/eval_benchmark.py --baseline docs/EVAL-BASELINE.json
uv run python scripts/eval_agent.py --baseline docs/AGENT-EVAL-BASELINE.json
```

With the local server running on `:3025` and Playwright Chromium installed:

```bash
python scripts/a11y_audit.py --url http://localhost:3025 --max-impact moderate
TRIPWISE_URL=http://127.0.0.1:3025 python scripts/agent_ux_guardrail.py
python scripts/e2e_two_users.py
python scripts/load_sanity.py
```

**Static assets:** after editing any file under `static/`, run:

```bash
python scripts/bump_assets.py
```

This keeps cache-busting query strings in `static/index.html`, `static/sw.js` and the asset-contract tests in sync. Do not hand-edit generated version numbers.

## Issues and specs

- Use the GitHub issue forms for bug reports and feature ideas.
- For **significant changes** — public API/data-contract changes, agent safety/approval behavior, access-control changes, roadmap or governance changes — open a **Spec / RFC proposal** issue first. Include problem, proposed behavior, alternatives, compatibility/security impact and test plan.
- Specs remain open for community comment for at least 7 calendar days before a maintainer decides (see `GOVERNANCE.md`). Small fixes and documentation clarity edits do not need a spec.

## Pull requests

1. Fork the repo and create a focused branch.
2. Keep each pull request scoped to one problem and include tests where behavior changes.
3. Sign off your commits (Developer Certificate of Origin):
   ```bash
   git commit -s -m "Your message"
   ```
4. Describe what changed, how it was tested, and any user-visible or security impact.
5. Make sure CI (`Quality gate`) passes.
6. Be ready to update docs (`README.md`, `README-RU.md`, `README-HE.md`, `README-ZH.md`, `CHANGELOG.md`) and localized strings (English, Russian, Hebrew, Chinese).

### Safety invariants to preserve

- Trip changes are previewed as **proposals**; nothing is applied automatically. Approval must be an explicit user action with `previewHash` + `baseRevisionSeq` checks and undo support.
- Nothing books, pays, or spends automatically.
- Estimates are labelled as estimates; do not invent live data or adoption claims.
- Do not commit secrets, API keys, `.env`, user data under `data/`, or generated logs/reports.
- Keep user-facing copy plain and clear across all four UI languages.

## Release process

Releases follow Semantic Versioning. Maintainers update `CHANGELOG.md`, bump the version in `pyproject.toml`, tag the release (`vX.Y.Z`), push the tag, and publish a GitHub Release. The `docker-publish.yml` workflow builds and publishes the image to GHCR for `main` and `v*` tags. Details and current cadence are in `ROADMAP.md`.

## Documentation

- Project overview and user guide: `README.md` (`README-RU.md`, `README-HE.md`, `README-ZH.md`)
- Threat model: `docs/TW-4.0-SECURITY.md`
- Testing and evaluation: `docs/TESTING.md`, `docs/EVALS.md`
- Governance: `GOVERNANCE.md`, `MAINTAINERS.md`

## Need help?

Open a GitHub issue or discussion. There is no paid support or SLA; this is a volunteer open-source project.
