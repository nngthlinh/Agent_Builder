"""LiteLLM adapter for running Agent Builder experts on Google Colab or Jupyter."""

from __future__ import annotations

import json
import os
import time
from typing import Any, Callable, Dict, List, Optional

from .core import get_active_telemetry


def load_colab_secret(env_var: str) -> Optional[str]:
    """Read an API key from environment variables or Google Colab userdata if available."""
    if os.environ.get(env_var):
        val = os.environ[env_var].strip()
        os.environ[env_var] = val
        return val
    try:
        from google.colab import userdata  # type: ignore

        value = userdata.get(env_var)
        if value:
            value = value.strip()
            os.environ[env_var] = value
            return value
    except Exception:
        pass
    return None


def _build_system_prompt(prompt_payload: Dict[str, Any]) -> str:
    goals_text = "\n".join(
        f"{g['priority']}. {g['name']}: {g['description']}"
        for g in prompt_payload.get("goals", [])
    )
    return (
        f"Agent: {prompt_payload.get('agent')}\n"
        f"Environment: {prompt_payload.get('environment')}\n\n"
        f"{prompt_payload.get('persona', '')}\n\n"
        f"Goals:\n{goals_text}"
    ).strip()


_COMPACTABLE_READ_TOOLS = {
    "read_baseline_file",
    "list_baseline_files",
    "read_shared_artifact",
    "read_all_shared_artifacts",
}

# Core specification artifacts that must NEVER be truncated out of coding/QA/QC context
# unless superseded by a newer read of the exact same artifact key.
_PINNED_ARTIFACT_KEYS = {
    "game_architecture_spec",
    "acceptance_test_spec",
    "language_design",
    "tdd_test_report",
}


def _extract_read_artifact_key(item: Dict[str, Any]) -> Optional[str]:
    if item.get("tool") != "read_shared_artifact":
        return None
    content = item.get("content")
    if not isinstance(content, dict):
        return None
    inner = content.get("result")
    if isinstance(inner, dict) and isinstance(inner.get("artifact_key"), str):
        return inner["artifact_key"]
    return None


def _build_messages(prompt_payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": _build_system_prompt(prompt_payload)}
    ]
    memory = prompt_payload.get("memory", [])
    tool_result_indices = [
        idx for idx, item in enumerate(memory) if item.get("type") == "tool_result"
    ]
    recent_tool_cutoff = tool_result_indices[-4] if len(tool_result_indices) > 4 else -1
    read_all_indices = [
        idx
        for idx, item in enumerate(memory)
        if item.get("type") == "tool_result"
        and item.get("tool") == "read_all_shared_artifacts"
    ]
    latest_read_all_idx = read_all_indices[-1] if read_all_indices else -1

    latest_idx_by_artifact: Dict[str, int] = {}
    for idx, item in enumerate(memory):
        if item.get("type") == "tool_result":
            akey = _extract_read_artifact_key(item)
            if akey:
                latest_idx_by_artifact[akey] = idx

    for idx, item in enumerate(memory):
        item_type = item.get("type")
        if item_type == "user":
            messages.append({"role": "user", "content": str(item.get("content", ""))})
        elif item_type == "assistant":
            messages.append({"role": "assistant", "content": str(item.get("content", ""))})
        elif item_type == "tool_result":
            tool_name = item.get("tool")
            serialized = json.dumps(item.get("content"), ensure_ascii=False)
            akey = _extract_read_artifact_key(item)
            superseded_by_read_all = (
                latest_read_all_idx > idx
                and tool_name in ("read_shared_artifact", "read_all_shared_artifacts")
            )
            superseded_same_key = bool(akey and latest_idx_by_artifact.get(akey, idx) > idx)
            is_pinned_latest = (
                (akey in _PINNED_ARTIFACT_KEYS and not superseded_same_key and not superseded_by_read_all)
                or (tool_name == "read_all_shared_artifacts" and idx == latest_read_all_idx)
            )
            if (
                not is_pinned_latest
                and (superseded_by_read_all or superseded_same_key or idx < recent_tool_cutoff)
                and tool_name in _COMPACTABLE_READ_TOOLS
                and len(serialized) > 800
            ):
                serialized = (
                    serialized[:400]
                    + f"... [compacted {len(serialized)} chars from earlier turn]"
                )
            messages.append(
                {
                    "role": "user",
                    "content": f"[Tool '{tool_name}' result]: {serialized}",
                }
            )
        elif item_type in ("error", "status"):
            messages.append(
                {
                    "role": "user",
                    "content": f"[{item_type.upper()}]: {item.get('content', '')}",
                }
            )
    return messages


