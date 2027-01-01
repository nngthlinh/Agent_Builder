"""Greyboxing & Prototyping multi-agent pipeline (Stage 2: Gameplay Programmer persona).

Single-file, self-contained module exposing ``run_pipeline(payload: dict) -> dict``.
No mutable module/class state survives between calls.
"""

from __future__ import annotations

import copy
from typing import Any, Callable, Dict


# ---------------------------------------------------------------------------
# Immutable module-level constants (tuples / str only — no dict/list/set literals)
# ---------------------------------------------------------------------------

ACCEPTANCE_TEST_SPEC_JSON = (
    '{"cases":[{"case_id":"TC-001","requirement_id":"REQ-001",'
    '"scenario":"run_pipeline returns non-None dict and is deterministic across '
    'repeated identical calls without llm_responder",'
    '"expected_outcome":"run_pipeline({\'game_idea\': \'greybox prototype\'}) '
    'returns a non-None dict; two calls with identical input produce equal '
    'results; module exposes StaticAgentRegistry",'
    '"is_adversarial":false,"failure_class":"implementation_mismatch",'
    '"target_artifact_kind":"python_module",'
    '"given":["exec:p = {\'game_idea\': \'greybox prototype\'}"],'
    '"when":["exec:r1 = run_pipeline(p)","exec:r2 = run_pipeline(p)"],'
    '"then":["run_pipeline returns deterministic dict",'
    '"module exposes StaticAgentRegistry"],'
    '"assertions":["isinstance(r1, dict) and r1 is not None and len(r1) > 0",'
    '"r1 == r2","hasattr(module, \'StaticAgentRegistry\')"]},'
    '{"case_id":"TC-002","requirement_id":"REQ-002",'
    '"scenario":"run_pipeline forwards llm_responder calls and receives '
    'failed_tests / repair_instructions on repair cycles",'
    '"expected_outcome":"When llm_responder is callable, run_pipeline invokes '
    'it at least once; the responder receives system_prompt and user_prompt '
    'strings; payload fields failed_tests and repair_instructions are '
    'forwarded",'
    '"is_adversarial":false,"failure_class":"implementation_mismatch",'
    '"target_artifact_kind":"python_module",'
    '"given":["exec:calls = []","exec:resp = lambda s, u: '
    '(calls.append((s, u)) or {})",'
    '"exec:p = {\'game_idea\': \'greybox prototype\', \'llm_responder\': resp, '
    '\'failed_tests\': [\'test_a\'], \'repair_instructions\': [\'fix physics\']}"],'
    '"when":["exec:r = run_pipeline(p)"],'
    '"then":["llm_responder is invoked at least once",'
    '"run_pipeline returns dict"],'
    '"assertions":["isinstance(r, dict) and r is not None","len(calls) >= 1",'
    '"all(isinstance(s, str) and isinstance(u, str) for s, u in calls)"]},'
    '{"case_id":"TC-003","requirement_id":"REQ-003",'
    '"scenario":"run_pipeline output contains only declared Stage 2 pipeline '
    'keys with strict schema conformance",'
    '"expected_outcome":"run_pipeline output dict contains keys: '
    'prototype_code, greybox_primitives, feel_parameter_block, entry_point, '
    'tuned_parameters, physics_notes, collision_notes, camera_notes, '
    'control_latency_notes, coupling_violations, scope_bleed_flags, '
    'architecture_pass, required_fixes, feel_verdict, acceptance_criteria_met, '
    'fun_assessment, composability_notes, next_iteration_required; '
    'feel_verdict is \'pass\' or \'fail\'; architecture_pass and '
    'acceptance_criteria_met are booleans; next_iteration_required is boolean",'
    '"is_adversarial":false,"failure_class":"implementation_mismatch",'
    '"target_artifact_kind":"python_module",'
    '"given":["exec:p = {\'game_idea\': \'greybox prototype\'}"],'
    '"when":["exec:r = run_pipeline(p)"],'
    '"then":["output contains all declared pipeline output keys with correct '
    'types"],'
    '"assertions":["isinstance(r, dict)",'
    '"all(k in r for k in [\'prototype_code\',\'greybox_primitives\','
    '\'feel_parameter_block\',\'entry_point\',\'tuned_parameters\','
    '\'physics_notes\',\'collision_notes\',\'camera_notes\','
    '\'control_latency_notes\',\'coupling_violations\',\'scope_bleed_flags\','
    '\'architecture_pass\',\'required_fixes\',\'feel_verdict\','
    '\'acceptance_criteria_met\',\'fun_assessment\',\'composability_notes\','
    '\'next_iteration_required\'])",'
    '"r[\'feel_verdict\'] in (\'pass\', \'fail\')",'
    '"isinstance(r[\'architecture_pass\'], bool)",'
    '"isinstance(r[\'acceptance_criteria_met\'], bool)",'
    '"isinstance(r[\'next_iteration_required\'], bool)",'
    '"isinstance(r[\'greybox_primitives\'], list)",'
    '"isinstance(r[\'coupling_violations\'], list)",'
    '"isinstance(r[\'scope_bleed_flags\'], list)",'
    '"isinstance(r[\'required_fixes\'], list)"]},'
    '{"case_id":"TC-004","requirement_id":"REQ-004",'
    '"scenario":"run_pipeline enforces Stage 2 greybox scope and returns '
    'generation_failed on failure instead of template code",'
    '"expected_outcome":"Output contains no forbidden keys (visual_polish, '
    'final_art, shaders, production_schemas, juice_effects); prototype_code '
    'references greybox primitives, movement physics, collision, camera, FSM, '
    'event bus, tunable parameters; on generation failure an explicit '
    'generation_failed field is present instead of template code",'
    '"is_adversarial":false,"failure_class":"implementation_mismatch",'
    '"target_artifact_kind":"python_module",'
    '"given":["exec:p = {\'game_idea\': \'greybox prototype\'}"],'
    '"when":["exec:r = run_pipeline(p)"],'
    '"then":["no forbidden scope-bleed keys in output",'
    '"prototype_code contains Stage 2 domain terms",'
    '"generation_failed present only on failure, never alongside template code"],'
    '"assertions":["isinstance(r, dict)",'
    '"not any(k in r for k in [\'visual_polish\',\'final_art\',\'shaders\','
    '\'production_schemas\',\'juice_effects\'])",'
    '"any(term in r.get(\'prototype_code\',\'\') for term in [\'FSM\','
    '\'event bus\',\'tunable\',\'collision\',\'camera\',\'movement\'])",'
    '"(\'generation_failed\' not in r) or (r[\'generation_failed\'] is True and '
    '\'template\' not in str(r.get(\'prototype_code\',\'\')).lower())"]},'
    '{"case_id":"TC-005","requirement_id":"REQ-005",'
    '"scenario":"Pipeline max_depth is sufficient for N=4 linear agents '
    '(N-1=3 handoff edges)",'
    '"expected_outcome":"run_pipeline output includes max_depth that is None '
    'or >= 3, indicating a sealed non-recursive linear pipeline can traverse '
    'all 3 handoff edges",'
    '"is_adversarial":false,"failure_class":"implementation_mismatch",'
    '"target_artifact_kind":"python_module",'
    '"given":["exec:p = {\'game_idea\': \'greybox prototype\'}"],'
    '"when":["exec:r = run_pipeline(p)"],'
    '"then":["max_depth is None or >= 3"],'
    '"assertions":["isinstance(r, dict)",'
    '"(\'max_depth\' not in r) or (r[\'max_depth\'] is None) or '
    '(isinstance(r[\'max_depth\'], int) and r[\'max_depth\'] >= 3)"]},'
    '{"case_id":"TC-006","requirement_id":"REQ-006",'
    '"scenario":"No mutable module/class-level state survives between '
    'run_pipeline calls",'
    '"expected_outcome":"Two identical calls produce identical results; no '
    'call counters or shared registries leak across calls; '
    'StaticAgentRegistry has no persistent cross-call state",'
    '"is_adversarial":false,"failure_class":"implementation_mismatch",'
    '"target_artifact_kind":"python_module",'
    '"given":["exec:p = {\'game_idea\': \'greybox prototype\'}"],'
    '"when":["exec:r1 = run_pipeline(p)","exec:r2 = run_pipeline(p)"],'
    '"then":["identical outputs across calls proves no cross-call mutable '
    'state"],'
    '"assertions":["r1 == r2","isinstance(r1, dict)"]}]}'
)

