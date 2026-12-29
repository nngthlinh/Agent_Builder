"""Tagged tool building blocks for Agent Builder expert agents.

All tools are registered via `@tool_register(tags=[...])` so each expert agent
receives only the exact tool subset matching its role and environment boundary.
"""

from __future__ import annotations

import ast
import copy
import json
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .core import (
    DEFAULT_TIMEOUT_SECONDS,
    MAX_ITERATIONS_CEILING,
    ActionContext,
    HandoffIntercepted,
    Memory,
    get_active_telemetry,
    tool_register,
)

# ---------------------------------------------------------------------------
# Controlled Cross-Environment Communication
# ---------------------------------------------------------------------------


SUBAGENT_MAX_ITERATIONS = 20
SUBAGENT_TIMEOUT_SECONDS = 600.0
MAX_CALLS_PER_AGENT = 5
_IGNORED_BASELINE_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ipynb_checkpoints",
    "node_modules",
    "AI-Agents-Course",
    "generated_agents",
}


def _artifact_fingerprints(artifacts: Dict[str, Any]) -> Dict[str, str]:
    """Build stable JSON fingerprints to detect added or updated artifacts."""
    out: Dict[str, str] = {}
    for key, val in artifacts.items():
        try:
            out[key] = json.dumps(val, ensure_ascii=False, sort_keys=True, default=str)
        except Exception:
            out[key] = repr(val)
    return out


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
            "status": "error",
            "agent": agent_name,
            "published_artifacts": [],
            "error": f"Handoff depth limit ({_max_handoff_depth}) reached.",
        }

    registry = action_context.get_agent_registry()
    if registry is None:
        return {
            "success": False,
            "status": "error",
            "agent": agent_name,
            "published_artifacts": [],
            "error": "No StaticAgentRegistry found in ActionContext.",
        }

    target_agent = registry.get_agent(agent_name)
    if target_agent is None:
        return {
            "success": False,
            "status": "error",
            "agent": agent_name,
            "published_artifacts": [],
            "error": f"Pre-registered agent '{agent_name}' not found.",
        }

    shared_state = action_context.get("shared_state", {})
    call_counts = shared_state.setdefault("agent_call_counts", {})
    current_calls = int(call_counts.get(agent_name, 0))
    if current_calls >= MAX_CALLS_PER_AGENT:
        return {
            "success": False,
            "status": "error",
            "agent": agent_name,
            "call_count": current_calls,
            "max_calls": MAX_CALLS_PER_AGENT,
            "published_artifacts": [],
            "error": (
                f"Call limit ({MAX_CALLS_PER_AGENT}) reached for '{agent_name}'. "
                "Stop and report the open issue to the user instead of re-delegating."
            ),
        }

    interceptor = action_context.get("handoff_interceptor")
    if callable(interceptor):
        if interceptor(agent_name, task, shared_state):
            raise HandoffIntercepted(
                agent_name=agent_name,
                task=task,
                shared_state=copy.deepcopy(shared_state),
            )

    call_counts[agent_name] = current_calls + 1
    stages_executed = shared_state.setdefault("stages_executed", [])
    if agent_name not in stages_executed:
        stages_executed.append(agent_name)

    artifacts_before = _artifact_fingerprints(shared_state.get("artifacts", {}))
    telemetry = action_context.get("telemetry") or get_active_telemetry()
    if telemetry is not None:
        telemetry.record(
            "handoff_start",
            agent=agent_name,
            handoff_depth=_handoff_depth + 1,
            task=task,
            input_artifact_keys=sorted(artifacts_before.keys()),
        )

    # Fresh memory isolates the target agent's context; shared_state carries verified artifacts only.
    invoked_memory = Memory()
    t0 = time.monotonic()
    try:
        result_memory = target_agent.run(
            user_input=task,
            memory=invoked_memory,
            action_context_props={
                "shared_state": shared_state,
                "workspace_root": action_context.get("workspace_root"),
                "generated_output_dir": action_context.get("generated_output_dir", "generated_agents"),
                "hitl_callback": action_context.get("hitl_callback"),
                "telemetry": telemetry,
                "handoff_depth": _handoff_depth + 1,
                "max_handoff_depth": _max_handoff_depth,
                # Intentionally omit agent_registry by default to prevent unbounded chains.
            },
            max_iterations=min(SUBAGENT_MAX_ITERATIONS, MAX_ITERATIONS_CEILING),
            timeout_seconds=min(SUBAGENT_TIMEOUT_SECONDS, DEFAULT_TIMEOUT_SECONDS),
        )
        duration_ms = round((time.monotonic() - t0) * 1000.0, 1)
        memories = result_memory.get_memories()
        last_item = memories[-1] if memories else {"content": "No output produced."}

        if last_item.get("type") == "status" and last_item.get("status") in ("timeout", "max_iterations"):
            sub_status = str(last_item["status"])
            succeeded = False
            iterations = int(last_item.get("iteration", 0))
        else:
            sub_status = "completed"
            succeeded = True
            iterations = sum(
                1 for item in memories if item.get("type") in ("tool_result", "assistant", "error")
            )

        artifacts_after = _artifact_fingerprints(shared_state.get("artifacts", {}))
        published_artifacts = sorted(
            k for k, fp in artifacts_after.items() if artifacts_before.get(k) != fp
        )
        result_content = last_item.get("content", last_item)

        if telemetry is not None:
            telemetry.record(
                "handoff_end",
                agent=agent_name,
                handoff_depth=_handoff_depth + 1,
                status=sub_status,
                success=succeeded,
                duration_ms=duration_ms,
                iterations=iterations,
                published_artifacts=published_artifacts,
                result_preview=str(result_content)[:240],
            )

        return {
            "success": succeeded,
            "status": sub_status,
            "agent": agent_name,
            "target_environment": target_agent.environment.name,
            "call_count": call_counts[agent_name],
            "max_calls": MAX_CALLS_PER_AGENT,
            "published_artifacts": published_artifacts,
            "duration_ms": duration_ms,
            "result": result_content,
        }
    except HandoffIntercepted:
        raise
    except Exception as exc:
        duration_ms = round((time.monotonic() - t0) * 1000.0, 1)
        artifacts_after = _artifact_fingerprints(shared_state.get("artifacts", {}))
        published_artifacts = sorted(
            k for k, fp in artifacts_after.items() if artifacts_before.get(k) != fp
        )
        if telemetry is not None:
            telemetry.record(
                "handoff_end",
                agent=agent_name,
                handoff_depth=_handoff_depth + 1,
                status="error",
                success=False,
                duration_ms=duration_ms,
                iterations=0,
                published_artifacts=published_artifacts,
                error=f"{type(exc).__name__}: {str(exc)[:200]}",
            )
        return {
            "success": False,
            "status": "error",
            "agent": agent_name,
            "published_artifacts": published_artifacts,
            "duration_ms": duration_ms,
            "error": str(exc),
        }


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


