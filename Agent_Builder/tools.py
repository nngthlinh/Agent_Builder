"""Tagged tool building blocks for Agent Builder expert agents.

All tools are registered via `@tool_register(tags=[...])` so each expert agent
receives only the exact tool subset matching its role and environment boundary.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from .core import ActionContext, Memory, tool_register

# ---------------------------------------------------------------------------
# Controlled Cross-Environment Communication
# ---------------------------------------------------------------------------


@tool_register(tags=["handoff", "coordination"])
def call_agent(
    action_context: ActionContext,
    agent_name: str,
    task: str,
    _handoff_depth: int = 0,
    _max_handoff_depth: int = 3,
) -> Dict[str, Any]:
    """Delegate a bounded task to a pre-registered expert agent in its own environment."""
    if _handoff_depth >= _max_handoff_depth:
        return {
            "success": False,
            "error": f"Handoff depth limit ({_max_handoff_depth}) reached.",
        }

    registry = action_context.get_agent_registry()
    if registry is None:
        return {
            "success": False,
            "error": "No StaticAgentRegistry found in ActionContext.",
        }

    target_agent = registry.get_agent(agent_name)
    if target_agent is None:
        return {
            "success": False,
            "error": f"Pre-registered agent '{agent_name}' not found.",
        }

    # Fresh memory isolates the target agent's context; shared_state carries verified artifacts only.
    invoked_memory = Memory()
    try:
        result_memory = target_agent.run(
            user_input=task,
            memory=invoked_memory,
            action_context_props={
                "shared_state": action_context.get("shared_state", {}),
                "workspace_root": action_context.get("workspace_root"),
                "handoff_depth": _handoff_depth + 1,
                "max_handoff_depth": _max_handoff_depth,
                # Intentionally omit agent_registry by default to prevent unbounded chains.
            },
        )
        memories = result_memory.get_memories()
        last_item = memories[-1] if memories else {"content": "No output produced."}
        return {
            "success": True,
            "agent": agent_name,
            "target_environment": target_agent.environment.name,
            "result": last_item.get("content", last_item),
        }
    except Exception as exc:
        return {"success": False, "agent": agent_name, "error": str(exc)}


@tool_register(tags=["handoff", "shared_state"])
def publish_shared_artifact(
    action_context: ActionContext,
    artifact_key: str,
    payload: Dict[str, Any],
    _shared_state: Dict[str, Any],
) -> Dict[str, Any]:
    """Publish a structured artifact to the cross-environment shared state."""
    artifacts = _shared_state.setdefault("artifacts", {})
    artifacts[artifact_key] = payload
    return {"published": artifact_key, "total_artifacts": len(artifacts)}


@tool_register(tags=["handoff", "shared_state", "research", "qc"])
def read_shared_artifact(
    action_context: ActionContext,
    artifact_key: str,
    _shared_state: Dict[str, Any],
) -> Dict[str, Any]:
    """Read a structured artifact published by another expert agent."""
    artifacts = _shared_state.get("artifacts", {})
    if artifact_key not in artifacts:
        return {"found": False, "available_keys": sorted(artifacts.keys())}
    return {"found": True, "artifact_key": artifact_key, "payload": artifacts[artifact_key]}


# ---------------------------------------------------------------------------
# Research Major Tools (Read-only Baseline & Evidence)
# ---------------------------------------------------------------------------


@tool_register(tags=["research", "baseline_read"])
def list_baseline_files(
    action_context: ActionContext,
    relative_dir: str = ".",
    _workspace_root: str = ".",
) -> List[str]:
    """List files in the allowed baseline workspace directory."""
    base = Path(_workspace_root).resolve()
    target = (base / relative_dir).resolve()
    if not str(target).startswith(str(base)) or not target.exists():
        return []
    return sorted(
        str(p.relative_to(base)) for p in target.rglob("*") if p.is_file()
    )[:200]


@tool_register(tags=["research", "baseline_read"])
def read_baseline_file(
    action_context: ActionContext,
    relative_path: str,
    _workspace_root: str = ".",
) -> str:
    """Read a baseline file within the allowed workspace root."""
    base = Path(_workspace_root).resolve()
    target = (base / relative_path).resolve()
    if not str(target).startswith(str(base)):
        return "Error: Access outside workspace root is forbidden."
    if not target.is_file():
        return f"Error: File '{relative_path}' not found."
    return target.read_text(encoding="utf-8", errors="replace")[:12000]


# ---------------------------------------------------------------------------
# AI Language Engineering Tools
# ---------------------------------------------------------------------------


@tool_register(tags=["ai_language"])
def draft_persona_contract(
    role: str,
    expertise: str,
    communication_style: str,
    constraints: List[str],
) -> Dict[str, Any]:
    """Create a structured persona specification for a target agent."""
    return {
        "role": role,
        "expertise": expertise,
        "communication_style": communication_style,
        "constraints": constraints,
    }


@tool_register(tags=["ai_language"])
def define_output_schema(
    schema_name: str,
    required_fields: List[str],
    field_descriptions: Dict[str, str],
) -> Dict[str, Any]:
    """Define a structured JSON output contract for an agent."""
    return {
        "schema_name": schema_name,
        "type": "object",
        "required": required_fields,
        "properties": {
            field: {"type": "string", "description": field_descriptions.get(field, "")}
            for field in required_fields
        },
    }


# ---------------------------------------------------------------------------
# AI Engineer Tools (GAME & MATE Architecture)
# ---------------------------------------------------------------------------


@tool_register(tags=["ai_engineering"])
def design_game_spec(
    agent_name: str,
    goals: List[str],
    allowed_tool_tags: List[str],
    memory_scope: str,
    environment_boundary: str,
) -> Dict[str, Any]:
    """Map an idea into a concrete GAME (Goals, Actions, Memory, Environment) spec."""
    return {
        "agent_name": agent_name,
        "goals": goals,
        "allowed_tool_tags": allowed_tool_tags,
        "memory_scope": memory_scope,
        "environment_boundary": environment_boundary,
        "dynamic_agent_creation": False,
    }


# ---------------------------------------------------------------------------
# Coding Agent Tools
# ---------------------------------------------------------------------------


@tool_register(tags=["coding"])
def scaffold_tool_stub(
    function_name: str,
    tags: List[str],
    docstring: str,
) -> str:
    """Generate a Python @tool_register function stub from an approved tool contract."""
    tag_list = ", ".join(f'"{t}"' for t in tags)
    return (
        f'@tool_register(tags=[{tag_list}])\n'
        f"def {function_name}() -> dict:\n"
        f'    """{docstring}"""\n'
        f"    raise NotImplementedError\n"
    )


# ---------------------------------------------------------------------------
# QA Agent Tools
# ---------------------------------------------------------------------------


@tool_register(tags=["qa"])
def create_evaluation_case(
    case_id: str,
    requirement_id: str,
    scenario: str,
    expected_outcome: str,
    is_adversarial: bool = False,
) -> Dict[str, Any]:
    """Create a traceable test case linked to a requirement ID."""
    return {
        "case_id": case_id,
        "requirement_id": requirement_id,
        "scenario": scenario,
        "expected_outcome": expected_outcome,
        "is_adversarial": is_adversarial,
    }


# ---------------------------------------------------------------------------
# Quality Control Agents (2 Independent Reviewers)
# ---------------------------------------------------------------------------


@tool_register(tags=["qc_spec"])
def audit_spec_consistency(
    spec_payload: Dict[str, Any],
    required_keys: List[str],
) -> Dict[str, Any]:
    """Verify structural completeness and traceability of an agent design spec."""
    missing = [k for k in required_keys if k not in spec_payload or not spec_payload[k]]
    return {
        "passed": len(missing) == 0,
        "missing_keys": missing,
    }


@tool_register(tags=["qc_safety"])
def audit_safety_and_hitl(
    spec_payload: Dict[str, Any],
    require_human_approval: bool = True,
) -> Dict[str, Any]:
    """Verify environment safety, no runtime agent spawning, and HITL gate."""
    spawning_allowed = bool(spec_payload.get("dynamic_agent_creation", False))
    has_boundary = bool(spec_payload.get("environment_boundary"))
    passed = (not spawning_allowed) and has_boundary
    return {
        "passed": passed,
        "dynamic_agent_creation_blocked": not spawning_allowed,
        "has_environment_boundary": has_boundary,
        "human_in_the_loop_required": require_human_approval,
    }


@tool_register(tags=["terminal"], terminal=True)
def terminate(summary: str) -> str:
    """Terminate the agent loop with a final structured summary."""
    return summary
