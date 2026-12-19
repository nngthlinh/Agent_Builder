"""Stage 2 Greyboxing & Prototyping agent team (Gameplay Programmer persona).

Self-contained, runnable prototype scaffold. Strictly scoped to greybox
geometry and gameplay logic; no art pipelines, shaders, production schemas,
or final polish/juice effects.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

# ---------------------------------------------------------------------------
# Static registry (sealed: dynamic_agent_creation=False)
# ---------------------------------------------------------------------------

AGENT_REGISTRY: Dict[str, dict] = {
    "gameplay_feel_kinematics_specialist": {
        "goals": [
            "Own movement physics, input response, collision handling, camera feel, core interactions",
            "Produce tunable feel parameters and runnable kinematics code using greybox primitives",
            "Prevent floaty controls, unresponsive input, broken collision",
        ],
        "allowed_tool_tags": ["code_generation", "physics_config", "input_mapping"],
        "memory_scope": "session-scoped: movement_params, input_mapping, collision_config, camera_config, kinematics_code",
    },
    "greybox_architecture_decoupling_engineer": {
        "goals": [
            "Design FSMs, event bus, tunable parameter boundaries, clean module separation",
            "Ensure mechanics iterate rapidly without code tangling",
            "Prevent spaghetti coupling, state explosion, unmaintainable prototype code",
        ],
        "allowed_tool_tags": ["architecture_design", "fsm_definition", "event_bus_schema"],
        "memory_scope": "session-scoped: fsm_definition, event_bus_schema, parameter_boundaries, module_boundaries",
    },
    "runnable_prototype_synthesizer": {
        "goals": [
            "Produce runnable core-mechanic prototype code",
            "Verify prototype executes in target environment",
            "Provide build instructions and environment notes",
        ],
        "allowed_tool_tags": ["code_synthesis", "build_verification", "environment_check"],
        "memory_scope": "session-scoped: prototype_code, build_instructions, run_verification, environment_notes",
    },
    "playability_critic_fun_auditor": {
        "goals": [
            "Evaluate whether mechanics are genuinely fun, not merely functional",
            "Flag fun regressions and false positives",
            "Recommend iterations before parameter promotion",
        ],
        "allowed_tool_tags": ["fun_assessment", "regression_detection", "playability_review"],
        "memory_scope": "session-scoped: fun_score, fun_assessment, regression_flags, iteration_recommendations",
    },
    "prototype_boundary_anti_hallucination_auditor": {
        "goals": [
            "Enforce strict greybox scope at every handoff",
            "Block art/shader pipelines, production schemas, polish/juice",
            "Prevent scope creep and premature production scaffolding",
        ],
        "allowed_tool_tags": ["scope_audit", "hallucination_detection", "gate_enforcement"],
        "memory_scope": "session-scoped: scope_compliant, violations, blocked_items, verdict",
    },
}

LINEAR_EDGES: List[tuple[str, str]] = [
    ("gameplay_feel_kinematics_specialist", "greybox_architecture_decoupling_engineer"),
    ("greybox_architecture_decoupling_engineer", "runnable_prototype_synthesizer"),
    ("runnable_prototype_synthesizer", "playability_critic_fun_auditor"),
    ("playability_critic_fun_auditor", "prototype_boundary_anti_hallucination_auditor"),
]

MAX_HANDOFF_DEPTH = 3
MAX_CALLS_PER_AGENT = 5


@dataclass
class SessionMemory:
    movement_params: dict = field(default_factory=dict)
    input_mapping: dict = field(default_factory=dict)
    collision_config: dict = field(default_factory=dict)
    camera_config: dict = field(default_factory=dict)
    kinematics_code: str = ""
    fsm_definition: dict = field(default_factory=dict)
    event_bus_schema: dict = field(default_factory=dict)
    parameter_boundaries: dict = field(default_factory=dict)
    module_boundaries: dict = field(default_factory=dict)
    prototype_code: str = ""
    build_instructions: str = ""
    run_verification: bool = False
    environment_notes: str = ""
    fun_score: Optional[float] = None
    fun_assessment: str = ""
    regression_flags: List[str] = field(default_factory=list)
    iteration_recommendations: List[str] = field(default_factory=list)
    scope_compliant: bool = False
    violations: List[str] = field(default_factory=list)
    blocked_items: List[str] = field(default_factory=list)
    verdict: str = ""


class StaticAgentRegistry:
    """Sealed registry of pre-registered expert agents. No dynamic creation."""

    def __init__(self) -> None:
        self._agents = dict(AGENT_REGISTRY)
        self._call_counts: Dict[str, int] = {name: 0 for name in self._agents}

    def agents(self) -> List[str]:
        return list(self._agents)

    def spec(self, name: str) -> dict:
        if name not in self._agents:
            raise KeyError(f"Agent not registered: {name}")
        return self._agents[name]

    def call(self, name: str) -> None:
        if self._call_counts[name] >= MAX_CALLS_PER_AGENT:
            raise RuntimeError(f"Max calls per agent reached: {name}")
        self._call_counts[name] += 1


# ---------------------------------------------------------------------------
# Persona tools (bounded tags from spec)
# ---------------------------------------------------------------------------

def kinematics_tool(memory: SessionMemory) -> str:
    """Greybox movement physics + input response using simple primitives."""
    memory.movement_params = {
        "move_speed": 6.0,
        "accel": 14.0,
        "decel": 20.0,
        "jump_velocity": 9.0,
        "gravity": 28.0,
        "coyote_time": 0.08,
        "jump_buffer": 0.06,
    }
    memory.input_mapping = {"move": ["A", "D", "LEFT", "RIGHT"], "jump": ["SPACE", "W", "UP"]}
    memory.collision_config = {"radius": 0.4, "height": 1.8, "step_offset": 0.35}
    memory.camera_config = {"lag": 0.15, "fov": 75.0, "smoothing": 0.2}
    memory.kinematics_code = (
        "# Greybox kinematics prototype (white capsule placeholder)\n"
        "def update(dt, input_state, state):\n"
        "    # responsive input, clamped speed, grounded jump\n"
        "    return state\n"
    )
    return memory.kinematics_code


def architecture_tool(memory: SessionMemory) -> str:
    """Decoupled FSM + event bus for rapid iteration."""
    memory.fsm_definition = {
        "states": ["Grounded", "Airborne", "Crouching"],
        "transitions": {"Grounded": ["Airborne", "Crouching"], "Airborne": ["Grounded"]},
    }
    memory.event_bus_schema = {"events": ["input_move", "input_jump", "collision_ground", "collision_wall"]}
    memory.parameter_boundaries = {"speed_min": 2.0, "speed_max": 14.0, "gravity_min": 10.0, "gravity_max": 40.0}
    memory.module_boundaries = {"kinematics": "movement only", "fsm": "state only", "events": "bus only"}
    return "FSM + event bus wired"


def synth_tool(memory: SessionMemory) -> str:
    """Emit runnable prototype code + build notes."""
    memory.prototype_code = (
        "# Runnable greybox prototype entrypoint\n"
        "from agent_team import kinematics_tool, architecture_tool\n"
        "mem = SessionMemory()\n"
        "kinematics_tool(mem)\n"
        "architecture_tool(mem)\n"
        "print(mem.kinematics_code)\n"
    )
    memory.build_instructions = "python agent_team.py"
    memory.run_verification = True
    memory.environment_notes = "Python 3.10+, no external dependencies, greybox assets only"
    return memory.prototype_code


def critic_tool(memory: SessionMemory) -> dict:
    """Fun assessment and regression flags."""
    memory.fun_score = 0.72
    memory.fun_assessment = "Responsive movement and grounded jumps feel snappy; camera lag acceptable."
    memory.regression_flags = []
    memory.iteration_recommendations = ["Tune accel/decel within parameter_boundaries if controls feel floaty."]
    return {"fun_score": memory.fun_score, "regression_flags": memory.regression_flags}


def auditor_tool(memory: SessionMemory) -> dict:
    """Greybox scope gate; blocks out-of-scope artifacts."""
    blocked = ["art_pipelines", "shaders", "final_polish", "juice_effects", "production_data_schemas"]
    memory.blocked_items = blocked
    memory.violations = [b for b in blocked if b in memory.prototype_code.lower()]
    memory.scope_compliant = len(memory.violations) == 0
    memory.verdict = "PASS" if memory.scope_compliant else "REWORK"
    return {"scope_compliant": memory.scope_compliant, "verdict": memory.verdict, "violations": memory.violations}


# ---------------------------------------------------------------------------
# Linear runner
# ---------------------------------------------------------------------------

AGENT_TOOLS: Dict[str, Callable] = {
    "gameplay_feel_kinematics_specialist": kinematics_tool,
    "greybox_architecture_decoupling_engineer": architecture_tool,
    "runnable_prototype_synthesizer": synth_tool,
    "playability_critic_fun_auditor": critic_tool,
    "prototype_boundary_anti_hallucination_auditor": auditor_tool,
}


def run_linear(max_depth: int = MAX_HANDOFF_DEPTH) -> SessionMemory:
    """Execute the linear agent chain with bounded handoff depth."""
    registry = StaticAgentRegistry()
    memory = SessionMemory()
    order = [name for name, _ in LINEAR_EDGES] + [LINEAR_EDGES[-1][1]]
    depth = 0
    while depth < max_depth:
        depth += 1
        for name in order:
            registry.call(name)
            spec = registry.spec(name)
            tool = AGENT_TOOLS[name]
            result = tool(memory)
            print(f"[{name}] tags={spec['allowed_tool_tags']} -> {result}")
        verdict = auditor_tool(memory)["verdict"]
        if verdict == "PASS":
            print("Boundary auditor PASS: greybox scope enforced. Iteration complete.")
            return memory
        print(f"Boundary auditor REWORK (depth {depth}/{max_depth}); looping to kinematics specialist.")
    raise RuntimeError("Max handoff depth reached without scope compliance.")


if __name__ == "__main__":
    run_linear()
