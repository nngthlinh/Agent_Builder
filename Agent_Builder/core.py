"""Core GAME framework building blocks for Agent Builder.

Implements the Goal, Action, Memory, Environment (GAME) architecture,
decorator-based tool registration (`@tool_register(tags=[...])`),
dependency-injecting `PythonEnvironment`, `Persona` abstraction, and a
sealed `StaticAgentRegistry` that forbids runtime agent creation.
"""

from __future__ import annotations

import contextvars
import inspect
import json
import os
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import sys
from typing import (
    Any,
    Callable,
    Dict,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    Union,
    get_args,
    get_origin,
    get_type_hints,
)

MAX_ITERATIONS_CEILING = 50
DEFAULT_TIMEOUT_SECONDS = 3600.0


class TelemetryCollector:
    """Out-of-band structured telemetry sink.

    Kept strictly outside `Memory` and `shared_state["artifacts"]` so recording
    diagnostic metrics never alters the prompt seen by any LLM agent.
    """

    def __init__(self) -> None:
        self.started_at: str = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self._started_mono: float = time.monotonic()
        self.events: List[Dict[str, Any]] = []

    def record(self, event_type: str, **fields: Any) -> Dict[str, Any]:
        entry: Dict[str, Any] = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "elapsed_s": round(time.monotonic() - self._started_mono, 3),
            "type": event_type,
            **fields,
        }
        self.events.append(entry)
        return entry

    def summary(self) -> Dict[str, Any]:
        llm_calls = [e for e in self.events if e.get("type") == "llm_call"]
        handoffs = [e for e in self.events if e.get("type") == "handoff_end"]
        hitl_events = [e for e in self.events if e.get("type") == "hitl_gate"]
        return {
            "total_events": len(self.events),
            "llm_call_count": len(llm_calls),
            "llm_fallback_count": sum(1 for e in llm_calls if e.get("is_fallback")),
            "llm_error_count": sum(1 for e in llm_calls if not e.get("ok", True)),
            "llm_total_latency_ms": round(sum(float(e.get("latency_ms", 0.0)) for e in llm_calls), 1),
            "dropped_tool_calls_total": sum(int(e.get("dropped_tool_count", 0)) for e in llm_calls),
            "multi_tool_turns": sum(1 for e in llm_calls if len(e.get("requested_tools") or []) > 1),
            "handoff_count": len(handoffs),
            "hitl_total_wait_ms": round(sum(float(e.get("wait_ms", 0.0)) for e in hitl_events), 1),
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "started_at": self.started_at,
            "summary": self.summary(),
            "events": list(self.events),
        }


_ACTIVE_TELEMETRY: contextvars.ContextVar[Optional[TelemetryCollector]] = contextvars.ContextVar(
    "agent_builder_active_telemetry",
    default=None,
)


def get_active_telemetry() -> Optional[TelemetryCollector]:
    """Return the currently bound out-of-band TelemetryCollector, if any."""
    return _ACTIVE_TELEMETRY.get()


class HandoffIntercepted(Exception):
    """Raised by an optional handoff interceptor to halt cleanly before a target call_agent."""

    def __init__(self, agent_name: str, task: str, shared_state: Dict[str, Any]) -> None:
        super().__init__(f"Handoff intercepted before calling '{agent_name}'.")
        self.agent_name = agent_name
        self.task = task
        self.shared_state = shared_state

# Global tool registries populated by @tool_register / @register_tool
TOOLS: Dict[str, Dict[str, Any]] = {}
TOOLS_BY_TAG: Dict[str, List[str]] = {}


def _unwrap_optional(py_type: Any) -> Any:
    """Unwrap Optional[T] / Union[T, None] to T when unambiguous."""
    origin = get_origin(py_type)
    if origin is Union:
        non_none = [arg for arg in get_args(py_type) if arg is not type(None)]
        if len(non_none) == 1:
            return non_none[0]
    return py_type