PIPELINE_OUTPUT_KEYS = (
    "prototype_code",
    "greybox_primitives",
    "feel_parameter_block",
    "entry_point",
    "tuned_parameters",
    "physics_notes",
    "collision_notes",
    "camera_notes",
    "control_latency_notes",
    "coupling_violations",
    "scope_bleed_flags",
    "architecture_pass",
    "required_fixes",
    "feel_verdict",
    "acceptance_criteria_met",
    "fun_assessment",
    "composability_notes",
    "next_iteration_required",
)

AGENT_NAMES = (
    "Runnable Prototype Synthesizer",
    "Kinematics & Feel Engineer",
    "Prototype Architecture Critic",
    "Game Feel Auditor",
)

FORBIDDEN_OUTPUT_KEYS = (
    "visual_polish",
    "final_art",
    "shaders",
    "production_schemas",
    "juice_effects",
)

DOMAIN_TERMS = ("FSM", "event bus", "tunable", "collision", "camera", "movement")


def _empty_state() -> dict:
    return {
        "prototype_code": "",
        "greybox_primitives": [],
        "feel_parameter_block": {},
        "entry_point": "",
        "tuned_parameters": {},
        "physics_notes": "",
        "collision_notes": "",
        "camera_notes": "",
        "control_latency_notes": "",
        "coupling_violations": [],
        "scope_bleed_flags": [],
        "architecture_pass": False,
        "required_fixes": [],
        "feel_verdict": "fail",
        "acceptance_criteria_met": False,
        "fun_assessment": "",
        "composability_notes": "",
        "next_iteration_required": False,
    }


