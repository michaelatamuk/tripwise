# Free Render demo stand (no card, no disk, no payment)

This guide deploys TripWise as a **free demo** on Render without payment details.
It intentionally has **no persistent disk**.

> **Important limits:** Render free web services sleep after inactivity (the
> first visit can take up to a minute to wake), and the filesystem is temporary.
> Any trips, accounts, expenses or settings created on the demo disappear after
> a restart, sleep or redeploy. For real saved trips use TripWise locally
> (`http://localhost:3025`) or a paid setup with a persistent disk.

Do **not** apply the existing root `render.yaml` for the free demo — it declares
a 1 GB disk and a paid instance, which is why Render asks for payment.

## Recommended: manual Free Web Service (2 minutes)

1. In Render Dashboard open **New + → Web Service**.
2. Connect GitHub and choose the repository **michaelatamuk/tripwise** (branch `main`).
3. Fill in:
   - **Name:** `tripwise-free`
   - **Region:** closest to you
   - **Runtime:** Docker
   - **Dockerfile Path:** `./Dockerfile`
   - **Instance Type:** **Free**
   - **Disk:** none (do not add a disk)
   - **Health Check Path:** `/health`
4. Under **Environment Variables** add (values for `HOST`, `PORT`,
   `TRIPWISE_ACCESS_USER`, `OPENJIUWEN_MODEL`, `OPENJIUWEN_BASE_URL`,
   `TRIPWISE_DISABLE_WATCH_POLLER` come from `render-free.yaml`):
   - `HOST=0.0.0.0`
   - `PORT=3025`
   - `TRIPWISE_ACCESS_USER=tripwise`
   - `TRIPWISE_DISABLE_WATCH_POLLER=true`
   - `TRIPWISE_ACCESS_PASSWORD` — optional demo login password (set as Secret if you want visitors to log in)
   - `TRIPWISE_QUICK_LITE=true` — lightweight Quick Planning direct model call
     (auto-enabled on Render; keeps memory low for the 512 MB free instance)
   - `OPENJIUWEN_API_KEY` — optional, only for real AI planning
   - `OPENJIUWEN_MODEL=deepseek-chat`
   - `OPENJIUWEN_BASE_URL=https://api.deepseek.com/anthropic`
5. Click **Create Web Service** / **Deploy**. Wait until the status is **Live**
   and the health check `/health` is green.
6. Open the `https://tripwise-free-xxxx.onrender.com` address. When the page
   asks for a login and you set `TRIPWISE_ACCESS_PASSWORD`, use user `tripwise`
   and that password.

If Render still asks for payment details while **Instance Type = Free** and
**no disk** is attached, stop there and do not enter a card — free demos do not
require payment; the local app on your computer works without any hosting.

## Optional: Blueprint file

`render-free.yaml` at the repo root is the equivalent free configuration with
`plan: free` and no disk block, kept for reference or for a repo where the
default blueprint file is renamed/switched to it. Existing paid persistent setup
stays in `render.yaml`.

## What works on the free demo

- The full interface, 5-day Barcelona & Costa Brava demo, languages, help,
  offline pack, calendar `.ics` import, optimizer, multi-city planner and
  settings.
- Data is in-memory/ephemeral on Render: treat the free demo as a showcase.
- Background watch polling is disabled (`TRIPWISE_DISABLE_WATCH_POLLER=true`)
  on the free service.

## If you see “502 Bad Gateway” or “Server is restarting”

A 502 page comes from Render's proxy, not from TripWise itself: the free
instance was asleep, restarting after a new deploy, or ran out of memory during
real AI planning. TripWise now replaces that HTML page with a short plain
message and a **Try Again** button.

What to do:

1. Wait 15–30 seconds, reload the page or press **Try Again**.
2. Check `https://<your-service>.onrender.com/health` — it should return
   `{"status":"ok"}`.
3. On the free demo prefer **Settings → Instant Preview** (or **Preview a
   finished trip**): it needs no AI model and uses no extra memory.
4. Real AI planning (**Settings → Quick Planning**) works on the free instance
   in lightweight mode: TripWise automatically enables `TRIPWISE_QUICK_LITE`
   on Render (also set explicitly in `render-free.yaml`) and calls the model
   API directly via streaming HTTP, without loading the heavy openJiuwen SDK
   (which alone needs ~290 MB before any answer). Set `OPENJIUWEN_API_KEY` in
   Render **Environment** — the key is still required. Every new push restarts
   the service and interrupts an in-flight plan; wait for **Live** and retry.
   To force the full SDK on a larger host set `TRIPWISE_QUICK_LITE=0`;
   locally TripWise keeps using the full openJiuwen Native SDK by default.

## After deploy

Send the Render URL to the project owner so the external checks can be run:

```bash
python scripts/load_sanity.py --url https://your-service.onrender.com
python scripts/e2e_two_users.py --url https://your-service.onrender.com
```

(The accessibility audit needs Playwright and can be pointed at the same URL
with `--url`.) Remember that accounts/trips created by tests disappear on the
next free-service restart.
