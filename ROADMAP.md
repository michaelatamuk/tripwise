# TripWise Roadmap

This roadmap is public and living; it describes priorities rather than guaranteed delivery dates. It is updated through public issues and pull requests (see `GOVERNANCE.md`).

## Status (December 2026)

- TripWise 1.0.0 is the first tagged open-source release: a personal trip planner with memory, a safe approval-only agent layer, and local-first / self-hostable deployment.
- The project is **early-stage and solo-maintained**. It is preparing an application to the Agentic AI Foundation (AAIF) **Sandbox** stage. Sandbox status is not an endorsement.
- No external production adoption is claimed yet; growing a contributor base and documenting real-world use are explicit near-term goals.

## Near-term priorities (next 3–6 months)

### 1. Release and delivery discipline
- Keep the `Quality gate` CI green (tests, evaluation baselines, accessibility, agent UX guardrail, end-to-end and load checks).
- Ship regular Semantic Versioning releases with a changelog and GitHub Releases; publish Docker images to GHCR for tags.
- Keep the project website / documentation portal (`https://michaelatamuk.github.io/tripwise/`) current.

### 2. Community and maintainership
- Attract and mentor additional contributors; nominate committers under `GOVERNANCE.md`.
- Create at least one additional maintainer/committer for an area such as planner providers, localization, accessibility, or security reviews.
- Enable public GitHub Discussions (or another listed channel) for usage questions and design conversations.
- Collect and publish honest adoption stories from external users/pilots (with permission).

### 3. Security and quality posture
- Complete an OpenSSF Best Practices / Scorecard self-assessment and publish the badge once criteria are met.
- Add dependency/license scanning and secret scanning to CI; keep `THIRD_PARTY_NOTICES.md` current.
- Continue threat-model review of access modes, capability links, agent approval boundaries and offline data.
- Expand automated tests and accessibility checks for all four UI languages (EN/RU/HE/ZH) and 390px mobile flows.

### 4. Product and agentic capabilities
- Strengthen the reusable agent safety layer: typed proposals, verification/evidence records, scheduler/shadow-watch controls, audit events and offline queue.
- Improve free-text assistant coverage beyond the four deterministic example commands while preserving approval-only/no-auto-apply guarantees.
- Optional, explicitly documented provider adapters for prices, flight status and routing when operator keys are configured; keep estimates clearly labelled when absent.
- Continue migrations: single-file Offline Pack, calendar sync, booking inbox, trip room collaboration and travel memory.

## Path to AAIF Growth (target criteria)

TripWise intends to apply for Growth only after meeting the AAIF criteria, which include:

- documented production use by at least two unaffiliated organizations;
- commits from at least two organizations over the prior six months, named committers and a documented committer-acceptance process;
- a written growth plan accepted by a TC sponsor, including the project's own definition of Impact graduation;
- an ongoing flow of merged contributions and active technical/community participation.

## Non-goals

TripWise is not an autonomous booking or payment agent. It will not add auto-apply, auto-booking, or automatic spending. It will not claim live prices, adoption, or security certifications it does not have.

## How to influence the roadmap

Open a GitHub issue using the feature request or Spec / RFC form. Roadmap changes follow the public decision process in `GOVERNANCE.md`.
