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
    model: str = "gemini/gemini-2.5-flash",
    temperature: float = 0.2,
    timeout: float = 60.0,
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
