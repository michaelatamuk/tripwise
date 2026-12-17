# Security Policy

TripWise handles trip plans, booking confirmations, travel memory, and optional model API keys. We take security and honest risk disclosure seriously.

## Supported versions

| Version | Supported |
|---|---|
| `1.0.x` (current release line) | Yes |
| Older or unreleased snapshots | Best effort only |

## Reporting a vulnerability

**Please do not open public GitHub issues for security problems.**

1. Use GitHub's **private vulnerability reporting / Security Advisories** for this repository: go to the **Security** tab → **Report a vulnerability**.
2. If private reporting is unavailable to you, email the maintainer at **mishat@gmail.com** with a short description and reproduction steps. Do not include real API keys, personal travel documents or other sensitive data.

Please include, if possible:

- affected version/commit and deployment mode (local, shared password, account mode, hosted);
- steps to reproduce or a proof of concept;
- impact and any suspected affected endpoints/features;
- whether the issue is already public.

We aim to acknowledge reports within **3 business days** and provide an initial assessment within **10 business days**. This is a volunteer project with no bug bounty program; timelines are best-effort. Please allow a reasonable disclosure window (normally 90 days or until a fix is released) before publishing details.

## Scope

In scope:

- Authentication/authorization and account-mode access controls
- CSRF/session handling and capability links (`/s/{token}`, calendar/inbound tokens)
- Agent approval bypasses (applying a patch, booking/spending, or changing trip state without explicit approval)
- Server-side request forgery, unsafe file handling/upload parsing, path traversal
- Secret leakage (API keys, SMTP/webhook credentials, session tokens) into logs, exports or sharing
- XSS/HTML injection in trip content, booking imports, chat replies, or localized UI
- Dependency or CI issues with a realistic exploit path

Out of scope:

- Vulnerabilities requiring a compromised local device or an attacker with direct access to the SQLite database file
- Social engineering, physical access, or denial-of-service against a demo deployment with trivial resource exhaustion
- Issues in third-party model providers, booking providers, map tiles, or other external services
- Missing hardening headers with no demonstrated exploit path (still welcome as a low-severity report)

## Security model and documentation

- Detailed threat model, implemented controls and residual risks: `docs/TW-4.0-SECURITY.md`.
- Access modes: local loopback anonymous, shared-password HTTP Basic, and optional account/trip-membership mode.
- Agent safety: proposals are approval-only; approval requires verified `previewHash` + `baseRevisionSeq`; no automatic booking, spending or model-initiated apply.
- Deployment guidance, including why the free Render demo is not for real personal documents: `docs/RENDER-FREE.md` and `docs/DEPLOYMENT.md`.

## Safe harbour

We support good-faith security research that follows this policy, avoids privacy violations and service disruption, and gives us a reasonable chance to fix the issue before public disclosure. We will not pursue legal action for such research.