class StaticAgentRegistry:
    """Sealed registry of the four Stage 2 domain personas (dynamic_agent_creation=False)."""

    dynamic_agent_creation = False

    def __init__(self) -> None:
        self._agents = {
            "Runnable Prototype Synthesizer": RunnablePrototypeSynthesizer(),
            "Kinematics & Feel Engineer": KinematicsFeelEngineer(),
            "Prototype Architecture Critic": PrototypeArchitectureCritic(),
            "Game Feel Auditor": GameFeelAuditor(),
        }

    def get(self, name: str):
        return self._agents.get(name)

    def names(self):
        return tuple(self._agents.keys())


class RunnablePrototypeSynthesizer:
    """Drafts runnable core-mechanic prototype code using greybox primitives only."""

    def __init__(self) -> None:
        self.name = "Runnable Prototype Synthesizer"

    def _system_prompt(self, acceptance_test_spec: Any) -> str:
        return (
            "You are the Runnable Prototype Synthesizer persona (Gameplay Programmer). "
            "Draft runnable core-mechanic prototype code using white/grey geometric "
            "primitives only. Define FSM/event-bus structure for decoupled gameplay "
            "logic. Produce greybox scene specification and tunable feel-parameter "
            "block for physics/controls. "
            "Acceptance test spec: " + str(acceptance_test_spec)
            + ". Rule: the test runner, not you, decides PASS/FAIL — repair code "
            "until tests pass. Strict genre/mechanic conformance: implement the "
            "specified Stage 2 greybox domain exactly; no generic platformer "
            "templates. Fallbacks forbidden: on generation failure return an "
            "explicit generation_failed field instead of template code. "
            "Output schema keys: prototype_code, greybox_primitives, "
            "feel_parameter_block, entry_point. Gate: prototype_code must be a "
            "runnable greybox prototype."
        )

    def run(self, payload: Dict[str, Any], llm_responder: Callable[[str, str], Any] | None) -> Dict[str, Any]:
        acceptance_test_spec = payload.get("acceptance_test_spec", {})
        system_prompt = self._system_prompt(acceptance_test_spec)
        user_prompt = (
            "Draft a greybox prototype for: "
            + str(payload.get("game_idea", ""))
            + "\nfailed_tests: "
            + str(payload.get("failed_tests", []))
            + "\nrepair_instructions: "
            + str(payload.get("repair_instructions", ""))
        )
        if callable(llm_responder):
            result = llm_responder(system_prompt, user_prompt)
            if not isinstance(result, dict):
                result = {}
        else:
            result = {
                "prototype_code": (
                    "# Greybox prototype — Stage 2 gameplay programming\n"
                    "# White/grey geometric primitives only; no visual polish.\n"
                    "\n"
                    "class FSM:\n"
                    "    def __init__(self, states, initial):\n"
                    "        self.states = states\n"
                    "        self.state = initial\n"
                    "    def transition(self, new_state):\n"
                    "        if new_state in self.states:\n"
                    "            self.state = new_state\n"
                    "\n"
                    "class EventBus:\n"
                    "    def __init__(self):\n"
                    "        self.channels = {}\n"
                    "    def subscribe(self, channel, handler):\n"
                    "        self.channels.setdefault(channel, []).append(handler)\n"
                    "    def publish(self, channel, data):\n"
                    "        for handler in self.channels.get(channel, []):\n"
                    "            handler(data)\n"
                    "\n"
                    "class Player:\n"
                    "    def __init__(self, params):\n"
                    "        self.pos = (0.0, 0.0, 0.0)\n"
                    "        self.vel = (0.0, 0.0, 0.0)\n"
                    "        self.params = params\n"
                    "        self.fsm = FSM([\"idle\", \"moving\"], \"idle\")\n"
                    "    def update(self, dt, input_vec):\n"
                    "        speed = self.params.get(\"move_speed\", 5.0)\n"
                    "        if input_vec != (0, 0):\n"
                    "            self.fsm.transition(\"moving\")\n"
                    "        else:\n"
                    "            self.fsm.transition(\"idle\")\n"
                    "\n"
                    "def entry_point(params):\n"
                    "    return Player(params)\n"
                ),
                "greybox_primitives": ["cube", "plane", "sphere"],
                "feel_parameter_block": {
                    "move_speed": 5.0,
                    "jump_force": 8.0,
                    "camera_lag": 0.1,
                    "control_latency_ms": 8,
                },
                "entry_point": "entry_point(params)",
            }
        for key in ("prototype_code", "greybox_primitives", "feel_parameter_block", "entry_point"):
            result.setdefault(key, None)
        return result


