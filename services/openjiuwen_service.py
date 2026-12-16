"""openJiuwen Native backend.

Runs an openJiuwen agent in-process through the ``openjiuwen`` Python SDK
(DeepAgent harness + model client). No external webhook or agent-studio server
is required. This mirrors the native harness pattern used by openJiuwen Works.
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import tempfile
import time
from typing import Any

from config import settings


class _LiteModelError(RuntimeError):
    """Error raised by the lightweight direct model client."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _quick_lite_enabled() -> bool:
    """Use the lightweight direct model call (no openJiuwen SDK) on small hosts.

    Explicit TRIPWISE_QUICK_LITE=1/0 wins. Otherwise it switches on automatically
    on Render (RENDER / RENDER_SERVICE_ID env vars) to stay inside the 512 MB free
    instance. Local runs keep the full openJiuwen Native SDK by default.
    """
    raw = (os.environ.get("TRIPWISE_QUICK_LITE") or "").strip().lower()
    if raw in ("1", "true", "yes", "on"):
        return True
    if raw in ("0", "false", "no", "off"):
        return False
    return bool((os.environ.get("RENDER") or os.environ.get("RENDER_SERVICE_ID") or "").strip())


def _quick_max_tokens() -> int:
    try:
        return max(256, min(32000, int(os.environ.get("TRIPWISE_QUICK_MAX_TOKENS", "8192") or 8192)))
    except ValueError:
        return 8192


def _model_endpoint_and_headers(base_url: str, api_key: str) -> tuple[str, str, dict[str, str]]:
    """Return (api_kind, url, headers) for Anthropic-messages or OpenAI-compatible endpoints."""
    base = (base_url or "https://api.deepseek.com/anthropic").strip().rstrip("/")
    if "anthropic" in base.lower():
        if base.endswith("/messages"):
            url = base
        elif base.endswith("/v1"):
            url = base + "/messages"
        else:
            url = base + "/v1/messages"
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        return "anthropic", url, headers
    if base.endswith("/chat/completions"):
        url = base
    elif base.endswith("/v1"):
        url = base + "/chat/completions"
    else:
        url = base + "/v1/chat/completions"
    headers = {"authorization": f"Bearer {api_key}", "content-type": "application/json"}
    return "openai", url, headers


def _model_payload(kind: str, model: str, system_prompt: str, user_message: str,
                   max_tokens: int, stream: bool = True) -> dict[str, Any]:
    if kind == "anthropic":
        body: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_message}],
        }
    else:
        body = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
        }
    if stream:
        body["stream"] = True
    return body


def _extract_text_from_message(data: Any, kind: str) -> str:
    """Extract plain answer text from a non-streaming Anthropic/OpenAI JSON response."""
    if not isinstance(data, dict):
        return ""
    if kind == "anthropic":
        content = data.get("content")
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            return "".join(
                block.get("text", "") for block in content
                if isinstance(block, dict) and isinstance(block.get("text"), str)
            )
        return ""
    choices = data.get("choices") or []
    if choices and isinstance(choices[0], dict):
        msg = choices[0].get("message") or choices[0].get("delta") or {}
        if isinstance(msg, dict):
            content = msg.get("content")
            if isinstance(content, str):
                return content
            if isinstance(content, list):
                return "".join(
                    part.get("text", "") for part in content
                    if isinstance(part, dict) and isinstance(part.get("text"), str)
                )
    return ""


def _extract_stream_piece(data: dict[str, Any], kind: str) -> str:
    if kind == "anthropic":
        if data.get("type") == "content_block_delta":
            delta = data.get("delta") or {}
            if isinstance(delta, dict) and isinstance(delta.get("text"), str):
                return delta["text"]
        return ""
    choices = data.get("choices") or []
    if choices and isinstance(choices[0], dict):
        delta = choices[0].get("delta") or {}
        if isinstance(delta, dict) and isinstance(delta.get("content"), str):
            return delta["content"]
    return ""


def _classify_model_error(message: str, status: int = 0) -> str:
    if status in (401, 403):
        return "bad_key"
    if status == 429:
        return "rate_limited"
    low = (message or "").lower()
    if any(k in low for k in ("api key", "unauthorized", "authentication", "invalid x-api-key", "401", "403")):
        return "bad_key"
    if any(k in low for k in ("rate limit", "too many requests", "quota", "429")):
        return "rate_limited"
    return "provider_error"