def _build_litellm_tools(available_tools: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t["description"],
                "parameters": t["parameters"],
            },
        }
        for t in available_tools
    ]


DEFAULT_MAX_OUTPUT_TOKENS = 8192
_NEMOTRON_SUPER_VL = "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b"


class _CodingOutputLimit(RuntimeError):
    """Retrying the same generation budget will not recover a truncated answer."""


def make_litellm_responder(
    model: str = "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b",
    temperature: float = 0.2,
    timeout: float = 120.0,
    max_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS,
    api_base: Optional[str] = None,
    api_key: Optional[str] = None,
    _is_fallback: bool = False,
) -> Callable[[Dict[str, Any]], Dict[str, Any]]:
    """Create a `generate_response` callable powered by `litellm.completion`."""

    def generate_response(prompt_payload: Dict[str, Any]) -> Dict[str, Any]:
        try:
            import litellm  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "litellm is not installed. In Colab run: !pip install -q litellm"
            ) from exc

        litellm.suppress_debug_info = True
        agent_name = str(prompt_payload.get("agent", "agent"))
        messages = _build_messages(prompt_payload)
        tools = _build_litellm_tools(prompt_payload.get("available_tools", []))

        remaining_budget = prompt_payload.get("remaining_timeout_seconds")
        effective_timeout = float(timeout)
        if isinstance(remaining_budget, (int, float)):
            effective_timeout = max(5.0, min(effective_timeout, float(remaining_budget)))

        kwargs: Dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "timeout": effective_timeout,
            "num_retries": 0,
        }
        if max_tokens and max_tokens > 0:
            kwargs["max_tokens"] = int(max_tokens)
        is_nemotron_super = model == _NEMOTRON_SUPER_VL
        if is_nemotron_super:
            # NIM shares the completion budget between reasoning (<think>) and tool arguments.
            # Disable thinking across all pipeline agents on Nemotron Super so qa_agent,
            # ai_engineer, and coding_agent never burn 8k+ tokens before emitting tool_calls.
            kwargs["extra_body"] = {"chat_template_kwargs": {"enable_thinking": False}}
            if max_tokens == DEFAULT_MAX_OUTPUT_TOKENS:
                kwargs["max_tokens"] = 16384
        if api_base:
            kwargs["api_base"] = api_base
        if api_key:
            kwargs["api_key"] = api_key
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        telemetry = get_active_telemetry()
        t0 = time.monotonic()
        stream_deadline = t0 + effective_timeout + 120.0
        if isinstance(remaining_budget, (int, float)):
            stream_deadline = min(stream_deadline, t0 + max(10.0, float(remaining_budget)))

        def _complete(call_kwargs: Dict[str, Any]) -> Any:
            if prompt_payload.get("_retry_without_stream"):
                return litellm.completion(**call_kwargs, stream=False)
            stream_resp = litellm.completion(**call_kwargs, stream=True)
            chunks = []
            for chunk in stream_resp:
                chunks.append(chunk)
                if time.monotonic() >= stream_deadline:
                    raise TimeoutError(
                        f"Stream exceeded deadline ({round(time.monotonic() - t0, 1)}s)"
                    )
            return litellm.stream_chunk_builder(chunks, messages=messages) if chunks else None

        try:
            try:
                response = _complete(kwargs)
            except Exception as first_exc:
                if "max_tokens" in str(first_exc).lower() and "max_tokens" in kwargs:
                    kwargs["max_tokens"] = min(4096, int(kwargs["max_tokens"]))
                    response = _complete(kwargs)
                else:
                    raise
            if not getattr(response, "choices", None):
                raise RuntimeError("Empty completion response (no choices)")
            choice0 = response.choices[0]
            finish_reason = getattr(choice0, "finish_reason", None)
            message = getattr(choice0, "message", None)
            tool_calls = getattr(message, "tool_calls", None)
            if agent_name in ("coding_agent", "qa_agent"):
                usage = getattr(response, "usage", None)
                print(
                    f"[{agent_name}] {model} finish_reason={finish_reason!r} "
                    f"max_tokens={kwargs.get('max_tokens', 'default')} "
                    f"completion_tokens={getattr(usage, 'completion_tokens', None)} "
                    f"tool_calls={len(tool_calls or [])} "
                    f"names={[getattr(getattr(c, 'function', None), 'name', '?') for c in tool_calls or []]} "
                    f"elapsed={time.monotonic() - t0:.1f}s",
                    flush=True,
                )
            if is_nemotron_super and finish_reason == "length" and not tool_calls:
                raise _CodingOutputLimit("Output token limit reached (finish_reason='length')")
            if not tool_calls and not str(getattr(message, "content", None) or "").strip():
                raise RuntimeError(f"Empty completion response (finish_reason={finish_reason!r})")
        except Exception as exc:
            latency_ms = round((time.monotonic() - t0) * 1000.0, 1)
            if telemetry is not None:
                telemetry.record(
                    "llm_call",
                    agent=agent_name,
                    model=model,
                    is_fallback=_is_fallback,
                    latency_ms=latency_ms,
                    ok=False,
                    error=f"{type(exc).__name__}: {str(exc)[:160]}",
                    requested_tools=[],
                    executed_tools=[],
                    dropped_tool_count=0,
                )
            raise

        latency_ms = round((time.monotonic() - t0) * 1000.0, 1)
        if tool_calls:
            requested_tools = [
                getattr(getattr(tc, "function", None), "name", None) or "unknown"
                for tc in tool_calls
            ]
            parsed_calls: List[Dict[str, Any]] = []
            for tc in tool_calls:
                fn_name = getattr(getattr(tc, "function", None), "name", None) or ""
                raw_args = getattr(getattr(tc, "function", None), "arguments", None) or "{}"
                if isinstance(raw_args, dict):
                    parsed_calls.append({"tool": fn_name, "args": raw_args})
                    continue
                try:
                    decoded = json.loads(raw_args)
                    if not isinstance(decoded, dict):
                        parsed_calls.append(
                            {
                                "tool": fn_name,
                                "args": {},
                                "tool_parse_error": (
                                    f"Tool '{fn_name}' arguments must decode to a JSON object, "
                                    f"got {type(decoded).__name__}."
                                ),
                            }
                        )
                    else:
                        parsed_calls.append({"tool": fn_name, "args": decoded})
                except json.JSONDecodeError as exc:
                    parsed_calls.append(
                        {
                            "tool": fn_name,
                            "args": {},
                            "tool_parse_error": (
                                f"Malformed or truncated JSON arguments for tool '{fn_name}' "
                                f"({exc.msg} at char {exc.pos} of {len(raw_args)} chars, "
                                f"finish_reason={finish_reason!r}). "
                                "Your tool-call JSON was cut off or had unescaped quotes/newlines. "
                                "Retry immediately with a more compact payload and valid JSON escaping."
                            ),
                        }
                    )

            first = parsed_calls[0]
            if telemetry is not None:
                telemetry.record(
                    "llm_call",
                    agent=agent_name,
                    model=model,
                    is_fallback=_is_fallback,
                    latency_ms=latency_ms,
                    ok=True,
                    requested_tools=requested_tools,
                    executed_tools=requested_tools,
                    dropped_tool_count=0,
                )
            out: Dict[str, Any] = {
                "tool": first["tool"],
                "args": first["args"],
                "tool_calls": parsed_calls,
            }
            if "tool_parse_error" in first:
                out["tool_parse_error"] = first["tool_parse_error"]
            return out

        if telemetry is not None:
            telemetry.record(
                "llm_call",
                agent=agent_name,
                model=model,
                is_fallback=_is_fallback,
                latency_ms=latency_ms,
                ok=True,
                requested_tools=[],
                executed_tools=[],
                dropped_tool_count=0,
            )
        return {"content": getattr(message, "content", "") or ""}

    return generate_response


