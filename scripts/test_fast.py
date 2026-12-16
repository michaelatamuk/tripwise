"""Fast local test runner: critical smoke checks + tests mapped from changed files.

Usage:
    python scripts/test_fast.py                 # smoke + changed-file mapped tests
    python scripts/test_fast.py --smoke-only    # only the ~15 critical invariants
    python scripts/test_fast.py --all-fast      # all unit/api/ui tests, excluding slow
    python scripts/test_fast.py --list          # show what would run, do not execute
    python scripts/test_fast.py -- -x -vv       # extra args after "--" go to pytest

This is the per-edit command. Before commit/push run full `python scripts/test_all.py`
and, when UI changed, the Playwright guardrails (see docs/TESTING.md).
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ~15 fast, high-signal invariants across the riskiest contracts (assets/cache,
# i18n, CSRF, Assistant planner, Trip Ledger, proposals, translation, docs).
SMOKE_TESTS = [
    "tests/test_tw40_docs.py::test_tw40_release_notes_exist_and_readmes_link_them",
    "tests/test_tw40_docs.py::test_tw40_agent_eval_and_guardrail_are_release_gates",
    "tests/test_dev_tooling.py::test_bump_assets_check_reports_versions_in_sync",
    "tests/test_dev_tooling.py::test_fast_test_tooling_and_marker_config_present",
    "tests/test_agent_ui.py::test_agent_ui_assets_wired_and_cache_bumped",
    "tests/test_csrf.py::test_frontend_csrf_fetch_wrapper_is_loaded_early",
    "tests/test_tw4_leftovers.py::test_trip_draft_rail_assets_phase_aware_and_mobile",
    "tests/test_tw4_leftovers.py::test_planning_assistant_composer_assets_i18n_and_no_hidden_save",
    "tests/test_tw4_leftovers.py::test_shadow_watch_default_and_signoff_recorded",
    "tests/test_i18n_coverage.py::test_core_i18n_keys_exist_in_all_three_translated_catalogs",
    "tests/test_help_i18n.py::test_help_center_has_all_four_languages_and_sections",
    "tests/test_a11y.py::test_skip_link_focus_outline_reduced_motion_and_touch_targets",
    "tests/test_pwa.py::test_service_worker_shell_completeness_and_safe_areas",
    "tests/test_translation_proposal.py::test_translation_unavailable_without_model_key_is_honest",
    "tests/test_agent_workflows.py::test_plan_trip_sample_preset_creates_verified_proposal_without_mutation",
    "tests/test_agent_workflows.py::test_plan_trip_end_to_end_draft_proposal_apply_and_undo",
]

# Source path regex -> tests that exercise it. Whole mapped modules run only when
# a matching source file changed; smoke tests remain the baseline.
RULES: list[tuple[str, list[str]]] = [
    (r"^static/(index\.html|sw\.js|css/|js/)", [
        "tests/test_agent_ui.py", "tests/test_csrf.py",
        "tests/test_tw4_leftovers.py", "tests/test_a11y.py",
    ]),
    (r"^static/js/(i18n\.js|i18n_toasts\.js)$", [
        "tests/test_i18n_coverage.py", "tests/test_help_i18n.py",
    ]),
    (r"^static/js/(trip_rail|save_load_trips)\.js$", [
        "tests/test_tw4_leftovers.py", "tests/test_a11y.py",
    ]),
    (r"^static/js/(agent|agent_panel|agent_status|planning_assistant)\.js$", [
        "tests/test_agent_ui.py", "tests/test_tw4_leftovers.py",
    ]),
    (r"^services/agent/translation\.py$", ["tests/test_translation_proposal.py"]),
    (r"^(services/agent/(workflows|missions|planning_draft)\.py|services/patch_engine\.py|models/schemas\.py|routers/agent\.py)$", [
        "tests/test_agent_workflows.py", "tests/test_agent_proposals.py",
        "tests/test_agent_missions.py", "tests/test_translation_proposal.py",
        "tests/test_agent_security_privacy.py",
    ]),
    (r"^services/travel_info_service\.py$", [
        "tests/test_tw4_leftovers.py", "tests/test_travel_info.py",
    ]),
    (r"^services/(provider_hub|providers|live_providers|flight_status_service|routing_service|map_pack_service|post_trip_debrief|group_negotiation_service|offline_pack_service)\.py$", [
        "tests/test_tw41_safe_local.py", "tests/test_quotes.py",
    ]),
    (r"^(services/agent/config\.py|routers/trips\.py|routers/agent\.py)$", [
        "tests/test_tw41_safe_local.py", "tests/test_agent_foundation.py",
    ]),
    (r"^static/js/(live_trip|settings_modal)\.js$", [
        "tests/test_tw41_safe_local.py", "tests/test_tw4_leftovers.py",
    ]),
    (r"^docs/", ["tests/test_tw40_docs.py"]),
    (r"^scripts/(ux_guardrail|agent_ux_guardrail|a11y_audit|release_check)\.py$", [
        "tests/test_release_quality.py", "tests/test_tw40_docs.py",
    ]),
    (r"^scripts/(bump_assets|test_fast|test_all)\.py$", ["tests/test_dev_tooling.py"]),
    (r"^pyproject\.toml$|^tests/conftest\.py$|^docs/TESTING\.md$", ["tests/test_dev_tooling.py"]),
]


def _changed_files() -> list[str]:
    try:
        out = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=10,
        )
    except Exception:
        return []
    if out.returncode != 0:
        return []
    changed: list[str] = []
    for line in out.stdout.splitlines():
        if len(line) < 4:
            continue
        path = line[3:].strip()
        if " -> " in path:
            path = path.split(" -> ", 1)[1].strip()
        path = path.strip('"').replace("\\", "/")
        if path and (ROOT / path).exists():
            changed.append(path)
    return sorted(set(changed))


def mapped_tests(changed: list[str]) -> tuple[list[str], list[str]]:
    """Return (test_modules, unmapped_source_paths)."""
    modules: set[str] = set()
    unmapped: list[str] = []
    for rel in changed:
        if rel.startswith("tests/") and rel.endswith(".py") and Path(rel).name.startswith("test_"):
            if (ROOT / rel).exists():
                modules.add(rel)
            continue
        matched = False
        for pattern, targets in RULES:
            if re.search(pattern, rel):
                for target in targets:
                    if (ROOT / target).exists():
                        modules.add(target)
                matched = True
        if not matched and not rel.startswith("docs/") and not rel.endswith(".md"):
            unmapped.append(rel)
    return sorted(modules), sorted(unmapped)


def build_selection(changed: list[str]) -> tuple[list[str], list[str]]:
    modules, unmapped = mapped_tests(changed)
    mapped_files = set(modules)
    selection = list(modules)
    for node in SMOKE_TESTS:
        file_rel = node.split("::", 1)[0]
        if file_rel not in mapped_files:
            selection.append(node)
    return selection, unmapped


def main(argv=None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    extra: list[str] = []
    if "--" in raw:
        idx = raw.index("--")
        raw, extra = raw[:idx], raw[idx + 1:]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--smoke-only", action="store_true", help="run only the critical smoke invariants")
    ap.add_argument("--all-fast", action="store_true", help="run every unit/api/ui test except slow ones")
    ap.add_argument("--list", action="store_true", help="print selected tests without executing them")
    args = ap.parse_args(raw)

    if args.all_fast:
        cmd = [sys.executable, "-m", "pytest", "-q", "-m", "not slow", *extra]
        print("test_fast: all non-slow tests")
        if args.list:
            print(" ".join(cmd))
            return 0
        return subprocess.run(cmd, cwd=str(ROOT)).returncode

    if args.smoke_only:
        selection = list(SMOKE_TESTS)
        unmapped: list[str] = []
    else:
        changed = _changed_files()
        selection, unmapped = build_selection(changed)
        if changed:
            print(f"test_fast: changed files -> {', '.join(changed[:8])}{'...' if len(changed) > 8 else ''}")
    if unmapped:
        print("test_fast: no direct mapping for: " + ", ".join(unmapped[:10]) + " (run test_all.py before push)")
    missing = [n for n in selection if not (ROOT / n.split("::", 1)[0]).exists()]
    if missing:
        print("test_fast: missing test files: " + ", ".join(missing), file=sys.stderr)
        return 2
    cmd = [sys.executable, "-m", "pytest", "-q", *selection, *extra]
    if args.list:
        print(" ".join(cmd))
        return 0
    print(f"test_fast: {len(selection)} test target(s) (smoke + changed-file mapping)")
    return subprocess.run(cmd, cwd=str(ROOT)).returncode


if __name__ == "__main__":
    raise SystemExit(main())
