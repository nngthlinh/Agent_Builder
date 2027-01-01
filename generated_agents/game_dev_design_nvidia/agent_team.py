"""Stage 1 Game Design pipeline: Ideation & Core Loop Design.

Sealed 5-persona linear pipeline with critique gates. No mutable module- or
class-level state; all per-run state is created inside run_pipeline.
"""

from __future__ import annotations

import json
from typing import Any, Callable, Dict, List


class Persona:
    """Base persona with per-run state only."""

    def __init__(self, name: str, schema: Dict[str, Any]) -> None:
        self.name = name
        self.schema = schema

    def run(self, payload: Dict[str, Any], llm_responder: Callable[[str, str], Dict[str, Any]] | None) -> Dict[str, Any]:
        raise NotImplementedError


class CoreLoopArchitect(Persona):
    def run(self, payload: Dict[str, Any], llm_responder: Callable[[str, str], Dict[str, Any]] | None) -> Dict[str, Any]:
        game_idea = payload.get("game_idea", "")
        system_prompt = (
            "You are the Core Loop Architect persona for Stage 1 game design. "
            "Define the core feeling, primary player action, and the Player Action -> "
            "Reward -> Upgrade/Progression -> Repeat loop. Emit game rules and mechanic "
            "spec conforming to the declared JSON schema. Strict Stage 1 scope: no "
            "prototype code, DB/network, art/shader assets, QA bug reports, or lore "
            "bloat. Embed the full acceptance_test_spec in your reasoning."
        )
        user_prompt = (
            f"Game idea: {game_idea}\n"
            f"Acceptance test spec: {json.dumps(payload.get('acceptance_test_spec', {}))}\n"
            "Output JSON with required fields: core_feeling, primary_player_action, "
            "core_loop, game_rules."
        )
        if callable(llm_responder):
            raw = llm_responder(system_prompt, user_prompt)
            if isinstance(raw, dict) and all(k in raw for k in ["core_feeling", "primary_player_action", "core_loop", "game_rules"]):
                return raw
            return {"generation_failed": True, "reason": "llm_responder output missing required schema fields"}
        return {
            "core_feeling": f"nurturing growth from {game_idea or 'a core idea'}",
            "primary_player_action": "tend and nurture",
            "core_loop": "Player Action -> Reward -> Upgrade/Progression -> Repeat",
            "game_rules": ["Nurture the core element", "Earn progression rewards", "Upgrade to deepen the loop"],
        }


class PlayerExperienceCritic(Persona):
    def run(self, payload: Dict[str, Any], llm_responder: Callable[[str, str], Dict[str, Any]] | None) -> Dict[str, Any]:
        core_loop_spec = payload.get("core_loop_spec", {})
        system_prompt = (
            "You are the Player Experience Critic. Audit the design from player "
            "emotional/cognitive perspective. Return gate_decision: approve | "
            "revision_required. Embed the full acceptance_test_spec."
        )
        user_prompt = (
            f"Core loop spec: {json.dumps(core_loop_spec)}\n"
            "Output JSON with required fields: ux_review, player_action_clarity, "
            "emotional_resonance_check, gate_decision."
        )
        if callable(llm_responder):
            raw = llm_responder(system_prompt, user_prompt)
            if isinstance(raw, dict) and all(k in raw for k in ["ux_review", "player_action_clarity", "emotional_resonance_check", "gate_decision"]):
                return raw
            return {"generation_failed": True, "reason": "llm_responder output missing required schema fields"}
        return {
            "ux_review": "Clear player action with positive emotional resonance",
            "player_action_clarity": "high",
            "emotional_resonance_check": "positive",
            "gate_decision": "approve",
        }


