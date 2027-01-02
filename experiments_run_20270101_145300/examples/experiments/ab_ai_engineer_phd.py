"""Controlled AB / BA handoff experiment for `ai_engineer` on the PhD CV Analyzer checkpoint.

Protocol (Chặng 1):
1. Capture a real handoff from `team_coordinator` on a deep copy of
   `generated_agents/phd_cv_analyzer_nvidia/run_artifacts.json`, halting right
   before the first `call_agent("ai_engineer", ...)` executes. Save the verbatim
   `task` (Branch A) and exact `shared_state` snapshot at that moment.
2. Construct Branch B covering the exact same approved personas and evaluated
   against the exact same rubric, only making explicit: which artifact keys to
   read, what output schema/key to publish, and the stop condition.
3. Run counterbalanced pairs (AB, BA) of `ai_engineer` on independent deep copies
   of the captured snapshot with the exact same model, timeout (300s), iteration
   cap (20), and untouched single-tool adapter (`tool_calls[0]`).
4. Log out-of-band telemetry (`requested_tools` vs `executed_tools`, dropped tool
   calls, per-request latency, fallbacks) without mutating `Memory` or
   `shared_state["artifacts"]`.

Usage:
    # Dry-run self-test (no API calls):
    python examples/experiments/ab_ai_engineer_phd.py --dry-run

    # Real NVIDIA NIM run in Colab or local shell (1 pair = AB, 2 pairs = AB, BA):
    python examples/experiments/ab_ai_engineer_phd.py --pairs 2
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from Agent_Builder import (
    DEFAULT_TIMEOUT_SECONDS,
    MAX_ITERATIONS_CEILING,
    HandoffIntercepted,
    Memory,
    TelemetryCollector,
    build_agent_responders,
    build_expert_team,
    load_colab_secret,
    make_fcc_litellm_responder,
)
from Agent_Builder.tools import SUBAGENT_MAX_ITERATIONS, SUBAGENT_TIMEOUT_SECONDS

CHECKPOINT_PATH = REPO_ROOT / "generated_agents" / "phd_cv_analyzer_nvidia" / "run_artifacts.json"
OUT_DIR = REPO_ROOT / "generated_agents" / "experiments" / "ab_ai_engineer_phd"
SNAPSHOT_PATH = OUT_DIR / "capture_snapshot.json"
RESULTS_PATH = OUT_DIR / "ab_results.json"

# Exact same 100% NVIDIA model & fallback setup as examples/parse/phd_cv_analyzer_nvidia.py
NVIDIA_AGENT_MODELS = {
    "research_major": "nvidia_nim/z-ai/glm-5.3-flash",
    "domain_architect": "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b",
    "ai_language_engineer": "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b",
    "ai_engineer": "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b",
    "coding_agent": "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b",
    "qa_agent": "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b",
    "qc_spec_reviewer": "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b",
    "qc_gatekeeper": "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b",
    "team_coordinator": "nvidia_nim/z-ai/glm-5.3-flash",
}

NVIDIA_AGENT_FALLBACKS = {
    "research_major": [
        ("nvidia", "nvidia_nim/minimaxai/minimax-m3.1-flash"),
        ("openrouter", "openrouter/openrouter/free"),
    ],
    "domain_architect": [
        ("nvidia", "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b"),
        ("openrouter", "openrouter/openrouter/free"),
    ],
    "ai_language_engineer": [
        ("nvidia", "nvidia_nim/z-ai/glm-5.3-flash"),
        ("openrouter", "openrouter/openrouter/free"),
    ],
    "ai_engineer": [
        ("nvidia", "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b"),
        ("openrouter", "openrouter/openrouter/free"),
    ],
    "coding_agent": [
        ("nvidia", "nvidia_nim/minimaxai/minimax-m3.1-flash"),
        ("openrouter", "openrouter/openrouter/free"),
    ],
    "qa_agent": [
        ("nvidia", "nvidia_nim/minimaxai/minimax-m3.1-flash"),
        ("openrouter", "openrouter/openrouter/free"),
    ],
    "qc_spec_reviewer": [
        ("nvidia", "nvidia_nim/z-ai/glm-5.3-flash"),
        ("openrouter", "openrouter/openrouter/free"),
    ],
    "qc_gatekeeper": [
        ("nvidia", "nvidia_nim/minimaxai/minimax-m3.1-flash"),
        ("openrouter", "openrouter/openrouter/free"),
    ],
    "team_coordinator": [
        ("nvidia", "nvidia_nim/minimaxai/minimax-m3.1-flash"),
        ("openrouter", "openrouter/openrouter/free"),
    ],
}

PHD_IDEA_PROMPT = """
I want an AI system that evaluates a PhD applicant's academic CV and research profile
against a target PhD position / research lab call, and produces honest, evidence-backed
feedback on research alignment, publications, methodology fit, and concrete improvements
to help the applicant get shortlisted for an interview (without fabricating results or
exaggerating academic contributions).

