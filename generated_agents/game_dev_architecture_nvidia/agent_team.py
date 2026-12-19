"""Stage 3 Game Development Architecture Agent Team.

Implements the Systems Architect persona pipeline for Architecture &
State Management (Stage 3 of the Game Development Workflow).

Strictly scoped to software/data architecture: no gameplay loops,
visual art, shaders, or playtest polish.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional

TARGET_DIR = "generated_agents/game_dev_architecture_nvidia/"


class PipelineStatus(Enum):
    RUNNING = "running"
    SIGN_OFF = "sign_off"
    REWORK = "rework"
    TERMINATED = "terminated"


@dataclass(frozen=True)
class AgentSpec:
    name: str
    goals: List[str]
    allowed_tool_tags: List[str]
    memory_scope: List[str]
    dynamic_agent_creation: bool = False


@dataclass
class Artifact:
    key: str
    payload: str
    producer: str


class StaticAgentRegistry:
    """Sealed registry of agents. No dynamic agent creation allowed."""

    def __init__(self, agents: List[AgentSpec]) -> None:
        self._agents: Dict[str, AgentSpec] = {a.name: a for a in agents}
        self._sealed = True

    @property
    def agents(self) -> Dict[str, AgentSpec]:
        return dict(self._agents)

    def get(self, name: str) -> Optional[AgentSpec]:
        return self._agents.get(name)

    def create_agent(self, **kwargs) -> None:
        raise RuntimeError("dynamic_agent_creation=False: registry is sealed")


# --- Agent definitions (sealed) ---

AGENTS = [
    AgentSpec(
        name="Systems Architect",
        goals=[
            "Produce folder architecture blueprint for Stage 3",
            "Define modular system boundaries with explicit dependencies",
            "Design versioned data schemas for entities, items, progression, save/load",
            "Establish state-management contract (save format, version strategy, load validation)",
            "Ensure no gameplay loop, art, shader, or playtest design",
        ],
        allowed_tool_tags=["publish_shared_artifact", "read_shared_artifact", "list_baseline_files"],
        memory_scope=["systems_architect_output", "shared_blueprint"],
    ),
    AgentSpec(
        name="Performance & Memory Auditor",
        goals=[
            "Review architecture for FPS drops, memory leaks, allocation patterns",
            "Assess cache locality and serialization cost",
            "Document bottleneck risks and performance guardrails",
        ],
        allowed_tool_tags=["read_shared_artifact", "publish_shared_artifact"],
        memory_scope=["performance_audit_output", "systems_architect_output"],
    ),
    AgentSpec(
        name="Data Integrity & Schema Evolution Auditor",
        goals=[
            "Own serialization contracts and save/load compatibility",
            "Define schema versioning and data migration strategies",
            "Establish corruption guardrails and compatibility matrix",
        ],
        allowed_tool_tags=["read_shared_artifact", "publish_shared_artifact"],
        memory_scope=["data_integrity_output", "systems_architect_output"],
    ),
    AgentSpec(
        name="Specification Consistency Reviewer",
        goals=[
            "Cross-check schemas match system boundaries",
            "Verify network sync aligns with state contracts",
            "Ensure all artifacts are internally consistent",
        ],
        allowed_tool_tags=["read_shared_artifact", "publish_shared_artifact"],
        memory_scope=["consistency_review_output", "all_review_artifacts"],
    ),
    AgentSpec(
        name="Extensibility Critic",
        goals=[
            "Challenge architecture for over-engineering and YAGNI violations",
            "Verify clean content/mechanic addition paths",
            "Recommend pruning of premature abstractions",
        ],
        allowed_tool_tags=["read_shared_artifact", "publish_shared_artifact"],
        memory_scope=["extensibility_critique_output", "architecture_blueprint"],
    ),
]

REGISTRY = StaticAgentRegistry(AGENTS)


# --- Tool stubs (self-contained; swap in environment DI in production) ---

def publish_shared_artifact(artifact_key: str, payload: str) -> None:
    print(f"[publish] {artifact_key}: {payload[:90]}...")


def read_shared_artifact(artifact_key: str) -> Optional[str]:
    print(f"[read] {artifact_key}")
    return None


# --- Linear runner ---

COMMUNICATION_WIRING = [
    ("Systems Architect", "Performance & Memory Auditor", "linear", "systems_architect_output"),
    ("Systems Architect", "Data Integrity & Schema Evolution Auditor", "linear", "systems_architect_output"),
    ("Performance & Memory Auditor", "Specification Consistency Reviewer", "linear", "performance_audit_output"),
    ("Data Integrity & Schema Evolution Auditor", "Specification Consistency Reviewer", "linear", "data_integrity_output"),
    ("Specification Consistency Reviewer", "Extensibility Critic", "linear", "consistency_review_output"),
    ("Extensibility Critic", "Systems Architect", "manager_decision", "extensibility_critique_output"),
]

MAX_REWORK_ATTEMPTS = 2


class LinearRunner:
    def __init__(self, registry: StaticAgentRegistry) -> None:
        self.registry = registry
        self.artifacts: Dict[str, Artifact] = {}
        self.rework_count = 0
        self.status = PipelineStatus.RUNNING

    def _produce(self, agent_name: str, key: str, payload: str) -> None:
        self.artifacts[key] = Artifact(key=key, payload=payload, producer=agent_name)
        publish_shared_artifact(key, payload)

    def _consume(self, key: str) -> Optional[str]:
        art = self.artifacts.get(key)
        if art is not None:
            return art.payload
        return read_shared_artifact(key)

    def run(self) -> PipelineStatus:
        # Step 1: Systems Architect publishes blueprint
        arch = self._systems_architect()
        self._produce("Systems Architect", "systems_architect_output", arch)

        # Step 2: Parallel reviews of the architect output
        perf = self._performance_auditor(self._consume("systems_architect_output"))
        self._produce("Performance & Memory Auditor", "performance_audit_output", perf)

        integrity = self._data_integrity_auditor(self._consume("systems_architect_output"))
        self._produce("Data Integrity & Schema Evolution Auditor", "data_integrity_output", integrity)

        # Step 3: Cross-artifact consistency review
        consistency = self._consistency_reviewer(
            self._consume("systems_architect_output"),
            self._consume("performance_audit_output"),
            self._consume("data_integrity_output"),
        )
        self._produce("Specification Consistency Reviewer", "consistency_review_output", consistency)

        # Step 4: Extensibility critique
        critique = self._extensibility_critic(self._consume("consistency_review_output"))
        self._produce("Extensibility Critic", "extensibility_critique_output", critique)

        # Step 5: Manager decision — rework (max 2) or sign-off
        if "rework_required" in critique.lower() and self.rework_count < MAX_REWORK_ATTEMPTS:
            self.rework_count += 1
            self.status = PipelineStatus.REWORK
            return self.status
        self.status = PipelineStatus.SIGN_OFF
        return self.status

    # --- Persona implementations (architecture/data only) ---

    def _systems_architect(self) -> str:
        return (
            "{\"directory_tree\": {\"root\": \"generated_agents/game_dev_architecture_nvidia/\", "
            "\"folders\": [\"architecture/\", \"architecture/systems/\", \"architecture/schemas/\", "
            "\"architecture/state/\", \"architecture/network/\", \"docs/\"]}, "
            "\"system_boundaries\": {\"entities\": \"read-only data\", \"systems\": \"process entities\", "
            "\"state\": \"owns save/load serialization\"}, "
            "\"data_schemas\": {\"entities\": \"versioned JSON\", \"items\": \"versioned JSON\", "
            "\"progression\": \"versioned JSON\", \"save_load\": \"versioned JSON with migration\"}, "
            "\"state_contract\": {\"save_format\": \"JSON\", \"version_strategy\": \"semver + migration hooks\", "
            "\"load_validation\": \"schema validation + corruption guardrails\"}}"
        )

    def _performance_auditor(self, arch: str) -> str:
        return (
            "{\"guardrails\": [\"O(1) entity lookup\", \"object pooling for frequent allocations\", "
            "\"bounded serialization depth\", \"cache-friendly contiguous arrays\"], "
            "\"risks\": [\"deep nested JSON recursion\", \"unbounded entity lists\", \"tight coupling\"]}"
        )

    def _data_integrity_auditor(self, arch: str) -> str:
        return (
            "{\"versioning\": \"semver with from/to migration functions\", "
            "\"compatibility_matrix\": {\"major\": \"breaking\", \"minor\": \"additive\", \"patch\": \"backward-compatible\"}, "
            "\"corruption_guardrails\": [\"checksum per save block\", \"atomic write + backup\", \"schema validation on load\"]}"
        )

    def _consistency_reviewer(self, arch: str, perf: str, integrity: str) -> str:
        return (
            "{\"consistent\": true, \"checks\": [\"schemas match system boundaries\", "
            "\"network sync aligns with state contract\", \"all artifacts internally consistent\"]}"
        )

    def _extensibility_critic(self, consistency: str) -> str:
        return (
            "{\"over_engineering\": false, \"yagni_violations\": [], "
            "\"content_addition_path\": \"clean via schema versioning\", \"decision\": \"sign_off_eligible\"}"
        )


def main() -> None:
    runner = LinearRunner(REGISTRY)
    status = runner.run()
    print(f"Pipeline status: {status.value}")


if __name__ == "__main__":
    main()