def make_fcc_litellm_responder(
    provider: str = "nvidia",
    model: Optional[str] = None,
    fcc_base_url: Optional[str] = "http://127.0.0.1:8082/v1",
    api_base: Optional[str] = None,
    fallback_providers: Optional[List[tuple[str, str]]] = None,
    temperature: float = 0.2,
    timeout: float = 120.0,
    fallback_timeout: float = 120.0,
    max_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS,
) -> Callable[[Dict[str, Any]], Dict[str, Any]]:
    """Create a LiteLLM responder supporting NVIDIA NIM, Anthropic/3rd-party, and OpenRouter.

    - If `fcc_base_url` is set (default `http://127.0.0.1:8082/v1`), routes via the local
      FCC OpenAI-compatible server using the selected Colab Secret.
    - If `fcc_base_url` is None, calls LiteLLM provider endpoints directly (using `api_base`
      if provided, e.g. `https://api.nghimmo.com` for Claude) with optional 429/5xx fallback.
    """
    secret_map = {
        "nvidia": "NVIDIA_NIM_API_KEY",
        "anthropic": "ANTHROPIC_API_KEY",
        "openrouter": "OPENROUTER_API_KEY",
    }
    default_models = {
        "nvidia": "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b",
        "anthropic": "anthropic/nghi/claude-sonnet-5.5",
        "openrouter": "openrouter/openrouter/free",
    }

    primary_secret = secret_map.get(provider, "NVIDIA_NIM_API_KEY")
    primary_key = load_colab_secret(primary_secret)
    primary_model = model or default_models.get(provider, "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b")

    if fcc_base_url:
        # Local FCC proxy speaks OpenAI-compatible /v1
        fcc_model = primary_model if primary_model.startswith("openai/") else f"openai/{primary_model}"
        return make_litellm_responder(
            model=fcc_model,
            temperature=temperature,
            timeout=timeout,
            max_tokens=max_tokens,
            api_base=fcc_base_url,
            api_key=primary_key or "fcc-local",
        )

    primary_fn = make_litellm_responder(
        model=primary_model,
        temperature=temperature,
        timeout=timeout,
        max_tokens=max_tokens,
        api_base=api_base,
        api_key=primary_key,
    )
    fallback_fns: List[tuple[str, Callable[[Dict[str, Any]], Dict[str, Any]]]] = []
    fb_timeout = max(30.0, float(fallback_timeout))
    for idx, (fb_provider, fb_model) in enumerate(fallback_providers or []):
        fb_key = load_colab_secret(secret_map.get(fb_provider, ""))
        if fb_key:
            # Cap secondary/last-resort free fallbacks (e.g. OpenRouter free) so they cannot stall a subagent.
            this_fb_timeout = fb_timeout if idx == 0 else min(fb_timeout, 60.0)
            fallback_fns.append(
                (
                    fb_model,
                    make_litellm_responder(
                        model=fb_model,
                        temperature=temperature,
                        timeout=this_fb_timeout,
                        max_tokens=max_tokens,
                        api_key=fb_key,
                        _is_fallback=True,
                    ),
                )
            )

    def _is_empty_response(res: Dict[str, Any]) -> bool:
        return not res.get("tool") and not str(res.get("content", "")).strip()

    def generate_with_fallback(prompt_payload: Dict[str, Any]) -> Dict[str, Any]:
        agent_name = prompt_payload.get("agent", "agent")
        last_exc: Optional[Exception] = None
        max_attempts = 4
        initial_budget = prompt_payload.get("remaining_timeout_seconds")
        call_deadline = (
            time.monotonic() + float(initial_budget)
            if isinstance(initial_budget, (int, float))
            else None
        )

        def _payload_with_remaining() -> Dict[str, Any]:
            if call_deadline is None:
                return prompt_payload
            updated = dict(prompt_payload)
            updated["remaining_timeout_seconds"] = max(1.0, call_deadline - time.monotonic())
            return updated

        def _budget_exhausted(min_needed_s: float = 10.0) -> bool:
            return call_deadline is not None and (call_deadline - time.monotonic()) < min_needed_s

        retry_without_stream = False
        for attempt in range(max_attempts):
            if attempt > 0 and _budget_exhausted():
                break
            try:
                payload = _payload_with_remaining()
                if retry_without_stream:
                    payload = {**payload, "_retry_without_stream": True}
                res = primary_fn(payload)
                if _is_empty_response(res):
                    raise RuntimeError("Empty completion response (no tool call and blank content)")
                tool_name = res.get("tool") or "reply"
                print(f"[{agent_name}] ({primary_model}) -> {tool_name}", flush=True)
                return res
            except Exception as exc:
                last_exc = exc
                err_str = str(exc)
                short_err = f"{type(exc).__name__}: {err_str[:160]}"
                is_timeout = "timeout" in err_str.lower() or "timeout" in type(exc).__name__.lower()
                is_empty = "empty completion" in err_str.lower()
                output_limit = isinstance(exc, _CodingOutputLimit)
                is_retryable = output_limit or is_timeout or is_empty or any(
                    code in err_str for code in ("429", "500", "502", "503", "504")
                )
                if not is_retryable:
                    print(f"[{agent_name}] ERROR ({primary_model}): {short_err}", flush=True)
                    raise
                # Spend one existing attempt on a full non-streamed response before slow fallbacks.
                if (is_empty and not output_limit and attempt == 0
                        and not _budget_exhausted(min_needed_s=20.0)):
                    retry_without_stream = True
                    print(f"[{agent_name}] {short_err}. Retrying {primary_model} without streaming.", flush=True)
                    continue
                retry_without_stream = False
                if fallback_fns and not _budget_exhausted():
                    print(f"[{agent_name}] {primary_model} failed ({short_err}), trying {len(fallback_fns)} fallback(s)...", flush=True)
                    for fb_model, fb_fn in fallback_fns:
                        if _budget_exhausted():
                            print(f"[{agent_name}] Skipping remaining fallback ({fb_model}): agent timeout budget nearly exhausted.", flush=True)
                            break
                        try:
                            res = fb_fn(_payload_with_remaining())
                            if _is_empty_response(res):
                                raise RuntimeError("Empty completion response from fallback")
                            print(f"[{agent_name}] (fallback: {fb_model}) -> {res.get('tool') or 'reply'}", flush=True)
                            return res
                        except Exception as fb_exc:
                            last_exc = fb_exc
                            print(f"[{agent_name}] fallback ({fb_model}) failed ({type(fb_exc).__name__}: {str(fb_exc)[:120]})", flush=True)
                            continue
                # Changing stream mode does not change the token limit. Try fallbacks once.
                if output_limit:
                    break
                # Avoid burning multiple minutes retrying slow timeouts after primary + fallbacks already failed
                if is_timeout and (fallback_fns or attempt >= 1):
                    break
                if _budget_exhausted(min_needed_s=20.0):
                    break
                if attempt < max_attempts - 1:
                    wait_s = 10 * (attempt + 1)
                    print(f"[{agent_name}] Rate-limit/transient error ({short_err}); retrying in {wait_s}s...", flush=True)
                    time.sleep(wait_s)
        assert last_exc is not None
        raise last_exc

    return generate_with_fallback


