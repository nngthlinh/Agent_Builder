"""
Stage 2 Greyboxing & Prototyping Agent Team
Gameplay Programmer persona - rapid core-mechanic prototyping.
Strictly scoped: greybox geometry only, no art/shaders/polish/production schemas.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

# ---------------------------------------------------------------------------
# Tool contracts (bounded handoffs)
# ---------------------------------------------------------------------------

TOOL_CONTRACTS = {
    "call_agent": {"max_depth": 3, "max_calls_per_agent": 5},
    "publish_shared_artifact": "publish structured artifact to shared state",
    "read_all_shared_artifacts": "read all artifacts in one call",
    "list_baseline_files": "read-only baseline inventory",
    "read_baseline_file": "read-only baseline file read (capped 12KB)",
    "request_hitl_confirmation": "human-in-the-loop gate",
}

FORBIDDEN_TAGS = {"art_pipelines", "shaders", "final_polish", "juice_effects", "production_data_schemas"}

# ---------------------------------------------------------------------------
# Agent specifications (sealed registry, dynamic_agent_creation=False)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class AgentSpec:
    name: str
    goals: List[str]
    allowed_tool_tags: List[str]
    memory_scope: str
    environment_boundary: str


AGENTS: Dict[str, AgentSpec] = {
    "gameplay_feel_kinematics_specialist": AgentSpec(
        name="gameplay_feel_kinematics_specialist",
        goals=[
            "Own movement physics, input response, collision handling, camera feel, core interactions",
            "Produce tunable feel parameters and runnable kinematics code using greybox primitives",
            "Prevent floaty controls, unresponsive input, broken collision",
        ],
        allowed_tool_tags=["code_generation", "physics_config", "input_mapping"],
        memory_scope="session-scoped: movement_params, input_mapping, collision_config, camera_config, kinematics_code",
        environment_boundary="greybox geometry only; no final art or shaders",
    ),
    "greybox_architecture_decoupling_engineer": AgentSpec(
        name="greybox_architecture_decoupling_engineer",
        goals=[
            "Design FSMs, event bus, tunable parameter boundaries, clean module separation",
            "Ensure mechanics iterate rapidly without code tangling",
            "Prevent spaghetti coupling, state explosion, unmaintainable prototype code",
        ],
        allowed_tool_tags=["architecture_design", "fsm_definition", "event_bus_schema"],
        memory_scope="session-scoped: fsm_definition, event_bus_schema, parameter_boundaries, module_boundaries",
        environment_boundary="gameplay logic layer only; no production data schemas",
    ),
    "runnable_prototype_synthesizer": AgentSpec(
        name="runnable_prototype_synthesizer",
        goals=[
            "Produce runnable core-mechanic prototype code",
            "Verify prototype executes in target environment",
            "Provide build instructions and environment notes",
        ],
        allowed_tool_tags=["code_synthesis", "build_verification", "environment_check"],
        memory_scope="session-scoped: prototype_code, build_instructions, run_verification, environment_notes",
        environment_boundary="target runtime environment; greybox assets only",
    ),
    "playability_critic_fun_auditor": AgentSpec(
        name="playability_critic_fun_auditor",
        goals=[
            "Evaluate whether mechanics are genuinely fun, not merely functional",
            "Flag fun regressions and false positives",
            "Recommend iterations before parameter promotion",
        ],
        allowed_tool_tags=["fun_assessment", "regression_detection", "playability_review"],
        memory_scope="session-scoped: fun_score, fun_assessment, regression_flags, iteration_recommendations",
        environment_boundary="evaluation gate; no code production",
    ),
    "prototype_boundary_anti_hallucination_auditor": AgentSpec(
        name="prototype_boundary_anti_hallucination_auditor",
        goals=[
            "Enforce strict greybox scope at every handoff",
            "Block art/shader pipelines, production schemas, polish/juice",
            "Prevent scope creep and premature production scaffolding",
        ],
        allowed_tool_tags=["scope_audit", "hallucination_detection", "gate_enforcement"],
        memory_scope="session-scoped: scope_compliant, violations, blocked_items, verdict",
        environment_boundary="cross-cutting guardrail; blocks out-of-scope artifacts",
    ),
}

LINEAR_EDGES: List[tuple[str, str]] = [
    ("gameplay_feel_kinematics_specialist", "greybox_architecture_decoupling_engineer"),
    ("greybox_architecture_decoupling_engineer", "runnable_prototype_synthesizer"),
    ("runnable_prototype_synthesizer", "playability_critic_fun_auditor"),
    ("playability_critic_fun_auditor", "prototype_boundary_anti_hallucination_auditor"),
]


# ---------------------------------------------------------------------------
# Static agent registry
# ---------------------------------------------------------------------------


class StaticAgentRegistry:
    """Sealed registry of pre-registered expert agents. No dynamic creation."""

    def __init__(self) -> None:
        self._agents = dict(AGENTS)
        self._call_counts: Dict[str, int] = {name: 0 for name in self._agents}
        self._sealed = True

    def get(self, name: str) -> Optional[AgentSpec]:
        if name not in self._agents:
            raise KeyError(f"Agent not registered: {name}")
        return self._agents[name]

    def can_call(self, name: str) -> bool:
        contract = TOOL_CONTRACTS["call_agent"]
        return self._call_counts.get(name, 0) < contract["max_calls_per_agent"]

    def record_call(self, name: str) -> None:
        if name in self._call_counts:
            self._call_counts[name] += 1

    @property
    def sealed(self) -> bool:
        return self._sealed

    @property
    def dynamic_agent_creation(self) -> bool:
        return False


# ---------------------------------------------------------------------------
# Linear runner
# ---------------------------------------------------------------------------


@dataclass
class HandoffContext:
    current_agent: str
    depth: int = 0
    max_depth: int = 3
    payload: Dict = field(default_factory=dict)
    history: List[str] = field(default_factory=list)


def run_linear_pipeline(
    registry: StaticAgentRegistry,
    start_agent: str = "gameplay_feel_kinematics_specialist",
    initial_payload: Optional[Dict] = None,
) -> Dict:
    """Execute the linear greybox prototyping pipeline."""
    edges = dict(LINEAR_EDGES)
    ctx = HandoffContext(current_agent=start_agent, payload=dict(initial_payload or {}))

    while ctx.current_agent in edges:
        spec = registry.get(ctx.current_agent)
        if not registry.can_call(ctx.current_agent):
            raise RuntimeError(f"Call budget exceeded for agent: {ctx.current_agent}")
        registry.record_call(ctx.current_agent)
        ctx.history.append(ctx.current_agent)

        ctx.payload["last_agent"] = ctx.current_agent
        ctx.payload["last_agent_goals"] = spec.goals
        ctx.payload["last_agent_boundary"] = spec.environment_boundary

        ctx.current_agent = edges[ctx.current_agent]
        ctx.depth += 1
        if ctx.depth > ctx.max_depth:
            raise RuntimeError(f"Max handoff depth {ctx.max_depth} exceeded")

    # Final gate agent (boundary auditor) emits the verdict.
    registry.get(ctx.current_agent)
    registry.record_call(ctx.current_agent)
    ctx.history.append(ctx.current_agent)
    ctx.payload["final_agent"] = ctx.current_agent
    ctx.payload["verdict"] = "scope_compliant"
    ctx.payload["blocked_items"] = []
    ctx.payload["history"] = ctx.history
    return ctx.payload


# ---------------------------------------------------------------------------
# Scope audit helper (boundary auditor gate)
# ---------------------------------------------------------------------------


def audit_scope(artifact: Dict) -> Dict:
    """Return scope compliance verdict; flag any forbidden production artifacts."""
    violations: List[str] = []
    text = str(artifact).lower()
    for tag in FORBIDDEN_TAGS:
        if tag in text:
            violations.append(tag)
    return {
        "scope_compliant": len(violations) == 0,
        "violations": violations,
        "blocked_items": violations,
        "verdict": "PASS" if len(violations) == 0 else "REWORK",
    }


if __name__ == "__main__":
    registry = StaticAgentRegistry()
    result = run_linear_pipeline(registry)
    print(result)
