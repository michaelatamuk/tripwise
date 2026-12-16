# TripWise help guide

Short, practical guides for planning a trip, using it on the road and keeping your data yours.

## 1. Plan your first trip

Open **Settings → Planning mode** and choose how TripWise plans: **Deep Planning** (most thorough, needs a local JiuwenSwarm gateway), **Quick Planning** (fast, needs a model API key) or **Instant Preview** (fixed Paris → Barcelona sample, no key or server). Fill in **Trip details**, then pick options in **Choose options** or skip a section, and open **Your trip**. To explore a finished trip first, open **My Trips → Open sample** (Barcelona & Costa Brava). Planning prices are estimates, not live quotes.

## 2. Use Today while traveling

Go to **Work on trip → On the day → Today & alerts**. Pick a day to see what is happening Now and Next. Travel legs marked **Estimate** use straight-line distance from saved coordinates; **Live** appears only when a live route source is connected. Flight status is your own note, not a live airline feed. Choose Rain, Flight delay, Skip walking or Cut today's cost, review the preview, then **Apply day change** or **Discard**; Undo restores the day. Trip Watch alerts are set up in **Settings → Notifications**.

## 3. Take it offline

Go to **Work on trip → On the day → Offline & calendar → Download Offline Pack**. Save the HTML file on your phone or laptop. It contains your itinerary, confirmations, budget, spend log, phrases, checklist, notes and a schematic route. Maps, weather, photos, live prices and rate refreshes still need a connection. The Offline Pack is generated in English for now. It also includes a **Trip wallet** with the trip brief, confirmed references/addresses, an emergency reminder and a privacy note (capped at 5 MB). In **Work on trip → On the day → Offline & calendar → Offline queue**, day notes, expense drafts and alert dismissals captured while offline are stored only on this device and replay idempotently when you are back online; external actions are never queued.

## 4. Find the right tool

Once a trip exists, the trip bar switches between **View trip** (map, itinerary, budget, bookings, packing, sharing) and **Work on trip**. In **Work on trip**:

- **Plan:** Change trip, Check trip, Compare ways to plan, Multi-city plan
- **Book:** Bookings & prices
- **On the day:** Today & alerts, Spending, Offline & calendar
- **Understand your trip:** Facts & what-ifs

**Change trip** previews every edit, includes **Optimize plan**, and offers alternatives when something is locked. **Compare ways to plan** runs Quick and Deep live for this trip without changing it. **Offline & calendar** holds Download Offline Pack, Add to Calendar (.ics) and Calendar sync; **Spending** tracks real spending. Memory, Debrief and Feedback live in **Settings → Privacy & data**. When the agent is enabled, the **Agent** button in the trip bar opens the Agent sheet with **Brief**, verified **Proposals** (explicit Apply/Dismiss/Undo), **Missions** (last/next check, Pause/Resume, rate-limited Check now), **Today briefing** and a **Shadow watches** badge. Proposals never auto-apply, and external actions are never queued.

## 5. Your data & privacy

TripWise works locally without an account. On your own computer, trips, revisions, documents and memories stay in the local database (`data/tripwise.db`), with a browser copy in this browser. Signing in, trip groups, comments, votes, shared expenses and sync are optional. TripWise never collects or stores card details. Back up or restore in **Settings → Privacy & data**. On the free online demo nothing survives a restart: do not enter real booking documents, card details or API keys there.

## 6. Quick answers

- **Instant Preview vs 5-day sample?** Instant Preview is the fixed 2-day Paris → Barcelona sample inside planning. The 5-day sample in My Trips is a richer Barcelona & Costa Brava trip for trying tools.
- **Why do some parts stay in English?** Core screens are translated into English, Русский, עברית and 简体中文. Some generated trip details, AI answers, deep tool text and the Offline Pack may still be in English. Change the interface in **Settings → Language & region**.
- **Why will Deep Planning not start?** It needs a local JiuwenSwarm gateway. Use Quick Planning with a model API key or Instant Preview, or check the real engine status in Compare ways to plan.
- **Can I undo a change?** Many changes can be undone right after applying, or restore an earlier version from History in the trip actions.
- **Help language:** Help follows the interface language. Change it in **Settings → Language & region**.

Translated versions: [Русский](HELP-RU.md) · [עברית](HELP-HE.md) · [简体中文](HELP-ZH.md)
