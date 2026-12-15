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
   - `OPENJIUWEN_API_KEY` — optional, only for real AI planning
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

## After deploy

Send the Render URL to the project owner so the external checks can be run:

```bash
python scripts/load_sanity.py --url https://your-service.onrender.com
python scripts/e2e_two_users.py --url https://your-service.onrender.com
```

(The accessibility audit needs Playwright and can be pointed at the same URL
with `--url`.) Remember that accounts/trips created by tests disappear on the
next free-service restart.
