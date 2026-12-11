"""LiteLLM adapter for running Agent Builder experts on Google Colab or Jupyter."""

from __future__ import annotations

import json
import os
from typing import Any, Callable, Dict, List, Optional


def load_colab_secret(env_var: str) -> Optional[str]:
    """Read an API key from environment variables or Google Colab userdata if available."""
    if os.environ.get(env_var):
        return os.environ[env_var]
    try:
        from google.colab import userdata  # type: ignore

        value = userdata.get(env_var)
        if value:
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
    model: str = "nvidia_nim/meta/llama-3.1-70b-instruct",
    temperature: float = 0.2,
    timeout: float = 60.0,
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
    fallback_providers: Optional[List[tuple[str, str]]] = None,
    temperature: float = 0.2,
    timeout: float = 60.0,
) -> Callable[[Dict[str, Any]], Dict[str, Any]]:
    """Create a LiteLLM responder matching the Colab FCC setup (NVIDIA NIM / OpenRouter).

    - If `fcc_base_url` is set (default `http://127.0.0.1:8082/v1`), routes via the local
      FCC OpenAI-compatible server using the selected Colab Secret.
    - If `fcc_base_url` is None, calls LiteLLM provider endpoints directly with optional
      429/5xx fallback across `fallback_providers`.
    """
    secret_map = {
        "nvidia": "NVIDIA_NIM_API_KEY",
        "openrouter": "OPENROUTER_API_KEY",
    }
    default_models = {
        "nvidia": "nvidia_nim/meta/llama-3.1-70b-instruct",
        "openrouter": "openrouter/openai/gpt-4o-mini",
    }

    primary_secret = secret_map.get(provider, "NVIDIA_NIM_API_KEY")
    primary_key = load_colab_secret(primary_secret)
    primary_model = model or default_models.get(provider, "nvidia_nim/meta/llama-3.1-70b-instruct")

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
        try:
            return primary_fn(prompt_payload)
        except Exception as exc:
            err_str = str(exc)
            is_retryable = any(code in err_str for code in ("429", "500", "502", "503", "504"))
            if is_retryable and fallback_fns:
                for fb_fn in fallback_fns:
                    try:
                        return fb_fn(prompt_payload)
                    except Exception:
                        continue
            raise

    return generate_with_fallback
