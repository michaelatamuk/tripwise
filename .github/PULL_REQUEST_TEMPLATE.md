## Summary

<!-- What does this PR change and why? Link related issues/specs. -->

## How was it tested?

- [ ] `uv run pytest -q`
- [ ] Relevant scripts (e.g., `agent_ux_guardrail.py`, `a11y_audit.py`, evaluation baselines) if UI/agent behavior changed
- [ ] Manual check on desktop and 390px mobile where applicable

## Checklist

- [ ] Commits are signed off (`git commit -s`, Developer Certificate of Origin)
- [ ] I followed `CODE_OF_CONDUCT.md` and `CONTRIBUTING.md`
- [ ] No secrets, API keys, `.env`, personal trip data or generated logs/reports are committed
- [ ] Agent changes preserve approval-only proposals, `previewHash` + `baseRevisionSeq`, undo, and no automatic booking/spending
- [ ] User-visible text is localized for English, Russian, Hebrew and Chinese where applicable
- [ ] `python scripts/bump_assets.py` was run after static asset edits
- [ ] Documentation/changelog updated where needed