MAX_REWORK_ATTEMPTS_PER_ARTIFACT = 2


@tool_register(tags=["coordination", "handoff", "shared_state"])
def record_rework(
    action_context: ActionContext,
    artifact_key: str,
    issue: str,
    responsible_agent: str,
    _shared_state: Dict[str, Any],
) -> Dict[str, Any]:
    """Open or count a rework cycle for one artifact before re-delegating it.

    Records which expert is responsible for the fix and the evidence of the
    problem. Returns ``allowed=False`` once the per-artifact rework budget is
    exhausted; the caller must then stop and report to the user instead of
    re-delegating again.
    """
    ledger = _shared_state.setdefault("rework", {})
    entry = ledger.setdefault(
        artifact_key,
        {"attempts": 0, "issues": [], "responsible_agent": None},
    )
    entry["attempts"] += 1
    entry["issues"].append(str(issue)[:500])
    entry["responsible_agent"] = responsible_agent
    allowed = entry["attempts"] <= MAX_REWORK_ATTEMPTS_PER_ARTIFACT
    return {
        "artifact_key": artifact_key,
        "attempt": entry["attempts"],
        "max_attempts": MAX_REWORK_ATTEMPTS_PER_ARTIFACT,
        "allowed": allowed,
        "responsible_agent": responsible_agent,
    }


