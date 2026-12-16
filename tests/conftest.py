"""Shared pytest configuration: automatic test-tier markers.

Tiers let local development run only what is relevant:
    pytest -q -m "unit or ui"          # pure + static contract checks (seconds)
    pytest -q -m "not slow"            # fast unit/api/ui, skips heavier integration
    pytest -q                           # full suite (CI / pre-commit)

Markers are assigned by test module so adding a new test file needs no imports.
Override with an explicit `pytestmark = pytest.mark.<tier>` only when needed.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

# Tests exercise the local-first dev sign-in token; production requires an
# explicit opt-in or a loopback request.
os.environ.setdefault("TRIPWISE_DEV_AUTH", "1")

# Static/contract checks on shipped HTML/CSS/JS, docs, i18n and PWA assets.
UI_FILES = {
    "test_a11y.py",
    "test_agent_ui.py",
    "test_dev_tooling.py",
    "test_help_i18n.py",
    "test_i18n_coverage.py",
    "test_pwa.py",
    "test_readme_locales.py",
    "test_release_quality.py",
    "test_render_free.py",
    "test_tw40_docs.py",
}

# Service/domain logic tests that do not go through FastAPI's TestClient.
UNIT_FILES = {
    "test_agent_events_retention.py",
    "test_agent_events_sse.py",
    "test_agent_legacy_migration.py",
    "test_agent_notification_controls.py",
    "test_agent_offline_wallet.py",
    "test_agent_security_privacy.py",
    "test_agent_shadow.py",
    "test_agent_tools.py",
    "test_agent_watch_failures.py",
    "test_eval_agent.py",
    "test_migrations.py",
    "test_modes_and_parser.py",
    "test_outbox.py",
    "test_outbox_lock.py",
    "test_prompts.py",
    "test_quick_lite.py",
    "test_sample_service.py",
}

# Heavier integration/audit modules excluded by `test_fast.py --all-fast`
# and `pytest -m "not slow"`.
SLOW_FILES = {
    "test_access_hardening.py",      # account mode guards across many routes (~4.6s)
    "test_access_route_audit.py",    # enumerates every API route twice (~8s)
    "test_agent_watch_cooldown.py",  # time-based watch cooldown setup
    "test_bookings.py",              # OCR image/PDF parsing (~8s)
    "test_eval_agent.py",            # subprocess evaluation baseline (~3s)
}


def pytest_collection_modifyitems(items):
    for item in items:
        name = Path(str(item.path)).name
        if name in UI_FILES:
            item.add_marker(pytest.mark.ui)
        elif name in UNIT_FILES:
            item.add_marker(pytest.mark.unit)
        else:
            item.add_marker(pytest.mark.api)
        if name in SLOW_FILES:
            item.add_marker(pytest.mark.slow)