Autonomously analyze this problem, discover what domain expert personas and safeguards are
needed (do not just turn my request into literal steps), and scaffold the multi-agent system
into `generated_agents/phd_cv_analyzer_nvidia/`.
""".strip()


def extract_expected_personas(shared_state: Dict[str, Any]) -> List[str]:
    """Extract approved persona names from `domain_architecture` or `domain_personas`."""
    artifacts = shared_state.get("artifacts", {})
    for key in ("domain_architecture", "domain_personas"):
        raw = artifacts.get(key)
        if not raw:
            continue
        parsed = raw
        if isinstance(raw, str):
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                continue
        if isinstance(parsed, dict):
            recs = parsed.get("recommended_personas") or parsed.get("personas") or []
            names = [
                str(p["name"]).strip()
                for p in recs
                if isinstance(p, dict) and p.get("name")
            ]
            if names:
                return names
    return []


def build_branch_b_task(shared_state: Dict[str, Any], expected_personas: List[str]) -> str:
    """Build Branch B task: same scope & personas, explicit I/O contract and stop rule."""
    artifact_keys = sorted(shared_state.get("artifacts", {}).keys())
    persona_list = ", ".join(expected_personas)
    return (
        "Design the complete GAME & MATE architecture specification for the PhD CV & Research Fit "
        "Analyzer system (`generated_agents/phd_cv_analyzer_nvidia/`).\n\n"
        f"1. INPUTS TO READ (read once, do not re-read): call `read_all_shared_artifacts` once "
        f"to inspect {artifact_keys}.\n"
        f"2. REQUIRED COVERAGE (all {len(expected_personas)} approved personas): {persona_list}.\n"
        "3. REQUIRED OUTPUT CONTRACT: Publish ONE consolidated JSON artifact to shared_state "
        "under key `game_architecture_spec` using `publish_shared_artifact`. It MUST contain:\n"
        "   - `agents`: array with one entry per approved persona, each having `agent_name`, "
        "`goals`, `allowed_tool_tags`, `memory_scope`, `environment_boundary`, and "
        "`dynamic_agent_creation: false`.\n"
        "   - `tool_contracts`: concise list of tools (`name`, `tags`, `inputs`, `outputs`).\n"
        "   - `orchestration_flow`: execution order, handoff depth limit, and HITL gates.\n"
        "   - `file_scaffold_plan`: target Python modules under `generated_agents/phd_cv_analyzer_nvidia/`.\n"
        "4. EFFICIENCY & STOP CONDITION: You do NOT need to call `design_game_spec` separately "
        "for each persona before publishing. As soon as `publish_shared_artifact` succeeds for "
        "`game_architecture_spec` covering all required personas and fields, call `terminate` immediately."
    )


def evaluate_architecture_rubric(
    before_artifacts: Dict[str, Any],
    after_artifacts: Dict[str, Any],
    expected_personas: List[str],
    run_status: str,
) -> Dict[str, Any]:
    """Identical rubric applied to both Branch A and Branch B outputs."""
    new_or_updated: Dict[str, Any] = {}
    for k, v in after_artifacts.items():
        if k not in before_artifacts or before_artifacts[k] != v:
            new_or_updated[k] = v

    combined_text = json.dumps(new_or_updated, ensure_ascii=False, default=str)
    lower = combined_text.lower()

    covered = [p for p in expected_personas if p.lower() in lower]
    missing = [p for p in expected_personas if p.lower() not in lower]

    has_goals = "goal" in lower
    has_actions_or_tools = ("tool" in lower) or ("action" in lower)
    has_memory = "memory" in lower
    has_environment = "environment" in lower
    has_game_dimensions = all([has_goals, has_actions_or_tools, has_memory, has_environment])

    has_no_spawn_guard = (
        "dynamic_agent_creation" in lower
        or "staticagentregistry" in lower
        or "no runtime agent" in lower
    )

    completed_in_time = run_status == "completed"
    published_artifact = len(new_or_updated) > 0
    all_personas_covered = len(expected_personas) > 0 and len(missing) == 0
    usable_for_coding_agent = (
        completed_in_time
        and published_artifact
        and all_personas_covered
        and has_game_dimensions
        and has_no_spawn_guard
    )

    return {
        "completed_within_300s": completed_in_time,
        "published_artifact_keys": sorted(new_or_updated.keys()),
        "published_artifact_chars": len(combined_text),
        "expected_persona_count": len(expected_personas),
        "personas_covered_count": len(covered),
        "personas_missing": missing,
        "has_game_dimensions": has_game_dimensions,
        "has_no_spawn_guard": has_no_spawn_guard,
        "usable_for_coding_agent": usable_for_coding_agent,
    }


def _build_nvidia_registry():
    if not load_colab_secret("NVIDIA_NIM_API_KEY"):
        nvidia_key = load_colab_secret("NVIDIA_API_KEY")
        if nvidia_key:
            os.environ["NVIDIA_NIM_API_KEY"] = nvidia_key

    default_fallbacks = [
        ("nvidia", "nvidia_nim/minimaxai/minimax-m3.1-flash"),
        ("openrouter", "openrouter/openrouter/free"),
    ]
    default_responder = make_fcc_litellm_responder(
        provider="nvidia",
        model="nvidia_nim/z-ai/glm-5.3-flash",
        fcc_base_url=None,
        fallback_providers=default_fallbacks,
        temperature=0.2,
    )
    agent_responders = build_agent_responders(
        model_map=NVIDIA_AGENT_MODELS,
        provider="nvidia",
        fcc_base_url=None,
        agent_fallbacks=NVIDIA_AGENT_FALLBACKS,
        temperature=0.2,
        gatekeeper_escalation_model=None,
    )
    return build_expert_team(
        generate_response=default_responder,
        agent_responders=agent_responders,
    )


def _build_dry_run_registry(expected_personas: List[str]):
    """Deterministic mock responders to verify capture + AB/BA + telemetry locally."""

    def coord_responder(payload: Dict[str, Any]) -> Dict[str, Any]:
        mem = payload.get("memory", [])
        tool_turns = [m for m in mem if m.get("type") == "tool_result"]
        if not tool_turns:
            return {"tool": "read_all_shared_artifacts", "args": {}}
        return {
            "tool": "call_agent",
            "args": {
                "agent_name": "ai_engineer",
                "task": (
                    "Synthesize domain_architecture and language_design into a complete GAME spec "
                    "for all approved personas, mapping every capability to Goals, Actions, Memory, "
                    "and Environment, then publish to shared_state."
                ),
            },
        }

    def ai_eng_responder(payload: Dict[str, Any]) -> Dict[str, Any]:
        mem = payload.get("memory", [])
        user_prompt = str(payload.get("user_input", ""))
        tool_turns = [m for m in mem if m.get("type") == "tool_result"]
        if not tool_turns:
            return {"tool": "read_all_shared_artifacts", "args": {}}
        # Branch B publishes directly in 1 step; Branch A simulates per-persona design_game_spec calls
        is_branch_b = "game_architecture_spec" in user_prompt
        spec_calls = [m for m in tool_turns if m.get("tool") == "design_game_spec"]
        pub_calls = [m for m in tool_turns if m.get("tool") == "publish_shared_artifact"]
        if not is_branch_b and len(spec_calls) < len(expected_personas):
            p_name = expected_personas[len(spec_calls)]
            return {
                "tool": "design_game_spec",
                "args": {
                    "agent_name": p_name,
                    "goals": [f"Fulfill {p_name} duties"],
                    "allowed_tool_tags": ["shared_state"],
                    "memory_scope": "fresh_per_call",
                    "environment_boundary": f"{p_name}_env",
                },
            }
        if not pub_calls:
            payload_obj = {
                "agents": [
                    {
                        "agent_name": p,
                        "goals": [f"Fulfill {p} duties"],
                        "allowed_tool_tags": ["shared_state"],
                        "memory_scope": "fresh_per_call",
                        "environment_boundary": f"{p}_env",
                        "dynamic_agent_creation": False,
                    }
                    for p in expected_personas
                ],
                "tool_contracts": [{"name": "verify_claim", "tags": ["verify"]}],
                "orchestration_flow": "Sequential + critic gates, handoff depth <= 3",
            }
            return {
                "tool": "publish_shared_artifact",
                "args": {
                    "artifact_key": "game_architecture_spec",
                    "payload": payload_obj,
                },
            }
        return {"tool": "terminate", "args": {"message": "Published game_architecture_spec."}}

    return build_expert_team(
        generate_response=coord_responder,
        agent_responders={
            "team_coordinator": coord_responder,
            "ai_engineer": ai_eng_responder,
        },
    )


def capture_ai_engineer_handoff(
    checkpoint_path: Path,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Run coordinator on a copy of the PhD checkpoint and halt right before `call_agent('ai_engineer', ...)`."""
    raw = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    shared_state = {
        "artifacts": copy.deepcopy(raw.get("artifacts") or {}),
        "hitl_approvals": copy.deepcopy(raw.get("hitl_approvals") or {}),
    }
    expected_personas = extract_expected_personas(shared_state)
    approved_gates = sorted(
        k
        for k, v in shared_state["hitl_approvals"].items()
        if isinstance(v, dict) and v.get("approved")
    )
    resume_prompt = (
        PHD_IDEA_PROMPT
        + "\n\n[RESUME MODE]\n"
        + f"- Already published shared_state artifacts: {sorted(shared_state['artifacts'].keys())}.\n"
        + f"- Already approved HITL gates: {approved_gates}.\n"
        + "- Do NOT re-run experts whose artifacts are already in shared_state or re-ask already-approved HITL gates.\n"
        + "- Read existing artifacts with `read_shared_artifact` as needed and continue directly from the next incomplete stage "
        "(pipeline order: research_major -> domain_architect -> HITL post_research_agents -> ai_language_engineer -> ai_engineer -> HITL pre_coding_loops -> coding_agent -> qa_agent -> qc_spec_reviewer -> qc_gatekeeper)."
    )

    registry = _build_dry_run_registry(expected_personas) if dry_run else _build_nvidia_registry()
    coordinator = registry.get_agent("team_coordinator")
    assert coordinator is not None

    telemetry = TelemetryCollector()

    def interceptor(agent_name: str, task: str, state: Dict[str, Any]) -> bool:
        return agent_name == "ai_engineer"

    captured: Optional[HandoffIntercepted] = None
    try:
        coordinator.run(
            user_input=resume_prompt,
            action_context_props={
                "agent_registry": registry,
                "shared_state": shared_state,
                "workspace_root": str(REPO_ROOT),
                "generated_output_dir": "generated_agents",
                "telemetry": telemetry,
                "handoff_interceptor": interceptor,
            },
            max_iterations=10,
            timeout_seconds=300.0,
        )
    except HandoffIntercepted as exc:
        captured = exc

    if captured is None:
        return {
            "captured": False,
            "reason": "team_coordinator stopped without invoking call_agent('ai_engineer', ...).",
            "capture_telemetry": telemetry.to_dict(),
        }

    return {
        "captured": True,
        "checkpoint_source": str(checkpoint_path),
        "target_agent": captured.agent_name,
        "task_a": captured.task,
        "snapshot_shared_state": captured.shared_state,
        "expected_personas": extract_expected_personas(captured.shared_state),
        "capture_telemetry": telemetry.to_dict(),
    }