class ScopeAndMVPBoundaryEditor(Persona):
    def run(self, payload: Dict[str, Any], llm_responder: Callable[[str, str], Dict[str, Any]] | None) -> Dict[str, Any]:
        ux_review = payload.get("ux_review", {})
        system_prompt = (
            "You are the Scope & MVP Boundary Editor. Separate MVP core loop from "
            "cut/deferred features. Enforce solo/indie finishability guardrail. "
            "Embed the full acceptance_test_spec."
        )
        user_prompt = (
            f"UX review: {json.dumps(ux_review)}\n"
            "Output JSON with required fields: mvp_core_loop, cut_features, "
            "deferred_features, finishability_guardrail, gate_decision."
        )
        if callable(llm_responder):
            raw = llm_responder(system_prompt, user_prompt)
            if isinstance(raw, dict) and all(k in raw for k in ["mvp_core_loop", "cut_features", "deferred_features", "finishability_guardrail", "gate_decision"]):
                return raw
            return {"generation_failed": True, "reason": "llm_responder output missing required schema fields"}
        return {
            "mvp_core_loop": "Tend the core element -> earn rewards -> upgrade -> repeat",
            "cut_features": ["multiplayer", "lore-heavy campaign"],
            "deferred_features": ["seasonal events", "advanced crafting"],
            "finishability_guardrail": "MVP core loop only; defer all non-essential features",
            "gate_decision": "approve",
        }


class EconomyAndBalanceAuditor(Persona):
    def run(self, payload: Dict[str, Any], llm_responder: Callable[[str, str], Dict[str, Any]] | None) -> Dict[str, Any]:
        mvp_core_loop = payload.get("mvp_core_loop", {})
        system_prompt = (
            "You are the Economy & Balance Auditor. Validate balance tables, "
            "progression curves, and economy. Return gate_decision: approve | "
            "revision_required. Embed the full acceptance_test_spec."
        )
        user_prompt = (
            f"MVP core loop: {json.dumps(mvp_core_loop)}\n"
            "Output JSON with required fields: balance_tables, progression_curves, "
            "economy_validation, gate_decision."
        )
        if callable(llm_responder):
            raw = llm_responder(system_prompt, user_prompt)
            if isinstance(raw, dict) and all(k in raw for k in ["balance_tables", "progression_curves", "economy_validation", "gate_decision"]):
                return raw
            return {"generation_failed": True, "reason": "llm_responder output missing required schema fields"}
        return {
            "balance_tables": {"resource_gain_rate": 1.0, "upgrade_cost_scale": 1.5},
            "progression_curves": ["linear early growth", "diminishing late returns"],
            "economy_validation": "balanced for solo indie scope",
            "gate_decision": "approve",
        }


class DesignArtifactSynthesizer(Persona):
    def run(self, payload: Dict[str, Any], llm_responder: Callable[[str, str], Dict[str, Any]] | None) -> Dict[str, Any]:
        core_loop_spec = payload.get("core_loop_spec", {})
        ux_review = payload.get("ux_review", {})
        mvp_core_loop = payload.get("mvp_core_loop", {})
        balance_tables = payload.get("balance_tables", {})
        system_prompt = (
            "You are the Design Artifact Synthesizer. Collapse all persona outputs "
            "into concise GDD JSON, core loop diagram/spec, and scope boundary "
            "document. Publish only when all_gates_passed is true. Embed the full "
            "acceptance_test_spec."
        )
        user_prompt = (
            f"core_loop_spec: {json.dumps(core_loop_spec)}\n"
            f"ux_review: {json.dumps(ux_review)}\n"
            f"mvp_core_loop: {json.dumps(mvp_core_loop)}\n"
            f"balance_tables: {json.dumps(balance_tables)}\n"
            "Output JSON with required fields: gdd, core_loop_diagram, "
            "scope_boundary_document, all_gates_passed."
        )
        if callable(llm_responder):
            raw = llm_responder(system_prompt, user_prompt)
            if isinstance(raw, dict) and all(k in raw for k in ["gdd", "core_loop_diagram", "scope_boundary_document", "all_gates_passed"]):
                return raw
            return {"generation_failed": True, "reason": "llm_responder output missing required schema fields"}
        return {
            "gdd": {
                "title": "Stage 1 Game Design Document",
                "core_feeling": core_loop_spec.get("core_feeling", ""),
                "primary_player_action": core_loop_spec.get("primary_player_action", ""),
            },
            "core_loop_diagram": {
                "flow": core_loop_spec.get("core_loop", "Player Action -> Reward -> Upgrade/Progression -> Repeat"),
                "stages": ["action", "reward", "upgrade", "repeat"],
            },
            "scope_boundary_document": {
                "mvp_core_loop": mvp_core_loop.get("mvp_core_loop", ""),
                "cut_features": mvp_core_loop.get("cut_features", []),
                "deferred_features": mvp_core_loop.get("deferred_features", []),
            },
            "all_gates_passed": True,
        }


