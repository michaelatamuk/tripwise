# AAIF Project Proposal — Issue Draft

> **Do not submit until the two placeholders below are resolved and CI is green.**
> This text follows the AAIF `project-proposal.yml` issue form for `aaif/project-proposals`.
> Issue title: `[Project Proposal] TripWise`

## Before submitting — placeholders to fill

- **Country (contact):** `[COUNTRY]` for Michael — public in the issue.
- **Contributing/sponsoring entity signatory:** still to decide (individual vs organization). Use the matching table from the template at the bottom of this draft.

---

## Project Name

TripWise

## Project Description

TripWise is an open-source, personal trip planner with memory and a safety-first agentic core. A user describes a trip in plain language (or uses a guided 9-step wizard) and receives a complete plan: destinations, flights, stays, a car, attractions, and a day-by-day map with budget, bookings, checks and travel-memory preferences. A built-in Assistant provides a persistent chat thread, quick checks (weather, day briefing, booking/calendar checks), and approval-only proposals for changing the trip.

TripWise is valuable to the agentic ecosystem as a working reference implementation of safe, approval-only agent behaviour in a real multi-step workflow: every agent edit is a revision-bound proposal (`previewHash` + `baseRevisionSeq`) requiring explicit user approval and supporting undo; deterministic verification, server-minted evidence and honest estimate labels sit between model output and user decisions; append-only events and an activity history provide auditability; reusable checks have cooldowns, quotas, shadow would-notify mode and quiet hours; and nothing is booked, spent or applied automatically.