def _get_json_type(py_type: Any) -> str:
    """Map basic and generic Python types (e.g. Dict[str, Any], List[str]) to JSON Schema types."""
    resolved = _unwrap_optional(py_type)
    origin = get_origin(resolved)
    base = origin if origin is not None else resolved
    if base in (dict, Mapping):
        return "object"
    if base in (list, tuple, set, frozenset, Sequence) and base not in (str, bytes, bytearray):
        return "array"
    mapping = {
        str: "string",
        int: "integer",
        float: "number",
        bool: "boolean",
        list: "array",
        dict: "object",
    }
    return mapping.get(base, "string")


def _build_param_schema(py_type: Any) -> Dict[str, Any]:
    """Build a JSON Schema property dict, including `items` for array types."""
    resolved = _unwrap_optional(py_type)
    json_type = _get_json_type(resolved)
    if json_type == "array":
        args = get_args(resolved)
        if args and args[0] is not Any and args[0] is not Ellipsis:
            item_schema = _build_param_schema(args[0])
        else:
            item_schema = {"type": "string"}
        return {"type": "array", "items": item_schema}
    return {"type": json_type}


def get_tool_metadata(
    func: Callable[..., Any],
    tool_name: Optional[str] = None,
    description: Optional[str] = None,
    parameters_override: Optional[Dict[str, Any]] = None,
    terminal: bool = False,
    tags: Optional[List[str]] = None,
    required_scopes: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Extract tool metadata while hiding injected dependencies (`action_context`, `_...`)."""
    resolved_name = tool_name or func.__name__
    resolved_desc = description or (
        func.__doc__.strip() if func.__doc__ else "No description provided."
    )

    if parameters_override is None:
        signature = inspect.signature(func)
        try:
            type_hints = get_type_hints(func)
        except Exception:
            type_hints = {}

        args_schema: Dict[str, Any] = {
            "type": "object",
            "properties": {},
            "required": [],
        }

        for param_name, param in signature.parameters.items():
            # Hide runtime-injected parameters from the LLM tool schema
            if param_name in ("action_context", "action_agent") or param_name.startswith("_"):
                continue

            param_type = type_hints.get(param_name, str)
            args_schema["properties"][param_name] = _build_param_schema(param_type)
            if param.default is inspect.Parameter.empty:
                args_schema["required"].append(param_name)
    else:
        args_schema = parameters_override

    return {
        "tool_name": resolved_name,
        "description": resolved_desc,
        "parameters": args_schema,
        "function": func,
        "terminal": terminal,
        "tags": list(tags or []),
        "required_scopes": list(required_scopes or []),
    }


def register_tool(
    tool_name: Optional[str] = None,
    description: Optional[str] = None,
    parameters_override: Optional[Dict[str, Any]] = None,
    terminal: bool = False,
    tags: Optional[List[str]] = None,
    required_scopes: Optional[List[str]] = None,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Register a Python function as a tagged agent tool."""

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        metadata = get_tool_metadata(
            func=func,
            tool_name=tool_name,
            description=description,
            parameters_override=parameters_override,
            terminal=terminal,
            tags=tags,
            required_scopes=required_scopes,
        )
        name = metadata["tool_name"]
        TOOLS[name] = {
            "description": metadata["description"],
            "parameters": metadata["parameters"],
            "function": metadata["function"],
            "terminal": metadata["terminal"],
            "tags": metadata["tags"],
            "required_scopes": metadata["required_scopes"],
        }
        for tag in metadata["tags"]:
            TOOLS_BY_TAG.setdefault(tag, [])
            if name not in TOOLS_BY_TAG[tag]:
                TOOLS_BY_TAG[tag].append(name)
        return func

    return decorator


# Alias matching the requested @tool_register(tags=[...]) syntax
tool_register = register_tool


@dataclass(frozen=True)
class Goal:
    """Represents a prioritized objective for an agent."""

    priority: int
    name: str
    description: str


@dataclass(frozen=True)
class Persona:
    """Explicit expert persona attached to an agent as a modular building block."""

    role: str
    expertise: str
    communication_style: str
    constraints: List[str] = field(default_factory=list)

    def to_system_block(self) -> str:
        """Render the persona into a concise, token-efficient system instruction."""
        constraint_lines = "\n".join(f"- {c}" for c in self.constraints)
        return (
            f"Role: {self.role}\n"
            f"Expertise: {self.expertise}\n"
            f"Style: {self.communication_style}\n"
            f"Constraints:\n{constraint_lines}"
        ).strip()


@dataclass
class Action:
    """Executable tool binding exposed to an agent."""

    name: str
    function: Callable[..., Any]
    description: str
    parameters: Dict[str, Any]
    terminal: bool = False
    tags: List[str] = field(default_factory=list)
    required_scopes: List[str] = field(default_factory=list)

    def execute(self, **kwargs: Any) -> Any:
        return self.function(**kwargs)


class ActionRegistry:
    """Curated set of actions filtered by tool tags or explicit names."""

    def __init__(
        self,
        tags: Optional[List[str]] = None,
        tool_names: Optional[List[str]] = None,
    ) -> None:
        self._actions: Dict[str, Action] = {}
        if tags or tool_names:
            self.load_from_global(tags=tags, tool_names=tool_names)

    def load_from_global(
        self,
        tags: Optional[List[str]] = None,
        tool_names: Optional[List[str]] = None,
    ) -> None:
        selected: set[str] = set(tool_names or [])
        for tag in tags or []:
            selected.update(TOOLS_BY_TAG.get(tag, []))

        for name in sorted(selected):
            meta = TOOLS.get(name)
            if meta is None:
                continue
            self._actions[name] = Action(
                name=name,
                function=meta["function"],
                description=meta["description"],
                parameters=meta["parameters"],
                terminal=meta["terminal"],
                tags=list(meta["tags"]),
                required_scopes=list(meta.get("required_scopes", [])),
            )

    def register(self, action: Action) -> None:
        self._actions[action.name] = action

    def get_action(self, name: str) -> Optional[Action]:
        return self._actions.get(name)

    def get_actions(self) -> List[Action]:
        return list(self._actions.values())


class Memory:
    """Stores conversation/execution items for a single agent run."""

    def __init__(self) -> None:
        self.items: List[Dict[str, Any]] = []

    def add_memory(self, item: Dict[str, Any]) -> None:
        self.items.append(item)

    def get_memories(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        if limit is None:
            return list(self.items)
        if limit <= 0:
            return []
        return self.items[-limit:]


class ActionContext:
    """Runtime dependency container passed selectively to tools."""

    def __init__(self, properties: Optional[Dict[str, Any]] = None) -> None:
        self.properties: Dict[str, Any] = dict(properties or {})

    def get(self, key: str, default: Any = None) -> Any:
        return self.properties.get(key, default)

    def get_agent_registry(self) -> Optional["StaticAgentRegistry"]:
        return self.properties.get("agent_registry")


class Environment:
    """Base execution environment boundary for an agent."""

    def __init__(self, name: str = "default", allowed_scopes: Optional[List[str]] = None) -> None:
        self.name = name
        self.allowed_scopes = list(allowed_scopes or [])

    def execute_action(
        self,
        agent: "Agent",
        action_context: ActionContext,
        action: Action,
        args: Dict[str, Any],
    ) -> Dict[str, Any]:
        raise NotImplementedError


def _has_named_parameter(func: Callable[..., Any], param_name: str) -> bool:
    return param_name in inspect.signature(func).parameters


class PythonEnvironment(Environment):
    """Environment that performs automatic dependency injection for tools."""

    def format_result(self, result: Any) -> Dict[str, Any]:
        return {"tool_executed": True, "environment": self.name, "result": result}

    def execute_action(
        self,
        agent: "Agent",
        action_context: ActionContext,
        action: Action,
        args: Dict[str, Any],
    ) -> Dict[str, Any]:
        if action.required_scopes:
            missing = [s for s in action.required_scopes if s not in self.allowed_scopes]
            if missing:
                return {
                    "tool_executed": False,
                    "environment": self.name,
                    "error": (
                        f"PermissionError: Action '{action.name}' requires scope(s) {missing}, "
                        f"but environment '{self.name}' only allows {self.allowed_scopes}."
                    ),
                }
        try:
            args_copy = dict(args)
            if _has_named_parameter(action.function, "action_context"):
                args_copy["action_context"] = action_context
            if _has_named_parameter(action.function, "action_agent"):
                args_copy["action_agent"] = agent

            for key, value in action_context.properties.items():
                injected_name = f"_{key}"
                if _has_named_parameter(action.function, injected_name):
                    args_copy[injected_name] = value

            result = action.execute(**args_copy)
            return self.format_result(result)
        except HandoffIntercepted:
            raise
        except Exception as exc:
            return {
                "tool_executed": False,
                "environment": self.name,
                "error": str(exc),
            }


class StaticAgentRegistry:
    """Fixed registry of pre-built agents.

    Once sealed, no agent can register or spawn new agents at runtime.
    """

    def __init__(self) -> None:
        self._agents: Dict[str, "Agent"] = {}
        self._sealed: bool = False

    def register_agent(self, name: str, agent: "Agent") -> None:
        if self._sealed:
            raise RuntimeError(
                "StaticAgentRegistry is sealed: runtime agent creation is forbidden."
            )
        self._agents[name] = agent

    def seal(self) -> None:
        """Freeze the registry so no new agents can be added during execution."""
        self._sealed = True

    @property
    def is_sealed(self) -> bool:
        return self._sealed

    def get_agent(self, name: str) -> Optional["Agent"]:
        return self._agents.get(name)

    def list_agents(self) -> List[str]:
        return sorted(self._agents.keys())


class Agent:
    """GAME-based expert agent with an explicit Persona and bounded Environment."""

    def __init__(
        self,
        name: str,
        persona: Persona,
        goals: List[Goal],
        action_registry: ActionRegistry,
        environment: Environment,
        generate_response: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None,
    ) -> None:
        self.name = name
        self.persona = persona
        self.goals = sorted(goals, key=lambda g: g.priority)
        self.action_registry = action_registry
        self.environment = environment
        self.generate_response = generate_response

    def build_prompt_context(self, user_input: str, memory: Memory) -> Dict[str, Any]:
        """Construct structured GAME context for the model or caller."""
        return {
            "agent": self.name,
            "environment": self.environment.name,
            "persona": self.persona.to_system_block(),
            "goals": [
                {"priority": g.priority, "name": g.name, "description": g.description}
                for g in self.goals
            ],
            "available_tools": [
                {
                    "name": a.name,
                    "description": a.description,
                    "parameters": a.parameters,
                    "terminal": a.terminal,
                }
                for a in self.action_registry.get_actions()
            ],
            "memory": memory.get_memories(),
            "user_input": user_input,
        }

    def run(
        self,
        user_input: str,
        memory: Optional[Memory] = None,
        action_context_props: Optional[Dict[str, Any]] = None,
        max_iterations: int = MAX_ITERATIONS_CEILING,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> Memory:
        """Execute the bounded agent loop within hard iteration (50) and timeout (600s) ceilings."""
        active_memory = memory or Memory()
        active_memory.add_memory({"type": "user", "content": user_input})

        if self.generate_response is None:
            raise RuntimeError(
                f"Agent '{self.name}' has no `generate_response` LLM adapter configured."
            )

        effective_max_iters = min(max(1, max_iterations), MAX_ITERATIONS_CEILING)
        effective_timeout = min(max(1.0, float(timeout_seconds)), DEFAULT_TIMEOUT_SECONDS)
        deadline = time.monotonic() + effective_timeout
        context = ActionContext(action_context_props)
        completed_cleanly = False

        telemetry = context.get("telemetry")
        if not isinstance(telemetry, TelemetryCollector):
            telemetry = get_active_telemetry()
        token = _ACTIVE_TELEMETRY.set(telemetry) if telemetry is not None else None

        try:
            for iteration in range(1, effective_max_iters + 1):
                if time.monotonic() >= deadline:
                    active_memory.add_memory(
                        {
                            "type": "status",
                            "status": "timeout",
                            "iteration": iteration - 1,
                            "content": f"Stopped: timeout ceiling ({effective_timeout}s) reached. Partial result returned.",
                        }
                    )
                    completed_cleanly = True
                    break

                prompt_payload = self.build_prompt_context(user_input, active_memory)
                prompt_payload["remaining_timeout_seconds"] = max(1.0, deadline - time.monotonic())
                decision = self.generate_response(prompt_payload)

                raw_calls = decision.get("tool_calls")
                if isinstance(raw_calls, list) and raw_calls:
                    calls_to_run = raw_calls
                elif decision.get("tool"):
                    calls_to_run = [
                        {
                            "tool": decision.get("tool"),
                            "args": decision.get("args", {}),
                            **(
                                {"tool_parse_error": decision["tool_parse_error"]}
                                if decision.get("tool_parse_error")
                                else {}
                            ),
                        }
                    ]
                else:
                    calls_to_run = []

                if not calls_to_run:
                    if telemetry is not None:
                        telemetry.record(
                            "agent_turn",
                            agent=self.name,
                            iteration=iteration,
                            tool=None,
                            tool_executed=None,
                            terminal=True,
                        )
                    active_memory.add_memory(
                        {"type": "assistant", "content": decision.get("content", "")}
                    )
                    completed_cleanly = True
                    break

                for call_idx, call_spec in enumerate(calls_to_run):
                    tool_name = call_spec.get("tool")
                    tool_args = call_spec.get("args", {})
                    parse_error = call_spec.get("tool_parse_error")

                    if parse_error:
                        if telemetry is not None:
                            telemetry.record(
                                "agent_turn",
                                agent=self.name,
                                iteration=iteration,
                                tool=tool_name,
                                tool_executed=False,
                                terminal=False,
                            )
                        skipped_tail = [c.get("tool") for c in calls_to_run[call_idx + 1 :]]
                        err_msg = str(parse_error)
                        if skipped_tail:
                            err_msg += f" (Skipped queued tool calls {skipped_tail} until this error is fixed.)"
                        if self.name == "coding_agent":
                            print(f"[coding_agent] {tool_name} argument error: {err_msg}", flush=True)
                        active_memory.add_memory({"type": "error", "content": err_msg})
                        break

                    action = self.action_registry.get_action(tool_name)
                    if action is None:
                        if telemetry is not None:
                            telemetry.record(
                                "agent_turn",
                                agent=self.name,
                                iteration=iteration,
                                tool=tool_name,
                                tool_executed=False,
                                terminal=False,
                            )
                        active_memory.add_memory(
                            {
                                "type": "error",
                                "content": f"Tool '{tool_name}' is not allowed for agent '{self.name}'.",
                            }
                        )
                        break

                    result = self.environment.execute_action(self, context, action, tool_args)
                    if self.name == "coding_agent":
                        if not result.get("tool_executed"):
                            print(f"[coding_agent] {tool_name} failed: {str(result.get('error'))[:500]}", flush=True)
                        elif tool_name == "write_generated_py_file":
                            written = result["result"]
                            detail = (
                                f"bytes={written.get('bytes')}" if written.get("written")
                                else f"errors={str(written.get('errors'))[:800]}"
                            )
                            print(
                                f"[coding_agent] written={written.get('written')} "
                                f"path={written.get('path')} {detail}",
                                flush=True,
                            )
                    if telemetry is not None:
                        telemetry.record(
                            "agent_turn",
                            agent=self.name,
                            iteration=iteration,
                            tool=tool_name,
                            tool_executed=bool(result.get("tool_executed", True)),
                            terminal=bool(action.terminal),
                        )
                    active_memory.add_memory(
                        {
                            "type": "tool_result",
                            "tool": tool_name,
                            "content": result,
                        }
                    )
                    if action.terminal:
                        completed_cleanly = True
                        break

                    auto_term_key = context.get("auto_terminate_on_artifact")
                    if (
                        auto_term_key
                        and tool_name == "publish_shared_artifact"
                        and result.get("tool_executed")
                        and auto_term_key in (context.get("shared_state") or {}).get("artifacts", {})
                    ):
                        completed_cleanly = True
                        break

                    inner_res = result.get("result") if isinstance(result, dict) else None
                    call_failed = (
                        not result.get("tool_executed", True)
                        or (isinstance(inner_res, dict) and inner_res.get("written") is False)
                    )
                    if call_failed and call_idx + 1 < len(calls_to_run):
                        skipped_tail = [c.get("tool") for c in calls_to_run[call_idx + 1 :]]
                        active_memory.add_memory(
                            {
                                "type": "error",
                                "content": (
                                    f"Tool '{tool_name}' reported an error/validation failure; "
                                    f"skipped queued tool calls {skipped_tail} until '{tool_name}' succeeds."
                                ),
                            }
                        )
                        break

                if completed_cleanly:
                    break

            if not completed_cleanly:
                active_memory.add_memory(
                    {
                        "type": "status",
                        "status": "max_iterations",
                        "iteration": effective_max_iters,
                        "content": f"Stopped: max_iterations ceiling ({effective_max_iters}) reached. Partial result returned.",
                    }
                )
        finally:
            if token is not None:
                _ACTIVE_TELEMETRY.reset(token)

        return active_memory


def _resolve_fresh_or_resume_mode(
    force_fresh: Optional[bool] = None,
    argv: Optional[Sequence[str]] = None,
) -> Optional[str]:
    """Determine 'FRESH', 'RESUME', or None (prompt interactively) from explicit args/CLI/env."""
    if force_fresh is True:
        return "FRESH"
    if force_fresh is False:
        return "RESUME"

    cli_args = list(sys.argv[1:] if argv is None else argv)
    for raw_arg in cli_args:
        token = str(raw_arg).strip().lower().lstrip("-")
        if token in ("false", "0", "no", "fresh", "clean", "reset", "no-resume", "no_resume"):
            return "FRESH"
        if token in ("true", "1", "yes", "resume"):
            return "RESUME"

    env_fresh = os.environ.get("FRESH", "").strip().lower()
    if env_fresh in ("1", "true", "yes", "fresh"):
        return "FRESH"

    env_resume = os.environ.get("RESUME", "").strip().upper()
    if env_resume in ("0", "FALSE", "NO", "FRESH", "CLEAN"):
        return "FRESH"
    if env_resume in ("1", "TRUE", "YES", "RESUME"):
        return "RESUME"
    return None


def load_resume_checkpoint(
    artifacts_path: Union[str, Path],
    base_prompt: str,
    *,
    force_fresh: Optional[bool] = None,
    argv: Optional[Sequence[str]] = None,
) -> Tuple[Dict[str, Any], str]:
    """Prompt to resume from a saved `run_artifacts.json` checkpoint if one exists.

    Supports explicit fresh-run or resume control without interactive stdin hangs:
    - CLI flags/args: `false` / `--fresh` / `--no-resume` -> fresh run; `true` / `--resume` -> resume.
    - Env vars: `FRESH=1` or `RESUME=0` / `RESUME=false` -> fresh run; `RESUME=1` -> resume.
    """
    shared_state: Dict[str, Any] = {"artifacts": {}, "hitl_approvals": {}}
    effective_prompt = base_prompt.strip()
    path = Path(artifacts_path)
    mode = _resolve_fresh_or_resume_mode(force_fresh=force_fresh, argv=argv)
    if mode == "FRESH":
        if path.is_file():
            print(f"[checkpoint] Starting fresh run (ignoring existing {path}).", flush=True)
        return shared_state, effective_prompt

    if not path.is_file():
        return shared_state, effective_prompt

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return shared_state, effective_prompt

    saved_artifacts = data.get("artifacts") or {}
    saved_hitl = data.get("hitl_approvals") or {}
    if not saved_artifacts and not saved_hitl:
        return shared_state, effective_prompt

    print(f"\n=== SAVED CHECKPOINT FOUND: {path} ===")
    print("Saved artifacts:", sorted(saved_artifacts.keys()))
    print("HITL approvals :", saved_hitl)

    if mode == "RESUME":
        choice = "RESUME"
    else:
        try:
            choice = input("Type RESUME to continue from checkpoint, or press Enter for a fresh run: ").strip().upper()
        except EOFError:
            choice = ""

    if choice != "RESUME":
        return shared_state, effective_prompt

    cleaned_artifacts: Dict[str, Any] = {}
    for art_key, art_val in saved_artifacts.items():
        if isinstance(art_val, str):
            stripped = art_val.strip()
            try:
                cleaned_artifacts[art_key] = json.loads(stripped)
            except Exception:
                print(
                    f"[checkpoint] Dropping corrupted non-JSON artifact '{art_key}' so its stage re-runs cleanly.",
                    flush=True,
                )
        else:
            cleaned_artifacts[art_key] = art_val

    shared_state = {
        "artifacts": cleaned_artifacts,
        "coding_progress": data.get("coding_progress") or {},
        "hitl_approvals": dict(saved_hitl),
        "stages_executed": list(data.get("stages_executed") or []),
        "agent_call_counts": {},
    }
    approved_gates = sorted(
        k for k, v in saved_hitl.items() if isinstance(v, dict) and v.get("approved")
    )
    default_pipeline = (
        "research_major -> domain_architect -> HITL post_research_agents -> "
        "ai_language_engineer -> ai_engineer -> HITL pre_coding_loops -> qa_agent -> "
        "coding_agent -> qc_spec_reviewer -> qc_gatekeeper"
    )
    resume_note = (
        "\n\n[RESUME MODE]\n"
        f"- Already published shared_state artifacts: {sorted(saved_artifacts.keys())}.\n"
        f"- Already approved HITL gates: {approved_gates}.\n"
        "- Do NOT re-run experts whose artifacts are already in shared_state or re-ask already-approved HITL gates.\n"
        "- Read existing artifacts with `read_shared_artifact` as needed and continue directly from the next incomplete stage.\n"
        f"- Default pipeline order: {default_pipeline}; skip stages the request does not need and say so in your plan notes.\n"
        "- An artifact with no open entry in `shared_state['rework']` counts as accepted; "
        "check `get_rework_ledger` before treating a published artifact as done."
    )
    print("Resuming from saved checkpoint...\n")
    return shared_state, effective_prompt + resume_note


def save_run_checkpoint(
    artifacts_path: Union[str, Path],
    shared_state: Dict[str, Any],
    memory: Optional[Memory] = None,
) -> bool:
    """Persist run artifacts/HITL state without clobbering a prior non-empty checkpoint on empty failures."""
    path = Path(artifacts_path)
    artifacts = shared_state.get("artifacts", {})
    hitl_approvals = shared_state.get("hitl_approvals", {})
    last_mem = memory.get_memories(limit=3) if memory is not None else []

    is_empty_run = (not artifacts) and (not hitl_approvals) and (not last_mem)
    if is_empty_run and path.is_file():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
            if existing.get("artifacts") or existing.get("hitl_approvals") or existing.get("last_memory"):
                print(
                    f"[checkpoint] Skipped overwriting non-empty {path} with an empty failed run.",
                    flush=True,
                )
                return False
        except Exception:
            pass

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "artifacts": artifacts,
                "hitl_approvals": hitl_approvals,
                "stages_executed": shared_state.get("stages_executed", []),
                "agent_call_counts": shared_state.get("agent_call_counts", {}),
                "last_memory": last_mem,
                "coding_progress": shared_state.get("coding_progress") or {},
            },
            ensure_ascii=False,
            indent=2,
            default=str,
        )
        + "\n",
        encoding="utf-8",
    )
    return True