def _provider_error_detail(raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        return ""
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            err = data.get("error")
            if isinstance(err, dict):
                return str(err.get("message") or err.get("type") or "")[:300]
            if isinstance(err, str):
                return err[:300]
            if isinstance(data.get("message"), str):
                return data["message"][:300]
    except Exception:
        pass
    if "<html" in text.lower() or "<!doctype" in text.lower():
        return "The model endpoint returned an HTML error page."
    return text.replace("\n", " ")[:300]


def _sse_lines_text(raw: str, kind: str) -> str:
    """Fallback parser when a provider streams SSE with a non-SSE content type."""
    parts: list[str] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if not payload or payload == "[DONE]":
            continue
        try:
            data = json.loads(payload)
        except Exception:
            continue
        if isinstance(data, dict):
            parts.append(_extract_stream_piece(data, kind))
    return "".join(parts)


async def _stream_lite_model(system_prompt: str, user_message: str, task: str):
    """Stream answer text straight from the model provider via httpx.

    Keeps memory low (no openJiuwen SDK / agent runtime import) so Quick Planning
    can run on Render's free 512 MB instance. Yields text pieces.
    """
    import httpx

    api_key = _resolve_api_key()
    if not api_key:
        raise _LiteModelError(
            "missing_key",
            "openJiuwen Native has no model API key. Set OPENJIUWEN_API_KEY "
            "(or ANTHROPIC_API_KEY / DEEPSEEK_API_KEY) in .env.",
        )
    model, base_url = _resolve_model_config()
    kind, url, headers = _model_endpoint_and_headers(base_url, api_key)
    body = _model_payload(kind, model, system_prompt, user_message, _quick_max_tokens(), stream=True)
    timeout = httpx.Timeout(connect=15.0, read=float(settings.ws_timeout), write=60.0, pool=15.0)
    started = time.monotonic()
    total_chars = 0

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream("POST", url, headers=headers, json=body) as resp:
                if resp.status_code >= 400:
                    raw = (await resp.aread()).decode("utf-8", "replace")
                    detail = _provider_error_detail(raw)
                    msg = f"Model API error {resp.status_code}: {detail}" if detail else f"Model API error {resp.status_code}"
                    raise _LiteModelError(_classify_model_error(detail, resp.status_code), msg)
                ctype = (resp.headers.get("content-type") or "").lower()
                if "text/event-stream" not in ctype:
                    raw = (await resp.aread()).decode("utf-8", "replace")
                    try:
                        data = json.loads(raw)
                    except Exception:
                        text = _sse_lines_text(raw, kind)
                        if not text.strip():
                            raise _LiteModelError("provider_error", "The model returned an unexpected response.")
                        total_chars += len(text)
                        yield text
                        return
                    if isinstance(data, dict) and data.get("error"):
                        detail = _provider_error_detail(raw)
                        raise _LiteModelError(_classify_model_error(detail), f"Model API error: {detail}")
                    text = _extract_text_from_message(data, kind)
                    if not text.strip():
                        raise _LiteModelError("provider_error", "The model returned an empty response.")
                    total_chars += len(text)
                    yield text
                    return

                pending: list[str] = []
                last_emit = time.monotonic()
                got_any = False
                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if not payload or payload == "[DONE]":
                        continue
                    try:
                        data = json.loads(payload)
                    except Exception:
                        continue
                    if not isinstance(data, dict):
                        continue
                    err = data.get("error")
                    if isinstance(err, dict) or data.get("type") == "error":
                        msg = ""
                        if isinstance(err, dict):
                            msg = str(err.get("message") or err.get("type") or "")
                        elif isinstance(err, str):
                            msg = err
                        if not msg:
                            msg = str(data.get("message") or "stream error")
                        raise _LiteModelError(_classify_model_error(msg), f"Model API error: {msg}")
                    piece = _extract_stream_piece(data, kind)
                    if piece:
                        got_any = True
                        pending.append(piece)
                        now = time.monotonic()
                        if sum(len(x) for x in pending) >= 240 or now - last_emit >= 0.5:
                            chunk = "".join(pending)
                            pending = []
                            last_emit = now
                            total_chars += len(chunk)
                            yield chunk
                if pending:
                    chunk = "".join(pending)
                    total_chars += len(chunk)
                    yield chunk
                if not got_any:
                    raise _LiteModelError("provider_error", "The model returned an empty response.")
    except httpx.TimeoutException as exc:
        raise TimeoutError("model request timed out") from exc
    except httpx.HTTPError as exc:
        raise _LiteModelError("network_error", f"Could not reach model endpoint: {exc}") from exc

    elapsed = time.monotonic() - started
    print(f"[Tripewise ✅ Quick Planning lite]: task={task!r} model={model} finished in {elapsed:.1f}s ({total_chars} chars)")


def _native_model_kind(base_url: str) -> tuple[str, str]:
    """Map a model endpoint onto openjiuwen's model client provider and API mode."""
    base = (base_url or "").lower()
    if "anthropic" in base:
        return "Anthropic", "anthropic_messages"
    if "deepseek" in base:
        return "DeepSeek", "chat_completions"
    return "OpenAI", "chat_completions"


def _saved_setting(key: str) -> str:
    """Read a non-empty string saved from the Settings UI (app_settings table)."""
    try:
        from services import store
        val = store.get_settings().get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    except Exception:
        pass
    return ""


def _resolve_api_key() -> str:
    """Resolve the model API key (Settings UI saved key first, then env/.env)."""
    return (
        _saved_setting("openjiuwen_api_key")
        or settings.openjiuwen_api_key
        or os.environ.get("OPENJIUWEN_API_KEY", "")
        or os.environ.get("ANTHROPIC_API_KEY", "")
        or os.environ.get("DEEPSEEK_API_KEY", "")
        or _saved_setting("anthropic_api_key")
        or settings.anthropic_api_key
        or ""
    ).strip()


def model_key_configured() -> bool:
    """True when Quick Planning has a model API key (env or Settings)."""
    return bool(_resolve_api_key())


def _resolve_model_config() -> tuple[str, str]:
    """Resolve (model, base_url), allowing values saved in Settings to override defaults."""
    model = _saved_setting("openjiuwen_model") or settings.openjiuwen_model
    base_url = _saved_setting("openjiuwen_base_url") or settings.openjiuwen_base_url
    return model, base_url


def _final_text(result: Any) -> str:
    """Extract final assistant text from an openjiuwen turn result."""
    final_output = getattr(result, "final_output", None)
    if isinstance(final_output, str) and final_output.strip():
        return final_output
    parts: list[str] = []
    for message in getattr(result, "messages", ()) or ():
        for block in getattr(message, "content", ()) or ():
            content = getattr(block, "content", None)
            if isinstance(content, str):
                parts.append(content)
    return "\n".join(parts)


async def _run_native_turn(system_prompt: str, user_message: str, task: str) -> str:
    """Run one in-process openJiuwen Native turn and return the final text."""
    try:
        from openjiuwen.core.foundation.llm import (
            LLMApiMode,
            ModelClientConfig,
            ModelRequestConfig,
        )
        from openjiuwen.core.single_agent.schema.agent_card import AgentCard
        from openjiuwen.harness.schema.deep_agent_spec import (
            DeepAgentSpec,
            TeamModelConfig,
            WorkspaceSpec,
        )
        from openjiuwen.harness_providers.factory import resolve_provider
        from openjiuwen.harness_protocol import (
            HarnessContext,
            HarnessInput,
            TurnEventKind,
            TurnLifecycleEvent,
        )
    except ImportError as exc:
        raise RuntimeError("openJiuwen Native SDK is not installed. Run: uv sync") from exc

    api_key = _resolve_api_key()
    if not api_key:
        raise RuntimeError(
            "openJiuwen Native has no model API key. Set OPENJIUWEN_API_KEY "
            "(or ANTHROPIC_API_KEY / DEEPSEEK_API_KEY) in .env."
        )

    model, base_url = _resolve_model_config()
    client_provider, api_mode = _native_model_kind(base_url)

    workdir = tempfile.mkdtemp(prefix="tripwise_native_")
    harness: Any = None
    started = time.monotonic()
    try:
        spec = DeepAgentSpec(
            card=AgentCard(
                id="tripwise-native",
                name="tripwise-native",
                description="TripWise openJiuwen Native trip-planning agent",
            ),
            model=TeamModelConfig(
                model_client_config=ModelClientConfig(
                    client_provider=client_provider,
                    api_key=api_key,
                    api_base=base_url,
                    api_mode=LLMApiMode(api_mode),
                ),
                model_request_config=ModelRequestConfig(model=model),
            ),
            system_prompt=system_prompt,
            workspace=WorkspaceSpec(root_path=workdir, language="en"),
            cwd=workdir,
            project_root=workdir,
            rails=[],
            tools=[],
            subagents=[],
            enable_sys_operation=False,
            enable_task_planning=False,
            enable_task_loop=False,
            enable_async_subagent=False,
            enable_subagent_runtime=False,
            add_general_purpose_agent=False,
            max_iterations=4,
            auto_create_workspace=False,
            restrict_to_sandbox=True,
            language="en",
        )
        provider = resolve_provider("native")
        harness = provider.create({"deep_agent": spec.model_dump(mode="json")})

        context = HarnessContext(
            agent_name="tripwise-native",
            agent_id="tripwise-native",
            host_session_id=f"tripwise-{task}",
            system_prompt=system_prompt,
            cwd=workdir,
        )
        terminal: Any = None
        await harness.start(context)
        receipt = await harness.send(HarnessInput(content=f"[Task: {task}]\n\n{user_message}"))
        async with asyncio.timeout(settings.ws_timeout):
            async for event in harness.turn_events(receipt.turn_id):
                payload = event.event
                if (
                    isinstance(payload, TurnLifecycleEvent)
                    and payload.kind is not TurnEventKind.STARTED
                ):
                    terminal = payload

        if terminal is None:
            raise RuntimeError("openJiuwen Native turn produced no terminal event.")
        if terminal.kind is not TurnEventKind.FINISHED:
            detail = getattr(terminal.result, "error", None)
            raise RuntimeError(f"openJiuwen Native turn ended as {terminal.kind}: {detail}")

        text = _final_text(terminal.result)
        if not text.strip():
            raise RuntimeError("openJiuwen Native returned an empty response.")

        elapsed = time.monotonic() - started
        print(
            f"[Tripewise ✅ openJiuwen Native]: task={task!r} model={model} "
            f"finished in {elapsed:.1f}s ({len(text)} chars)"
        )
        if settings.verbose_logs:
            print(f"[Tripewise ← openJiuwen Native]: {text[:500]}")
        return text
    finally:
        if harness is not None:
            try:
                await harness.stop()
            except Exception:
                pass
        shutil.rmtree(workdir, ignore_errors=True)


async def call_openjiuwen(system_prompt: str, user_message: str, task: str) -> str:
    """Run one Quick Planning turn and return its text response.

    On Render/small hosts (TRIPWISE_QUICK_LITE=1 or RENDER env) this calls the
    model API directly with httpx to stay well under the 512 MB free memory limit.
    Otherwise it runs the full in-process openJiuwen Native SDK agent.
    """
    if _quick_lite_enabled():
        parts: list[str] = []
        async for piece in _stream_lite_model(system_prompt, user_message, task):
            parts.append(piece)
        text = "".join(parts)
        if not text.strip():
            raise _LiteModelError("provider_error", "The model returned an empty response.")
        return text
    return await _run_native_turn(system_prompt, user_message, task)


async def stream_openjiuwen(system_prompt: str, user_message: str, task: str):
    """Yield SSE-style event dicts around one Quick Planning turn."""
    lite = _quick_lite_enabled()
    mode_label = "Quick Planning lite" if lite else "openJiuwen Native"
    print(f"[Tripewise → {mode_label}]: Starting agent task={task!r}")
    yield {"event": "chat.processing_status", "payload": {"is_processing": True}}
    yield {
        "event": "chat.agent_call",
        "payload": {
            "agent_call": {
                "name": "quick_planning_agent" if lite else "openjiuwen_native_agent",
                "arguments": f"task={task}",
            }
        },
    }

    try:
        if lite:
            parts: list[str] = []
            async for piece in _stream_lite_model(system_prompt, user_message, task):
                parts.append(piece)
                yield {"event": "chat.delta", "payload": {"content": piece}}
            text = "".join(parts)
            if not text.strip():
                raise _LiteModelError("provider_error", "The model returned an empty response.")
        else:
            text = await _run_native_turn(system_prompt, user_message, task)
        yield {
            "event": "chat.agent_result",
            "payload": {"agent_name": "openjiuwen_native_agent", "result": text},
        }
        yield {"event": "chat.processing_status", "payload": {"is_processing": False}}
        yield {"event": "chat.final", "payload": {"content": text}}
        yield {"_type": "done", "data": text}
    except TimeoutError:
        msg = f"Quick Planning timeout after {settings.ws_timeout}s"
        print(f"[Tripewise ❌ {mode_label}]: {msg}")
        yield {"_type": "error", "code": "planning_timeout", "message": msg}
    except _LiteModelError as exc:
        print(f"[Tripewise ❌ {mode_label}]: {exc.code}: {exc}")
        yield {"_type": "error", "code": exc.code, "message": str(exc)}
    except Exception as exc:
        msg = str(exc) or f"openJiuwen Native error: {type(exc).__name__}"
        print(f"[Tripewise ❌ {mode_label}]: {msg}")
        low = msg.lower()
        code = ""
        if "no model api key" in low:
            code = "missing_key"
        elif "sdk is not installed" in low:
            code = "sdk_missing"
        err = {"_type": "error", "message": msg}
        if code:
            err["code"] = code
        yield err
