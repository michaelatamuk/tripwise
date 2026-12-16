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
    assert resolve_server_mode("openjiuwen") == "openjiuwen"
    assert resolve_server_mode("sample") == "sample"


def test_resolve_server_mode_falls_back_to_jiuwenswarm():
    for raw in ("debug", "claude", "openclaw", "bogus", "", "  "):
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


def test_jiuwenswarm_connection_failure_is_friendly(monkeypatch):
    import asyncio
    from services import jiuwenswarm_service as js
    monkeypatch.setattr(js.settings, "jiuwenswarm_ws_url", "ws://127.0.0.1:1/ws", raising=False)
    monkeypatch.setattr(js.settings, "ws_timeout", 2, raising=False)

    async def run():
        out = []
        async for ev in js.stream_jiuwenswarm("sys", "user", "destinations"):
            out.append(ev)
        return out

    evs = asyncio.run(run())
    last = evs[-1]
    assert last.get("_type") == "error" and last.get("code") == "gateway_unavailable"
    assert "not reachable" in last.get("message", "")


def test_openjiuwen_missing_key_and_timeout_have_error_codes(monkeypatch):
    import asyncio
    from services import openjiuwen_service as oj

    async def missing(*_a, **_k):
        raise RuntimeError("openJiuwen Native has no model API key. Set OPENJIUWEN_API_KEY")

    monkeypatch.setattr(oj, "_run_native_turn", missing)

    async def collect():
        out = []
        async for ev in oj.stream_openjiuwen("sys", "user", "destinations"):
            out.append(ev)
        return out

    evs = asyncio.run(collect())
    assert evs[-1]["_type"] == "error" and evs[-1]["code"] == "missing_key"

    async def slow(*_a, **_k):
        raise TimeoutError("timed out")

    monkeypatch.setattr(oj, "_run_native_turn", slow)
    evs2 = asyncio.run(collect())
    assert evs2[-1]["_type"] == "error" and evs2[-1]["code"] == "planning_timeout"


def test_extract_json_repairs_unescaped_quotes_and_control_chars():
    raw = '[{"name": "Abu Dabbab", "description": "Snorkel at the "Blue Hole" and see "dugongs".\nBring water", "tips": "Go early",}]'
    parsed = extract_json(raw)
    assert parsed[0]["name"] == "Abu Dabbab"
    assert '"Blue Hole"' in parsed[0]["description"]
    assert "dugongs" in parsed[0]["description"]
    assert parsed[0]["tips"] == "Go early"


def test_extract_json_repairs_truncated_tail():
    raw = '[{"name": "A", "description": "ok", "tips": "go'
    parsed = extract_json(raw)
    assert parsed[0]["name"] == "A"
    assert parsed[0]["description"] == "ok"
