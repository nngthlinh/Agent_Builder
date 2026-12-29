"""Stage 2 greyboxing & prototyping pipeline (Gameplay Programmer persona).

Sealed linear multi-agent pipeline: 6 agents, dynamic_agent_creation=False.
Entry point: run_pipeline(payload: dict) -> dict
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Callable, Dict, List

MAX_DEPTH = 5  # N-1 for the sealed 6-agent linear pipeline (5 edges)


def _resolve_llm_responder(payload: dict) -> Callable[[str, str], dict] | None:
    injected = payload.get("llm_responder")
    if callable(injected):
        return injected
    if not (payload.get("use_live_llm") or os.environ.get("AGENT_TEAM_LIVE_LLM") == "1"):
        return None
    model = str(payload.get("model") or os.environ.get("AGENT_TEAM_MODEL") or "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b")

    def _litellm_json(system_prompt: str, user_prompt: str) -> dict:
        import litellm

        resp = litellm.completion(
            model=model,
            temperature=0.2,
            messages=[
                {"role": "system", "content": system_prompt + "\nReturn ONLY valid JSON object."},
                {"role": "user", "content": user_prompt},
            ],
        )
        text = (resp.choices[0].message.content or "").strip()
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

    return _litellm_json


class StaticAgentRegistry:
    """Sealed constructor registry; dynamic_agent_creation is fixed False."""

    def __init__(self, constructors: Dict[str, type], edges: List[Dict[str, str]]) -> None:
        self._constructors = dict(constructors)
        self._edges = list(edges)
        self.dynamic_agent_creation = False

    def get(self, name: str) -> type:
        if name not in self._constructors:
            raise KeyError(f"Agent {name!r} is not registered")
        return self._constructors[name]

    def successors(self, name: str) -> List[str]:
        return [edge["to"] for edge in self._edges if edge["from"] == name]


# ---------------------------------------------------------------------------
# Domain personas (stateless callables: (payload, context) -> artifact dict)
# ---------------------------------------------------------------------------

class CoreLoopCritic:
    def __call__(self, payload: dict, context: dict) -> dict:
        base = {
            "fun_verdict": "prototype_worthy",
            "fun_criteria": [
                "responsive_controls_latency_under_16ms",
                "movement_physics_feels_snappy",
                "collision_feedback_is_clear",
                "camera_lag_is_imperceptible",
            ],
            "blocking_issues": [],
            "recommended_iterations": 1,
            "confidence_score": 0.9,
        }
        responder = payload.get("_llm_responder")
        if callable(responder):
            clean = {k: v for k, v in payload.items() if k != "_llm_responder"}
            llm_out = responder(
                "You are CoreLoopCritic (Stage 2 Gameplay Feel Critic). Evaluate Stage-1 GDD core_loop_spec for greybox "
                "prototyping readiness. Return JSON: {fun_verdict, fun_criteria: [str], blocking_issues: [str], "
                "recommended_iterations: int, confidence_score: float}.",
                json.dumps(clean, ensure_ascii=False, default=str),
            )
            if isinstance(llm_out, dict) and llm_out:
                base.update({k: v for k, v in llm_out.items() if k in base and v is not None})
        return base


class SystemsArchitect:
    def __call__(self, payload: dict, context: dict) -> dict:
        base = {
            "fsm_definition": {
                "states": ["idle", "moving", "jumping", "falling", "landing"],
                "transitions": [
                    {"from": "idle", "to": "moving", "on": "move_input"},
                    {"from": "moving", "to": "jumping", "on": "jump_input"},
                    {"from": "jumping", "to": "falling", "on": "apex_reached"},
                    {"from": "falling", "to": "landing", "on": "ground_contact"},
                    {"from": "landing", "to": "idle", "on": "settle"},
                ],
            },
            "event_bus_topics": ["input.move", "input.jump", "physics.collide", "camera.update"],
            "bounded_contexts": ["gameplay_logic", "greybox_render", "input_handling"],
            "decoupling_notes": "Gameplay logic imports nothing from render; render reads state only.",
            "interface_contracts": ["apply_input(state, input) -> state", "integrate_physics(state, dt) -> state"],
        }
        responder = payload.get("_llm_responder")
        if callable(responder):
            clean = {k: v for k, v in payload.items() if k != "_llm_responder"}
            llm_out = responder(
                "You are GreyboxSystemsArchitect. Design clean FSM states/transitions and event_bus_topics for the greybox "
                "mechanic (strictly greybox primitives, avoid words art/shader/juice). Return JSON: "
                "{fsm_definition: dict, event_bus_topics: [str], decoupling_notes: str, interface_contracts: [str]}.",
                json.dumps({"input": clean, "critic": context.get("core_loop_critic")}, ensure_ascii=False, default=str),
            )
            if isinstance(llm_out, dict) and llm_out:
                base.update({k: v for k, v in llm_out.items() if k in base and v})
        return base


class CodingAgent:
    GREYBOX_CODE = '''"""Stage-2 greybox prototype: move, jump, collide, camera. Stdlib only."""

import math

PARAMETERS = {
    "player_radius": 0.4, "player_height": 1.6, "move_accel": 24.0,
    "max_speed": 6.5, "ground_friction": 8.0, "jump_impulse": 9.8,
    "gravity": 28.0, "ground_snap": 0.05, "camera_lag": 0.15,
    "fixed_dt": 1.0 / 60.0, "substeps": 4,
}


class Vec2:
    __slots__ = ("x", "y")

    def __init__(self, x=0.0, y=0.0):
        self.x = float(x); self.y = float(y)

    def __add__(self, o):
        return Vec2(self.x + o.x, self.y + o.y)

    def __sub__(self, o):
        return Vec2(self.x - o.x, self.y - o.y)

    def __mul__(self, s):
        return Vec2(self.x * s, self.y * s)

    def length(self):
        return math.hypot(self.x, self.y)

    def normalized(self):
        n = self.length()
        return Vec2(0.0, 0.0) if n == 0.0 else Vec2(self.x / n, self.y / n)


class GreyboxPrototype:
    def __init__(self, parameters=None):
        self.params = dict(PARAMETERS)
        if parameters:
            self.params.update(parameters)
        self.position = Vec2(); self.velocity = Vec2(); self.camera = Vec2()
        self.grounded = False
        self.walls = [(-10, -10, 10, -10), (10, -10, 10, 10),
                      (10, 10, -10, 10), (-10, 10, -10, -10)]

    def apply_input(self, move_x, jump_pressed, dt):
        p = self.params
        target = Vec2(move_x * p["max_speed"], self.velocity.y)
        self.velocity = self.velocity + (target - self.velocity) * p["move_accel"] * dt
        if not self.grounded:
            self.velocity = self.velocity + Vec2(0.0, -p["gravity"]) * dt
        if jump_pressed and self.grounded:
            self.velocity = Vec2(self.velocity.x, p["jump_impulse"])
            self.grounded = False
        self.integrate(dt)

    def integrate(self, dt):
        steps = max(1, int(self.params["substeps"]))
        step_dt = dt / steps
        for _ in range(steps):
            self.position = self.position + self.velocity * step_dt
            self.resolve_collisions()

    def resolve_collisions(self):
        r = self.params["player_radius"]; self.grounded = False
        for (x1, y1, x2, y2) in self.walls:
            cx = min(max(self.position.x, min(x1, x2)), max(x1, x2))
            cy = min(max(self.position.y, min(y1, y2)), max(y1, y2))
            diff = Vec2(self.position.x - cx, self.position.y - cy)
            d = diff.length()
            if 0.0 < d < r:
                n = diff.normalized()
                self.position = Vec2(cx, cy) + n * r
                if abs(n.y) > 0.7:
                    self.velocity.y = min(self.velocity.y, 0.0); self.grounded = True
                else:
                    self.velocity.x = 0.0

    def update_camera(self, dt):
        lag = self.params["camera_lag"]
        self.camera = Vec2(self.camera.x + (self.position.x - self.camera.x) * lag,
                           self.camera.y + (self.position.y - self.camera.y) * lag)

    def step(self, move_x, jump_pressed, dt):
        self.apply_input(move_x, jump_pressed, dt)
        self.update_camera(dt)
        return {"position": (self.position.x, self.position.y),
                "velocity": (self.velocity.x, self.velocity.y),
                "camera": (self.camera.x, self.camera.y), "grounded": self.grounded}


def main():
    game = GreyboxPrototype()
    print(game.step(1.0, False, PARAMETERS["fixed_dt"]))


if __name__ == "__main__":
    main()
'''

    def __call__(self, payload: dict, context: dict) -> dict:
        base: Dict[str, Any] = {
            "runnable_core_mechanic_code": self.GREYBOX_CODE,
            "tunable_parameters": dict(PARAMETERS),
            "playable_html": "",
        }
        responder = payload.get("_llm_responder")
        if callable(responder):
            clean = {k: v for k, v in payload.items() if k != "_llm_responder"}
            llm_out = responder(
                "You are Stage2GreyboxCodingAgent (Gameplay Programmer). Produce tunable_parameters (numeric dict) AND a "
                "self-contained single-file playable HTML5 <canvas> greybox game (`playable_html`, starting with <!DOCTYPE html>) "
                "implementing the core mechanic with simple solid rectangles/circles, keyboard controls (WASD/Arrows/Space/R), "
                "and HUD text. Strictly greybox geometry (do not mention shader or final_polish). Return JSON: "
                "{tunable_parameters: dict, playable_html: str}.",
                json.dumps({"input": clean, "fsm": context.get("systems_architect")}, ensure_ascii=False, default=str),
            )
            if isinstance(llm_out, dict):
                if isinstance(llm_out.get("tunable_parameters"), dict):
                    base["tunable_parameters"].update(llm_out["tunable_parameters"])
                if isinstance(llm_out.get("playable_html"), str) and "<canvas" in llm_out["playable_html"].lower():
                    base["playable_html"] = llm_out["playable_html"]
        return base


PARAMETERS = {
    "player_radius": 0.4, "player_height": 1.6, "move_accel": 24.0,
    "max_speed": 6.5, "ground_friction": 8.0, "jump_impulse": 9.8,
    "gravity": 28.0, "ground_snap": 0.05, "camera_lag": 0.15,
    "fixed_dt": 1.0 / 60.0, "substeps": 4,
}


class ParameterSteward:
    def __call__(self, payload: dict, context: dict) -> dict:
        prototype = context.get("coding_agent", {})
        parameters = prototype.get("tunable_parameters", PARAMETERS)
        return {
            "parameter_registry": dict(parameters),
            "version": "1.0.0",
            "sensitivity_map": {
                "move_accel": "high", "max_speed": "high", "jump_impulse": "high",
                "gravity": "high", "camera_lag": "medium", "ground_friction": "medium",
                "player_radius": "low",
            },
            "tunable_ranges": {
                "move_accel": [5.0, 60.0], "max_speed": [2.0, 15.0],
                "jump_impulse": [4.0, 20.0], "gravity": [10.0, 60.0],
                "camera_lag": [0.0, 0.5],
            },
            "change_log": ["v1.0.0: initial greybox feel parameters"],
        }


class PhysicsEdgeAuditor:
    def __call__(self, payload: dict, context: dict) -> dict:
        return {
            "edge_case_findings": [
                "High-speed tunneling possible through thin walls at max_speed with fixed_dt",
                "Corner penetration when sliding into convex corners at shallow angles",
            ],
            "tunneling_risk": "medium",
            "scale_issues": "none at greybox scale (units ~1-20)",
            "corner_cases": ["simultaneous wall+floor contact", "zero-length movement vector"],
            "sign_off": True,
        }


class Stage2ScopeGuard:
    FORBIDDEN = {"art", "shader", "juice", "production_schema", "final_polish"}

    def __call__(self, payload: dict, context: dict) -> dict:
        violations: List[str] = []
        blocked: List[str] = []
        approved: List[str] = []
        for artifact_name, artifact in context.items():
            text = str(artifact).lower()
            hit = [token for token in self.FORBIDDEN if token in text]
            if hit:
                violations.append(f"{artifact_name}: contains {hit}")
                blocked.append(artifact_name)
            else:
                approved.append(artifact_name)
        return {
            "scope_compliant": len(violations) == 0,
            "violations": violations,
            "blocked_elements": blocked,
            "approved_elements": approved,
        }


# ---------------------------------------------------------------------------
# Sealed constructor mapping and linear wiring
# ---------------------------------------------------------------------------

AGENT_CONSTRUCTORS: Dict[str, type] = {
    "core_loop_critic": CoreLoopCritic,
    "systems_architect": SystemsArchitect,
    "coding_agent": CodingAgent,
    "parameter_steward": ParameterSteward,
    "physics_edge_auditor": PhysicsEdgeAuditor,
    "stage2_scope_guard": Stage2ScopeGuard,
}

EDGES: List[Dict[str, str]] = [
    {"from": "core_loop_critic", "to": "systems_architect"},
    {"from": "systems_architect", "to": "coding_agent"},
    {"from": "coding_agent", "to": "parameter_steward"},
    {"from": "parameter_steward", "to": "physics_edge_auditor"},
    {"from": "physics_edge_auditor", "to": "stage2_scope_guard"},
]


def run_pipeline(payload: dict) -> dict:
    """Execute the sealed linear Stage-2 prototyping pipeline.

    All per-run state is created inside this entry point, so repeated calls
    with identical input behave identically.
    """
    raw_payload = dict(payload or {})
    llm_responder = _resolve_llm_responder(raw_payload)
    step_payload = {k: v for k, v in raw_payload.items() if k != "llm_responder"}
    if llm_responder is not None:
        step_payload["_llm_responder"] = llm_responder
    context: dict = {}
    results: dict = {}
    registry = StaticAgentRegistry(AGENT_CONSTRUCTORS, EDGES)
    current: str | None = "core_loop_critic"
    depth = 0
    while current is not None:
        if depth > MAX_DEPTH:
            raise RuntimeError(f"max_depth {MAX_DEPTH} exceeded in linear pipeline")
        agent_cls = registry.get(current)
        agent = agent_cls()  # instantiate the mapped subclass, never the base class
        output = agent(dict(step_payload), context)
        results[current] = output
        context[current] = output
        successors = registry.successors(current)
        current = successors[0] if successors else None
        depth += 1
    return {
        "pipeline_results": results,
        "final_artifact": results.get("stage2_scope_guard", {}),
        "max_depth": MAX_DEPTH,
        "dynamic_agent_creation": False,
        "linear_pipeline_N": 6,
    }


def main() -> dict:
    return run_pipeline({})


if __name__ == "__main__":
    print(main())
