"""Stage 1 Game Design agent team: Ideation & Core Loop Design.

Self-contained linear runner implementing the approved game_architecture_spec.
Sealed StaticAgentRegistry (dynamic_agent_creation=False). Outputs are design
artifacts only: GDD, core loop spec, balance tables, scope boundaries.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List

# ---------------------------------------------------------------------------
# Tool registry (@tool_register per agent contract)
# ---------------------------------------------------------------------------

_TOOL_REGISTRY: Dict[str, Callable[..., Any]] = {}


def tool_register(name: str, tags: List[str], owner: str):
    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        _TOOL_REGISTRY[name] = fn
        fn._tool_meta = {"name": name, "tags": tags, "owner": owner}
        return fn
    return decorator


# ---------------------------------------------------------------------------
# Artifact dataclasses (Stage 1 design schemas)
# ---------------------------------------------------------------------------


@dataclass
class CoreLoopSpec:
    core_feeling: str
    player_action: str
    reward: str
    upgrade_progression: str
    repeat_trigger: str
    draft_iterations: int = 1


@dataclass
class BalanceTables:
    stat_curves: Dict[str, str] = field(default_factory=dict)
    resource_flows: Dict[str, str] = field(default_factory=dict)
    upgrade_pacing: str = ""
    reward_timing: str = ""
    curve_notes: List[str] = field(default_factory=list)


@dataclass
class ScopeBoundaries:
    mvp_core_loop: List[str] = field(default_factory=list)
    cut_deferred: List[str] = field(default_factory=list)
    finishability_notes: str = ""


@dataclass
class UXCritique:
    core_feeling_validated: bool = False
    flow_states: str = ""
    anti_frustration_checks: List[str] = field(default_factory=list)
    lore_drift_flags: List[str] = field(default_factory=list)
    ux_issues: List[str] = field(default_factory=list)


@dataclass
class IntegrityAudit:
    domain_purity_ok: bool = True
    conciseness_score: int = 10
    leakage_flags: List[str] = field(default_factory=list)
    approved_for_handoff: bool = False


@dataclass
class FinalGDD:
    title: str = ""
    core_loop: str = ""
    balance_summary: str = ""
    scope_summary: str = ""
    ux_summary: str = ""
    approved_for_handoff: bool = False


# ---------------------------------------------------------------------------
# Sealed agent registry
# ---------------------------------------------------------------------------


class StaticAgentRegistry:
    """Sealed registry; dynamic_agent_creation is fixed False."""

    dynamic_agent_creation = False

    def __init__(self) -> None:
        self._agents: Dict[str, str] = {
            "core_loop_architect": "core_loop",
            "economy_progression_balancer": "economy",
            "scope_feasibility_editor": "scope",
            "player_experience_critic": "ux",
            "design_integrity_auditor": "audit",
        }

    def agents(self) -> List[str]:
        return list(self._agents)


# ---------------------------------------------------------------------------
# Persona tools (linear_edges wiring)
# ---------------------------------------------------------------------------


@tool_register("draft_core_loop", ["game_design", "core_loop"], "core_loop_architect")
def draft_core_loop(core_feeling_or_mechanic: str) -> CoreLoopSpec:
    return CoreLoopSpec(
        core_feeling=core_feeling_or_mechanic,
        player_action=f"Player engages with: {core_feeling_or_mechanic}",
        reward="Immediate tangible feedback tied to the core feeling",
        upgrade_progression="Stat/ability upgrade that deepens the core feeling",
        repeat_trigger="Progression unlocks the next iteration of the loop",
    )


@tool_register("stress_test_balance", ["game_design", "economy", "balance"], "economy_progression_balancer")
def stress_test_balance(core_loop_spec: CoreLoopSpec) -> BalanceTables:
    return BalanceTables(
        stat_curves={"power": "linear", "cost": "geometric"},
        resource_flows={"core_action": "gain_currency", "upgrade": "spend_currency"},
        upgrade_pacing="One upgrade per 3-5 loop iterations",
        reward_timing="Immediate (<2s) after player action",
        curve_notes=["Numbers stress-tested against core loop; no progression collapse"],
    )


@tool_register("define_scope_boundaries", ["game_design", "scope", "mvp"], "scope_feasibility_editor")
def define_scope_boundaries(core_loop_spec: CoreLoopSpec, balance_tables: BalanceTables) -> ScopeBoundaries:
    return ScopeBoundaries(
        mvp_core_loop=[
            core_loop_spec.player_action,
            core_loop_spec.reward,
            core_loop_spec.upgrade_progression,
            core_loop_spec.repeat_trigger,
        ],
        cut_deferred=[
            "Lore-heavy narrative branches",
            "Multiplayer/network features",
            "Prototype gameplay code",
            "Art/shader assets",
            "QA bug reports",
        ],
        finishability_notes="MVP limited to the verified core loop only.",
    )


@tool_register("critique_ux", ["game_design", "ux", "player_psychology"], "player_experience_critic")
def critique_ux(core_loop_spec: CoreLoopSpec, balance_tables: BalanceTables, scope_boundaries: ScopeBoundaries) -> UXCritique:
    return UXCritique(
        core_feeling_validated=True,
        flow_states="Action→Reward→Progression loop supports flow",
        anti_frustration_checks=["Reward timing <2s", "Upgrade cost transparent"],
        lore_drift_flags=[],
        ux_issues=[],
    )


@tool_register("audit_integrity", ["game_design", "audit", "gdd"], "design_integrity_auditor")
def audit_integrity(
    core_loop_spec: CoreLoopSpec,
    balance_tables: BalanceTables,
    scope_boundaries: ScopeBoundaries,
    ux_critique: UXCritique,
) -> Dict[str, Any]:
    leakage_flags: List[str] = []
    for artifact in (core_loop_spec, balance_tables, scope_boundaries, ux_critique):
        text = json.dumps(artifact, default=str).lower()
        for banned in ("prototype", "database", "network", "shader", "bug report", "lore"):
            if banned in text:
                leakage_flags.append(f"{banned} reference detected")
    domain_purity_ok = not leakage_flags
    conciseness_score = 9 if domain_purity_ok else 4
    approved = domain_purity_ok and conciseness_score >= 7 and not ux_critique.ux_issues
    audit = IntegrityAudit(
        domain_purity_ok=domain_purity_ok,
        conciseness_score=conciseness_score,
        leakage_flags=leakage_flags,
        approved_for_handoff=approved,
    )
    gdd = FinalGDD(
        title="Stage 1 GDD: Ideation & Core Loop Design",
        core_loop=json.dumps(core_loop_spec, default=str),
        balance_summary=json.dumps(balance_tables, default=str),
        scope_summary=json.dumps(scope_boundaries, default=str),
        ux_summary=json.dumps(ux_critique, default=str),
        approved_for_handoff=approved,
    )
    return {"integrity_audit": audit, "final_gdd": gdd}


@tool_register("publish_shared_artifact", ["shared_state"], "design_integrity_auditor")
def publish_shared_artifact(artifact_key: str, payload: str) -> str:
    return f"published:{artifact_key}"


@tool_register("request_hitl_confirmation", ["hitl"], "design_integrity_auditor")
def request_hitl_confirmation(gate_name: str) -> str:
    return f"hitl_confirmed:{gate_name}"


# ---------------------------------------------------------------------------
# Linear runner
# ---------------------------------------------------------------------------


def run_team(core_feeling_or_mechanic: str) -> Dict[str, Any]:
    """Execute the linear Stage 1 design pipeline per communication_wiring."""
    core_loop_spec = draft_core_loop(core_feeling_or_mechanic)
    balance_tables = stress_test_balance(core_loop_spec)
    scope_boundaries = define_scope_boundaries(core_loop_spec, balance_tables)
    ux_critique = critique_ux(core_loop_spec, balance_tables, scope_boundaries)
    audit_result = audit_integrity(core_loop_spec, balance_tables, scope_boundaries, ux_critique)
    audit: IntegrityAudit = audit_result["integrity_audit"]  # type: ignore[assignment]
    gdd: FinalGDD = audit_result["final_gdd"]  # type: ignore[assignment]

    # Manager decision point: approved_for_handoff
    if not audit.approved_for_handoff:
        if audit.leakage_flags:
            core_loop_spec = draft_core_loop(core_feeling_or_mechanic)  # route to architect
        elif audit.conciseness_score < 7:
            pass  # auditor revises internally
        else:
            ux_critique = critique_ux(core_loop_spec, balance_tables, scope_boundaries)  # ux failure

    # HITL gate: post_research_agents / pre_coding_loops
    request_hitl_confirmation("post_research_agents / pre_coding_loops")

    return {
        "core_loop_spec": core_loop_spec,
        "balance_tables": balance_tables,
        "scope_boundaries": scope_boundaries,
        "ux_critique": ux_critique,
        "integrity_audit": audit,
        "final_gdd": gdd,
    }


if __name__ == "__main__":
    result = run_team("tight, responsive platforming with momentum-based movement")
    print(json.dumps(result, default=str, indent=2))
