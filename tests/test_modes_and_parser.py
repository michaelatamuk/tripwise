import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from routers.travel import resolve_server_mode
from services.jiuwenswarm_service import resolve_mode
from services.openjiuwen_service import _native_model_kind
from utils.json_parser import extract_json


def test_resolve_mode_maps_approval_gated_plan_modes():
    assert resolve_mode("agent.plan") == "agent"
    assert resolve_mode("code.plan") == "code.normal"
    assert resolve_mode("team.plan") == "team"


def test_resolve_mode_keeps_autonomous_modes():
    for mode in ("agent", "agent.fast", "team", "code.normal"):
        assert resolve_mode(mode) == mode


def test_resolve_server_mode_whitelists_active_backends():
    assert resolve_server_mode("jiuwenswarm") == "jiuwenswarm"
    assert resolve_server_mode("debug") == "debug"
    assert resolve_server_mode("openjiuwen") == "openjiuwen"
    assert resolve_server_mode("debug") == "debug"


def test_resolve_server_mode_falls_back_to_jiuwenswarm():
    for raw in ("claude", "openclaw", "bogus", "", "  "):
        assert resolve_server_mode(raw) == "jiuwenswarm"
    assert resolve_server_mode(None) == "jiuwenswarm"


def test_extract_json_plain_array():
    assert extract_json('[{"name": "Lisbon"}]') == [{"name": "Lisbon"}]


def test_extract_json_markdown_fence():
    text = 'Here you go:\n```json\n[{"name": "Lisbon"}]\n```\nEnjoy!'
    assert extract_json(text) == [{"name": "Lisbon"}]


def test_extract_json_object_with_prose():
    text = 'Sure! {"title": "Trip", "days": []} hope that helps'
    assert extract_json(text) == {"title": "Trip", "days": []}


def test_extract_json_array_with_prose():
    text = 'Here are the results: [{"name": "Lisbon"}, {"name": "Barcelona"}] done'
    assert extract_json(text) == [{"name": "Lisbon"}, {"name": "Barcelona"}]


def test_extract_json_invalid_returns_none():
    assert extract_json("not json at all") is None


def test_native_model_kind_maps_endpoints():
    assert _native_model_kind("https://api.deepseek.com/anthropic") == ("Anthropic", "anthropic_messages")
    assert _native_model_kind("https://api.anthropic.com") == ("Anthropic", "anthropic_messages")
    assert _native_model_kind("https://api.deepseek.com/v1") == ("DeepSeek", "chat_completions")
    assert _native_model_kind("https://api.openai.com/v1") == ("OpenAI", "chat_completions")