class StaticAgentRegistry:
    """Sealed registry of exactly 5 fixed personas; no dynamic creation."""

    _PERSONAS = (
        ("Core Loop Architect", CoreLoopArchitect),
        ("Player Experience Critic", PlayerExperienceCritic),
        ("Scope & MVP Boundary Editor", ScopeAndMVPBoundaryEditor),
        ("Economy & Balance Auditor", EconomyAndBalanceAuditor),
        ("Design Artifact Synthesizer", DesignArtifactSynthesizer),
    )

    def __init__(self) -> None:
        self._agents: Dict[str, Persona] = {
            name: cls(name, {}) for name, cls in self._PERSONAS
        }

    def get(self, name: str) -> Persona:
        return self._agents[name]

    def names(self) -> List[str]:
        return [name for name, _ in self._PERSONAS]


def run_pipeline(payload: dict) -> dict:
    """Unified entry point. Deterministic and repeatable across identical calls."""
    registry = StaticAgentRegistry()
    llm_responder = payload.get("llm_responder")
    failed_tests = payload.get("failed_tests")
    repair_instructions = payload.get("repair_instructions")

    results: Dict[str, Any] = {}
    gate_passed = True

    # Stage 1: Core Loop Architect
    core_loop_spec = registry.get("Core Loop Architect").run(payload, llm_responder)
    results["core_loop_spec"] = core_loop_spec

    # Stage 2: Player Experience Critic
    ux_review = registry.get("Player Experience Critic").run(
        {"core_loop_spec": core_loop_spec, "failed_tests": failed_tests, "repair_instructions": repair_instructions},
        llm_responder,
    )
    results["ux_review"] = ux_review
    if ux_review.get("gate_decision") != "approve":
        gate_passed = False

    # Stage 3: Scope & MVP Boundary Editor
    mvp_core_loop = registry.get("Scope & MVP Boundary Editor").run(
        {"ux_review": ux_review, "failed_tests": failed_tests, "repair_instructions": repair_instructions},
        llm_responder,
    )
    results["mvp_core_loop"] = mvp_core_loop
    if mvp_core_loop.get("gate_decision") != "approve":
        gate_passed = False

    # Stage 4: Economy & Balance Auditor
    balance_tables = registry.get("Economy & Balance Auditor").run(
        {"mvp_core_loop": mvp_core_loop, "failed_tests": failed_tests, "repair_instructions": repair_instructions},
        llm_responder,
    )
    results["balance_tables"] = balance_tables
    if balance_tables.get("gate_decision") != "approve":
        gate_passed = False

    # Stage 5: Design Artifact Synthesizer
    synth_input = {
        "core_loop_spec": core_loop_spec,
        "ux_review": ux_review,
        "mvp_core_loop": mvp_core_loop,
        "balance_tables": balance_tables,
        "failed_tests": failed_tests,
        "repair_instructions": repair_instructions,
    }
    final = registry.get("Design Artifact Synthesizer").run(synth_input, llm_responder)
    results["gdd"] = final.get("gdd", {})
    results["core_loop_diagram"] = final.get("core_loop_diagram", {})
    results["scope_boundary_document"] = final.get("scope_boundary_document", {})
    results["all_gates_passed"] = bool(gate_passed and final.get("all_gates_passed", False))

    return results


def main() -> dict:
    return run_pipeline({"game_idea": "a cozy gardening game about nurturing plants"})