DEFAULT_CLAUDE_API_BASE = "https://api.nghimmo.com"

DEFAULT_NVIDIA_AGENT_MODELS: Dict[str, str] = {
    "research_major": "nvidia_nim/z-ai/glm-5.3-flash",
    "ai_language_engineer": "nvidia_nim/moonshotai/kimi-k3.1-pro",
    "coding_agent": "nvidia_nim/moonshotai/kimi-k3.1-pro",
    "qa_agent": "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b",
    "team_coordinator": "nvidia_nim/z-ai/glm-5.3-flash",
    "domain_architect": "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b",
    "ai_engineer": "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b",
    "qc_spec_reviewer": "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b",
    "qc_gatekeeper": "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b",
}

DEFAULT_HYBRID_AGENT_MODELS: Dict[str, str] = {
    # NVIDIA Free — 5 agents
    "research_major": "nvidia_nim/z-ai/glm-5.3-flash",
    "ai_language_engineer": "nvidia_nim/moonshotai/kimi-k3.1-pro",
    "coding_agent": "nvidia_nim/moonshotai/kimi-k3.1-pro",
    "qa_agent": "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b",
    "team_coordinator": "nvidia_nim/z-ai/glm-5.3-flash",
    # Claude Sonnet 5.5 — 3 agents
    "domain_architect": "anthropic/nghi/claude-sonnet-5.5",
    "ai_engineer": "anthropic/nghi/claude-sonnet-5.5",
    "qc_spec_reviewer": "anthropic/nghi/claude-sonnet-5.5",
    # qc_gatekeeper: defaults to NVIDIA Free, escalates to Claude Opus 5.5 when complex
    "qc_gatekeeper": "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b",
}


