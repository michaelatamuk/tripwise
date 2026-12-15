# Deploying TripWise

TripWise is a Python web server (FastAPI + SSE + local SQLite), so it needs a host that runs a container or a Python process. **GitHub Pages cannot run it** — Pages serves static files only.

## What is included

- `Dockerfile` — buildable image on port `3025` with a `/health` healthcheck and `/app/data` volume.
- `docker-compose.yml` — local or VPS run with a named volume for the database and uploads.
- `.github/workflows/docker-publish.yml` — on every push to `main` builds and publishes `ghcr.io/<owner>/tripwise:latest` and `:sha-<sha>` to GitHub Container Registry.
- `render.yaml` — Render blueprint with a persistent disk mounted at `/app/data`.

## Before you put it on a public URL

TripWise is designed as a local single-user app. For a public deployment:

1. **Enable login.** Set `TRIPWISE_ACCESS_PASSWORD` (and optionally `TRIPWISE_ACCESS_USER`, default `tripwise`). With the password set, every page and `/api/*` route requires HTTP Basic auth; `/health` stays public for hosting checks and read-only `/s/{token}` share links stay open for guests. Leave the password empty for local open mode.
   Also recommended on public hosts: `TRIPWISE_RATE_LIMIT_PER_MIN=120` (in-memory per-IP limit; sensitive endpoints are 10x stricter), `TRIPWISE_HTTPS=1` (adds HSTS behind HTTPS), and `TRIPWISE_CORS_ORIGINS` only if another origin must call the API (default is same-origin). `/health` returns only `{"status":"ok"}`; details live behind login at `/api/health/detail`.
2. **Keep data on a persistent disk.** Mount a volume at `/app/data` (SQLite database `tripwise.db` and `uploads/` live there). Containers with ephemeral disks lose trips on redeploy.
3. **Store secrets in the host, not in the repo.** Add `OPENJIUWEN_API_KEY` (only needed for Quick/Deep Planning), SMTP/webhook settings and `TRIPWISE_ACCESS_PASSWORD` as hosting environment variables or secrets.
4. **Run one replica.** The Trip Watch background poller lives inside the process; multiple replicas would duplicate notifications. Long request timeouts must be enabled for planning streams.
5. **Use HTTPS** (most hosts do this automatically) and do not commit `.env`.
6. **Sample-only mode:** without a model key, Instant Preview and all trip-library tools still work; only Quick/Deep Planning need `OPENJIUWEN_API_KEY`.

## Option A — Docker Compose on a VPS (recommended for full control)

```bash
cp .env.example .env
# edit .env: set TRIPWISE_ACCESS_PASSWORD, OPENJIUWEN_API_KEY, etc.
docker compose up -d --build
```

Open `http://SERVER_IP:3025`. Data persists in the `tripwise-data` volume. Back it up from **Settings → Download backup** or copy the volume.

## Option B0 - Free Render demo without payment (no disk)

See [RENDER-FREE.md](RENDER-FREE.md): create a manual Render Web Service with
Instance Type **Free**, no disk, Dockerfile `./Dockerfile`, health check
`/health`. Files are temporary (data disappears on restart/sleep), so use it
only as a showcase; `render-free.yaml` is the equivalent reference config.
Do not apply the paid root `render.yaml` blueprint if you do not want payment.

## Option B - Render

1. Push the repo to GitHub and create a new **Blueprint** in Render using `render.yaml`.
2. Set the secret `TRIPWISE_ACCESS_PASSWORD` and optionally `OPENJIUWEN_API_KEY`.
3. Render builds the Dockerfile, mounts the 1 GB disk at `/app/data` and checks `/health`.
4. Note: Render disks require a paid instance type; without a disk the database is lost on deploy.

## Option C — Fly.io / Railway / Azure Container Apps / Cloud Run

Build the image from this repo (or pull the published `ghcr.io/<owner>/tripwise:latest`), expose port `3025`, attach a persistent volume at `/app/data`, add the same environment variables, and set the health check path to `/health`.

## Option D — GitHub Codespaces (temporary demo only)

Open the repo in a Codespace, run `python main.py` or `uv run main.py`, and forward port `3025`. Codespaces suspend when idle and are not a permanent hosting URL.

## CI image

After pushing to `main`, GitHub Actions publishes the image to GHCR. To run it locally:

```bash
docker pull ghcr.io/<owner>/tripwise:latest
docker run -p 3025:3025 -v tripwise-data:/app/data \
  -e TRIPWISE_ACCESS_PASSWORD=change-me \
  ghcr.io/<owner>/tripwise:latest
```

## Smoke checks after deploy

- `GET /health` returns `200` without login.
- Opening `/` asks for the Basic auth login when `TRIPWISE_ACCESS_PASSWORD` is set; wrong password returns 401.
- Load **My Trips → Load 5-day demo**, open **Manage trip → Check trip**, confirm the check runs.
- Restart the container and confirm the saved trip is still in **My Trips** (volume persistence).
