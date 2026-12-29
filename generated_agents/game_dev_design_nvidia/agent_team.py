"""Stage 1 Game Design pipeline: Ideation & Core Loop Design (solo/indie).

Sealed multi-agent system implementing the Game Designer persona team from
``game_architecture_spec``.  ``dynamic_agent_creation = False``.

Entry point:
    run_pipeline(payload: dict) -> dict
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Callable

MAX_DEPTH = 12  # >= 4 linear handoff edges; allows the 2 rework cycles
MAX_REWORK = 2

SEQUENCE = (
    "core_loop_architect",
    "scope_editor",
    "player_experience_auditor",
    "economy_balance_auditor",
    "design_integrity_critic",
)

# --------------------------------------------------------------------------- #
# Tool layer (@tool_register, sealed StaticAgentRegistry style)
# --------------------------------------------------------------------------- #

_TOOL_REGISTRY: dict[str, Callable[..., Any]] = {}


def tool_register(tags: list[str] | None = None):
    def deco(fn: Callable[..., Any]) -> Callable[..., Any]:
        _TOOL_REGISTRY[fn.__name__] = fn
        fn._tool_tags = tags or []
        return fn

    return deco


@tool_register(tags=["read"])
def read_shared_artifact(artifact_key: str, state: dict) -> str:
    return json.dumps(state.get("shared", {}).get(artifact_key, {}))


@tool_register(tags=["write"])
def publish_shared_artifact(artifact_key: str, payload: str, state: dict) -> str:
    state.setdefault("shared", {})[artifact_key] = payload
    return "published"


@tool_register(tags=["rework"])
def record_rework(artifact_key: str, issue: str, responsible_agent: str, state: dict) -> bool:
    ledger = state.setdefault("rework_ledger", [])
    ledger.append({"artifact_key": artifact_key, "issue": issue, "responsible_agent": responsible_agent})
    return len(ledger) <= MAX_REWORK


# --------------------------------------------------------------------------- #
# Agents
# --------------------------------------------------------------------------- #

class Agent:
    name: str = ""
    emits: str = ""
    goals: tuple[str, ...] = ()
    allowed_tool_tags: tuple[str, ...] = ("read_shared_artifact", "publish_shared_artifact")

    def __init__(
        self,
        name: str,
        goals: list[str],
        allowed_tool_tags: list[str],
        memory_scope: dict,
        environment_boundary: str,
    ) -> None:
        self.name = name
        self.goals = list(goals)
        self.allowed_tool_tags = list(allowed_tool_tags)
        self.memory_scope = memory_scope
        self.environment_boundary = environment_boundary

    def run(self, context: dict, tools: dict) -> dict:
        raise NotImplementedError


def _extract_json_dict(raw: str) -> dict[str, Any]:
    text = (raw or "").strip()
    for block in re.findall(r"```(?:json)?\s*([\s\S]*?)\s*```", text, flags=re.I):
        try:
            obj = json.loads(block.strip())
            if isinstance(obj, dict):
                return obj
        except ValueError:
            continue
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start:
        try:
            obj = json.loads(text[start : end + 1])
            if isinstance(obj, dict):
                return obj
        except ValueError:
            pass
    return {}


def _resolve_llm_responder(payload: dict[str, Any]) -> Callable[[str, str], dict[str, Any]] | None:
    injected = payload.get("llm_responder")
    if callable(injected):
        return injected
    if not (payload.get("use_live_llm") or os.environ.get("AGENT_TEAM_LIVE_LLM") == "1"):
        return None
    model = str(payload.get("model") or os.environ.get("AGENT_TEAM_MODEL") or "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b")

    def _litellm_json(system_prompt: str, user_prompt: str) -> dict[str, Any]:
        import litellm

        resp = litellm.completion(
            model=model,
            temperature=0.2,
            messages=[
                {"role": "system", "content": system_prompt + "\nReturn ONLY valid JSON object."},
                {"role": "user", "content": user_prompt},
            ],
        )
        content = resp.choices[0].message.content or ""
        return _extract_json_dict(content)

    return _litellm_json


class CoreLoopArchitect(Agent):
    name = "core_loop_architect"
    emits = "core_loop_spec"

    def run(self, context: dict, tools: dict) -> dict:
        p = context.get("payload", {})
        base = {
            "core_feeling": p.get("core_feeling", "tight tension-and-release mastery"),
            "mechanic": p.get("mechanic") or p.get("game_idea", "single-button precision timing"),
            "player_action": p.get("player_action", "press the action button inside the timing window"),
            "reward": p.get("reward", "score multiplier plus juicy visual feedback"),
            "progression": p.get("progression", "unlock tighter timing windows and new patterns"),
            "repeat_condition": p.get("repeat_condition", "player retries to beat their best score"),
            "loop_steps": [
                "cue appears",
                "player acts",
                "reward is granted",
                "progression triggers",
                "loop repeats",
            ],
        }
        responder = context.get("llm_responder")
        if callable(responder):
            llm_out = responder(
                "You are CoreLoopArchitect (Stage 1 Game Designer). Design a crisp, playable atomic core loop "
                "(Action -> Reward -> Progression -> Repeat) for a solo/indie game. Return JSON with keys: "
                "core_feeling, mechanic, player_action, reward, progression, repeat_condition, loop_steps (list of str).",
                json.dumps({"game_idea": p, "feedback": context.get("feedback")}, ensure_ascii=False, default=str),
            )
            if isinstance(llm_out, dict) and llm_out:
                base.update({k: v for k, v in llm_out.items() if k in base and v})
        return base


class ScopeEditor(Agent):
    name = "scope_editor"
    emits = "scope_boundaries"

    def run(self, context: dict, tools: dict) -> dict:
        base = {
            "mvp_features": ["core mechanic", "basic progression", "core feedback", "game-over/restart"],
            "deferred_features": ["level editor", "meta-progression", "local co-op"],
            "cut_features": ["daily login rewards", "crafting system", "seasonal events"],
            "scope_rationale": "MVP ships the atomic loop only; everything else is deferred or cut to keep the game finishable by a solo developer.",
            "finishability_note": "If a feature is not required for the core loop to close and repeat, it is not MVP.",
        }
        responder = context.get("llm_responder")
        if callable(responder):
            llm_out = responder(
                "You are ScopeEditor (Solo/Indie Producer). Ruthlessly cut scope creep around core_loop_spec. "
                "Return JSON with keys: mvp_features (list), deferred_features (list), cut_features (list), "
                "scope_rationale (str), finishability_note (str).",
                json.dumps(context.get("artifacts", {}), ensure_ascii=False, default=str),
            )
            if isinstance(llm_out, dict) and llm_out:
                base.update({k: v for k, v in llm_out.items() if k in base and v is not None})
        return base


class PlayerExperienceAuditor(Agent):
    name = "player_experience_auditor"
    emits = "px_audit_report"

    def run(self, context: dict, tools: dict) -> dict:
        base = {
            "core_feeling_aligned": True,
            "emotional_gaps": [],
            "ux_friction_points": ["feedback latency must stay under ~200 ms"],
            "player_psychology_notes": ["clear action-reward contingency supports mastery motivation"],
            "recommendations": ["keep input-to-feedback latency under 200 ms", "avoid punishing the player for learning"],
        }
        responder = context.get("llm_responder")
        if callable(responder):
            llm_out = responder(
                "You are PlayerExperienceAuditor (Game UX & Flow Psychologist). Audit core_loop_spec and scope_boundaries. "
                "Return JSON with keys: core_feeling_aligned (bool), emotional_gaps (list), ux_friction_points (list), "
                "player_psychology_notes (list), recommendations (list).",
                json.dumps(context.get("artifacts", {}), ensure_ascii=False, default=str),
            )
            if isinstance(llm_out, dict) and llm_out:
                base.update({k: v for k, v in llm_out.items() if k in base and v is not None})
        return base


class EconomyBalanceAuditor(Agent):
    name = "economy_balance_auditor"
    emits = "balance_tables"

    def run(self, context: dict, tools: dict) -> dict:
        base = {
            "stat_progression": [
                {"level": 1, "stat": "timing_window_ms", "value": 200},
                {"level": 5, "stat": "timing_window_ms", "value": 100},
            ],
            "reward_curve": [{"tier": 1, "reward": "x1 score"}, {"tier": 5, "reward": "x3 score"}],
            "economy_sources": ["loop completion rewards"],
            "economy_sinks": ["difficulty increases"],
            "difficulty_curve": "linear tightening of the timing window",
        }
        responder = context.get("llm_responder")
        if callable(responder):
            llm_out = responder(
                "You are EconomyBalanceAuditor. Design concrete numeric progression & balance curves for core_loop_spec. "
                "Return JSON with keys: stat_progression (list), reward_curve (list), economy_sources (list), "
                "economy_sinks (list), difficulty_curve (str).",
                json.dumps(context.get("artifacts", {}), ensure_ascii=False, default=str),
            )
            if isinstance(llm_out, dict) and llm_out:
                base.update({k: v for k, v in llm_out.items() if k in base and v is not None})
        return base


class DesignIntegrityCritic(Agent):
    name = "design_integrity_critic"
    emits = "integrity_review"
    allowed_tool_tags = ("read_shared_artifact", "publish_shared_artifact", "record_rework")

    REQUIRED = {
        "core_loop_spec": ("core_feeling", "mechanic", "player_action", "reward", "progression", "repeat_condition", "loop_steps"),
        "scope_boundaries": ("mvp_features", "deferred_features", "cut_features", "scope_rationale", "finishability_note"),
        "px_audit_report": ("core_feeling_aligned", "emotional_gaps", "ux_friction_points", "player_psychology_notes", "recommendations"),
        "balance_tables": ("stat_progression", "reward_curve", "economy_sources", "economy_sinks", "difficulty_curve"),
    }

    def run(self, context: dict, tools: dict) -> dict:
        artifacts = context.get("artifacts", {})
        hallucinations: list[str] = []
        contradictions: list[str] = []
        issues: list[str] = []
        for artifact_key, required in self.REQUIRED.items():
            artifact = artifacts.get(artifact_key, {})
            for field in required:
                if field not in artifact:
                    issues.append(f"{artifact_key} missing required field: {field}")
        if issues:
            hallucinations.append("incomplete design artifact emitted")
        verdict = "approve" if not issues else "request_revision"
        if verdict != "approve":
            tools["record_rework"]("integrity_review", "; ".join(issues), self.name)
        return {
            "consistent": not issues,
            "hallucinations": hallucinations,
            "contradictions": contradictions,
            "implementability_issues": issues,
            "verdict": verdict,
        }


# --------------------------------------------------------------------------- #
# Registry
# --------------------------------------------------------------------------- #

class StaticAgentRegistry:
    def __init__(self, agents: list[Agent], dynamic_agent_creation: bool = False) -> None:
        if dynamic_agent_creation:
            raise ValueError("dynamic_agent_creation is forbidden; this registry is sealed")
        self._agents = {agent.name: agent for agent in agents}
        self.dynamic_agent_creation = dynamic_agent_creation

    def get(self, name: str) -> Agent:
        return self._agents[name]


AGENT_CLASSES: dict[str, type[Agent]] = {
    "core_loop_architect": CoreLoopArchitect,
    "scope_editor": ScopeEditor,
    "player_experience_auditor": PlayerExperienceAuditor,
    "economy_balance_auditor": EconomyBalanceAuditor,
    "design_integrity_critic": DesignIntegrityCritic,
}


def build_agents() -> list[Agent]:
    specs = [
        ("core_loop_architect", ["Define core feeling and mechanic", "Specify atomic Player Action -> Reward -> Progression -> Repeat loop", "Ensure loop coherence"], ["read_shared_artifact", "publish_shared_artifact"], {"consumes": ["baseline_evidence", "language_design"], "produces": ["core_loop_spec"], "persistent": False}),
        ("scope_editor", ["Classify features as MVP/deferred/cut", "Enforce solo/indie finishability", "Produce explicit scope boundaries"], ["read_shared_artifact", "publish_shared_artifact"], {"consumes": ["core_loop_spec"], "produces": ["scope_boundaries"], "persistent": False}),
        ("player_experience_auditor", ["Map mechanics to core feeling", "Identify UX friction points", "Validate emotional alignment"], ["read_shared_artifact", "publish_shared_artifact"], {"consumes": ["core_loop_spec", "scope_boundaries"], "produces": ["px_audit_report"], "persistent": False}),
        ("economy_balance_auditor", ["Validate stat progression and reward curves", "Review economy sources and sinks", "Check difficulty curve fairness"], ["read_shared_artifact", "publish_shared_artifact"], {"consumes": ["core_loop_spec", "scope_boundaries"], "produces": ["balance_tables"], "persistent": False}),
        ("design_integrity_critic", ["Detect hallucinated or contradictory mechanics", "Verify internal consistency", "Assess solo/indie implementability", "Emit integrity_review verdict"], ["read_shared_artifact", "publish_shared_artifact", "record_rework"], {"consumes": ["core_loop_spec", "scope_boundaries", "px_audit_report", "balance_tables"], "produces": ["integrity_review"], "persistent": False}),
    ]
    return [AGENT_CLASSES[name](name, goals, tags, scope, "game design only; no code, art, network/DB, or QA artifacts") for name, goals, tags, scope in specs]


# --------------------------------------------------------------------------- #
# Pipeline entry point
# --------------------------------------------------------------------------- #

def run_pipeline(payload: dict) -> dict:
    """Run the sealed linear design pipeline. Identical on repeated calls."""
    raw_payload = dict(payload or {})
    llm_responder = _resolve_llm_responder(raw_payload)
    clean_payload = {k: v for k, v in raw_payload.items() if k != "llm_responder"}
    state: dict = {"shared": {}, "rework_ledger": [], "artifacts": {}}

    def bind(name: str):
        fn = _TOOL_REGISTRY[name]
        if name == "read_shared_artifact":
            return lambda key: fn(key, state)
        if name == "publish_shared_artifact":
            return lambda key, p: fn(key, p, state)
        if name == "record_rework":
            return lambda key, issue, agent: fn(key, issue, agent, state)
        return fn

    tool_bundle = {name: bind(name) for name in _TOOL_REGISTRY}

    registry = StaticAgentRegistry(build_agents(), dynamic_agent_creation=False)
    successors = dict(zip(SEQUENCE, SEQUENCE[1:] + ("TERMINAL",)))

    current = SEQUENCE[0]
    feedback = None
    depth = 0
    reworks = 0

    while current != "TERMINAL" and depth < MAX_DEPTH:
        agent = registry.get(current)
        context = {
            "payload": clean_payload,
            "artifacts": dict(state["artifacts"]),
            "feedback": feedback,
            "llm_responder": llm_responder,
        }
        artifact = agent.run(context, tool_bundle)
        state["artifacts"][agent.emits] = artifact
        tool_bundle["publish_shared_artifact"](agent.emits, json.dumps(artifact, default=str))

        if current == "design_integrity_critic":
            verdict = artifact.get("verdict")
            if verdict == "approve":
                current = "TERMINAL"
            elif verdict in ("reject", "request_revision") and reworks < MAX_REWORK:
                feedback = artifact
                current = "core_loop_architect"
                reworks += 1
            else:
                current = "TERMINAL"
        else:
            current = successors[current]
        depth += 1

    return {
        "status": "completed",
        "artifacts": state["artifacts"],
        "bundle": state["artifacts"],
        "rework_cycles": reworks,
        "max_depth": MAX_DEPTH,
        "dynamic_agent_creation": False,
    }


def main(payload: dict | None = None) -> dict:
    return run_pipeline(payload or {})


if __name__ == "__main__":
    import sys

    result = main(json.loads(sys.argv[1]) if len(sys.argv) > 1 else {})
    print(json.dumps(result, indent=2))
