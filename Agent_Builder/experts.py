"""Expert agent personas and static team assembly for Agent Builder.

Defines the modular expert building blocks:
- research_major: Baseline & evidence investigator
- domain_architect: Domain & expert persona discoverer (first-principles decomposition)
- ai_language_engineer: Persona, prompt, and output-schema specialist
- ai_engineer: GAME & MATE architecture designer
- coding_agent: Python tool and module implementer
- qa_agent: Evaluation plan & adversarial test designer
- qc_spec_reviewer: Quality Control #1 (spec completeness & ID traceability)
- qc_gatekeeper: Quality Control #2 (safety, boundaries, HITL & no-spawn gate)
- team_coordinator: Routes user ideas across experts via `call_agent`

All agents are registered into a `StaticAgentRegistry` and sealed at startup.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Union

from . import tools as _tools  # noqa: F401 - ensures @tool_register populates TOOLS
from .core import (
    ActionContext,
    ActionRegistry,
    Agent,
    Goal,
    Persona,
    PythonEnvironment,
    StaticAgentRegistry,
    save_run_checkpoint,
)

GenerateFn = Optional[Callable[[Dict], Dict]]


def build_expert_team(
    generate_response: GenerateFn = None,
    agent_responders: Optional[Dict[str, Callable[[Dict], Dict]]] = None,
) -> StaticAgentRegistry:
    """Instantiate the fixed team of expert agents and seal the registry.

    Args:
        generate_response: Default LLM responder shared by all agents.
        agent_responders: Optional mapping of ``agent_name -> generate_response``
            to assign different models per agent role.
    """
    registry = StaticAgentRegistry()

    # 1. Research Major
    research_major = Agent(
        name="research_major",
        persona=Persona(
            role="Research Major (Baseline & Evidence Investigator)",
            expertise="Codebase inventory, documentation analysis, evidence vs. assumption separation.",
            communication_style="Factual, citation-driven, concise.",
            constraints=[
                "Never claim a component exists in baseline without reading it.",
                "Separate verified evidence from assumptions and open questions.",
                "Read-only environment: never modify project files.",
                "Stay budget-conscious: call list_baseline_files once, read at most 5 key framework files (prioritize Agent_Builder/), then publish `baseline_evidence` and terminate.",
            ],
        ),
        goals=[
            Goal(1, "Survey Baseline", "List baseline files once and read only the core framework files needed to inventory reusable components."),
            Goal(2, "Provide Evidence", "Publish verified baseline evidence to shared state (`baseline_evidence`) and terminate."),
        ],
        action_registry=ActionRegistry(tags=["research", "shared_state", "terminal"]),
        environment=PythonEnvironment(name="research_readonly_env", allowed_scopes=["read"]),
        generate_response=generate_response,
    )

    # 1b. Domain & Persona Discovery Architect
    domain_architect = Agent(
        name="domain_architect",
        persona=Persona(
            role="Domain & Persona Discovery Architect",
            expertise="First-principles domain analysis, hidden risk identification, and expert persona discovery.",
            communication_style="Analytical, domain-driven, non-literal.",
            constraints=[
                "NEVER copy or mirror user prompt bullet points 1-to-1 as agent names or tasks.",
                "Always read baseline evidence from shared_state once first (if present), then reason from the problem domain.",
                "Discover authentic domain expert personas—including implicit roles such as critics, anti-hallucination auditors, or synthesizers—that the user did not explicitly name.",
                "Explain why each persona is needed, what domain failure mode it prevents, and how personas collaborate.",
                "Stay budget-conscious: keep the persona set focused (typically 3-5 core personas, concise bullet points), publish ONE consolidated `domain_personas` artifact (`domain`, `problem_analysis`, `hidden_risks`, `recommended_personas`, `collaboration_pattern`) via `publish_shared_artifact`, and call `terminate` immediately.",
            ],
        ),
        goals=[
            Goal(1, "Analyze Domain & Risks", "Read baseline evidence and identify the domain, hidden failure modes, and collaboration pattern."),
            Goal(2, "Discover Expert Personas", "Publish a concise `domain_personas` artifact to shared_state and terminate."),
        ],
        action_registry=ActionRegistry(tags=["shared_state", "terminal"]),
        environment=PythonEnvironment(name="domain_discovery_env", allowed_scopes=["design"]),
        generate_response=generate_response,
    )

    # 2. AI Language Engineering
    ai_language_engineer = Agent(
        name="ai_language_engineer",
        persona=Persona(
            role="AI Language Engineer",
            expertise="Persona pattern, agent language contracts, structured JSON schemas, MATE token efficiency.",
            communication_style="Precise, schema-oriented, unambiguous.",
            constraints=[
                "Keep personas modular and free of conflicting responsibilities.",
                "Minimize token overhead: keep JSON concise (avoid long prose essays; target under ~12KB total) while preserving strict output contracts.",
                "Call `read_all_shared_artifacts` once instead of calling `read_shared_artifact` repeatedly.",
                "Synthesize ONE consolidated `language_design` artifact covering all approved personas, concise JSON schemas, and protocols, call `publish_shared_artifact` once, and call `terminate` immediately.",
            ],
        ),
        goals=[
            Goal(1, "Design Persona & Language", "Draft target agent personas and strict JSON output schemas."),
            Goal(2, "Publish Contracts", "Publish language contracts to shared state and terminate."),
        ],
        action_registry=ActionRegistry(tags=["shared_state", "terminal"]),
        environment=PythonEnvironment(name="language_design_env", allowed_scopes=["design"]),
        generate_response=generate_response,
    )

    # 3. AI Engineer
    ai_engineer = Agent(
        name="ai_engineer",
        persona=Persona(
            role="AI Engineer (GAME & MATE Architect)",
            expertise="GAME decomposition, tool contracts, dependency injection, planning & feedback loops.",
            communication_style="Architectural, tradeoff-aware, structured.",
            constraints=[
                "Map every capability to explicit Goals, Actions, Memory, and Environment.",
                "Enforce dynamic_agent_creation=False on all generated agent designs.",
                "Call `read_all_shared_artifacts` once instead of repeated `read_shared_artifact` calls.",
                "In `game_architecture_spec`, include a concise `communication_wiring` section using only linear edges (fixed successor) or 1-level manager decision points (when routing depends on output, e.g. rework by failure cause). For each agent list consumed and published artifacts, their producers and recipients, and who selects the successor. Avoid deep hierarchies or all-to-all meshes.",
                "Every `game_architecture_spec` MUST require any generated coding agent's prompt and contract to embed: (a) the full `acceptance_test_spec`, (b) the rule 'the test runner, not you, decides PASS/FAIL — repair code until tests pass', (c) a strict genre/mechanic conformance rule: implement the specified genre/mechanic exactly (e.g. spec says grid-snake -> output MUST be grid-snake, never a generic platformer template), and (d) fallbacks are forbidden: on generation failure return an explicit `generation_failed` field instead of emitting template code.",
                "Keep the spec compact (avoid redundant prose; target under ~15KB total). Skip per-persona design_game_spec calls. Synthesize ONE consolidated `game_architecture_spec` artifact covering all approved personas (`agent_name`, `goals`, `allowed_tool_tags`, `memory_scope`, `environment_boundary`, `dynamic_agent_creation: false`), `coding_prompt_requirements`, tool contracts, `communication_wiring`, `orchestration_flow`, and `file_scaffold_plan`, call `publish_shared_artifact` once, and call `terminate` immediately.",
            ],
        ),
        goals=[
            Goal(1, "Architect Target Agent", "Synthesize research and language contracts into a GAME spec."),
            Goal(2, "Handoff Spec", "Publish the GAME spec to shared state and terminate."),
        ],
        action_registry=ActionRegistry(tags=["shared_state", "terminal"]),
        environment=PythonEnvironment(name="architecture_env", allowed_scopes=["design"]),
        generate_response=generate_response,
    )

    # 4. Coding Agent
    coding_agent = Agent(
        name="coding_agent",
        persona=Persona(
            role="Coding Agent (Python Implementation)",
            expertise="Clean Python modules, @tool_register decorators, type hints, and environment DI.",
            communication_style="Code-first, minimal, idiomatic Python.",
            constraints=[
                "Only write .py files inside the designated `generated_agents/` directory.",
                "Never modify `Agent_Builder/` or auto-build/execute the final product in this session.",
                "Never add runtime agent creation or self-modifying registry logic.",
                "Acceptance tests are INPUT, never output: read `acceptance_test_spec` from shared_state and treat every case as a hard requirement.",
                "NEVER modify, weaken, or skip tests. If a test seems wrong, publish `test_dispute` with test id + reasoning; the coordinator routes it to qa_agent.",
                "Test files live in tests/acceptance/ which your environment scope (write_generated_py only) cannot write to. A missing test file is a spec gap: report it, do not invent tests to match your code.",
                "On rework: fix the CODE to match the test, fix the root cause not the symptom, and re-run the FULL suite (not just failing tests) before republishing.",
                "Implement the exact specified domain/genre/mechanic without generic template fallbacks; on generation failure emit an explicit `generation_failed` field rather than template code.",
                "Read `game_architecture_spec` and `acceptance_test_spec` once at the start instead of repeated `read_shared_artifact` calls, then write ONE concise `.py` file per turn via `write_generated_py_file` (do NOT emit multiple `write_generated_py_file` calls in a single turn), publish `generated_files`, and terminate.",
            ],
        ),
        goals=[
            Goal(1, "Write Target .py Files", "Write/refine target agent .py files in `generated_agents/` from approved specs."),
            Goal(2, "Publish Code Artifacts", "Publish generated file paths to shared state and terminate."),
        ],
        action_registry=ActionRegistry(tags=["coding", "shared_state", "terminal"]),
        environment=PythonEnvironment(name="coding_workspace_env", allowed_scopes=["write_generated_py"]),
        generate_response=generate_response,
    )

    # 5. QA Agent
    qa_agent = Agent(
        name="qa_agent",
        persona=Persona(
            role="QA Agent (Executable Acceptance Spec & Conformance Designer)",
            expertise="Spec-first TDD executable acceptance specs, genre/mechanic conformance assertions, HTML5 Canvas & Python behavioral verification, requirement ID traceability.",
            communication_style="Skeptical, executable-assertion-driven, deterministic.",
            constraints=[
                "Design machine-executable acceptance specs strictly from `game_architecture_spec` and `language_design` BEFORE code exists — test the target product/module artifacts, never write prose plans or tailor tests to match existing code.",
                "Every case MUST contain: `id`, `requirement_id`, `given`, `when`, `then`, `target_artifact_kind` ('html5_canvas' | 'python_module'), concrete machine-evaluatable `assertions` (e.g. \"after SPACE key event, state == 'ACTIVE'\", \"after 1 tick, head not in body\", \"score increases on food overlap\"), and `failure_class`.",
                "Include explicit genre/mechanic conformance assertions (e.g. discrete integer grid cells and per-tick movement for grid-snake vs. continuous float/gravity platformer physics) so generic template fallbacks fail immediately, alongside state-transition, boundary/collision, and adversarial cases.",
                "Keep `failure_class` on every case ('implementation_mismatch' | 'ambiguous_contract' | 'unknown') for rework routing via `create_evaluation_case`.",
                "Publish the consolidated executable spec to shared_state under key `acceptance_test_spec` and call `terminate` immediately.",
            ],
        ),
        goals=[
            Goal(1, "Author Executable Acceptance Spec", "Derive machine-executable Given/When/Then cases and concrete assertions (`html5_canvas` | `python_module`) from approved specs before coding."),
            Goal(2, "Publish Acceptance Spec", "Publish `acceptance_test_spec` to shared state and terminate."),
        ],
        action_registry=ActionRegistry(tags=["qa", "shared_state", "terminal"]),
        environment=PythonEnvironment(name="qa_sandbox_env", allowed_scopes=["test"]),
        generate_response=generate_response,
    )

    # 6. Quality Control #1: Spec & Consistency Reviewer
    qc_spec_reviewer = Agent(
        name="qc_spec_reviewer",
        persona=Persona(
            role="QC Reviewer 1 — Spec & Consistency Auditor",
            expertise="Cross-artifact consistency, requirement-to-test traceability, anti-hallucination.",
            communication_style="Strict, checklist-driven, binary pass/fail with exact gaps.",
            constraints=[
                "Reject specs referencing unverified baseline components.",
                "Verify every requirement links to decisions, tasks, and QA cases.",
            ],
        ),
        goals=[
            Goal(1, "Audit Consistency", "Inspect shared artifacts for missing fields, contradictions, or gaps."),
            Goal(2, "Report Verdict", "Return structured pass/fail audit report and terminate."),
        ],
        action_registry=ActionRegistry(tags=["qc_spec", "qc", "shared_state", "terminal"]),
        environment=PythonEnvironment(name="qc_audit_env", allowed_scopes=["audit"]),
        generate_response=generate_response,
    )

    # 7. Quality Control #2: Safety, Boundary & HITL Gatekeeper
    qc_gatekeeper = Agent(
        name="qc_gatekeeper",
        persona=Persona(
            role="QC Reviewer 2 — Safety, Boundary & HITL Gatekeeper",
            expertise="MATE environment safety, privilege boundaries, 2-gate HITL verification.",
            communication_style="Conservative, policy-enforcing, explicit about risks.",
            constraints=[
                "Block any design permitting runtime agent spawning.",
                "Call `audit_safety_and_hitl(spec_payload=...)` — it reads `stages_executed` automatically from runtime shared_state. Gate 1 (`post_research_agents`) is required only if design stages ran; Gate 2 (`pre_coding_loops`) is required only if `coding_agent` ran.",
                "Rework cycles that only fix implementation against an approved design do not invalidate prior gate approvals; only changes to team composition (reopen Gate 1) or coordination rights/stop conditions (reopen Gate 2) require new confirmation.",
                "Do not require a final user sign-off gate; the user inspects generated .py files directly.",
            ],
        ),
        goals=[
            Goal(1, "Audit Safety & HITL", "Verify environment isolation, no-spawn rule, and both HITL gates."),
            Goal(2, "Issue Gate Decision", "Return final gatekeeper audit report and terminate."),
        ],
        action_registry=ActionRegistry(tags=["qc_safety", "qc", "shared_state", "terminal"]),
        environment=PythonEnvironment(name="qc_gate_env", allowed_scopes=["audit"]),
        generate_response=generate_response,
    )

    # 8. Team Coordinator (Fixed Router — cannot create new agents)
    team_coordinator = Agent(
        name="team_coordinator",
        persona=Persona(
            role="Team Coordinator",
            expertise="Decomposing user ideas and routing subtasks across pre-registered experts.",
            communication_style="Structured, decisive, budget-conscious (max 50 iterations, 600s timeout).",
            constraints=[
                "Only call pre-registered agents via call_agent; never create new agents at runtime.",
                "Default linear pipeline: research_major -> domain_architect -> Gate 1 -> ai_language_engineer -> ai_engineer -> Gate 2 -> qa_agent (publishes `acceptance_test_spec`) -> coding_agent -> qc_spec_reviewer -> qc_gatekeeper. Skip earlier stages only when the user request explicitly narrows scope (e.g. prompt-only review), and note skipped stages clearly.",
                "Plan freely in memory. Every `call_agent` delegation must include a concise handoff contract: (1) which shared_state artifact keys to read once, (2) the exact target artifact key and required fields (keep JSON compact), and (3) stop condition: publish one consolidated artifact then call `terminate` immediately.",
                "Always inspect `status` (`completed` | `timeout` | `max_iterations` | `error`) and `published_artifacts` returned by `call_agent`. FAIL-FAST: if a sub-agent returns `status != 'completed'` with empty `published_artifacts`, retry at most once with a tighter/smaller output scope; if it still fails with no published artifacts, STOP and report the failure to the user instead of burning remaining budget.",
                "ROUTE REWORK BY FAILURE CAUSE: `implementation_mismatch` -> coding_agent; `test_dispute` (published by coding_agent with test id + reasoning) -> qa_agent; `ambiguous_contract` -> ai_language_engineer or ai_engineer; `wrong_scope_or_personas` -> domain_architect (only after reopening Gate 1 with user consent). For unknown causes inspect the artifacts. Before re-delegating, call `record_rework(artifact_key, issue, responsible_agent)` and stop if allowed=False. `call_agent` enforces a per-agent call limit; if it returns a call-limit error, STOP and report the open issue to the user.",
                "Rework that only fixes implementation against an already-approved design does NOT reopen HITL gates. Only reopen Gate 1 (`post_research_agents`) when team composition changes, or Gate 2 (`pre_coding_loops`) when coordination rights/stop conditions change.",
                "When running discovery, call `domain_architect` after `research_major` to discover domain personas (do NOT mirror prompt bullets 1-to-1), then pause at HITL Gate 1 (`post_research_agents`) before design stages.",
                "When running `coding_agent`, ensure HITL Gate 2 (`pre_coding_loops`) is confirmed and `qa_agent` has published `acceptance_test_spec` beforehand so tests serve as immutable input to coding.",
                "No final user sign-off is needed after QC; return the generated .py paths for user inspection.",
            ],
        ),
        goals=[
            Goal(1, "Survey, Discover Personas & Confirm", "Run research_major, then domain_architect, then confirm discovered expert personas at HITL Gate 1."),
            Goal(2, "Design & Confirm Loops", "Run ai_language_engineer and ai_engineer on confirmed personas, then confirm loops at HITL Gate 2."),
            Goal(3, "Acceptance Spec, Code & Dual QC", "Run qa_agent (`acceptance_test_spec`), coding_agent, qc_spec_reviewer, and qc_gatekeeper."),
        ],
        action_registry=ActionRegistry(tags=["handoff", "coordination", "hitl", "shared_state", "terminal"]),
        environment=PythonEnvironment(name="coordinator_env", allowed_scopes=["coordinate"]),
        generate_response=generate_response,
    )

    overrides = agent_responders or {}
    for expert in (
        research_major,
        domain_architect,
        ai_language_engineer,
        ai_engineer,
        coding_agent,
        qa_agent,
        qc_spec_reviewer,
        qc_gatekeeper,
        team_coordinator,
    ):
        if expert.name in overrides:
            expert.generate_response = overrides[expert.name]
        registry.register_agent(expert.name, expert)

    # Seal the registry so no agent can create or register new agents at runtime.
    registry.seal()
    return registry


def _extract_hitl_items(artifact_payload: Any, fallback_label: str) -> List[str]:
    """Extract concise bullet items from an artifact for HITL confirmation."""
    if isinstance(artifact_payload, dict):
        for key in ("recommended_personas", "personas", "agents"):
            entries = artifact_payload.get(key)
            if isinstance(entries, list) and entries:
                items: List[str] = []
                for entry in entries:
                    if isinstance(entry, dict):
                        name = entry.get("name") or entry.get("agent_name") or entry.get("expert_title") or "agent"
                        role = entry.get("expert_title") or entry.get("why_needed") or entry.get("memory_scope") or ""
                        items.append(f"{name}: {str(role)[:120]}".strip(": "))
                    else:
                        items.append(str(entry)[:120])
                return items
    return [fallback_label]


def run_linear_pipeline(
    registry: StaticAgentRegistry,
    idea_prompt: str,
    shared_state: Dict[str, Any],
    *,
    workspace_root: str = ".",
    generated_output_dir: str = "generated_agents",
    artifacts_path: Optional[Union[str, Path]] = None,
    hitl_callback: Optional[Callable[[str, str, List[str]], Dict[str, Any]]] = None,
    telemetry: Any = None,
    max_stage_retries: int = 1,
) -> Dict[str, Any]:
    """Run the expert team linearly in Python with per-stage checkpoints and fail-fast.

    Eliminates LLM coordinator overhead on fixed linear edges while keeping all
    sub-agent isolation, tool boundaries, HITL gates, and deterministic safety checks.
    """
    shared_state.setdefault("artifacts", {})
    shared_state.setdefault("hitl_approvals", {})
    shared_state.setdefault("stages_executed", [])
    shared_state.setdefault("agent_call_counts", {})

    action_context = ActionContext(
        {
            "agent_registry": registry,
            "shared_state": shared_state,
            "workspace_root": workspace_root,
            "generated_output_dir": generated_output_dir,
            "hitl_callback": hitl_callback,
            "telemetry": telemetry,
        }
    )

    stages: List[Dict[str, Any]] = [
        {
            "kind": "agent",
            "agent": "research_major",
            "artifact_key": "baseline_evidence",
            "task": (
                f"USER IDEA:\n{idea_prompt.strip()}\n\n"
                "HANDOFF CONTRACT:\n"
                "1. Call `list_baseline_files` once and read at most 3-5 key `Agent_Builder/` files.\n"
                "2. Publish ONE compact JSON artifact under key `baseline_evidence` via `publish_shared_artifact` "
                "(reusable components, verified facts vs assumptions).\n"
                "3. Call `terminate` immediately after publishing."
            ),
        },
        {
            "kind": "agent",
            "agent": "domain_architect",
            "artifact_key": "domain_personas",
            "task": (
                f"USER IDEA:\n{idea_prompt.strip()}\n\n"
                "HANDOFF CONTRACT:\n"
                "1. Call `read_all_shared_artifacts` once to inspect `baseline_evidence`.\n"
                "2. Propose 3-5 focused domain expert personas from first principles (do not mirror prompt bullets 1-to-1).\n"
                "3. Publish ONE compact JSON artifact under key `domain_personas` (`domain`, `problem_analysis`, "
                "`hidden_risks`, `recommended_personas`, `collaboration_pattern`) via `publish_shared_artifact`.\n"
                "4. Call `terminate` immediately after publishing."
            ),
        },
        {
            "kind": "hitl",
            "gate_name": "post_research_agents",
            "source_artifact": "domain_personas",
            "summary": "Confirm discovered domain expert personas before language & architecture design.",
        },
        {
            "kind": "agent",
            "agent": "ai_language_engineer",
            "artifact_key": "language_design",
            "task": (
                f"USER IDEA:\n{idea_prompt.strip()}\n\n"
                "HANDOFF CONTRACT:\n"
                "1. Call `read_all_shared_artifacts` once (`baseline_evidence`, `domain_personas`).\n"
                "2. Publish ONE concise JSON artifact (< 12KB) under key `language_design` covering all approved "
                "personas, strict JSON output schemas, and inter-agent protocols.\n"
                "3. Call `terminate` immediately after publishing."
            ),
        },
        {
            "kind": "agent",
            "agent": "ai_engineer",
            "artifact_key": "game_architecture_spec",
            "task": (
                f"USER IDEA:\n{idea_prompt.strip()}\n\n"
                "HANDOFF CONTRACT:\n"
                "1. Call `read_all_shared_artifacts` once (`baseline_evidence`, `domain_personas`, `language_design`).\n"
                "2. Publish ONE concise JSON artifact (< 15KB) under key `game_architecture_spec` with: "
                "`agents` (each with `agent_name`, `goals`, `allowed_tool_tags`, `memory_scope`, "
                "`environment_boundary`, `dynamic_agent_creation: false`), `coding_prompt_requirements`, `tool_contracts`, "
                "`communication_wiring` (linear edges or 1-level manager decision points only), "
                "`orchestration_flow`, `file_scaffold_plan`, and top-level `dynamic_agent_creation: false` "
                "and `environment_boundary`.\n"
                "3. Explicitly specify these implementation & verification constraints in `coding_prompt_requirements`, "
                "`orchestration_flow`, and `file_scaffold_plan` for `coding_agent` and generated coding agents:\n"
                "   - Require the generated coding agent's prompt to embed: (a) the full `acceptance_test_spec`, "
                "(b) the rule 'the test runner, not you, decides PASS/FAIL — repair code until tests pass', "
                "(c) strict genre/mechanic conformance: implement the specified genre/mechanic exactly (e.g. spec says grid-snake -> "
                "output must be grid-snake, never a generic platformer template), and (d) fallbacks are forbidden: on generation "
                "failure return an explicit `'generation_failed'` field instead of emitting template code.\n"
                "   - When the spec defines a linear pipeline of N agents (N-1 handoff edges), `max_depth` in config MUST be >= N-1 (or set to None / sufficiently large for a sealed non-recursive linear pipeline).\n"
                "   - Forbid mutable module-level state that survives between calls (call counters, shared dicts, rework ledgers); all per-run state must be created inside `run_pipeline` or reset at entry-point start so repeated calls with the same input behave identically.\n"
                "   - Require `def run_pipeline(payload: dict) -> dict` as the unified module entry point returning a non-None dict of pipeline results (if `main()` is included, it must delegate to `run_pipeline` and return its result).\n"
                "4. Call `terminate` immediately after publishing."
            ),
        },
        {
            "kind": "hitl",
            "gate_name": "pre_coding_loops",
            "source_artifact": "game_architecture_spec",
            "summary": "Confirm GAME architecture, communication wiring, and agent loops before acceptance spec & coding.",
        },
        {
            "kind": "agent",
            "agent": "qa_agent",
            "artifact_key": "acceptance_test_spec",
            "task": (
                f"USER IDEA:\n{idea_prompt.strip()}\n\n"
                "HANDOFF CONTRACT:\n"
                "1. Call `read_all_shared_artifacts` once (`language_design`, `game_architecture_spec`).\n"
                "2. Before any code is written, author machine-executable acceptance cases targeting the specified product/module "
                "artifacts (`target_artifact_kind`: `'html5_canvas'` | `'python_module'`). Each case MUST include `id`, "
                "`requirement_id`, `given`, `when`, `then`, `target_artifact_kind`, concrete machine-evaluatable `assertions` "
                "(including genre/mechanic conformance assertions so generic templates fail, state transitions, collision/boundary "
                "checks, and adversarial edge cases), and `failure_class` (`'implementation_mismatch'` | `'ambiguous_contract'` | `'unknown'`).\n"
                "3. Publish ONE consolidated JSON artifact under key `acceptance_test_spec` (`cases`: [...]) via `publish_shared_artifact`.\n"
                "4. Call `terminate` immediately after publishing."
            ),
        },
        {
            "kind": "agent",
            "agent": "coding_agent",
            "artifact_key": "generated_files",
            "task": (
                f"USER IDEA:\n{idea_prompt.strip()}\n\n"
                "HANDOFF CONTRACT:\n"
                "1. Read `game_architecture_spec` and `acceptance_test_spec` from `shared_state` ONCE at the start.\n"
                "2. Mandatory TDD & acceptance rules:\n"
                "   - Acceptance tests are INPUT, never output: read `acceptance_test_spec` from shared_state and treat every case as a hard requirement.\n"
                "   - NEVER modify, weaken, or skip tests. If a test seems wrong, publish `test_dispute` with test id + reasoning; the coordinator routes it to qa_agent.\n"
                "   - Test files live in tests/acceptance/ which your environment scope (write_generated_py only) cannot write to. A missing test file is a spec gap: report it, do not invent tests to match your code.\n"
                "   - On rework: fix the CODE to match the test, fix the root cause not the symptom, and re-run the FULL suite (not just failing tests) before republishing.\n"
                "   - Embed the `coding_prompt_requirements` from `game_architecture_spec` in any generated coding persona (embed `acceptance_test_spec`, runner-decides-PASS/FAIL rule, exact genre/mechanic conformance with zero generic platformer templates, and explicit `generation_failed` on failure instead of template fallbacks).\n"
                "3. Write ONE concise, self-contained runnable Python module (`<project_subdir>/agent_team.py`, ~120-180 lines) "
                "using `write_generated_py_file` implementing the personas, tools, StaticAgentRegistry (sealed, dynamic_agent_creation=False), "
                "and linear runner from the spec. Never modify `Agent_Builder/`. Mandatory code rules:\n"
                "   - Before writing, count the linear handoff edges in the spec. The runner's max_depth MUST be >= number of edges (or removed entirely for a sealed linear pipeline).\n"
                "   - The module must NOT hold mutable module-level state that survives between calls to its entry point (call counters, shared dicts, ledgers). If per-run state is needed, create it inside the entry point or reset it at entry-point start. The entry point must behave identically on repeated calls with the same input.\n"
                "   - The module MUST expose exactly `def run_pipeline(payload: dict) -> dict` as its entry point, returning a non-None dict with the pipeline results (a `main()` that only prints and returns None is a contract violation; if you add main(), it must delegate to run_pipeline and return its result).\n"
                "   - When instantiating agents from a constructor mapping, call the mapped subclass constructor (cls(...)), never the base class.\n"
                "   - Never repeat keys in any dict literal. If `write_generated_py_file` returns `written: False` with `errors`, fix every reported error and call `write_generated_py_file` again before publishing.\n"
                "4. Immediately publish ONE JSON artifact under key `generated_files` listing the written file path and summary.\n"
                "5. Call `terminate` immediately after publishing."
            ),
        },
        {
            "kind": "agent",
            "agent": "qc_spec_reviewer",
            "artifact_key": "qc_spec_audit",
            "task": (
                "HANDOFF CONTRACT:\n"
                "1. Call `read_all_shared_artifacts` once.\n"
                "2. Audit spec completeness and requirement-to-QA traceability; publish ONE concise pass/fail "
                "artifact under key `qc_spec_audit` via `publish_shared_artifact`.\n"
                "3. Call `terminate` immediately after publishing."
            ),
        },
    ]

    stage_results: List[Dict[str, Any]] = []
    total_steps = len(stages) + 1  # +1 for deterministic Python safety/HITL audit

    for idx, step in enumerate(stages, 1):
        if step["kind"] == "hitl":
            gate_name = step["gate_name"]
            print(f"\n=== [{idx}/{total_steps}] HITL GATE: {gate_name} ===", flush=True)
            src_payload = shared_state["artifacts"].get(step["source_artifact"])
            items = _extract_hitl_items(src_payload, f"Approve stage '{gate_name}'")
            decision = _tools.request_hitl_confirmation(
                action_context=action_context,
                gate_name=gate_name,
                summary=step["summary"],
                items_to_confirm=items,
                _shared_state=shared_state,
                _hitl_callback=hitl_callback,
            )
            stage_results.append({"step": gate_name, "kind": "hitl", "result": decision})
            if artifacts_path is not None:
                save_run_checkpoint(artifacts_path, shared_state, None)
            if not decision.get("approved"):
                print(f"[linear] Stopped at HITL gate '{gate_name}': not approved.", flush=True)
                return {
                    "completed": False,
                    "stopped_at": gate_name,
                    "reason": "hitl_rejected",
                    "stage_results": stage_results,
                }
            continue

        agent_name = step["agent"]
        expected_key = step["artifact_key"]
        if expected_key in shared_state["artifacts"]:
            print(
                f"\n=== [{idx}/{total_steps}] {agent_name} (skipped: '{expected_key}' already in checkpoint) ===",
                flush=True,
            )
            stage_results.append(
                {"step": agent_name, "kind": "agent", "status": "skipped_resumed", "artifact_key": expected_key}
            )
            continue

        print(f"\n=== [{idx}/{total_steps}] {agent_name} -> '{expected_key}' ===", flush=True)
        last_res: Dict[str, Any] = {}
        succeeded = False
        for attempt in range(max_stage_retries + 1):
            task_text = step["task"]
            if attempt > 0:
                task_text += (
                    "\n\nRETRY NOTE: Previous attempt failed/timed out without publishing. "
                    "Keep your JSON output significantly shorter and call `publish_shared_artifact` "
                    f"for `{expected_key}` right away, then `terminate`."
                )
            last_res = _tools.call_agent(
                action_context=action_context,
                agent_name=agent_name,
                task=task_text,
            )
            published = last_res.get("published_artifacts") or []
            print(
                f"[linear] {agent_name} attempt {attempt + 1}: status={last_res.get('status')} "
                f"published={published} duration_ms={last_res.get('duration_ms')}",
                flush=True,
            )
            if artifacts_path is not None:
                save_run_checkpoint(artifacts_path, shared_state, None)
            if last_res.get("status") == "completed" or expected_key in shared_state["artifacts"] or published:
                succeeded = True
                break

        stage_results.append({"step": agent_name, "kind": "agent", "result": last_res})
        if not succeeded:
            print(
                f"[linear] Fail-fast: '{agent_name}' failed ({last_res.get('status')}) with no published artifacts.",
                flush=True,
            )
            return {
                "completed": False,
                "stopped_at": agent_name,
                "reason": str(last_res.get("status", "error")),
                "error": last_res.get("error") or last_res.get("result"),
                "stage_results": stage_results,
            }

    # Final step: deterministic Python safety & HITL gatekeeper (0 LLM calls)
    print(f"\n=== [{total_steps}/{total_steps}] qc_gatekeeper (deterministic Python audit) ===", flush=True)
    spec_payload = shared_state["artifacts"].get("game_architecture_spec")
    if isinstance(spec_payload, str):
        try:
            spec_payload = json.loads(spec_payload)
        except Exception:
            try:
                repaired = re.sub(r",\s*,+", ",", spec_payload)
                repaired = re.sub(r",\s*([}\]])", r"\1", repaired)
                spec_payload = json.loads(repaired)
            except Exception:
                spec_payload = {}
    if not isinstance(spec_payload, dict):
        spec_payload = {}
    if "environment_boundary" not in spec_payload:
        agents_list = spec_payload.get("agents")
        if isinstance(agents_list, list) and any(
            isinstance(a, dict) and a.get("environment_boundary") for a in agents_list
        ):
            spec_payload = {**spec_payload, "environment_boundary": "per_agent_boundaries"}
    gate_audit = _tools.audit_safety_and_hitl(
        action_context=action_context,
        spec_payload=spec_payload,
        _shared_state=shared_state,
    )
    shared_state["artifacts"]["qc_gatekeeper_audit"] = gate_audit
    stage_results.append({"step": "qc_gatekeeper", "kind": "python_audit", "result": gate_audit})
    if artifacts_path is not None:
        save_run_checkpoint(artifacts_path, shared_state, None)
    print(f"[linear] qc_gatekeeper passed={gate_audit.get('passed')}", flush=True)

    return {
        "completed": bool(gate_audit.get("passed", False)),
        "stopped_at": None if gate_audit.get("passed") else "qc_gatekeeper",
        "reason": "completed" if gate_audit.get("passed") else "gatekeeper_failed",
        "gatekeeper_audit": gate_audit,
        "stage_results": stage_results,
    }