**Origin and history:** TripWise is a personal project created by Michael ([@michaelatamuk](https://github.com/michaelatamuk)) and first open-sourced in December 2026 under the MIT License. It has evolved from a FastAPI + vanilla-JS trip planner into a 1.0.0 release with a tested agent-safety layer, multi-language UI (English, Russian, Hebrew, Chinese), accessibility audits, evaluation baselines and deployment guides. It is currently solo-maintained and applies for Sandbox to establish neutral governance early.

## Preferred Lifecycle Stage

Sandbox

## Alignment with AAIF Mission

AAIF advances neutral, open, transparent, secure and reliable agentic AI. TripWise contributes concrete, inspectable patterns for that mission rather than another autonomous-agent demo:

- **Accuracy & Reliability:** deterministic verification and evidence, no-op/locked-patch rejection, labelled estimates, model text never directly applied.
- **Observability & Traceability:** append-only agent events, History feed, run/tool traces, proposal lifecycle states.
- **Security & Privacy:** approval-only mutation gates, access modes and membership roles, CSRF protection, capability tokens, local-first data, documented threat model (`docs/TW-4.0-SECURITY.md`).
- **Agentic Commerce:** explicit user approval before any change; no auto-booking, payment or spending; clear boundaries between planning advice and commercial actions.
- **Workflows & Process Integration:** a complete multi-step workflow (plan → review → approve/undo → monitor) with reusable checks and an offline capture queue.

See `docs/AAIF-THESIS.md` for the full 1–2 page Sandbox thesis.

## Relation to Existing AAIF Projects

TripWise is complementary to AAIF's founding projects. It follows the **AGENTS.md** convention for repository-level agent guidance (`AGENTS.md`) and shares **goose**'s focus on practical, user-controlled agent workflows from an application/reference-implementation angle. It does **not** currently integrate Model Context Protocol (MCP) or goose at code level and makes no code-level integration claim. It uses openJiuwen/JiuwenSwarm as an external planner dependency and is complementary to AAIF working groups on Accuracy & Reliability, Observability & Traceability, Security & Privacy, Agentic Commerce, and Workflows & Process Integration as a reference application demonstrating approval-only agent workflows. Future interoperability work (for example, MCP-compatible tool adapters or shared evaluation schemas) would be proposed publicly through the project's governance process.

## Example Use Cases and Evidence of Adoption

**Intended users:** individual travellers who want a full plan with explicit approval over changes; agent developers/researchers needing a compact reference for approval-only tool use, deterministic verification, auditability and safe scheduling; self-hosters/small teams evaluating local-first agent applications.

**Current adoption evidence (honest):** TripWise was open-sourced in December 2026 and is early-stage. There is **no documented external production adoption yet** (public repository has a single contributor and no external users/stars/forks at submission). Evidence at this stage is the working implementation, extensive automated tests, deterministic evaluation baselines, accessibility and UX guardrails, end-to-end and load checks in public CI, and a ready-to-try sample trip requiring no API key. The Sandbox case is a credible pre-adoption argument based on reusable safety mechanisms and a concrete plan to grow users and contributors (`docs/AAIF-THESIS.md`, `ROADMAP.md`).

## Technical Committee Sponsor (if identified)

Not identified at submission (optional; no sponsor named).

## GitHub Repository URL

https://github.com/michaelatamuk/tripwise

## License

MIT (OSI-approved permissive). See `LICENSE`; third-party dependency and asset notices are in `THIRD_PARTY_NOTICES.md`.

## Governance Model

Public governance is documented in `GOVERNANCE.md` and `MAINTAINERS.md`. Current model: Michael ([@michaelatamuk](https://github.com/michaelatamuk)) is lead maintainer and interim decision-maker while solo-maintained. Normal changes use lazy consensus with maintainer approval; larger changes (public API/data schema, agent safety/approval model, access control, licensing, governance, roadmap) require a public Spec/RFC issue with at least 7 days for comment. Committers and maintainers are added through public nomination and comment; inactive members move to Emeritus after 12 months. If admitted to AAIF, the project will adopt the Linux Foundation technical charter and transition to AAIF technical governance.

## CI/CD & Release Workflow

- **CI:** `.github/workflows/quality-gate.yml` runs on pushes and PRs to `main`: `uv sync --frozen`, full `pytest` suite, offline evaluation benchmark and agent evaluation baselines, Playwright accessibility audit (axe-core), agent UX guardrail, two-user end-to-end flow and load sanity check.
- **Container delivery:** `.github/workflows/docker-publish.yml` builds and publishes `ghcr.io/michaelatamuk/tripwise` for `main` and `v*` tags.
- **Releases:** Semantic Versioning; maintainers update `CHANGELOG.md`, bump `pyproject.toml`, create a `vX.Y.Z` tag and GitHub Release. Release `v1.0.0` is the first tagged release. Roadmap targets regular 1.x releases (`ROADMAP.md`).

## Public-Facing Contribution Process for Specifications

Contribution workflow is public in `CONTRIBUTING.md`; issue forms include a Spec / RFC template (`.github/ISSUE_TEMPLATE/spec_proposal.yml`). Significant API/data-contract, agent-safety, access-control, governance or roadmap proposals are opened as public `[Spec]` issues with problem, design, safety/security/privacy impact, compatibility and test plan, and remain open for comment for at least 7 calendar days before a maintainer decision. This is the project's public-facing specification contribution process.

## Publicly Accessible Issue Tracker

https://github.com/michaelatamuk/tripwise/issues

## External Project Dependencies

Full inventory with licenses: `THIRD_PARTY_NOTICES.md`; resolved transitive versions in `uv.lock`. Direct dependencies include:

- **Runtime (Python):** FastAPI (MIT), Uvicorn (BSD-3-Clause), Anthropic Python SDK (Apache-2.0), websockets (BSD-3-Clause), httpx (BSD-3-Clause), sse-starlette (BSD-3-Clause), pydantic / pydantic-settings (MIT), python-dotenv (BSD-3-Clause), openjiuwen (Apache-2.0), OpenTelemetry OTLP exporters (Apache-2.0), rapidocr-onnxruntime (Apache-2.0), pypdfium2/PDFium (BSD-3-Clause / Apache-2.0).
- **Dev/test:** pytest (MIT), pytest-asyncio (Apache-2.0), ruff (MIT), uv (Apache-2.0/MIT), Playwright (Apache-2.0), axe-core (MPL-2.0, audit tooling).
- **Browser-side:** Leaflet 1.9.4 (BSD-2-Clause), canvas-confetti 1.9.3 (MIT), Google Fonts Playfair Display & DM Sans (OFL-1.1), OpenStreetMap tiles/data (ODbL 1.0 attribution), optional runtime photos from Wikimedia/Openverse under per-file licenses, optional weather/exchange/geocoding services.
- **Optional external services:** self-hosted JiuwenSwarm gateway; operator-configured model API providers; SMTP/webhook/Web Push.

## Maintainers & Contributors

- **Michael** — GitHub: [@michaelatamuk](https://github.com/michaelatamuk); email: mishat@gmail.com; affiliation: independent; role: lead maintainer and sole active contributor at submission.
- Contribution activity: [commit history](https://github.com/michaelatamuk/tripwise/commits/main).
- No other committers or maintainers yet. The project documents its intent to grow the contributor base in `GOVERNANCE.md`, `MAINTAINERS.md` and `ROADMAP.md`.

## Leadership Team & Decision Process

Current leadership is the lead maintainer (Michael, independent) acting as interim decision-maker, supported by the public rules in `GOVERNANCE.md`: lazy consensus for normal changes, public 7-day comment for significant/spec changes, documented rationale for decisions, public committer/maintainer nomination, and emergency private handling for security fixes. While there is one maintainer, that maintainer makes the final call and records it publicly; with multiple maintainers, rough consensus is preferred and a simple majority decides if consensus fails. After AAIF admission, the Linux Foundation technical charter governs.

## Lifecycle Stage Evidence

- **Sandbox thesis (1–2 pages):** https://github.com/michaelatamuk/tripwise/blob/main/docs/AAIF-THESIS.md — covers intended users, pre-adoption rationale, early interest (honest: no external adoption yet), what would justify Growth graduation, and the project's proposed Impact definition.
- **Public roadmap:** https://github.com/michaelatamuk/tripwise/blob/main/ROADMAP.md
- **Growth criteria mapping:** documented production use by at least two unaffiliated organizations, commits from two organizations over the prior six months, named committers + committer-acceptance process, growth plan accepted by a TC sponsor, and released delivery/security discipline.

## Security

- Root security policy: `SECURITY.md` — private reporting via GitHub Security Advisories, scope, best-effort timelines and safe harbour.
- Threat model and implemented controls: `docs/TW-4.0-SECURITY.md` — approval-only mutation safety, previewHash/baseRevisionSeq, access modes and membership roles, CSRF double-submit protection, capability tokens, redaction, quotas/cooldowns, quiet hours, residual risks.
- **OpenSSF Best Practices badge:** not yet obtained; an OpenSSF Best Practices/Scorecard self-assessment is a near-term roadmap item. CI runs tests, evaluation baselines, accessibility audit, agent UX guardrail, end-to-end and load checks.

## Website URL

https://michaelatamuk.github.io/tripwise/

## Documented Governance Practices (if any)

- https://github.com/michaelatamuk/tripwise/blob/main/GOVERNANCE.md
- https://github.com/michaelatamuk/tripwise/blob/main/MAINTAINERS.md
- https://github.com/michaelatamuk/tripwise/blob/main/CONTRIBUTING.md
- https://github.com/michaelatamuk/tripwise/blob/main/CODE_OF_CONDUCT.md

## Links to Social Media Accounts

None. Official public channels: GitHub Issues (https://github.com/michaelatamuk/tripwise/issues) and GitHub Discussions (https://github.com/michaelatamuk/tripwise/discussions). No Discord/Slack/mailing list is operated at this time.

## Trademark and accounts

- [x] If the project is accepted, I agree to transfer all project trademarks and accounts to the Linux Foundation under the contribution agreement.

No registered trademarks, domains or social media accounts are currently claimed by the project; any project name/assets/accounts will be transferred as required.

## Details of Existing Financial Sponsorship

None.

## Infrastructure Needs or Requests

No funding, marketing or dedicated mentorship requested at Sandbox. Standard foundation infrastructure (CI/security infrastructure access) and neutral governance are welcome. A stable documentation/demo website is maintained via GitHub Pages. Future optional needs may include dependency/security scanning and hosted docs/demo support.

## Additional Information

TripWise is applying for Sandbox to establish neutral governance early. It commits not to represent itself as admitted/donated/contributed before all approval-gate conditions are met, and to state explicitly in its README after admission that Sandbox status is not an endorsement. The maintainer is still deciding whether the contribution agreement signatory will be an individual or an organization; contact details are provided below and the final signatory table will be completed before submission.

## Application contact name(s) and email(s)

Michael — mishat@gmail.com — `[COUNTRY: to confirm]`

## Contributing or sponsoring entity signatory information

**Option A — individual (if selected):**

| Name | Country | Email address |
|---|---|---|
| Michael | `[COUNTRY: to confirm]` | mishat@gmail.com |

**Option B — organization (if selected; fill before submission):**

| Name | Address | Type (e.g., Delaware corporation) | Signatory name and title | Email address |
|---|---|---|---|---|
| `[LEGAL NAME]` | `[ADDRESS]` | `[TYPE]` | `[NAME, TITLE]` | `[EMAIL]` |