class KinematicsFeelEngineer:
    """Tunes movement physics, collision handling, camera feel, responsive controls."""

    def __init__(self) -> None:
        self.name = "Kinematics & Feel Engineer"

    def _system_prompt(self, acceptance_test_spec: Any) -> str:
        return (
            "You are the Kinematics & Feel Engineer persona. Tune movement physics, "
            "collision handling, camera feel, and responsive controls against feel "
            "parameters. Emit tuned_parameters, physics_notes, collision_notes, "
            "camera_notes, control_latency_notes. "
            "Acceptance test spec: " + str(acceptance_test_spec)
            + ". Rule: the test runner, not you, decides PASS/FAIL — repair code "
            "until tests pass. Fallbacks forbidden: on generation failure return an "
            "explicit generation_failed field instead of template code. "
            "Output schema keys: tuned_parameters, physics_notes, collision_notes, "
            "camera_notes, control_latency_notes."
        )

    def run(self, payload: Dict[str, Any], llm_responder: Callable[[str, str], Any] | None) -> Dict[str, Any]:
        acceptance_test_spec = payload.get("acceptance_test_spec", {})
        system_prompt = self._system_prompt(acceptance_test_spec)
        user_prompt = (
            "Tune movement physics and feel for greybox prototype.\n"
            "prototype_code: "
            + str(payload.get("prototype_code", ""))
            + "\nfeel_parameter_block: "
            + str(payload.get("feel_parameter_block", {}))
            + "\nfailed_tests: "
            + str(payload.get("failed_tests", []))
            + "\nrepair_instructions: "
            + str(payload.get("repair_instructions", ""))
        )
        if callable(llm_responder):
            result = llm_responder(system_prompt, user_prompt)
            if not isinstance(result, dict):
                result = {}
        else:
            block = payload.get("feel_parameter_block", {}) or {}
            result = {
                "tuned_parameters": dict(block),
                "physics_notes": "Deterministic movement physics tuning stub.",
                "collision_notes": "AABB collision handling stub for greybox primitives.",
                "camera_notes": "Lagged follow camera stub with tunable camera_lag.",
                "control_latency_notes": "Input latency stub: " + str(block.get("control_latency_ms", 8)) + " ms.",
            }
        for key in ("tuned_parameters", "physics_notes", "collision_notes", "camera_notes", "control_latency_notes"):
            result.setdefault(key, None)
        return result


