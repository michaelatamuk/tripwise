"""Lightweight Quick Planning (direct model HTTP) for Render's 512 MB free instance."""
import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import openjiuwen_service as oj, sample_v2, store


def _env(monkeypatch, tmp_path):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    store.init_db()


def test_quick_lite_flag_env_and_render_detection(monkeypatch):
    for key in ("TRIPWISE_QUICK_LITE", "RENDER", "RENDER_SERVICE_ID"):
        monkeypatch.delenv(key, raising=False)
    assert oj._quick_lite_enabled() is False
    monkeypatch.setenv("RENDER", "true")
    assert oj._quick_lite_enabled() is True
    monkeypatch.setenv("TRIPWISE_QUICK_LITE", "0")
    assert oj._quick_lite_enabled() is False
    monkeypatch.setenv("TRIPWISE_QUICK_LITE", "yes")
    assert oj._quick_lite_enabled() is True


def test_model_endpoint_builder_normalizes_anthropic_and_openai_urls():
    kind, url, headers = oj._model_endpoint_and_headers("https://api.deepseek.com/anthropic", "k")
    assert kind == "anthropic" and url == "https://api.deepseek.com/anthropic/v1/messages"
    assert headers["x-api-key"] == "k" and headers["anthropic-version"] == "2023-06-01"
    kind, url, _ = oj._model_endpoint_and_headers("https://api.anthropic.com/v1", "k")
    assert kind == "anthropic" and url == "https://api.anthropic.com/v1/messages"
    kind, url, headers = oj._model_endpoint_and_headers("https://api.openai.com/v1", "k")
    assert kind == "openai" and url == "https://api.openai.com/v1/chat/completions"
    assert headers["authorization"] == "Bearer k"
    kind, url, _ = oj._model_endpoint_and_headers("https://api.deepseek.com", "k")
    assert kind == "openai" and url == "https://api.deepseek.com/v1/chat/completions"
    # payload builds streaming Anthropic/OpenAI bodies
    ab = oj._model_payload("anthropic", "deepseek-chat", "sys", "hi", 8192, stream=True)
    assert ab["stream"] is True and ab["system"] == "sys" and ab["messages"][0]["content"] == "hi"
    ob = oj._model_payload("openai", "gpt", "sys", "hi", 512, stream=True)
    assert ob["messages"][0] == {"role": "system", "content": "sys"} and ob["messages"][1]["content"] == "hi"


def test_lite_stream_calls_provider_directly_and_returns_done(monkeypatch, tmp_path):
    import httpx
    _env(monkeypatch, tmp_path)
    monkeypatch.setenv("TRIPWISE_QUICK_LITE", "1")
    monkeypatch.setenv("OPENJIUWEN_API_KEY", "sk-lite-test")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setattr(oj.settings, "openjiuwen_model", "deepseek-chat", raising=False)
    monkeypatch.setattr(oj.settings, "openjiuwen_base_url", "https://api.deepseek.com/anthropic", raising=False)
    monkeypatch.setattr(oj.settings, "openjiuwen_api_key", "", raising=False)
    monkeypatch.setattr(oj.settings, "anthropic_api_key", "", raising=False)
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["key"] = request.headers.get("x-api-key")
        seen["body"] = json.loads(request.content.decode("utf-8"))
        chunk = 'data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"{\\"name\\":\\"Barcelona\\"}"}}\n\n'
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=chunk.encode("utf-8"))

    transport = httpx.MockTransport(handler)
    orig_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: orig_client(transport=transport, **{kk: v for kk, v in k.items() if kk != "transport"}))

    async def collect():
        out = []
        async for ev in oj.stream_openjiuwen("sys prompt", "user prompt", "destinations"):
            out.append(ev)
        return out

    events = asyncio.run(collect())
    assert seen["url"] == "https://api.deepseek.com/anthropic/v1/messages"
    assert seen["key"] == "sk-lite-test" and seen["body"]["stream"] is True
    assert any(ev.get("event") == "chat.delta" for ev in events)
    last = events[-1]
    assert last.get("_type") == "done" and "Barcelona" in last.get("data", "")
    assert any(ev.get("event") == "chat.final" for ev in events)
    # non-streaming helper also works in lite mode
    assert "Barcelona" in asyncio.run(oj.call_openjiuwen("sys", "user", "destinations"))


def test_lite_missing_key_and_provider_errors_have_codes(monkeypatch, tmp_path):
    import httpx
    _env(monkeypatch, tmp_path)
    monkeypatch.setenv("TRIPWISE_QUICK_LITE", "1")
    for key in ("OPENJIUWEN_API_KEY", "ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(oj.settings, "openjiuwen_api_key", "", raising=False)
    monkeypatch.setattr(oj.settings, "anthropic_api_key", "", raising=False)

    async def collect():
        return [ev async for ev in oj.stream_openjiuwen("sys", "user", "destinations")]

    events = asyncio.run(collect())
    assert events[-1]["_type"] == "error" and events[-1]["code"] == "missing_key"

    # 401 from provider -> bad_key; 429 -> rate_limited; HTML 502 -> provider_error
    monkeypatch.setenv("OPENJIUWEN_API_KEY", "sk-bad")
    orig_client = httpx.AsyncClient

    def fake_client(status, body, ctype="application/json"):
        transport = httpx.MockTransport(lambda req: httpx.Response(status, headers={"content-type": ctype}, content=body.encode("utf-8")))
        return lambda *a, **k: orig_client(transport=transport, **{kk: v for kk, v in k.items() if kk != "transport"})

    monkeypatch.setattr(httpx, "AsyncClient", fake_client(401, '{"error":{"message":"invalid api key"}}'))
    assert asyncio.run(collect())[-1]["code"] == "bad_key"
    monkeypatch.setattr(httpx, "AsyncClient", fake_client(429, '{"error":{"message":"rate limit"}}'))
    assert asyncio.run(collect())[-1]["code"] == "rate_limited"
    monkeypatch.setattr(httpx, "AsyncClient", fake_client(502, "<html>Bad Gateway</html>", "text/html"))
    ev = asyncio.run(collect())[-1]
    assert ev["code"] == "provider_error" and "HTML" in ev["message"]
