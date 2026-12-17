# Changelog

All notable changes to TripWise are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Project governance, contribution, security, roadmap, maintainer, changelog and third-party notice documents.
- GitHub issue forms, pull request template and code owners.

### Changed
- Documentation aligned with the Assistant chat model, global Assistant preferences in Settings, clean default sample, current Work on trip hub and mobile flows.

## [1.0.0] - 2026-12-17

First tagged open-source release of TripWise.

### Added
- **Personal trip planner with memory:** one-line entry (`Where to next?`), guided 9-step wizard and clean ready-made sample trip.
- **Three planning modes:** Deep Planning (JiuwenSwarm), Quick Planning (openJiuwen Native with a model key) and Instant Preview (no key).
- **Trip workspace:** View trip reading screen and Work on trip hub (**Plan:** Make changes, Trip check, Trip style, Compare planners, Multi-city; **Manage trip:** Bookings & prices, Today & alerts, Spending, Calendar sync), with focused mobile tool screens.
- **Safe agentic companion (TW 4.0):** Assistant chat with persistent per-trip history; Quick checks fill the composer before sending; approval-only proposals with Apply / Dismiss / Undo backed by `previewHash` + `baseRevisionSeq`; deterministic fallback commands with honest suggestions; Checks (reusable weather/briefing/booking/calendar watches) separate from History (audit feed); no automatic booking or spending.
- **Global Assistant preferences:** goal, pace, walking limit and quiet hours stored app-wide in Settings → Plan → Assistant preferences, auto-saved and applied across trips; theme/language/units settings.
- **Mobile UX:** 390px single-column wizard with progress strip and floating Back/Next dock; Trip draft bottom sheet mirroring desktop; collapsible itinerary days, clustered dark map, bottom-sheet Assistant.
- **Data and collaboration:** local SQLite + browser copy, optional accounts and Trip Room collaboration, sharing, offline HTML pack, calendar `.ics` sync, Booking Inbox document parsing, spending tracker, packing list, read aloud and print/PDF.
- **Quality and security:** CSRF/access-control hardening with account-membership roles; deterministic evaluation baselines; pytest suite; accessibility audit; agent UX guardrail; Docker publishing workflow.
- **Localization:** English, Russian, Hebrew (RTL) and Simplified Chinese.

### Changed
- User-facing sample is clean by default (Barcelona, Casa Fuster Hotel, $3,260 estimated of $3,400, 0 blockers/warnings); seeded fixture remains available only for tests via `?clean=0`.

[Unreleased]: https://github.com/michaelatamuk/tripwise/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/michaelatamuk/tripwise/releases/tag/v1.0.0
