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

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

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
from .domain_specialists import specialist_instructions
from .team_generator import module_contract_cases as _module_contract_cases, read_specialists, render_team
from .requirement_analysis import ANALYSIS_INSTRUCTIONS
from .shared_infrastructure.quality_criteria import quality_plan
from .execution_layer import build_repair_prompt, run_acceptance_tests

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
                ANALYSIS_INSTRUCTIONS,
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
                "Stay budget-conscious: discover domain producers in dependency order, then integration, verification and domain_qa. Assign each a unique snake_case role, Python function name in name, and a capability, publish ONE consolidated `domain_personas` artifact (`domain`, `problem_analysis`, `hidden_risks`, `recommended_personas`, `collaboration_pattern`) via `publish_shared_artifact`, and call `terminate` immediately.",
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
                "Map all discovered capabilities to Goals, Actions, Memory and Environment. Preserve each exact name as agent_name. Builder supplies registry, state, handoffs, execution, testing and bounded repair. Integration emits the product. Verification and domain_qa return named boolean checks.",
                "Enforce dynamic_agent_creation=False on all generated agent designs.",
                "Call `read_all_shared_artifacts` once instead of repeated `read_shared_artifact` calls.",
                "ALWAYS include a top-level `requirements` array of 4-6 traceable items (`[{'id': 'REQ-001', 'description': '...', 'owner_agent': '<persona>'}, ...]`) in `game_architecture_spec` so `qa_agent` and `qc_spec_reviewer` have an authoritative requirement baseline.",
                "In `game_architecture_spec`, `agents` MUST contain ONLY the target domain personas from `domain_personas` / `language_design` (NEVER add the meta `coding_agent` into `agents`), and Builder constructs file_scaffold_plan with a specialist module per persona, shared infrastructure, metadata, tests, run.py and agent_team.py.",
                "In `game_architecture_spec`, include a concise `communication_wiring` section using only linear edges (fixed successor) or 1-level manager decision points (when routing depends on output, e.g. rework by failure cause). For each agent list consumed and published artifacts, their producers and recipients, and who selects the successor. Avoid deep hierarchies or all-to-all meshes.",
                "Every `game_architecture_spec` MUST include `coding_prompt_requirements` mandating that any generated coding/artifact-producing persona's prompt and contract embed: (a) the full `acceptance_test_spec`, (b) the rule 'the test runner, not you, decides PASS/FAIL — repair code until tests pass', (c) a strict genre/mechanic conformance rule: implement the specified domain/genre/mechanic exactly (e.g. spec says grid-snake -> output MUST be grid-snake, never a generic platformer template), and (d) fallbacks are forbidden: on generation failure return an explicit `generation_failed` field instead of emitting template code.",
                "Keep the spec compact (avoid redundant prose; target under ~12KB total). Skip per-persona design_game_spec calls. Synthesize ONE consolidated `game_architecture_spec` artifact covering `requirements` (`REQ-*`), all approved personas (`agent_name`, `goals`, `allowed_tool_tags`, `memory_scope`, `environment_boundary`, `dynamic_agent_creation: false`), `coding_prompt_requirements`, tool contracts, `communication_wiring`, `orchestration_flow`, and package entry point agent_team.py, call `publish_shared_artifact` once, and call `terminate` immediately.",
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
                "For a team_plan the tool assembles the package. Submit all named specialist functions together. Nest helpers inside their owner. Only write .py files inside the designated `generated_agents/` directory.",
                "Never modify `Agent_Builder/` or auto-build/execute the final product in this session.",
                "Never add runtime agent creation or self-modifying registry logic.",
                "Acceptance tests are INPUT, never output: read `acceptance_test_spec` from shared_state and treat every case as a hard requirement.",
                "NEVER modify, weaken, or skip tests. If a test seems wrong, publish `test_dispute` with test id + reasoning; the coordinator routes it to qa_agent.",
                "Test files live in tests/acceptance/ which your environment scope (write_generated_py only) cannot write to. A missing test file is a spec gap: report it, do not invent tests to match your code.",
                "On rework: fix the CODE to match the test, fix the root cause not the symptom, and re-run the FULL suite (not just failing tests) before republishing.",
                "Implement the exact specified domain/genre/mechanic without generic template fallbacks; on generation failure emit an explicit `generation_failed` field rather than template code.",
                "Call `read_shared_artifact` for `game_architecture_spec` and `acceptance_test_spec` once each at the start (do NOT call `read_all_shared_artifacts`), then submit the domain functions to the package entry point (`<project_subdir>/agent_team.py`) via `write_generated_py_file`, publish `generated_files`, and terminate.",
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
                "Include a valid offline example_payload dict and test meaningful product behavior including a negative scenario. Cover every declared requirement. Design 4-6 concise machine-executable acceptance cases (< 6KB total) strictly from `game_architecture_spec` and `language_design` BEFORE code exists — never write prose plans or exceed 8 cases.",
                "STRICT REQUIREMENT TRACEABILITY: Every case's `requirement_id` MUST exactly match an `id` declared in `game_architecture_spec['requirements']` (`REQ-*`). NEVER invent new `REQ-*` IDs.",
                "Exercise the whole team through its Python entry point `generated_agents/<project_subdir>/agent_team.py` using `target_artifact_kind: 'python_module'` (NEVER assert multi-file paths like `config.py`, `pipeline.py`, `agents/*.py`, `greybox_simulation.py`, `playable_greybox.html`, or `acceptance_test_spec.json`). Even when `agent_team.py`'s `run_pipeline(payload)` returns simulation/HTML strings inside its result dict, test them via `target_artifact_kind: 'python_module'` by calling `run_pipeline(payload)` in Python.",
                "EXECUTABLE PYTHON DSL (MANDATORY): `execution_layer.py` loads `agent_team.py` as `module` (exposing `run_pipeline`, `StaticAgentRegistry`, and module symbols in namespace `ns`), executes `given`/`when` items ONLY when prefixed with `'exec:'` (e.g. `\"exec:out1 = run_pipeline({'game_idea': 'test'})\"`), and evaluates each item in `assertions` with Python `eval(expr, ns, ns)`.",
                "Therefore `assertions` MUST be a JSON array (`list`) of pure boolean Python expressions valid for `eval()` (e.g. `[\"isinstance(out1, dict) and len(out1) > 0\", \"out1 == out2\", \"hasattr(module, 'StaticAgentRegistry')\"]`) — NEVER a single string, NEVER `assert ...` statements, NEVER `;` or `=` assignments, NEVER JS `===`/`true`/`false`, and NEVER natural-language prose. Also NEVER assume bespoke internal attribute names on `StaticAgentRegistry` or unpublished private helpers — stick to the public contract (`StaticAgentRegistry` class exists, `run_pipeline(payload)` returns a non-None dict conforming to `language_design` / `game_architecture_spec`, deterministic repeatability `run_pipeline(p) == run_pipeline(p)`, and custom `llm_responder` callable forwarding).",
                "Stay budget-conscious: read `game_architecture_spec` and `language_design` ONCE, SKIP per-case `create_evaluation_case` tool calls, publish ONE consolidated `acceptance_test_spec` JSON object (`{'example_payload': {...}, 'cases': [...]}`) via `publish_shared_artifact` once, and call `terminate` immediately.",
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
            expertise="Cross-artifact consistency, REQ-* to QA test traceability, scaffold/code alignment.",
            communication_style="Strict, checklist-driven, binary PASS/FAIL JSON verdict with exact gaps.",
            constraints=[
                "Verify every `requirement_id` in `acceptance_test_spec['cases']` traces to a declared `id` in `game_architecture_spec['requirements']` and that declared requirements are covered.",
                "Verify persona alignment across `domain_personas`, `language_design`, and `game_architecture_spec['agents']` (no meta `coding_agent` inside target `agents`).",
                "Verify the package matches file_scaffold_plan and generated_files.package_files with agent_team.py as entry point, and if `tdd_test_report` is present in shared_state, verify its `status == 'passed'`.",
                "Do NOT penalize `generated_agents/<project_subdir>/` for not existing during `research_major`'s read-only baseline survey, and do NOT penalize runtime API key environment variables.",
                "Publish `qc_spec_audit` as strict JSON: `{'verdict': 'PASS' | 'FAIL', 'passed': bool, 'responsible_agent': 'ai_engineer' | 'qa_agent' | 'coding_agent' | 'ai_language_engineer' | None, 'gaps': [...]}`.",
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
    if isinstance(artifact_payload, str):
        try:
            artifact_payload = json.loads(artifact_payload)
        except Exception:
            pass
    if isinstance(artifact_payload, dict):
        for key in ("recommended_personas", "personas", "agents"):
            entries = artifact_payload.get(key)
            if isinstance(entries, list) and entries:
                items: List[str] = []
                for entry in entries:
                    if isinstance(entry, dict):
                        name = entry.get("name") or entry.get("agent_name") or entry.get("expert_title") or "agent"
                        role = (
                            entry.get("expert_title")
                            or entry.get("role")
                            or entry.get("why_needed")
                            or (entry.get("goals") or [""])[0]
                            or entry.get("memory_scope")
                            or ""
                        )
                        items.append(f"{name}: {str(role)[:120]}".strip(": "))
                    else:
                        items.append(str(entry)[:120])
                return items
    return [fallback_label]


def _resolve_generated_agent_team_path(
    shared_state: Dict[str, Any],
    workspace_root: str,
    generated_output_dir: str,
    artifacts_path: Optional[Union[str, Path]] = None,
) -> Optional[Path]:
    """Locate the `agent_team.py` written by `coding_agent` for deterministic TDD verification."""
    base = Path(workspace_root).resolve()
    out_root = (base / generated_output_dir).resolve()
    gen_info = (shared_state.get("artifacts") or {}).get("generated_files")

    candidates: List[str] = []
    if isinstance(gen_info, dict):
        for key in ("file_path", "path"):
            val = gen_info.get(key)
            if isinstance(val, str) and val.strip():
                candidates.append(val.strip())
        files_val = gen_info.get("files")
        if isinstance(files_val, list):
            for entry in files_val:
                if isinstance(entry, str) and entry.strip():
                    candidates.append(entry.strip())
                elif isinstance(entry, dict) and isinstance(entry.get("path"), str):
                    candidates.append(entry["path"].strip())

    # Never substitute a different project's module if a published path is missing.
    if not candidates and artifacts_path is not None:
        candidates.append(str((base / artifacts_path).resolve().parent / "agent_team.py"))
    targets = set()
    for raw in candidates:
        path = Path(raw)
        if path.is_absolute():
            if not _tools._is_within(path.resolve(), out_root):
                return None
            raw = str(path.resolve().relative_to(out_root))
        try:
            target = _tools._resolve_generated_py_path(raw, workspace_root, generated_output_dir)
        except (ValueError, OSError):
            return None
        if target.name != "agent_team.py" or not target.is_file():
            return None
        targets.add(target)
    return targets.pop() if len(targets) == 1 else None


def _execute_tdd_verification(
    shared_state: Dict[str, Any],
    workspace_root: str,
    generated_output_dir: str,
    artifacts_path: Optional[Union[str, Path]] = None,
    baseline_tests_hash: Optional[str] = None,
) -> Dict[str, Any]:
    """Verify the exact generated source and execute all QA cases plus runtime probes."""
    artifacts = shared_state["artifacts"]
    arch_spec = artifacts.get("game_architecture_spec") or {}
    target = _resolve_generated_agent_team_path(
        shared_state, workspace_root, generated_output_dir, artifacts_path
    )

    def fail(check: str, expected: str, actual: Any) -> Dict[str, Any]:
        return {
            "verdict_source": "test_runner",
            "status": "failed",
            "target_module": str(target) if target else None,
            "passed": [],
            "failed": [{
                "id": check, "scenario": "Validate TDD inputs", "expected": expected,
                "actual": actual, "evidence": {},
            }],
            "tests_hash": baseline_tests_hash or "",
        }

    if isinstance(arch_spec, str):
        try:
            arch_spec = json.loads(arch_spec)
        except ValueError:
            arch_spec = None
    if not isinstance(arch_spec, dict):
        return fail("tdd.architecture.invalid", "JSON architecture object", "Invalid game_architecture_spec")
    try:
        spec = _tools._validate_published_artifact(
            "acceptance_test_spec", artifacts.get("acceptance_test_spec"), shared_state
        )
        cases = spec["cases"]
        if any(c["target_artifact_kind"] != "python_module" for c in cases):
            raise ValueError("All cases must target the generated Python module.")
        for case in cases:
            for field in ("given", "when"):
                if not isinstance(case.get(field) or [], (str, list)):
                    raise ValueError(f"{field} must be a string or list of steps.")
    except ValueError as exc:
        return fail("tdd.spec.invalid", "Executable Python acceptance tests", str(exc))

    if target is None:
        return fail(
            "tdd.artifact.missing_agent_team_py", "One existing agent_team.py inside generated_output_dir",
            f"Invalid or missing generated_files path: {artifacts.get('generated_files')!r}",
        )
    probes = _module_contract_cases(arch_spec, spec.get("example_payload"))
    try:
        if arch_spec.get("team_plan"):
            project = shared_state.get("builder_project")
            if project and target.parent != (Path(workspace_root) / generated_output_dir / project).resolve():
                return fail("tdd.project.invalid", project, str(target.parent))
            source = read_specialists(target.parent, arch_spec["team_plan"])
            package = render_team(source, arch_spec, spec, probes)
            for relative, expected in package.items():
                path = target.parent / relative
                if path.resolve() != path or path.read_text(encoding="utf-8") != expected:
                    return fail("tdd.package.invalid", "Exact package generated by Builder", relative)
        else:
            source = target.read_text(encoding="utf-8")
            package = {"agent_team.py": source}
    except (OSError, ValueError, SyntaxError) as exc:
        return fail("tdd.artifact.unreadable", "Complete, readable team package", str(exc))
    errors = _tools.validate_generated_py_source(source, arch_spec)
    if errors:
        return fail("tdd.contract.source", "Valid agent_team.py matching the architecture", errors)

    report = run_acceptance_tests(
        artifact_paths={"python_module": target},
        acceptance_spec={"cases": cases + probes},
        acceptance_dir=Path(workspace_root).resolve() / "tests" / "acceptance",
        baseline_tests_hash=baseline_tests_hash,
    )
    report["target_module"] = str(target)
    inputs = json.dumps([str(target), package, arch_spec, spec], sort_keys=True)
    report["inputs_hash"] = hashlib.sha256(inputs.encode()).hexdigest()
    return report


def _is_qc_spec_audit_passed(audit_payload: Any) -> bool:
    if isinstance(audit_payload, str):
        try:
            audit_payload = json.loads(audit_payload)
        except Exception:
            return False
    if not isinstance(audit_payload, dict) or not audit_payload:
        return False
    verdict = str(audit_payload.get("verdict") or "").strip().upper()
    if "passed" in audit_payload:
        if not bool(audit_payload["passed"]):
            return False
        if verdict == "FAIL":
            return False
        return True
    return verdict in ("PASS", "PASSED", "APPROVED")


def _infer_qc_responsible_agent(audit_payload: Dict[str, Any]) -> Tuple[str, str]:
    """Map a failing `qc_spec_audit` to `(responsible_agent, artifact_key)`."""
    explicit = str(audit_payload.get("responsible_agent") or "").strip()
    agent_to_key = {
        "ai_language_engineer": "language_design",
        "ai_engineer": "game_architecture_spec",
        "qa_agent": "acceptance_test_spec",
        "coding_agent": "generated_files",
    }
    if explicit in agent_to_key:
        return explicit, agent_to_key[explicit]

    text = json.dumps(audit_payload.get("gaps") or audit_payload, ensure_ascii=False).lower()
    if "game_architecture_spec" in text or "requirements" in text or "file_scaffold_plan" in text:
        return "ai_engineer", "game_architecture_spec"
    if "acceptance_test_spec" in text or "requirement_id" in text:
        return "qa_agent", "acceptance_test_spec"
    if "generated_files" in text or "agent_team.py" in text:
        return "coding_agent", "generated_files"
    return "qa_agent", "acceptance_test_spec"


def _failed_team_checks(report):
    return {
        item["id"]
        for case in report.get("failed", [])
        for result in case.get("evidence", {}).get("pipeline_failures", {}).values()
        for item in result.get("failures", [])
        if item.get("id", "").startswith(("verification.", "domain_qa."))
    }


def _repeated_team_checks(previous, current):
    """Rechecking an unchanged checkpoint is not a failed repair."""
    if not isinstance(previous, dict) or previous.get("status") != "failed" or current.get("status") != "failed":
        return []
    if not previous.get("inputs_hash") or not current.get("inputs_hash"):
        return []
    if previous["inputs_hash"] == current["inputs_hash"] or previous.get("tests_hash") != current.get("tests_hash"):
        return []
    return sorted(_failed_team_checks(previous) & _failed_team_checks(current))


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
    prior = shared_state["artifacts"].get("game_architecture_spec")
    if isinstance(prior, dict) and prior.get("team_plan") and prior["team_plan"].get("version") != 2:
        raise ValueError("This checkpoint predates multi-file teams. Start a new project to preserve it.")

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
                "(requirement_analysis as a non-empty list of observable requirements, reusable components, verified facts vs assumptions).\n"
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
                "The following are examples of responsibilities. Select producers based on the domain.\n"
                f"{specialist_instructions()}\n"
                "2. Discover specialist producers from requirement_analysis in dependency order. Use as many as needed. "
                "Then include integration, verification and domain_qa once each. Every recommended_personas entry "
                "needs name (distinct Python function identifier), role (unique snake_case id), capability (string). "
                "Shared infrastructure is supplied separately.\n"
                f"Required producer roles in relative execution order for this request: {shared_state.get('required_roles', [])}.\n"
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
                "2. Publish ONE concise JSON artifact (< 12KB) under key `game_architecture_spec` with:\n"
                "   - `requirements`: array of 4-6 traceable objects `[{'id': 'REQ-001', 'description': '...', 'owner_agent': '<persona_id>'}]` "
                "(include observable domain behavior from requirement_analysis, negative cases, `run_pipeline(payload)` contract & repeatability, `llm_responder` live forwarding, persona schema conformance, and domain scope/no-fallback guardrails),\n"
                "   - `agents` (ONLY the target domain personas from `domain_personas` / `language_design` — NEVER include the meta `coding_agent` in `agents`; "
                "preserve exact persona names in `agent_name`, include `goals`, `allowed_tool_tags`, `memory_scope`, `environment_boundary`, `dynamic_agent_creation: false`),\n"
                "   - `coding_prompt_requirements`, `tool_contracts`, `communication_wiring` (linear edges or 1-level manager decision points only),\n"
                "   - `orchestration_flow` in discovery order and a package with one file per specialist, "
                "one shared runtime, agent_team.py and run.py. Builder derives file_scaffold_plan. Include top-level "
                "`dynamic_agent_creation: false` and `environment_boundary`.\n"
                "3. Explicitly specify these implementation & verification constraints in `coding_prompt_requirements`, "
                "`orchestration_flow`, and `file_scaffold_plan`:\n"
                "   - Require any generated code/artifact-producing persona's prompt to embed: (a) the full `acceptance_test_spec`, "
                "(b) the rule 'the test runner, not you, decides PASS/FAIL — repair code until tests pass', "
                "(c) strict domain/genre/mechanic conformance: implement the specified genre/mechanic/contract exactly (e.g. spec says grid-snake -> "
                "output must be grid-snake, never a generic platformer template), and (d) fallbacks are forbidden: on generation "
                "failure return an explicit `'generation_failed'` field instead of emitting template code.\n"
                "   - When the spec defines a linear pipeline of N agents (N-1 handoff edges), `max_depth` in config MUST be >= N-1 (or set to None / sufficiently large for a sealed non-recursive linear pipeline).\n"
                "   - Forbid mutable module-level or class-level state that survives between calls (call counters, shared dicts, class-level `_agents = {}` registries mutated per run, rework ledgers); all per-run state must be created inside `run_pipeline` or reset at entry-point start so repeated calls with the same input behave identically.\n"
                "   - Require `def run_pipeline(payload: dict) -> dict` in `agent_team.py` as the unified module entry point returning a non-None dict of pipeline results (if `main()` is included, it must delegate to `run_pipeline` and return its result).\n"
                "   - Require `run_pipeline(payload)` to read `llm_responder = payload.get('llm_responder')` (`callable(system_prompt: str, user_prompt: str) -> dict`) and invoke it inside personas when callable (forwarding `payload.get('failed_tests')` and `payload.get('repair_instructions')` on repair cycles), while remaining deterministic across repeated calls when `llm_responder` is omitted.\n"
                "4. Call `terminate` immediately after publishing."
            ),
        },
        {
            "kind": "hitl",
            "gate_name": "pre_coding_loops",
            "source_artifact": "game_architecture_spec",
            "summary": "Confirm GAME architecture, requirements, communication wiring, and agent loops before acceptance spec & coding.",
        },
        {
            "kind": "agent",
            "agent": "qa_agent",
            "artifact_key": "acceptance_test_spec",
            "task": (
                f"USER IDEA:\n{idea_prompt.strip()}\n\n"
                "HANDOFF CONTRACT:\n"
                "1. Call `read_shared_artifact(artifact_key='game_architecture_spec')` and `read_shared_artifact(artifact_key='language_design')` ONCE (SKIP per-case `create_evaluation_case` tool calls).\n"
                "2. Before any code is written, synthesize 4-6 concise machine-executable acceptance cases (< 6KB total) testing `generated_agents/<project_subdir>/agent_team.py`:\n"
                "   - STRICT `REQ-*` TRACEABILITY: Every case's `requirement_id` MUST exactly match one of the IDs declared in `game_architecture_spec['requirements']` (cover the declared `REQ-*` IDs; NEVER invent undeclared `REQ-*` IDs).\n"
                "   - PUBLIC ENTRY POINT: Every case MUST set `target_artifact_kind: 'python_module'` targeting `agent_team.py`'s `StaticAgentRegistry` and `def run_pipeline(payload: dict) -> dict` (NEVER assert separate files like `config.py`, `pipeline.py`, `greybox_simulation.py`, or `playable_greybox.html` on disk; test any simulation/HTML strings inside the dict returned by `run_pipeline(payload)`).\n"
                "   - EXECUTABLE PYTHON DSL: The test runner imports `agent_team.py` as `module` (with `run_pipeline` and `StaticAgentRegistry` in scope), runs `given`/`when` strings ONLY when prefixed with `'exec:'`, and evaluates every element of `assertions` via Python `eval(expr)`.\n"
                "   - Example valid case:\n"
                "     `{\"id\": \"TC-001\", \"requirement_id\": \"REQ-001\", \"target_artifact_kind\": \"python_module\", \"failure_class\": \"implementation_mismatch\", \"given\": [\"exec:p = {'game_idea': 'greybox prototype'}\"], \"when\": [\"exec:r1 = run_pipeline(p)\", \"exec:r2 = run_pipeline(p)\"], \"then\": [\"run_pipeline returns deterministic dict\"], \"assertions\": [\"isinstance(r1, dict) and len(r1) > 0\", \"r1 == r2\", \"hasattr(module, 'StaticAgentRegistry')\"]}`\n"
                "   - Include one case testing `llm_responder` forwarding, e.g. `given: [\"exec:calls = []\", \"exec:resp = lambda s, u: (calls.append((s, u)) or {})\", \"exec:r = run_pipeline({'game_idea': 'test', 'llm_responder': resp})\"]`, `assertions: [\"isinstance(r, dict)\", \"len(calls) >= 1\"]`.\n"
                "   - Only assert exact keys/contracts explicitly defined in `game_architecture_spec` / `language_design` (do NOT assume undocumented internal class attributes on `StaticAgentRegistry`; only check `hasattr(module, 'StaticAgentRegistry')` and `run_pipeline(payload)` behavior/output keys). When asserting `'generation_failed' in r`, do NOT also assert `all(isinstance(v, dict) for v in r.values())` because `r['generation_failed']` may be a `bool` or reason `str`.\n"
                "   - `assertions` MUST be a JSON list of pure Python boolean expressions (NO `assert` keyword, NO `;`, NO `=`, NO `===`/`true`/`false`, NO prose).\n"
                "3. Include a realistic valid offline input example_payload, and test actual domain behavior and failures. Publish ONE consolidated JSON object under key `acceptance_test_spec` (`{'example_payload': {...}, 'cases': [...]}`) via `publish_shared_artifact` once and call `terminate` immediately."
            ),
        },
        {
            "kind": "agent",
            "agent": "coding_agent",
            "artifact_key": "generated_files",
            "task": (
                f"USER IDEA:\n{idea_prompt.strip()}\n\n"
                "HANDOFF CONTRACT:\n"
                "1. Call `read_shared_artifact(artifact_key='game_architecture_spec')` and `read_shared_artifact(artifact_key='acceptance_test_spec')` ONCE each (do NOT call `read_all_shared_artifacts`).\n"
                "2. Mandatory TDD & acceptance rules:\n"
                "   - Acceptance tests are INPUT, never output: read `acceptance_test_spec` from shared_state and treat every case as a hard requirement.\n"
                "   - NEVER modify, weaken, or skip tests. If a test seems wrong, publish `test_dispute` with test id + reasoning; the coordinator routes it to qa_agent.\n"
                "   - Test files live in tests/acceptance/ which your environment scope (write_generated_py only) cannot write to. A missing test file is a spec gap: report it, do not invent tests to match your code.\n"
                "   - On rework: fix the CODE to match the test, fix the root cause not the symptom, and re-run the FULL suite (not just failing tests) before republishing.\n"
                "   - Embed the `coding_prompt_requirements` from `game_architecture_spec` in any generated code/artifact-producing persona (embed `acceptance_test_spec`, runner-decides-PASS/FAIL rule, exact domain/genre/mechanic conformance with zero generic platformer templates, and explicit `generation_failed` on failure instead of template fallbacks).\n"
            ),
            "legacy_instructions": (
                "3. Write ONE concise, self-contained runnable Python module (`<project_subdir>/agent_team.py`, ~120-180 lines) "
                "using `write_generated_py_file` implementing the personas, tools, StaticAgentRegistry (sealed, dynamic_agent_creation=False), "
                "and linear runner from the spec. Never modify `Agent_Builder/`. Mandatory code rules:\n"
                "   - Before writing, count the linear handoff edges in the spec. The runner's max_depth MUST be >= number of edges (or removed entirely for a sealed linear pipeline).\n"
                "   - STRICT AST VALIDATOR RULE: NEVER place ANY `dict`, `list`, or `set` literal/call at module top-level or inside a `class` body — NOT EVEN FOR UPPER_CASE CONSTANTS (`SCHEMAS = {...}`, `DEFAULT_PARAMS = {...}`, `AGENT_MAP = {...}`, `ACCEPTANCE_SPEC = {...}` will ALL be rejected by `write_generated_py_file` as mutable state!). Use immutable `tuple` / `str` constants at module level, or return fresh `dict`/`list` objects from helper functions (e.g. `def _default_params() -> dict: return {...}`) or inside `__init__` / `run_pipeline`. Also NEVER use mutable default arguments (`def f(x=[])`).\n"
                "   - The module MUST expose `def run_pipeline(payload: dict) -> dict` as its entry point, returning a non-None dict with the pipeline results (if you add `main()`, it must delegate to `run_pipeline` and return its result), and MUST behave identically on repeated calls with the same input.\n"
                "   - Store a SHORT 1-line QUOTE-FREE plain-text constant `ACCEPTANCE_SPEC_SUMMARY = 'acceptance_test_spec: TC-001..TC-006 (REQ-001..REQ-006)'` listing the case & requirement IDs (NEVER paste raw JSON or backslash-escaped quotes `\\'` / `\\\"` into Python string literals — multi-layer quote escaping causes `SyntaxError: unexpected character after line continuation character`!). When `callable(payload.get('llm_responder'))` is provided, every persona MUST call `llm_responder(system_prompt, user_prompt)` embedding `str(payload.get('acceptance_test_spec') or ACCEPTANCE_SPEC_SUMMARY)` (always forward `acceptance_test_spec`, `failed_tests`, and `repair_instructions` through any internal state dict!), `'the test runner, not you, decides PASS/FAIL'`, and `'generation_failed'`. When `llm_responder` is omitted, return deterministic schema-conformant outputs.\n"
                "   - Ensure every persona name from `game_architecture_spec['agents']` appears as a class/identifier/registered agent name in `agent_team.py`, and `StaticAgentRegistry` has a real `__init__` implementation (never `pass`).\n"
                "   - Never repeat keys in any dict literal. If `write_generated_py_file` returns `written: False` with `errors`, fix every reported error and call `write_generated_py_file` again before publishing.\n"
                "4. Immediately publish ONE JSON artifact under key `generated_files` listing the written file path and summary.\n"
                "5. Call `terminate` immediately after publishing."
            ),
        },
        {"kind": "tdd"},
        {
            "kind": "agent",
            "agent": "qc_spec_reviewer",
            "artifact_key": "qc_spec_audit",
            "task": (
                "HANDOFF CONTRACT:\n"
                "1. Call `read_all_shared_artifacts` once.\n"
                "2. Audit cross-artifact consistency and requirement-to-QA traceability:\n"
                "   - Every `requirement_id` in `acceptance_test_spec['cases']` exists in `game_architecture_spec['requirements']`.\n"
                "   - Personas in `game_architecture_spec['agents']` align with `domain_personas` / `language_design` (no meta `coding_agent` in `agents`).\n"
                "   - the team package matches `file_scaffold_plan` and `generated_files.package_files` with public agent_team.py, and if `tdd_test_report` is present its `status == 'passed'`.\n"
                "   - Do NOT flag `generated_agents/<project_subdir>/` not existing in `baseline_evidence` (it is created by `coding_agent`) or runtime API key env vars.\n"
                "3. Publish ONE concise JSON artifact under key `qc_spec_audit`: "
                "`{'verdict': 'PASS' | 'FAIL', 'passed': true | false, 'responsible_agent': 'ai_engineer' | 'qa_agent' | 'coding_agent' | 'ai_language_engineer' | null, 'gaps': [...]}` "
                "via `publish_shared_artifact`.\n"
                "4. Call `terminate` immediately after publishing."
            ),
        },
    ]

    stage_results: List[Dict[str, Any]] = []
    stage_by_agent: Dict[str, Dict[str, Any]] = {
        s["agent"]: s for s in stages if s["kind"] == "agent"
    }
    total_steps = len(stages) + 1  # final Python safety/HITL audit

    def _run_agent_stage(
        step_label: str,
        agent_name: str,
        expected_key: str,
        base_task: str,
        extra_feedback: str = "",
    ) -> Tuple[bool, Dict[str, Any]]:
        print(f"\n=== [{step_label}] {agent_name} -> '{expected_key}' ===", flush=True)
        last_res: Dict[str, Any] = {}
        for attempt in range(max_stage_retries + 1):
            task_text = base_task
            quality = shared_state["artifacts"].get("quality_plan")
            if quality:
                task_text += (
                    "\nUse this Builder-derived quality plan when assigning responsibilities, "
                    "defining requirements and planning acceptance. The engine retrieves fresh rules "
                    "per game. Keep manual reviews distinct from executable tests. These are shared "
                    "capabilities, not additional personas. Keep existing REQ-* traceability.\n"
                    + json.dumps(quality, ensure_ascii=False) + "\n"
                )
            arch = shared_state["artifacts"].get("game_architecture_spec") or {}
            if agent_name == "coding_agent" and not (isinstance(arch, dict) and arch.get("team_plan")):
                task_text += stage_by_agent[agent_name]["legacy_instructions"]
            elif agent_name == "coding_agent":
                task_text += (
                    "3. Submit the full specialist source once using write_generated_py_file targeted at "
                    "<project_subdir>/agent_team.py. Builder splits it into separate modules. Use only imports "
                    "and one plain def per team_plan.specialists name. No classes, globals, decorators or main. "
                    "Nest any helpers inside the owning function. Never call another specialist directly. "
                    "Each accepts one dict ctx containing the original payload, ctx['handoffs'] keyed by "
                    "completed role in team_plan.execution_order, and on retry failed_tests, "
                    "previous_candidate, repair_cycle and repair_instructions. Return a nonempty dict. "
                    "Use ctx.get('llm_responder') when callable in production roles, forwarding the full "
                    "acceptance_test_spec and repair evidence. Without it implement deterministic behavior. "
                    "Integration returns the final domain output. Verification and domain_qa independently "
                    "inspect ctx['handoffs']['integration'] and each return a flat dict of meaningful "
                    "named boolean checks, never self-declared pass or unconditional True. The runtime "
                    "retries once then returns generation_failed and execution_report on failure. "
                    f"\n{specialist_instructions()}\n"
                    "On written=False fix errors. Publish generated_files only after success and terminate."
                )
            if extra_feedback:
                task_text += f"\n\n{extra_feedback.strip()}"
            if attempt > 0:
                prev_err = last_res.get("error") or last_res.get("result") or "no artifact published"
                task_text += (
                    f"\n\nRETRY NOTE: Previous attempt finished without publishing a valid `{expected_key}` "
                    f"(details: {str(prev_err)[:300]}). "
                    f"Keep your JSON output compact and call `publish_shared_artifact` for `{expected_key}` "
                    "immediately, then `terminate`."
                )
            action_context.properties["auto_terminate_on_artifact"] = expected_key
            try:
                last_res = _tools.call_agent(
                    action_context=action_context,
                    agent_name=agent_name,
                    task=task_text,
                )
            finally:
                action_context.properties.pop("auto_terminate_on_artifact", None)
            published = last_res.get("published_artifacts") or []
            print(
                f"[linear] {agent_name} attempt {attempt + 1}: status={last_res.get('status')} "
                f"published={published} duration_ms={last_res.get('duration_ms')}",
                flush=True,
            )
            if last_res.get("error"):
                print(f"[linear] {agent_name} error: {str(last_res['error'])[:500]}", flush=True)
            if artifacts_path is not None:
                save_run_checkpoint(artifacts_path, shared_state, None)
            if expected_key in shared_state["artifacts"] or (
                agent_name == "coding_agent" and "test_dispute" in shared_state["artifacts"]
            ):
                stage_results.append({"step": agent_name, "kind": "agent", "result": last_res})
                return True, last_res

        stage_results.append({"step": agent_name, "kind": "agent", "result": last_res})
        return False, last_res

    def _run_tdd_and_repair_loop(step_label: str) -> Tuple[bool, Dict[str, Any]]:
        """Execute deterministic acceptance & contract tests on `agent_team.py` with bounded repair."""
        baseline_hash = None
        artifacts = shared_state["artifacts"]
        while True:
            if "test_dispute" in artifacts:
                dispute = artifacts.pop("test_dispute")
                rw = _tools.record_rework(
                    action_context=action_context,
                    artifact_key="acceptance_test_spec",
                    issue=f"coding_agent test_dispute: {json.dumps(dispute, ensure_ascii=False)[:400]}",
                    responsible_agent="qa_agent",
                    _shared_state=shared_state,
                )
                if not rw.get("allowed"):
                    return False, {
                        "status": "failed",
                        "reason": "test_dispute_rework_exhausted",
                        "dispute": dispute,
                    }
                artifacts.pop("acceptance_test_spec", None)
                artifacts.pop("generated_files", None)
                ok_qa, res_qa = _run_agent_stage(
                    f"{step_label}/rework-qa",
                    "qa_agent",
                    "acceptance_test_spec",
                    stage_by_agent["qa_agent"]["task"],
                    extra_feedback=(
                        "REWORK MANDATE (`test_dispute` from `coding_agent`):\n"
                        f"{json.dumps(dispute, ensure_ascii=False)}\n"
                        "Fix any contradictory/unexecutable test assertion while keeping all declared `REQ-*` IDs covered."
                    ),
                )
                if not ok_qa:
                    return False, res_qa
                ok_code, res_code = _run_agent_stage(
                    f"{step_label}/rework-code",
                    "coding_agent",
                    "generated_files",
                    stage_by_agent["coding_agent"]["task"],
                )
                if not ok_code:
                    return False, res_code
                continue

            print(f"\n=== [{step_label}] tdd_acceptance_gate (deterministic execution_layer) ===", flush=True)
            tdd_report = _execute_tdd_verification(
                shared_state=shared_state,
                workspace_root=workspace_root,
                generated_output_dir=generated_output_dir,
                artifacts_path=artifacts_path,
                baseline_tests_hash=baseline_hash,
            )
            previous = artifacts.get("tdd_test_report") or {}
            repeated = _repeated_team_checks(previous, tdd_report)
            if repeated:
                tdd_report["repeated_checks"] = repeated
            if (
                tdd_report.get("status") != "passed"
                or not isinstance(previous, dict)
                or previous.get("inputs_hash") != tdd_report.get("inputs_hash")
                or previous.get("tests_hash") != tdd_report.get("tests_hash")
            ):
                artifacts.pop("qc_spec_audit", None)
                artifacts.pop("qc_gatekeeper_audit", None)
            baseline_hash = baseline_hash or tdd_report.get("tests_hash") or None
            artifacts["tdd_test_report"] = tdd_report
            stage_results.append({"step": "tdd_acceptance_gate", "kind": "tdd_audit", "result": tdd_report})
            if artifacts_path is not None:
                save_run_checkpoint(artifacts_path, shared_state, None)

            if tdd_report.get("status") == "passed":
                print(
                    f"[linear] tdd_acceptance_gate PASSED ({len(tdd_report.get('passed', []))} checks).",
                    flush=True,
                )
                return True, tdd_report

            failed_cases = tdd_report.get("failed") or []
            print(
                f"[linear] tdd_acceptance_gate FAILED ({len(failed_cases)} failing check(s)): "
                f"{[f.get('id') for f in failed_cases]}",
                flush=True,
            )

            causes = {
                failure["reason"]
                for case in failed_cases
                for failure in case.get("evidence", {}).get("pipeline_failures", {}).values()
                if failure.get("reason")
            }
            for cause in sorted(causes):
                print(f"[linear] team failure: {cause}", flush=True)
            details = {
                (item["id"], item["detail"])
                for case in failed_cases
                for result in case.get("evidence", {}).get("pipeline_failures", {}).values()
                for item in result.get("failures", []) if item.get("detail")
            }
            for check, detail in sorted(details):
                print(f"[linear] {check}: {detail}", flush=True)

            if tdd_report["status"] == "test_tampering" or any(
                f["id"] == "tdd.architecture.invalid" for f in failed_cases
            ):
                return False, tdd_report
            if any(
                f["id"] == "tdd.spec.invalid" or (f.get("evidence") or {}).get("phase") == "test_expression"
                for f in failed_cases
            ):
                rw_qa = _tools.record_rework(
                    action_context=action_context,
                    artifact_key="acceptance_test_spec",
                    issue=f"Invalid executable Python expression in acceptance_test_spec: {failed_cases[:2]}",
                    responsible_agent="qa_agent",
                    _shared_state=shared_state,
                )
                if not rw_qa.get("allowed"):
                    return False, tdd_report
                artifacts.pop("acceptance_test_spec", None)
                ok_qa, res_qa = _run_agent_stage(
                    f"{step_label}/repair-qa",
                    "qa_agent",
                    "acceptance_test_spec",
                    stage_by_agent["qa_agent"]["task"],
                    extra_feedback=(
                        "REWORK MANDATE (invalid acceptance_test_spec or test expression):\n"
                        f"{json.dumps(failed_cases, ensure_ascii=False, indent=2)}\n"
                        "Ensure every variable referenced in `assertions` is first bound in `given`/`when` via `'exec:...'` "
                        "(or comes from `run_pipeline` / `StaticAgentRegistry` / `module`)."
                    ),
                )
                if not ok_qa:
                    return False, res_qa
                continue

            rw = _tools.record_rework(
                action_context=action_context,
                artifact_key="generated_files",
                issue=json.dumps(failed_cases[:3], ensure_ascii=False)[:500],
                responsible_agent="coding_agent",
                _shared_state=shared_state,
            )
            if not rw.get("allowed"):
                print("[linear] TDD repair budget exhausted for 'coding_agent'.", flush=True)
                return False, tdd_report

            repair_instructions = build_repair_prompt(
                tdd_report,
                artifacts.get("acceptance_test_spec"),
            )
            artifacts.pop("generated_files", None)
            ok_code, res_code = _run_agent_stage(
                f"{step_label}/repair-{rw['attempt']}",
                "coding_agent",
                "generated_files",
                stage_by_agent["coding_agent"]["task"],
                extra_feedback=(
                    f"{repair_instructions}\n\n"
                    "Read your existing `agent_team.py` with `read_generated_py_file` if helpful, fix the root cause in "
                    "`agent_team.py` via `write_generated_py_file`, republish `generated_files`, and `terminate`."
                ),
            )
            if not ok_code:
                return False, res_code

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

        if step["kind"] == "tdd":
            tdd_ok, tdd_res = _run_tdd_and_repair_loop(f"{idx}/{total_steps}")
            if not tdd_ok:
                return {
                    "completed": False,
                    "stopped_at": "tdd_acceptance_gate",
                    "reason": "acceptance_tests_failed",
                    "tdd_test_report": tdd_res,
                    "stage_results": stage_results,
                }
            continue

        agent_name = step["agent"]
        expected_key = step["artifact_key"]
        if agent_name == "domain_architect" and shared_state.get("builder_profile") == "game_dev":
            # Also run on --reuse-plan, before the checkpoint skip below.
            artifacts = shared_state["artifacts"]
            brief = artifacts.get("build_request", {}).get("brief") or idea_prompt
            analysis = artifacts["baseline_evidence"]["requirement_analysis"]
            artifacts["quality_plan"] = quality_plan("\n".join([brief, *analysis]))
            criteria = artifacts["quality_plan"]["quality_criteria"]
            print("[linear] quality criteria:", [rule["id"] for rule in criteria], flush=True)
        if expected_key in shared_state["artifacts"]:
            print(
                f"\n=== [{idx}/{total_steps}] {agent_name} (skipped: '{expected_key}' already in checkpoint) ===",
                flush=True,
            )
            stage_results.append(
                {"step": agent_name, "kind": "agent", "status": "skipped_resumed", "artifact_key": expected_key}
            )
            continue

        succeeded, last_res = _run_agent_stage(
            f"{idx}/{total_steps}",
            agent_name,
            expected_key,
            step["task"],
        )
        if not succeeded:
            print(
                f"[linear] Fail-fast: '{agent_name}' failed ({last_res.get('status')}) without publishing '{expected_key}'.",
                flush=True,
            )
            return {
                "completed": False,
                "stopped_at": agent_name,
                "reason": str(last_res.get("status", "missing_expected_artifact")),
                "error": last_res.get("error") or last_res.get("result"),
                "stage_results": stage_results,
            }

    # Route rework if qc_spec_reviewer reported FAIL (never ignore a failing QC #1 verdict)
    while not _is_qc_spec_audit_passed(shared_state["artifacts"].get("qc_spec_audit")):
        qc_audit = shared_state["artifacts"].get("qc_spec_audit") or {}
        if isinstance(qc_audit, str):
            try:
                qc_audit = json.loads(qc_audit)
            except Exception:
                qc_audit = {"verdict": "FAIL", "gaps": [qc_audit]}
        resp_agent, resp_key = _infer_qc_responsible_agent(qc_audit)
        gaps_text = json.dumps(qc_audit.get("gaps") or qc_audit, ensure_ascii=False)
        rw = _tools.record_rework(
            action_context=action_context,
            artifact_key=resp_key,
            issue=f"qc_spec_reviewer FAIL: {gaps_text[:450]}",
            responsible_agent=resp_agent,
            _shared_state=shared_state,
        )
        if not rw.get("allowed"):
            print("[linear] qc_spec_reviewer failed and rework budget is exhausted.", flush=True)
            return {
                "completed": False,
                "stopped_at": "qc_spec_reviewer",
                "reason": "qc_spec_failed",
                "qc_spec_audit": qc_audit,
                "stage_results": stage_results,
            }

        print(
            f"[linear] Routing qc_spec_audit FAIL rework (attempt {rw['attempt']}) -> {resp_agent} ('{resp_key}')",
            flush=True,
        )
        qc_feedback = (
            "QC SPEC AUDIT REWORK MANDATE (`qc_spec_reviewer` reported FAIL):\n"
            f"{gaps_text}\n"
            "Resolve every gap above while preserving the package contract and requirement traceability."
        )

        rework_chain = ["ai_language_engineer", "ai_engineer", "qa_agent", "coding_agent"]
        start_pos = rework_chain.index(resp_agent) if resp_agent in rework_chain else 2
        to_rerun = rework_chain[start_pos:]
        for ag in to_rerun:
            shared_state["artifacts"].pop(stage_by_agent[ag]["artifact_key"], None)
        shared_state["artifacts"].pop("tdd_test_report", None)
        shared_state["artifacts"].pop("qc_spec_audit", None)

        for idx_r, ag in enumerate(to_rerun):
            st = stage_by_agent[ag]
            ok_ag, res_ag = _run_agent_stage(
                f"qc-rework/{ag}",
                ag,
                st["artifact_key"],
                st["task"],
                extra_feedback=qc_feedback if idx_r == 0 else "",
            )
            if not ok_ag:
                return {
                    "completed": False,
                    "stopped_at": ag,
                    "reason": str(res_ag.get("status", "rework_failed")),
                    "error": res_ag.get("error") or res_ag.get("result"),
                    "stage_results": stage_results,
                }
            if ag == "coding_agent":
                tdd_ok, tdd_res = _run_tdd_and_repair_loop("qc-rework/tdd")
                if not tdd_ok:
                    return {
                        "completed": False,
                        "stopped_at": "tdd_acceptance_gate",
                        "reason": "acceptance_tests_failed",
                        "tdd_test_report": tdd_res,
                        "stage_results": stage_results,
                    }

        qc_step = stage_by_agent["qc_spec_reviewer"]
        ok_qc, res_qc = _run_agent_stage(
            "qc-rework/qc_spec_reviewer",
            "qc_spec_reviewer",
            qc_step["artifact_key"],
            qc_step["task"],
        )
        if not ok_qc:
            return {
                "completed": False,
                "stopped_at": "qc_spec_reviewer",
                "reason": str(res_qc.get("status", "qc_spec_failed")),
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