@tool_register(tags=["coordination", "handoff", "shared_state"])
def get_rework_ledger(
    _shared_state: Dict[str, Any],
) -> Dict[str, Any]:
    """Read the rework ledger: which artifacts are being reworked, by whom, and how many attempts remain."""
    ledger = _shared_state.get("rework", {})
    return {
        "rework": ledger,
        "max_attempts_per_artifact": MAX_REWORK_ATTEMPTS_PER_ARTIFACT,
    }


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


@tool_register(tags=["handoff", "shared_state", "research", "qc"])
def read_all_shared_artifacts(
    action_context: ActionContext,
    _shared_state: Dict[str, Any],
) -> Dict[str, Any]:
    """Read all currently published shared_state artifacts in a single call."""
    artifacts = _shared_state.get("artifacts", {})
    return {"available_keys": sorted(artifacts.keys()), "artifacts": artifacts}


# ---------------------------------------------------------------------------
# Research Major Tools (Read-only Baseline & Evidence)
# ---------------------------------------------------------------------------


@tool_register(tags=["research", "baseline_read"])
def list_baseline_files(
    action_context: ActionContext,
    relative_dir: str = ".",
    _workspace_root: str = ".",
) -> List[str]:
    """List files in the allowed baseline workspace directory (excluding course/generated/cache dirs)."""
    base = Path(_workspace_root).resolve()
    target = (base / relative_dir).resolve()
    if not str(target).startswith(str(base)) or not target.exists():
        return []
    files: List[str] = []
    for p in target.rglob("*"):
        if not p.is_file():
            continue
        rel_parts = p.relative_to(base).parts
        if any(part in _IGNORED_BASELINE_DIRS or part.startswith(".") for part in rel_parts[:-1]):
            continue
        if p.name.startswith("."):
            continue
        files.append(str(p.relative_to(base)))
    return sorted(files)[:100]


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
# HITL & Coding Agent Tools
# ---------------------------------------------------------------------------


