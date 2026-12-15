# Accessibility: automated checks and manual screen-reader pass

## Automated checks

The release gate runs an offline axe-core audit (vendored at
`scripts/vendor/axe.min.js`, WCAG 2.1 A/AA tags) against 13 screens:
welcome, demo overview, Plan stage (Destinations with side rail), Edit trip,
Today, Calendar sync, Feedback, Optimize plan, Multi-city, Settings —
Planning & AI, Settings — Notifications, Help center, and mobile 390px Edit.

```bash
python scripts/a11y_audit.py --max-impact moderate --json a11y-report.json
```

The script fails on serious/critical findings by default (`--max-impact` can be
set to `critical`, `serious`, `moderate` or `minor`). Current result: **0
violations on all 12 screens at minor+ impact**. CI runs the same audit in
`.github/workflows/quality-gate.yml`; locally run
`python scripts/release_check.py --browser` (requires a running server on
port 3025) to execute tests, the benchmark gate, the accessibility audit, the
two-user flow and load sanity together.

## Automated keyboard / focus walkthrough (last run)

A Playwright keyboard pass mirrors the manual checklist where automation is
possible (Russian UI, desktop + 390px):

- first `Tab` lands on the localized skip link "Перейти к основному содержимому";
  `Enter` moves focus to `#mainContent`;
- header buttons have localized visible names and titles;
- Settings opens from the keyboard, focus moves inside, stays trapped across
  40 `Tab` presses, `Escape` closes it and returns focus to the trigger;
- all wizard inputs, selects and textareas on steps 1-3 have accessible names;
- Today modal controls and budget progressbar (`aria-label` + `aria-valuetext`)
  are named;
- switching to Hebrew sets `<html lang="he" dir="rtl">`;
- itinerary map buttons expose "Show <activity> on map" labels and every image
  has an `alt` attribute.

This does not replace listening to a real screen reader, but catches the
structural failures below automatically.

## Manual screen-reader checklist

Do this once before a public release (NVDA on Windows, VoiceOver on macOS/iOS
or TalkBack on Android; 15–20 minutes):

1. **Skip link:** press Tab first on the welcome screen — screen reader should
   announce "Skip to main content" (or its translation) and Enter should move
   focus to the main content.
2. **Header & navigation:** Tab through Help, Install app (only when offered),
   My Trips and Settings — each button should be announced with its name and
   purpose. Switch language in Settings → Language and confirm the page
   language/direction change is announced and Hebrew reads right-to-left.
3. **Modal dialogs:** open Settings, Today, Help and Calendar sync from the
   keyboard. Focus should move into the dialog, stay inside while tabbing,
   Escape should close it and return focus to the button that opened it.
4. **Wizard & budget:** fill Travelers and Budget fields — every input has a
   spoken label; the budget bar announces "Trip budget used" and a percentage.
5. **Today:** choose a day, save a transit note, save a delayed flight status,
   apply a day change and undo it — buttons, status badges ("Estimate"/"Live")
   and result messages should be read clearly.
6. **Optimizer & Multi-city:** run "Check route order" and "Check plan"; changes
   and estimate cards ("Seasonality", "Crowds", "Carbon footprint") should be
   announced with the "Estimate" badge.
7. **Offline/update banners:** go offline — the banner is a live status region
   and should be announced once.
8. **Images & maps:** flight/hotel/car/activity thumbnails have descriptive alt
   text; the map badge in the itinerary list is a real button labelled
   "Show … on map". Leaflet map tiles are decorative (`alt=""`).
9. **Reduced motion:** enable "reduce motion" in the OS/browser — confetti and
   long transitions are skipped.

If any step fails, note the screen, screen reader/version and browser, and add a
focused Playwright assertion to `scripts/a11y_audit.py` or `tests/test_a11y.py`.