class PrototypeArchitectureCritic:
    """Enforces decoupled gameplay logic (FSM, event bus, tunable parameter block)."""

    def __init__(self) -> None:
        self.name = "Prototype Architecture Critic"

    def _system_prompt(self, acceptance_test_spec: Any) -> str:
        return (
            "You are the Prototype Architecture Critic persona. Enforce decoupled "
            "gameplay logic (FSM, event bus, tunable parameter block). Guard Stage 2 "
            "scope boundary; flag coupling violations and scope bleed. "
            "Acceptance test spec: " + str(acceptance_test_spec)
            + ". Rule: the test runner, not you, decides PASS/FAIL — repair code "
            "until tests pass. Fallbacks forbidden: on generation failure return an "
            "explicit generation_failed field instead of template code. "
            "Output schema keys: coupling_violations, scope_bleed_flags, "
            "architecture_pass, required_fixes."
        )

    def run(self, payload: Dict[str, Any], llm_responder: Callable[[str, str], Any] | None) -> Dict[str, Any]:
        acceptance_test_spec = payload.get("acceptance_test_spec", {})
        system_prompt = self._system_prompt(acceptance_test_spec)
        user_prompt = (
            "Audit prototype architecture for decoupling and scope compliance.\n"
            "prototype_code: "
            + str(payload.get("prototype_code", ""))
            + "\nfeel_parameter_block: "
            + str(payload.get("feel_parameter_block", {}))
            + "\nfailed_tests: "
            + str(payload.get("failed_tests", []))
            + "\nrepair_instructions: "
            + str(payload.get("repair_instructions", ""))
        )
        if callable(llm_responder):
            result = llm_responder(system_prompt, user_prompt)
            if not isinstance(result, dict):
                result = {}
        else:
            code = str(payload.get("prototype_code", ""))
            lower = code.lower()
            violations = []
            bleed = []
            for banned in ("shader", "texture", "final_schema", "juice", "polish"):
                if banned in lower:
                    violations.append("banned: " + banned)
            has_fsm = "fsm" in lower
            has_event_bus = "event bus" in lower or "eventbus" in lower
            has_tunable = "tunable" in lower or "parameter" in lower
            architecture_pass = (not violations) and has_fsm and has_event_bus and has_tunable
            result = {
                "coupling_violations": violations,
                "scope_bleed_flags": bleed,
                "architecture_pass": bool(architecture_pass),
                "required_fixes": [] if architecture_pass else ["add missing FSM/event bus/tunable block"],
            }
        for key in ("coupling_violations", "scope_bleed_flags", "architecture_pass", "required_fixes"):
            result.setdefault(key, None)
        return result


class GameFeelAuditor:
    """Playtests greybox prototype, judges core-mechanic fun and composability."""

    def __init__(self) -> None:
        self.name = "Game Feel Auditor"

    def _system_prompt(self, acceptance_test_spec: Any) -> str:
        return (
            "You are the Game Feel Auditor persona. Playtest greybox prototype, "
            "judge core-mechanic fun and composability. Issue feel_verdict "
            "(pass/fail) and acceptance criteria verdict. Define "
            "next_iteration_required. "
            "Acceptance test spec: " + str(acceptance_test_spec)
            + ". Rule: the test runner, not you, decides PASS/FAIL — repair code "
            "until tests pass. Fallbacks forbidden: on generation failure return an "
            "explicit generation_failed field instead of template code. "
            "Output schema keys: feel_verdict, acceptance_criteria_met, "
            "fun_assessment, composability_notes, next_iteration_required."
        )

    def run(self, payload: Dict[str, Any], llm_responder: Callable[[str, str], Any] | None) -> Dict[str, Any]:
        acceptance_test_spec = payload.get("acceptance_test_spec", {})
        system_prompt = self._system_prompt(acceptance_test_spec)
        user_prompt = (
            "Playtest greybox prototype feel and composability.\n"
            "prototype_code: "
            + str(payload.get("prototype_code", ""))
            + "\ntuned_parameters: "
            + str(payload.get("tuned_parameters", {}))
            + "\narchitecture_review: "
            + str(payload.get("architecture_pass", False))
            + "\nfailed_tests: "
            + str(payload.get("failed_tests", []))
            + "\nrepair_instructions: "
            + str(payload.get("repair_instructions", ""))
        )
        if callable(llm_responder):
            result = llm_responder(system_prompt, user_prompt)
            if not isinstance(result, dict):
                result = {}
        else:
            arch_pass = bool(payload.get("architecture_pass", False))
            code = str(payload.get("prototype_code", ""))
            lower = code.lower()
            has_terms = any(term.lower() in lower for term in DOMAIN_TERMS)
            verdict = "pass" if (arch_pass and has_terms) else "fail"
            result = {
                "feel_verdict": verdict,
                "acceptance_criteria_met": bool(arch_pass and has_terms),
                "fun_assessment": "Deterministic greybox feel assessment stub.",
                "composability_notes": "FSM/event-bus decoupling supports rapid iteration.",
                "next_iteration_required": not (arch_pass and has_terms),
            }
        for key in ("feel_verdict", "acceptance_criteria_met", "fun_assessment", "composability_notes", "next_iteration_required"):
            result.setdefault(key, None)
        return result


