# Third-Party Notices and Dependencies

TripWise is released under the MIT License (see `LICENSE`). It depends on third-party open-source software, browser libraries, fonts and data services listed below. Exact transitive versions are resolved in `uv.lock`; this file lists direct dependencies and notable external components. License identifiers are taken from package metadata at the time of writing; verify the license texts shipped with each dependency and rerun a license scan before each release.

## Python runtime dependencies

| Package | Used for | License |
|---|---|---|
| FastAPI | Web API framework | MIT |
| Uvicorn | ASGI server | BSD-3-Clause |
| Anthropic Python SDK | Model API client | Apache-2.0 |
| websockets | WebSocket client | BSD-3-Clause |
| httpx | HTTP client | BSD-3-Clause |
| sse-starlette | Server-Sent Events | BSD-3-Clause |
| pydantic | Data validation | MIT |
| pydantic-settings | Settings loading | MIT |
| python-dotenv | `.env` loading | BSD-3-Clause |
| openjiuwen (`>=0.1.21,<0.2` in `pyproject.toml`) | Planner/agent runtime | Apache-2.0 |
| opentelemetry-exporter-otlp-proto-common | Telemetry export | Apache-2.0 |
| opentelemetry-exporter-otlp-proto-http | Telemetry export | Apache-2.0 |
| rapidocr-onnxruntime | Local OCR for confirmations | Apache-2.0 |
| pypdfium2 | PDF rendering (bundles PDFium) | BSD-3-Clause / Apache-2.0 (PDFium: BSD-3-Clause) |

## Development and test dependencies

| Package / tool | Used for | License |
|---|---|---|
| pytest | Test runner | MIT |
| pytest-asyncio | Async tests | Apache-2.0 |
| ruff | Linting/formatting (optional dev) | MIT |
| uv | Dependency management / runner | Apache-2.0 / MIT (dual) |
| Playwright + Chromium | Browser checks | Apache-2.0 (Chromium and browser binaries have their own licenses) |
| axe-core | Accessibility audit (loaded by `scripts/a11y_audit.py`) | MPL-2.0 |

## Browser-side libraries and assets

TripWise has no frontend build step. `static/index.html` loads:

| Component | Where | License / terms |
|---|---|---|
| Leaflet 1.9.4 | unpkg CDN (`leaflet.js`, `leaflet.css`) | BSD-2-Clause |
| canvas-confetti 1.9.3 | jsDelivr CDN | MIT |
| Playfair Display, DM Sans | Google Fonts CSS API | SIL Open Font License 1.1 |
| OpenStreetMap map tiles/data | `tile.openstreetmap.org` | ODbL 1.0 (attribution shown on map) |
| Wikipedia / Wikimedia images | destination/hotel/attraction photos fetched at runtime | Per-file licenses; attribution/link shown by the app; verify reuse terms |
| Openverse images | fallback photos fetched at runtime | Per-file Creative Commons licenses; verify reuse terms |
| Online weather / exchange-rate / geocoding services | fetched at runtime | Respect each provider's terms and attribution |

Project-owned icons, illustrations, screenshots and docs assets live under `static/` and `docs/` and are covered by the project's MIT license unless a file states otherwise. Any screenshots containing third-party map tiles or photos remain subject to those providers' attribution terms.

## Optional external services

- **JiuwenSwarm** WebSocket gateway (Deep Planning) — optional self-hosted service, not bundled.
- **openJiuwen Native / model providers** (e.g., DeepSeek, Anthropic-compatible endpoints) — optional; operators supply their own API key and are bound by the provider's terms.
- **SMTP / email, webhook, Web Push (VAPID)** — optional notification channels configured by the operator.
- **GitHub Container Registry / Docker** — used for release images.

## Full license texts

- Python distributions include their own license metadata/texts in `.venv` / site-packages after `uv sync`.
- Browser libraries retain their upstream license headers and notices; if you redistribute TripWise as a bundled appliance, include the upstream licenses for Leaflet (BSD-2-Clause), canvas-confetti (MIT), fonts (OFL-1.1), and any other copied assets.
- To produce a complete machine-generated inventory before release:

```bash
uv sync
python -m pip install pip-licenses  # optional local tool
pip-licenses --format=markdown --with-license-file
```

If you believe a dependency or asset is missing or incorrectly attributed, please open an issue with details.