def run_single_arm(
    arm_label: str,
    run_index: int,
    task: str,
    snapshot_shared_state: Dict[str, Any],
    expected_personas: List[str],
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Run `ai_engineer` in isolation on a fresh deep copy of the captured snapshot."""
    state_copy = copy.deepcopy(snapshot_shared_state)
    before_artifacts = copy.deepcopy(state_copy.get("artifacts", {}))

    registry = _build_dry_run_registry(expected_personas) if dry_run else _build_nvidia_registry()
    ai_engineer = registry.get_agent("ai_engineer")
    assert ai_engineer is not None

    telemetry = TelemetryCollector()
    t0 = time.monotonic()
    mem = ai_engineer.run(
        user_input=task,
        memory=Memory(),
        action_context_props={
            "shared_state": state_copy,
            "workspace_root": str(REPO_ROOT),
            "generated_output_dir": "generated_agents",
            "telemetry": telemetry,
        },
        max_iterations=min(SUBAGENT_MAX_ITERATIONS, MAX_ITERATIONS_CEILING),
        timeout_seconds=min(SUBAGENT_TIMEOUT_SECONDS, DEFAULT_TIMEOUT_SECONDS),
    )
    duration_ms = round((time.monotonic() - t0) * 1000.0, 1)

    memories = mem.get_memories()
    last_item = memories[-1] if memories else {"content": "No output produced."}
    if last_item.get("type") == "status" and last_item.get("status") in ("timeout", "max_iterations"):
        run_status = str(last_item["status"])
        iterations = int(last_item.get("iteration", 0))
    else:
        run_status = "completed"
        iterations = sum(
            1 for item in memories if item.get("type") in ("tool_result", "assistant", "error")
        )

    rubric = evaluate_architecture_rubric(
        before_artifacts=before_artifacts,
        after_artifacts=state_copy.get("artifacts", {}),
        expected_personas=expected_personas,
        run_status=run_status,
    )

    return {
        "run_index": run_index,
        "arm": arm_label,
        "status": run_status,
        "iterations": iterations,
        "duration_ms": duration_ms,
        "rubric": rubric,
        "telemetry_summary": telemetry.summary(),
        "telemetry_events": telemetry.events,
        "last_memory_item": last_item,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Controlled AB/BA handoff test for ai_engineer (PhD case).")
    parser.add_argument("--pairs", type=int, default=2, help="Number of counterbalanced pairs (1=AB, 2=AB+BA).")
    parser.add_argument("--recapture", action="store_true", help="Force fresh capture of coordinator task_a.")
    parser.add_argument("--dry-run", action="store_true", help="Use deterministic mock responders (no API calls).")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    snap_file = OUT_DIR / ("capture_snapshot_dryrun.json" if args.dry_run else "capture_snapshot.json")
    res_file = OUT_DIR / ("ab_results_dryrun.json" if args.dry_run else "ab_results.json")

    if snap_file.is_file() and not args.recapture:
        snapshot = json.loads(snap_file.read_text(encoding="utf-8"))
        print(f"Loaded frozen snapshot: {snap_file}")
    else:
        print(f"Capturing real `ai_engineer` handoff from: {CHECKPOINT_PATH}")
        snapshot = capture_ai_engineer_handoff(CHECKPOINT_PATH, dry_run=args.dry_run)
        snap_file.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
        if not snapshot.get("captured"):
            print("CAPTURE FAILED:", snapshot.get("reason"))
            sys.exit(1)
        print(f"Saved frozen snapshot: {snap_file}")

    task_a: str = snapshot["task_a"]
    snapshot_state: Dict[str, Any] = snapshot["snapshot_shared_state"]
    expected_personas: List[str] = snapshot["expected_personas"]
    task_b: str = build_branch_b_task(snapshot_state, expected_personas)

    schedule: List[str] = []
    for pair_idx in range(max(1, args.pairs)):
        schedule.extend(["A", "B"] if pair_idx % 2 == 0 else ["B", "A"])

    print(f"\nSchedule ({len(schedule)} runs): {schedule}")
    print(f"Expected personas ({len(expected_personas)}): {expected_personas}\n")

    runs: List[Dict[str, Any]] = []
    for idx, arm in enumerate(schedule, 1):
        task = task_a if arm == "A" else task_b
        print(f"--- Running [{idx}/{len(schedule)}] Arm {arm} ---")
        res = run_single_arm(
            arm_label=arm,
            run_index=idx,
            task=task,
            snapshot_shared_state=snapshot_state,
            expected_personas=expected_personas,
            dry_run=args.dry_run,
        )
        runs.append(res)
        r = res["rubric"]
        ts = res["telemetry_summary"]
        print(
            f"Arm {arm}: status={res['status']} | iters={res['iterations']} | "
            f"duration={res['duration_ms']}ms | usable={r['usable_for_coding_agent']} | "
            f"personas={r['personas_covered_count']}/{r['expected_persona_count']} | "
            f"dropped_tools={ts['dropped_tool_calls_total']} | fallbacks={ts['llm_fallback_count']}"
        )

    report = {
        "dry_run": args.dry_run,
        "schedule": schedule,
        "expected_personas": expected_personas,
        "task_a": task_a,
        "task_b": task_b,
        "runs": runs,
    }
    res_file.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    print(f"\nSaved AB/BA report: {res_file}")


if __name__ == "__main__":
    main()