@tool_register(tags=["coordination", "hitl"])
def request_hitl_confirmation(
    action_context: ActionContext,
    gate_name: str,
    summary: str,
    items_to_confirm: List[str],
    _shared_state: Dict[str, Any],
    _hitl_callback: Optional[Callable[[str, str, List[str]], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Pause at a Human-in-the-Loop gate (`post_research_agents` or `pre_coding_loops`).

    No final sign-off gate is used: the user inspects the generated .py files directly.
    """
    allowed_gates = {"post_research_agents", "pre_coding_loops"}
    if gate_name not in allowed_gates:
        return {
            "approved": False,
            "error": f"Unknown HITL gate '{gate_name}'. Allowed: {sorted(allowed_gates)}",
        }

    telemetry = action_context.get("telemetry") or get_active_telemetry()
    existing_approval = _shared_state.get("hitl_approvals", {}).get(gate_name)
    if isinstance(existing_approval, dict) and existing_approval.get("approved"):
        if telemetry is not None:
            telemetry.record(
                "hitl_gate",
                gate_name=gate_name,
                resumed=True,
                wait_ms=0.0,
                approved=True,
                notes=str(existing_approval.get("notes", "")),
            )
        return {"gate_name": gate_name, **existing_approval, "resumed": True}

    if isinstance(items_to_confirm, str):
        items_to_confirm = [line.strip() for line in items_to_confirm.splitlines() if line.strip()]
    elif not isinstance(items_to_confirm, list):
        items_to_confirm = [str(items_to_confirm)]

    t_hitl = time.monotonic()
    if _hitl_callback is not None:
        decision = _hitl_callback(gate_name, summary, items_to_confirm)
    else:
        print(f"\n=== HITL GATE: {gate_name} ===")
        print(summary)
        for idx, item in enumerate(items_to_confirm, 1):
            print(f"  {idx}. {item}")
        answer = input("Approve to proceed? [y/N]: ").strip().lower()
        decision = {
            "approved": answer in ("y", "yes"),
            "notes": "" if answer in ("y", "yes") else "Rejected by user",
        }
    wait_ms = round((time.monotonic() - t_hitl) * 1000.0, 1)
    if telemetry is not None:
        telemetry.record(
            "hitl_gate",
            gate_name=gate_name,
            resumed=False,
            wait_ms=wait_ms,
            approved=bool(decision.get("approved")),
            notes=str(decision.get("notes", "")),
        )

    approvals = _shared_state.setdefault("hitl_approvals", {})
    approvals[gate_name] = decision
    return {"gate_name": gate_name, **decision}


def _is_within(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def _resolve_generated_py_path(
    relative_path: str,
    workspace_root: str,
    generated_output_dir: str,
    allowed_scopes: Optional[List[str]] = None,
) -> Path:
    base = Path(workspace_root).resolve()
    acceptance_dir = (base / "tests" / "acceptance").resolve()

    # Check raw relative path first before stripping generated_output_dir prefix
    raw_cleaned = relative_path.replace("\\", "/").lstrip("/")
    raw_candidate = (base / raw_cleaned).resolve()
    scopes = set(allowed_scopes or [])
    if _is_within(raw_candidate, acceptance_dir) and "write_acceptance_tests" not in scopes:
        raise PermissionError(
            "tests/acceptance/ is owned by the execution layer; coding agents cannot access or write there."
        )

    out_root = (base / generated_output_dir).resolve()
    if not _is_within(out_root, base):
        raise ValueError("generated_output_dir must stay inside workspace_root.")
    if _is_within(out_root, acceptance_dir) and "write_acceptance_tests" not in scopes:
        raise PermissionError(
            "tests/acceptance/ is owned by the execution layer; generated_output_dir cannot target it."
        )

    # Normalize accidental duplicate prefix like "generated_agents/foo/bar.py"
    prefix = generated_output_dir.replace("\\", "/").strip("/") + "/"
    cleaned = raw_cleaned[len(prefix):] if raw_cleaned.startswith(prefix) else raw_cleaned

    target = (out_root / cleaned).resolve()
    if _is_within(target, acceptance_dir) and "write_acceptance_tests" not in scopes:
        raise PermissionError(
            "tests/acceptance/ is owned by the execution layer; coding agents cannot access or write there."
        )
    if not _is_within(target, out_root):
        raise ValueError("Write/read outside generated_output_dir is forbidden.")
    if target.suffix != ".py":
        raise ValueError("Only .py files may be written/read by coding_agent.")
    return target


def validate_generated_py_source(content: str) -> List[str]:
    """Statically validate generated Python source before writing it to disk.

    Enforces:
    - Valid Python syntax (`ast.parse` with line number on SyntaxError).
    - No duplicate `ast.Constant` keys in any `ast.Dict` literal.
    - Presence of `class StaticAgentRegistry`.
    - Presence of module-level `def run_pipeline(...)` entry point.
    """
    try:
        tree = ast.parse(content)
    except SyntaxError as exc:
        return [f"SyntaxError at line {exc.lineno}: {exc.msg}"]

    errors: List[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            seen_keys: set[tuple[type[Any], Any]] = set()
            for key_node in node.keys:
                if not isinstance(key_node, ast.Constant):
                    continue
                typed_key = (type(key_node.value), key_node.value)
                if typed_key in seen_keys:
                    errors.append(
                        f"duplicate dict key {key_node.value!r} at line {key_node.lineno}"
                    )
                else:
                    seen_keys.add(typed_key)

    has_registry = any(
        isinstance(node, ast.ClassDef) and node.name == "StaticAgentRegistry"
        for node in ast.walk(tree)
    )
    if not has_registry:
        errors.append("missing required class 'StaticAgentRegistry'")

    has_run_pipeline = any(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "run_pipeline"
        for node in tree.body
    )
    if not has_run_pipeline:
        errors.append(
            "missing required entry point 'def run_pipeline(payload: dict) -> dict'"
        )

    return errors


@tool_register(tags=["coding"], required_scopes=["write_generated_py"])
def write_generated_py_file(
    action_context: ActionContext,
    relative_path: str,
    content: str,
    action_agent: Any = None,
    _workspace_root: str = ".",
    _generated_output_dir: str = "generated_agents",
) -> Dict[str, Any]:
    """Write a target agent .py file into `generated_agents/` for future refinement.

    Forbidden from modifying `Agent_Builder/`, `tests/acceptance/`, or building/running the final product.
    Validates syntax, duplicate dict keys, StaticAgentRegistry, and run_pipeline before writing.
    """
    scopes = getattr(getattr(action_agent, "environment", None), "allowed_scopes", None)
    target = _resolve_generated_py_path(
        relative_path=relative_path,
        workspace_root=_workspace_root,
        generated_output_dir=_generated_output_dir,
        allowed_scopes=scopes,
    )
    errors = validate_generated_py_source(content)
    if errors:
        return {
            "written": False,
            "path": str(target),
            "errors": errors,
        }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return {
        "written": True,
        "path": str(target),
        "bytes": len(content.encode("utf-8")),
    }


@tool_register(tags=["coding"], required_scopes=["write_generated_py"])
def read_generated_py_file(
    action_context: ActionContext,
    relative_path: str,
    action_agent: Any = None,
    _workspace_root: str = ".",
    _generated_output_dir: str = "generated_agents",
) -> str:
    """Read an existing .py file inside `generated_agents/` for iterative refinement."""
    scopes = getattr(getattr(action_agent, "environment", None), "allowed_scopes", None)
    target = _resolve_generated_py_path(
        relative_path=relative_path,
        workspace_root=_workspace_root,
        generated_output_dir=_generated_output_dir,
        allowed_scopes=scopes,
    )
    if not target.is_file():
        return f"Error: File '{relative_path}' not found in '{_generated_output_dir}'."
    return target.read_text(encoding="utf-8", errors="replace")


@tool_register(tags=["acceptance_io"], required_scopes=["write_acceptance_tests"])
def write_acceptance_test_file(
    action_context: ActionContext,
    relative_path: str,
    content: str,
    _workspace_root: str = ".",
) -> Dict[str, Any]:
    """Write an executable acceptance test/spec file under `tests/acceptance/`.

    Owned exclusively by the execution layer (`write_acceptance_tests` scope);
    coding agents (`write_generated_py` scope) are blocked at the environment boundary.
    """
    base = Path(_workspace_root).resolve()
    acceptance_root = (base / "tests" / "acceptance").resolve()
    cleaned = relative_path.replace("\\", "/").lstrip("/")
    prefix = "tests/acceptance/"
    if cleaned.startswith(prefix):
        cleaned = cleaned[len(prefix):]
    target = (acceptance_root / cleaned).resolve()
    if not _is_within(target, acceptance_root):
        raise ValueError("write_acceptance_test_file may only write inside tests/acceptance/.")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return {"written": True, "path": str(target), "bytes": len(content.encode("utf-8"))}


# ---------------------------------------------------------------------------
# QA Agent Tools
# ---------------------------------------------------------------------------


@tool_register(tags=["qa"])
def create_evaluation_case(
    case_id: str,
    requirement_id: str,
    scenario: str = "",
    expected_outcome: str = "",
    is_adversarial: bool = False,
    failure_class: str = "implementation_mismatch",
    target_artifact_kind: str = "python_module",
    given: Optional[List[str]] = None,
    when: Optional[List[str]] = None,
    then: Optional[List[str]] = None,
    assertions: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Create a machine-executable acceptance test case linked to a requirement ID.

    ``target_artifact_kind`` must be ``"html5_canvas"`` or ``"python_module"``.
    ``failure_class`` classifies what a failing run of this case means for rework routing:
    - "implementation_mismatch": code deviates from the approved spec -> coding_agent.
    - "ambiguous_contract": spec/schema itself is unclear or contradictory -> ai_language_engineer / ai_engineer.
    - "unknown": evidence not yet sufficient to classify -> coordinator judges.
    - "none": informational/baseline check with no rework route.
    """
    allowed_kinds = {"html5_canvas", "python_module"}
    if target_artifact_kind not in allowed_kinds:
        raise ValueError(
            f"Invalid target_artifact_kind {target_artifact_kind!r}; expected one of {sorted(allowed_kinds)}"
        )
    allowed_failure_classes = {"implementation_mismatch", "ambiguous_contract", "unknown", "none"}
    if failure_class not in allowed_failure_classes:
        raise ValueError(
            f"Invalid failure_class {failure_class!r}; expected one of {sorted(allowed_failure_classes)}"
        )
    given_list = list(given or ([] if not scenario else [scenario]))
    when_list = list(when or [])
    then_list = list(then or ([] if not expected_outcome else [expected_outcome]))
    assertion_list = list(assertions or then_list)
    resolved_scenario = scenario or "; ".join(given_list + when_list)
    resolved_expected = expected_outcome or "; ".join(then_list or assertion_list)
    return {
        "id": case_id,
        "case_id": case_id,
        "requirement_id": requirement_id,
        "target_artifact_kind": target_artifact_kind,
        "given": given_list,
        "when": when_list,
        "then": then_list,
        "assertions": assertion_list,
        "scenario": resolved_scenario,
        "expected_outcome": resolved_expected,
        "is_adversarial": is_adversarial,
        "failure_class": failure_class,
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
    action_context: ActionContext,
    spec_payload: Dict[str, Any],
    _shared_state: Dict[str, Any],
) -> Dict[str, Any]:
    """Verify environment safety, no runtime agent spawning, and HITL gates scoped to executed stages.

    Reads ``stages_executed`` directly from runtime ``_shared_state`` (recorded automatically
    by ``call_agent``) rather than relying on LLM self-reporting.
    Gate 1 (`post_research_agents`): user confirms which agents to build — required
    only when the pipeline executed design stages (ai_language_engineer / ai_engineer).
    Gate 2 (`pre_coding_loops`): user confirms AI agent loops — required only when
    coding_agent executed. Stages skipped by the coordinator impose no gate.
    Rework that does not change approved designs or coordination rights does NOT
    reopen a gate.
    """
    spawning_allowed = bool(spec_payload.get("dynamic_agent_creation", False))
    has_boundary = bool(spec_payload.get("environment_boundary"))
    approvals = _shared_state.get("hitl_approvals", {})

    design_stages = {"ai_language_engineer", "ai_engineer"}
    coding_stages = {"coding_agent"}
    executed = set(_shared_state.get("stages_executed", []))
    if not executed:
        # Backward-compatible fallback for older checkpoints without stages_executed
        artifact_keys = set(_shared_state.get("artifacts", {}).keys())
        if any(k in artifact_keys for k in ("language_design", "game_architecture_spec", "architecture_design")):
            executed.update(design_stages)
        if any("code" in k or "generated_files" in k for k in artifact_keys):
            executed.update(coding_stages)

    gate1_required = bool(executed & design_stages)
    gate2_required = bool(executed & coding_stages)
    gate1_ok = bool(approvals.get("post_research_agents", {}).get("approved", False))
    gate2_ok = bool(approvals.get("pre_coding_loops", {}).get("approved", False))
    gates_ok = (gate1_ok or not gate1_required) and (gate2_ok or not gate2_required)
    passed = (not spawning_allowed) and has_boundary and gates_ok
    return {
        "passed": passed,
        "dynamic_agent_creation_blocked": not spawning_allowed,
        "has_environment_boundary": has_boundary,
        "stages_executed": sorted(executed),
        "gate1_post_research_agents_required": gate1_required,
        "gate1_post_research_agents_approved": gate1_ok,
        "gate2_pre_coding_loops_required": gate2_required,
        "gate2_pre_coding_loops_approved": gate2_ok,
        "final_signoff_required": False,
    }


@tool_register(tags=["terminal"], terminal=True)
def terminate(summary: str) -> str:
    """Terminate the agent loop with a final structured summary."""
    return summary
