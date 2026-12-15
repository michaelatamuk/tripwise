"""openJiuwen Native backend.

Runs an openJiuwen agent in-process through the ``openjiuwen`` Python SDK
(DeepAgent harness + model client). No external webhook or agent-studio server
is required. This mirrors the native harness pattern used by openJiuwen Works.
"""

from __future__ import annotations

import asyncio
import os
import shutil
import tempfile
import time
from typing import Any

from config import settings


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
    """Run one in-process openJiuwen Native turn and return its text response."""
    return await _run_native_turn(system_prompt, user_message, task)


async def stream_openjiuwen(system_prompt: str, user_message: str, task: str):
    """Yield SSE-style event dicts around the in-process openJiuwen Native turn."""
    print(f"[Tripewise → openJiuwen Native]: Starting in-process agent task={task!r}")
    yield {"event": "chat.processing_status", "payload": {"is_processing": True}}
    yield {
        "event": "chat.agent_call",
        "payload": {
            "agent_call": {
                "name": "openjiuwen_native_agent",
                "arguments": f"task={task}",
            }
        },
    }

    try:
        text = await _run_native_turn(system_prompt, user_message, task)
        yield {
            "event": "chat.agent_result",
            "payload": {"agent_name": "openjiuwen_native_agent", "result": text},
        }
        yield {"event": "chat.processing_status", "payload": {"is_processing": False}}
        yield {"event": "chat.final", "payload": {"content": text}}
        yield {"_type": "done", "data": text}
    except TimeoutError:
        msg = f"openJiuwen Native timeout after {settings.ws_timeout}s"
        print(f"[Tripewise ❌ openJiuwen Native]: {msg}")
        yield {"_type": "error", "code": "planning_timeout", "message": msg}
    except Exception as exc:
        msg = str(exc) or f"openJiuwen Native error: {type(exc).__name__}"
        print(f"[Tripewise ❌ openJiuwen Native]: {msg}")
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