def _infer_provider(model_id: str, default_provider: str) -> str:
    if model_id.startswith("anthropic/"):
        return "anthropic"
    if model_id.startswith("nvidia_nim/"):
        return "nvidia"
    if model_id.startswith("openrouter/"):
        return "openrouter"
    return default_provider


def _is_complex_gatekeeper_payload(prompt_payload: Dict[str, Any]) -> bool:
    """Detect real failure/escalation signals without false-positives on domain prose."""
    memory = prompt_payload.get("memory", [])
    for item in memory:
        item_type = item.get("type")
        if item_type == "error":
            return True
        if item_type == "tool_result":
            content = item.get("content")
            if isinstance(content, dict) and content.get("tool_executed") is False:
                return True

    if prompt_payload.get("agent") != "qc_gatekeeper":
        return False

    mem_text = "\n".join(
        json.dumps(item, ensure_ascii=False, default=str) for item in memory
    ).lower()
    return any(
        marker in mem_text
        for marker in ('"passed": false', '"status": "fail"', '"verdict": "fail"')
    )


def make_escalating_responder(
    default_fn: Callable[[Dict[str, Any]], Dict[str, Any]],
    escalate_fn: Callable[[Dict[str, Any]], Dict[str, Any]],
    should_escalate: Optional[Callable[[Dict[str, Any]], bool]] = None,
    escalate_label: str = "Claude Opus 5.5",
) -> Callable[[Dict[str, Any]], Dict[str, Any]]:
    """Wrap a default responder so complex cases escalate to a stronger model."""
    predicate = should_escalate or _is_complex_gatekeeper_payload

    def respond(prompt_payload: Dict[str, Any]) -> Dict[str, Any]:
        agent_name = prompt_payload.get("agent", "agent")
        if predicate(prompt_payload):
            print(f"[{agent_name}] Complex case detected -> escalating to {escalate_label}", flush=True)
            return escalate_fn(prompt_payload)

        try:
            res = default_fn(prompt_payload)
        except Exception as exc:
            print(
                f"[{agent_name}] Default model failed ({type(exc).__name__}) -> escalating to {escalate_label}",
                flush=True,
            )
            return escalate_fn(prompt_payload)

        tool_name = res.get("tool")
        args = res.get("args")
        content = str(res.get("content", "") or "")
        wants_escalation = (
            (isinstance(args, dict) and (args.get("escalate") or args.get("needs_opus")))
            or "escalate" in content.lower()
            or (not tool_name and not content.strip())
        )
        if wants_escalation:
            print(f"[{agent_name}] Default model requested escalation/empty output -> {escalate_label}", flush=True)
            return escalate_fn(prompt_payload)
        return res

    return respond


