"""LiteLLM adapter for running Agent Builder experts on Google Colab or Jupyter."""

from __future__ import annotations

import json
import os
import time
from typing import Any, Callable, Dict, List, Optional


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


def _build_messages(prompt_payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": _build_system_prompt(prompt_payload)}
    ]
    for item in prompt_payload.get("memory", []):
        item_type = item.get("type")
        if item_type == "user":
            messages.append({"role": "user", "content": str(item.get("content", ""))})
        elif item_type == "assistant":
            messages.append({"role": "assistant", "content": str(item.get("content", ""))})
        elif item_type == "tool_result":
            messages.append(
                {
                    "role": "user",
                    "content": f"[Tool '{item.get('tool')}' result]: {json.dumps(item.get('content'), ensure_ascii=False)}",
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


def make_litellm_responder(
    model: str = "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b",
    temperature: float = 0.2,
    timeout: float = 120.0,
    api_base: Optional[str] = None,
    api_key: Optional[str] = None,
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
        messages = _build_messages(prompt_payload)
        tools = _build_litellm_tools(prompt_payload.get("available_tools", []))

        kwargs: Dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "timeout": timeout,
        }
        if api_base:
            kwargs["api_base"] = api_base
        if api_key:
            kwargs["api_key"] = api_key
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        response = litellm.completion(**kwargs)
        message = response.choices[0].message

        tool_calls = getattr(message, "tool_calls", None)
        if tool_calls:
            call = tool_calls[0]
            raw_args = call.function.arguments or "{}"
            try:
                parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            except json.JSONDecodeError:
                parsed_args = {}
            return {
                "tool": call.function.name,
                "args": parsed_args,
            }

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
            api_base=fcc_base_url,
            api_key=primary_key or "fcc-local",
        )

    primary_fn = make_litellm_responder(
        model=primary_model,
        temperature=temperature,
        timeout=timeout,
        api_base=api_base,
        api_key=primary_key,
    )
    fallback_fns: List[Callable[[Dict[str, Any]], Dict[str, Any]]] = []
    for fb_provider, fb_model in fallback_providers or []:
        fb_key = load_colab_secret(secret_map.get(fb_provider, ""))
        if fb_key:
            fallback_fns.append(
                make_litellm_responder(
                    model=fb_model,
                    temperature=temperature,
                    timeout=timeout,
                    api_key=fb_key,
                )
            )

    def generate_with_fallback(prompt_payload: Dict[str, Any]) -> Dict[str, Any]:
        agent_name = prompt_payload.get("agent", "agent")
        last_exc: Optional[Exception] = None
        for attempt in range(4):
            try:
                res = primary_fn(prompt_payload)
                tool_name = res.get("tool") or "reply"
                print(f"[{agent_name}] ({primary_model}) -> {tool_name}", flush=True)
                return res
            except Exception as exc:
                last_exc = exc
                err_str = str(exc)
                short_err = f"{type(exc).__name__}: {err_str[:160]}"
                is_retryable = any(code in err_str for code in ("429", "500", "502", "503", "504", "timeout", "Timeout"))
                if not is_retryable:
                    print(f"[{agent_name}] ERROR ({primary_model}): {short_err}", flush=True)
                    raise
                if fallback_fns:
                    print(f"[{agent_name}] {primary_model} failed ({type(exc).__name__}), trying fallback...", flush=True)
                    for fb_fn in fallback_fns:
                        try:
                            res = fb_fn(prompt_payload)
                            print(f"[{agent_name}] (fallback) -> {res.get('tool') or 'reply'}", flush=True)
                            return res
                        except Exception as fb_exc:
                            last_exc = fb_exc
                            continue
                if attempt < 3:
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
    """Detect complexity signals (e.g., qc_spec_reviewer fail/contradiction or escalation flag)."""
    text_parts: List[str] = [str(prompt_payload.get("user_input", ""))]
    for item in prompt_payload.get("memory", []):
        text_parts.append(json.dumps(item, ensure_ascii=False, default=str))
    combined = "\n".join(text_parts).lower()
    complexity_markers = (
        '"passed": false',
        '"status": "fail"',
        "qc_spec_reviewer",
        "contradict",
        "escalate",
        "verdict: fail",
        "fail",
        "rejected",
    )
    # Trigger escalation if qc_spec_reviewer failed/contradicted or explicit escalate is requested
    has_spec_issue = ("fail" in combined or "contradict" in combined or "rejected" in combined) and (
        "qc_spec" in combined or "spec" in combined or "audit" in combined
    )
    return has_spec_issue or any(
        marker in combined for marker in ('"passed": false', '"status": "fail"', "escalate")
    )


def make_escalating_responder(
    default_fn: Callable[[Dict[str, Any]], Dict[str, Any]],
    escalate_fn: Callable[[Dict[str, Any]], Dict[str, Any]],
    should_escalate: Optional[Callable[[Dict[str, Any]], bool]] = None,
) -> Callable[[Dict[str, Any]], Dict[str, Any]]:
    """Wrap a default responder so complex cases escalate to a stronger model."""
    predicate = should_escalate or _is_complex_gatekeeper_payload

    def respond(prompt_payload: Dict[str, Any]) -> Dict[str, Any]:
        agent_name = prompt_payload.get("agent", "agent")
        if predicate(prompt_payload):
            print(f"[{agent_name}] Complex case detected -> escalating to Claude Opus 5.5", flush=True)
            return escalate_fn(prompt_payload)

        try:
            res = default_fn(prompt_payload)
        except Exception as exc:
            print(
                f"[{agent_name}] Default model failed ({type(exc).__name__}) -> escalating to Claude Opus 5.5",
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
            print(f"[{agent_name}] Default model requested escalation/empty output -> Claude Opus 5.5", flush=True)
            return escalate_fn(prompt_payload)
        return res

    return respond


def build_agent_responders(
    model_map: Dict[str, str],
    provider: str = "nvidia",
    fcc_base_url: Optional[str] = None,
    claude_api_base: str = DEFAULT_CLAUDE_API_BASE,
    fallback_providers: Optional[List[tuple[str, str]]] = None,
    temperature: float = 0.2,
    timeout: float = 120.0,
    gatekeeper_escalation_model: Optional[str] = "anthropic/nghi/claude-opus-5.5",
) -> Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]]:
    """Build per-agent responder callables from a static ``agent_name -> model`` map.

    Automatically infers provider (NVIDIA NIM vs Anthropic/3rd-party vs OpenRouter) from
    model ID prefixes and wraps ``qc_gatekeeper`` with Opus escalation when configured.
    """
    cache: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {}
    responders: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {}

    def _get_responder(model_id: str) -> Callable[[Dict[str, Any]], Dict[str, Any]]:
        if model_id not in cache:
            inferred_provider = _infer_provider(model_id, provider)
            api_base = claude_api_base if inferred_provider == "anthropic" else None
            # Keep OpenRouter fallback for NVIDIA Free models; avoid downgrading Claude tasks to free tier
            fb = fallback_providers if inferred_provider == "nvidia" else None
            cache[model_id] = make_fcc_litellm_responder(
                provider=inferred_provider,
                model=model_id,
                fcc_base_url=fcc_base_url,
                api_base=api_base,
                fallback_providers=fb,
                temperature=temperature,
                timeout=timeout,
            )
        return cache[model_id]

    for agent_name, model_id in model_map.items():
        base_fn = _get_responder(model_id)
        if (
            agent_name == "qc_gatekeeper"
            and gatekeeper_escalation_model
            and gatekeeper_escalation_model != model_id
            and load_colab_secret("ANTHROPIC_API_KEY")
        ):
            opus_fn = _get_responder(gatekeeper_escalation_model)
            responders[agent_name] = make_escalating_responder(base_fn, opus_fn)
        else:
            responders[agent_name] = base_fn
    return responders