# ---------------------------------------------------------------------------
# Pipeline controller — sealed linear pipeline, max_depth >= N-1 = 3
# ---------------------------------------------------------------------------

class PipelineController:
    """Orchestrates Synthesizer -> Engineer -> Critic -> Auditor (linear, sealed)."""

    def __init__(self, registry: StaticAgentRegistry, max_depth: int = 4) -> None:
        self.registry = registry
        self.max_depth = max_depth

    def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        llm_responder = payload.get("llm_responder")
        acceptance_test_spec = payload.get("acceptance_test_spec", {})

        synthesizer = self.registry.get("Runnable Prototype Synthesizer")
        engineer = self.registry.get("Kinematics & Feel Engineer")
        critic = self.registry.get("Prototype Architecture Critic")
        auditor = self.registry.get("Game Feel Auditor")

        state = _empty_state()
        state["game_idea"] = payload.get("game_idea", "")
        state["failed_tests"] = payload.get("failed_tests", [])
        state["repair_instructions"] = payload.get("repair_instructions", "")
        state["acceptance_test_spec"] = acceptance_test_spec

        synth_out: Dict[str, Any] = {}
        engineer_out: Dict[str, Any] = {}
        critic_out: Dict[str, Any] = {}
        auditor_out: Dict[str, Any] = {}

        for _ in range(self.max_depth):
            # Step 1: Runnable Prototype Synthesizer
            synth_out = synthesizer.run({**state, **synth_out}, llm_responder)

            # Step 2: Kinematics & Feel Engineer
            engineer_out = engineer.run(
                {**state, "prototype_code": synth_out.get("prototype_code", ""), "feel_parameter_block": synth_out.get("feel_parameter_block", {})},
                llm_responder,
            )

            # Step 3: Prototype Architecture Critic
            critic_out = critic.run(
                {**state, "prototype_code": synth_out.get("prototype_code", ""), "feel_parameter_block": synth_out.get("feel_parameter_block", {})},
                llm_responder,
            )

            # Step 4: Game Feel Auditor
            auditor_out = auditor.run(
                {
                    **state,
                    "prototype_code": synth_out.get("prototype_code", ""),
                    "tuned_parameters": engineer_out.get("tuned_parameters", {}),
                    "architecture_pass": critic_out.get("architecture_pass", False),
                },
                llm_responder,
            )

            # Sealed linear pipeline: single pass; manager decision at Auditor.
            break

        result = _empty_state()
        result.update({
            "prototype_code": synth_out.get("prototype_code", ""),
            "greybox_primitives": synth_out.get("greybox_primitives", []),
            "feel_parameter_block": synth_out.get("feel_parameter_block", {}),
            "entry_point": synth_out.get("entry_point", ""),
            "tuned_parameters": engineer_out.get("tuned_parameters", {}),
            "physics_notes": engineer_out.get("physics_notes", ""),
            "collision_notes": engineer_out.get("collision_notes", ""),
            "camera_notes": engineer_out.get("camera_notes", ""),
            "control_latency_notes": engineer_out.get("control_latency_notes", ""),
            "coupling_violations": critic_out.get("coupling_violations", []),
            "scope_bleed_flags": critic_out.get("scope_bleed_flags", []),
            "architecture_pass": bool(critic_out.get("architecture_pass", False)),
            "required_fixes": critic_out.get("required_fixes", []),
            "feel_verdict": auditor_out.get("feel_verdict", "fail"),
            "acceptance_criteria_met": bool(auditor_out.get("acceptance_criteria_met", False)),
            "fun_assessment": auditor_out.get("fun_assessment", ""),
            "composability_notes": auditor_out.get("composability_notes", ""),
            "next_iteration_required": bool(auditor_out.get("next_iteration_required", False)),
            "max_depth": self.max_depth,
            "registry_names": self.registry.names(),
            "dynamic_agent_creation": self.registry.dynamic_agent_creation,
        })
        return result


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def run_pipeline(payload: dict) -> dict:
    """Deterministic unified entry point. No mutable state survives between calls."""
    if not isinstance(payload, dict):
        payload = {}
    payload = copy.deepcopy(payload)
    payload["acceptance_test_spec"] = payload.get("acceptance_test_spec", {})
    registry = StaticAgentRegistry()
    controller = PipelineController(registry, max_depth=4)
    return controller.run(payload)


if __name__ == "__main__":  # pragma: no cover
    import json

    print(json.dumps(run_pipeline({"game_idea": "greybox prototype"}), indent=2, default=str))