def build_agent_responders(
    model_map: Dict[str, str],
    provider: str = "nvidia",
    fcc_base_url: Optional[str] = None,
    claude_api_base: str = DEFAULT_CLAUDE_API_BASE,
    fallback_providers: Optional[List[tuple[str, str]]] = None,
    agent_fallbacks: Optional[Dict[str, List[tuple[str, str]]]] = None,
    agent_escalations: Optional[Dict[str, str]] = None,
    temperature: float = 0.2,
    timeout: float = 120.0,
    fallback_timeout: float = 120.0,
    max_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS,
    gatekeeper_escalation_model: Optional[str] = "anthropic/nghi/claude-opus-5.5",
) -> Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]]:
    """Build per-agent responder callables from a static ``agent_name -> model`` map.

    Automatically infers provider (NVIDIA NIM vs Anthropic/3rd-party vs OpenRouter) from
    model ID prefixes and wraps agents with per-agent or gatekeeper escalation when configured.
    """
    cache: Dict[tuple[str, tuple[tuple[str, str], ...]], Callable[[Dict[str, Any]], Dict[str, Any]]] = {}
    responders: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {}

    def _get_responder(
        model_id: str,
        fb_override: Optional[List[tuple[str, str]]] = None,
    ) -> Callable[[Dict[str, Any]], Dict[str, Any]]:
        inferred_provider = _infer_provider(model_id, provider)
        if fb_override is not None:
            fb: Optional[List[tuple[str, str]]] = fb_override
        else:
            # Keep OpenRouter fallback for NVIDIA Free models; avoid downgrading Claude tasks to free tier
            fb = fallback_providers if inferred_provider == "nvidia" else None

        cache_key = (model_id, tuple(fb or ()))
        if cache_key not in cache:
            api_base = claude_api_base if inferred_provider == "anthropic" else None
            cache[cache_key] = make_fcc_litellm_responder(
                provider=inferred_provider,
                model=model_id,
                fcc_base_url=fcc_base_url,
                api_base=api_base,
                fallback_providers=fb,
                temperature=temperature,
                timeout=timeout,
                fallback_timeout=fallback_timeout,
                max_tokens=max_tokens,
            )
        return cache[cache_key]

    has_anthropic = bool(load_colab_secret("ANTHROPIC_API_KEY"))
    for agent_name, model_id in model_map.items():
        fb_override = agent_fallbacks.get(agent_name) if agent_fallbacks else None
        base_fn = _get_responder(model_id, fb_override=fb_override)
        esc_model: Optional[str] = None
        if agent_escalations is not None:
            esc_model = agent_escalations.get(agent_name)
        elif agent_name == "qc_gatekeeper":
            esc_model = gatekeeper_escalation_model

        if esc_model and esc_model != model_id and has_anthropic:
            esc_fn = _get_responder(esc_model)
            responders[agent_name] = make_escalating_responder(
                base_fn,
                esc_fn,
                escalate_label=esc_model,
            )
        else:
            responders[agent_name] = base_fn
    return responders
