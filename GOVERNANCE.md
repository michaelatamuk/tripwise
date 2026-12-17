# TripWise Governance

TripWise is an open-source, personal trip planner with memory and a safety-first agentic core. This document describes how the project is governed today and how that governance is expected to evolve as the contributor base grows.

## Current status

- **Project stage:** early-stage open-source project; applying for the Agentic AI Foundation (AAIF) **Sandbox** stage.
- **Interim lead:** Michael ([@michaelatamuk](https://github.com/michaelatamuk)) is the current maintainer and interim decision-maker while the project is a solo-maintained effort.
- **Foundation alignment:** if admitted to AAIF, the project will adopt the Linux Foundation technical charter and operate under AAIF Technical Committee oversight. The project is prepared to transfer its name, trademarks, domains and project accounts to the Linux Foundation under the contribution agreement. No public claim of admission or donation is made before the AAIF approval gate is complete.

## Principles

1. **User control first.** TripWise may propose changes, but it does not apply trip changes, book, or spend without explicit user approval.
2. **Honest data.** Estimates, previews, and uncertainty are labelled clearly; the project does not claim live data or adoption it does not have.
3. **Open collaboration.** Decisions, roadmap and design discussions happen in public GitHub issues and pull requests unless they involve security or personal data.
4. **Local-first and self-hostable.** The project should remain usable without a mandatory account or proprietary cloud service.
5. **Small, reviewable changes.** Safety-critical code (proposals, approvals, access control, CSRF, billing/spend boundaries) requires tests and maintainer review.

## Roles

| Role | Responsibilities |
|---|---|
| **User** | Uses TripWise and reports bugs, ideas or security issues. |
| **Contributor** | Opens issues, proposes specs, submits pull requests and reviews. Anyone who contributes under the Code of Conduct is a contributor. |
| **Committer** | A contributor with a sustained record of quality contributions who may be invited to help review or merge changes. Committers are listed in `MAINTAINERS.md`. |
| **Maintainer** | Stewards roadmap, releases, security response, governance and final review of changes. Listed in `MAINTAINERS.md` and `CODEOWNERS`. |
| **Emeritus** | A former committer or maintainer who has stepped away; listed in `MAINTAINERS.md` without active duties. |

## Decision-making

- **Normal changes:** lazy consensus. A pull request with passing CI and maintainer approval is merged; minor documentation fixes may be merged by a committer without a separate issue.
- **Larger changes** (public API or data-schema changes, agent safety model, approval flow, access/authentication model, licensing, governance, roadmap commitments): a public issue or `spec` issue is opened for comment. The maintainer allows at least **7 calendar days** for community input before deciding, then records the rationale in the issue/PR.
- **Urgent security fixes:** may be prepared privately and merged by the maintainer before public disclosure, following `SECURITY.md`.
- **Roadmap and release decisions:** made in public issues using the same consensus model; once AAIF admits the project, changes to governance, committer acceptance, and maintainer appointments follow the adopted technical charter and AAIF processes.
- **Deadlocks:** while there is one maintainer, that maintainer makes the final call and documents the reasoning. When there are multiple maintainers, decisions prefer rough consensus; if consensus fails, a simple majority of active maintainers decides, with the technical charter taking precedence once adopted.

## Becoming a committer or maintainer

1. Contribute consistently over time: bug fixes, tests, reviews, documentation or community support.
2. Demonstrate good judgement on safety and user-control invariants.
3. A maintainer nominates the contributor in a public issue. After a 7-day comment period with no sustained objection, the contributor is added to `MAINTAINERS.md` as a committer.
4. Maintainer status follows the same nomination process and requires agreement from the existing maintainers. The nominee must be able to review safety-critical areas and act in the project's best interest.
5. Inactive committers/maintainers may be moved to Emeritus after 12 months without activity, or at their request.

**Growing the contributor base** is an explicit Sandbox goal. The project tracks this in `ROADMAP.md` and welcomes co-maintainers for areas such as planner providers, i18n, accessibility, security reviews and documentation.

## Communication channels

- **Issues and pull requests:** [github.com/michaelatamuk/tripwise/issues](https://github.com/michaelatamuk/tripwise/issues) — the official public project record.
- **Questions and open-ended design conversations:** [GitHub Discussions](https://github.com/michaelatamuk/tripwise/discussions).
- **Security reports:** private GitHub Security Advisories (see `SECURITY.md`).
- **Code of Conduct reports:** contact the maintainer as described in `CODE_OF_CONDUCT.md`.
- No official Discord/Slack/mailing list is operated at this time; if one is created it will be listed in `README.md` and `MAINTAINERS.md`.

## Changing this document

Changes to `GOVERNANCE.md` are proposed via pull request or public issue and remain open for comment for at least 14 days before merge while the project is solo-maintained. After AAIF admission, governance changes follow the Linux Foundation technical charter and AAIF procedures.

## Related documents

- `CONTRIBUTING.md` — contribution workflow, tests and spec process
- `MAINTAINERS.md` — current and emeritus maintainers/committers
- `CODE_OF_CONDUCT.md` — community standards and reporting
- `SECURITY.md` — vulnerability reporting and security model
- `docs/TW-4.0-SECURITY.md` — detailed threat model and implemented controls
- `docs/AAIF-THESIS.md` — Sandbox thesis and growth criteria
