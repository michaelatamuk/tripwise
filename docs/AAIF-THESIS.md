# TripWise — AAIF Sandbox Thesis

**Project:** TripWise — a personal trip planner with memory and a safety-first agentic core
**Repository:** https://github.com/michaelatamuk/tripwise
**License:** MIT
**Preferred initial stage:** Sandbox
**Maintainer:** Michael [@michaelatamuk](https://github.com/michaelatamuk) (independent, solo maintainer at submission)

> Status note: this document is a submission thesis, not a claim of admission. If TripWise is admitted to AAIF Sandbox, the project README will state explicitly that Sandbox status is not an endorsement. No donation or acceptance will be announced before the AAIF approval gate is met.

## What TripWise is

TripWise is an open-source, local-first personal trip planner. A user describes a trip in plain language (or walks through a guided wizard) and receives a complete plan: destinations, flights, stays, a car, attractions and a day-by-day map with budget, bookings, checks and travel-memory preferences. A built-in Assistant lets the user ask questions and run quick checks such as weather, day briefing, booking or calendar reviews.

The project matters to AAIF less as a consumer travel UI and more as a **working reference implementation of safe, approval-only agent behaviour in a real multi-step workflow**:

- **Approval-only change engine:** every agent edit becomes a proposal bound to a patch preview (`previewHash` + `baseRevisionSeq`), requires explicit user approval, supports undo, and rejects stale/no-op/locked changes.
- **Verification and evidence:** deterministic checks, server-minted evidence, honest estimates and labelled uncertainty sit between model output and any user decision; model text never applies changes.
- **Observability and audit:** Append-only assistant events, an Activity/History timeline, run traces, tool-call records and proposal lifecycle states give users (and developers) a readable record of what the agent did.
- **Proactive watches with guardrails:** reusable Checks (weather, day briefing, booking mismatch, calendar) run on demand or while the app is open, with cooldowns, daily run quotas, scheduler leases, shadow would-notify mode and quiet hours.
- **Safety boundaries:** no automatic booking, spending or applying; optional account/membership access controls, CSRF protection, capability tokens, offline capture queue and a documented threat model (`docs/TW-4.0-SECURITY.md`).
- **Local-first and self-hostable:** trips live in SQLite plus a browser copy; users can run locally, self-host, or use shared-password/account deployments without a mandatory proprietary cloud.

## Intended users

1. **Individual travellers** who want a full plan they can read, edit and trust, with clear approval over every change and no surprise bookings or charges.
2. **Agent developers and researchers** who need a compact, inspectable reference for approval-only tool use, deterministic verification, auditability and safe scheduling in an end-to-end application.
3. **Self-hosters and small teams** evaluating local-first agent applications with opt-in collaboration, calendar sync, booking-inbox parsing and offline packs.

## Why it matters before adoption

Most agent demos optimise for autonomy; TripWise explores the complementary question: **how do you ship an agent that is useful in a multi-step, real-world workflow without giving it unilateral control over changes, money or bookings?** Its patterns — revision-bound proposals, user approval gates, deterministic fallbacks, labelled estimates, shadow-mode watchers, quiet hours, audit trails and an explicit threat model — are reusable across travel and other agentic domains and directly inform AAIF's Accuracy & Reliability, Observability & Traceability, Security & Privacy, Agentic Commerce and Workflows & Process Integration working groups.

The project is early and honest about that: it was open-sourced in December 2026, has a working implementation, an automated test/evaluation/accessibility/UX guardrail pipeline, and no external production adoption yet. A small, working sandbox with clear safety invariants is a credible candidate for neutral governance now so that contributor and governance practices grow with adoption rather than after it.

## Early interest and evidence

- Working implementation with extensive automated tests, deterministic evaluation baselines, accessibility auditing, an agent UX guardrail, end-to-end flows and load sanity checks (see `.github/workflows/quality-gate.yml`).
- Public documentation in English, Russian, Hebrew and Simplified Chinese, a detailed threat model, deployment guides and a working sample trip available without an API key.
- Public repository with issue tracker and open contribution/governance documents.
- External adoption at submission: **none documented yet** (0 stars/forks, single contributor as of December 2026). We do not claim early production users; the Sandbox case rests on the working implementation, concrete reusable safety mechanisms, and the plan below to validate external interest.

## What would justify Growth graduation

TripWise intends to apply for Growth after meeting AAIF's Growth criteria:

1. **Adoption:** documented production use by at least two unaffiliated organizations (for example, as a personal trip-planning deployment and/or as a reference/evaluation harness for approval-only agent workflows), with permission to publish case notes.
2. **Community:** commits from at least two organizations over the prior six months; named committers; a documented committer-acceptance process (already defined in `GOVERNANCE.md`).
3. **Maintainership:** at least one additional active maintainer/committer responsible for a defined area (e.g., planner providers, security reviews, i18n/accessibility, evaluation).
4. **Plan:** a written growth plan accepted by a TC sponsor, including TripWise's own definition of Impact graduation (e.g., reusable adoption of its approval/verification patterns beyond the travel app, broad production deployment, and a self-sustaining multi-organization maintainer group).
5. **Delivery discipline:** sustained releases with green CI, security/license scanning, and an OpenSSF best-practices self-assessment.
6. **Impact definition (proposed):** TripWise's safety mechanisms are adopted by multiple independent agentic applications or referenced in AAIF working-group outputs, with active multi-organization maintenance.

## Growth plan outline (Sandbox → Growth)

- **Months 0–3:** ship regular 1.x releases; complete governance/community files and website; enable discussions; submit OpenSSF Best Practices self-assessment; publish dependency/license notices.
- **Months 3–6:** recruit 2–3 external contributors; nominate first committer(s); run pilot deployments with at least two unaffiliated users/organizations and document them; refine assistant free-text scope while preserving approval-only guarantees.
- **Months 6–12:** grow to two organizations contributing over the prior six months; formalize the growth plan with the TC sponsor; report progress quarterly and apply for Growth when criteria are met.

## Relationship to AAIF mission and existing projects

- **Mission alignment:** TripWise advances open, transparent, secure and reliable agentic AI by providing inspectable code and operational patterns for approval gates, verification, observability and privacy-respecting deployment.
- **Relation to existing AAIF projects:** TripWise is complementary to AAIF's founding projects. It follows the **AGENTS.md** convention for repository-level agent guidance (see `AGENTS.md`), and shares **goose**'s goal of practical, user-controlled agent workflows from an application/reference-implementation angle. It does **not** currently integrate Model Context Protocol (MCP) or goose at code level and makes no compatibility claim beyond the AGENTS.md convention; MCP-compatible tool adapters or shared evaluation schemas are possible future work and would be proposed publicly under `GOVERNANCE.md`. TripWise uses openJiuwen/JiuwenSwarm as an external planner dependency and is complementary to AAIF working groups on accuracy/reliability, observability, security/privacy, agentic commerce and workflow integration.

## Licensing, assets and governance commitments

- Code and project docs are released under MIT. Third-party dependencies and browser libraries are inventoried in `THIRD_PARTY_NOTICES.md`.
- If admitted, the maintainer agrees to adopt the Linux Foundation technical charter and transfer the project's name, trademarks, domains and accounts (where applicable) under the contribution agreement. No registered trademarks or domains are currently claimed by the project.
- The project commits to AAIF's approval gate: it will not represent itself as admitted, donated or contributed before all approval and onboarding conditions are met.
- Sandbox status is not an endorsement; once admitted, the project will state that explicitly in its README.

## Requested stage and support

We request **Sandbox** admission and standard foundation infrastructure support. We do not request funding, marketing or dedicated mentorship at Sandbox; the most useful early support is neutral governance, CI/security infrastructure access, and visibility within relevant AAIF working groups. We are open to a TC sponsor or on-demand supporter as the process provides.
