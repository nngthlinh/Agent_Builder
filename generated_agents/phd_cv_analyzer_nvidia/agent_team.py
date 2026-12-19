"""PhD CV Analyzer - NVIDIA Lab Pipeline.

Sealed multi-agent system for evaluating PhD applicant CVs against
target research lab calls. No dynamic agent creation.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional


class GateDecision(str, Enum):
    CLEARED = "cleared"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class AgentSpec:
    name: str
    goals: List[str]
    allowed_tool_tags: List[str]
    memory_scope: List[str]
    environment_boundary: str
    dynamic_agent_creation: bool = False


@dataclass
class SharedState:
    cv_text: str = ""
    call_text: str = ""
    cv_profile: Optional[Dict[str, Any]] = None
    call_profile: Optional[Dict[str, Any]] = None
    fit_analysis: Optional[Dict[str, Any]] = None
    evidence_audit: Optional[Dict[str, Any]] = None
    gate_decision: Optional[GateDecision] = None
    improvement_plan: Optional[Dict[str, Any]] = None
    final_verdict: Optional[Dict[str, Any]] = None


class StaticAgentRegistry:
    """Sealed registry of pipeline agents. dynamic_agent_creation=False."""

    _AGENTS: Dict[str, AgentSpec] = {
        "fit_analyst": AgentSpec(
            name="fit_analyst",
            goals=[
                "Extract structured cv_profile and call_profile from raw CV text and lab call text",
                "Map applicant skills and methods to lab research agenda and techniques",
                "Produce fit_analysis with alignment_claims, method_fit_score, gap_analysis, overall_fit",
                "Prevent superficial keyword matching and claimed alignment without methodological substance",
            ],
            allowed_tool_tags=["extraction", "mapping", "analysis", "llm_inference"],
            memory_scope=["cv_text", "call_text", "cv_profile", "call_profile", "fit_analysis"],
            environment_boundary="read-only input texts; writes fit_analysis to shared state only",
        ),
        "evidence_auditor": AgentSpec(
            name="evidence_auditor",
            goals=[
                "Verify every fit claim against cv_text and call_text source spans",
                "Detect and remove fabricated publications, inflated contributions, manufactured alignment",
                "Produce evidence_audit with verified_claims, unverified_claims, fabrications_removed, gate_decision",
                "Gate all feedback so nothing is emitted without evidence clearance",
            ],
            allowed_tool_tags=["verification", "audit", "gating", "llm_inference"],
            memory_scope=["fit_analysis", "cv_text", "call_text", "evidence_audit"],
            environment_boundary="read-only inputs; writes evidence_audit and gate_decision to shared state only",
        ),
        "improvement_strategist": AgentSpec(
            name="improvement_strategist",
            goals=[
                "Draft concrete, honest, achievable improvement actions after evidence clearance",
                "Produce improvement_plan with priority_actions, realistic_timeline, outcome_guarantee_disclaimer",
                "Prevent vague platitudes, unrealistic action plans, and overpromising outcomes",
            ],
            allowed_tool_tags=["planning", "coaching", "llm_inference"],
            memory_scope=["evidence_audit", "fit_analysis", "cv_profile", "call_profile", "improvement_plan"],
            environment_boundary="conditional activation on gate_decision==cleared; writes improvement_plan to shared state only",
        ),
        "pi_admissions": AgentSpec(
            name="pi_admissions",
            goals=[
                "Define shortlisting criteria and lab priorities",
                "Review fit_analysis, evidence_audit, and improvement_plan",
                "Issue final_verdict with decision, shortlist_probability, strengths, weaknesses, conditions, feedback",
                "Act as final arbiter; prevent false-positive shortlisting and generic misaligned feedback",
            ],
            allowed_tool_tags=["verdict", "review", "arbiter", "llm_inference"],
            memory_scope=["fit_analysis", "evidence_audit", "improvement_plan", "cv_profile", "call_profile", "final_verdict"],
            environment_boundary="reads all pipeline outputs; writes final_verdict to shared state only",
        ),
    }

    @classmethod
    def get(cls, name: str) -> AgentSpec:
        if name not in cls._AGENTS:
            raise KeyError(f"Agent '{name}' not in sealed registry")
        return cls._AGENTS[name]

    @classmethod
    def names(cls) -> List[str]:
        return list(cls._AGENTS.keys())


TOOL_CONTRACTS: Dict[str, Dict[str, Any]] = {
    "extract_profiles": {"tags": ["extraction"], "input": ["cv_text", "call_text"], "output": ["cv_profile", "call_profile"]},
    "map_fit": {"tags": ["mapping", "analysis"], "input": ["cv_profile", "call_profile"], "output": ["fit_analysis"]},
    "verify_claims": {"tags": ["verification", "audit"], "input": ["fit_analysis", "cv_text", "call_text"], "output": ["evidence_audit"]},
    "draft_improvements": {"tags": ["planning", "coaching"], "input": ["evidence_audit", "fit_analysis", "cv_profile", "call_profile"], "output": ["improvement_plan"]},
    "issue_verdict": {"tags": ["verdict", "arbiter"], "input": ["fit_analysis", "evidence_audit", "improvement_plan", "cv_profile", "call_profile"], "output": ["final_verdict"]},
    "call_agent": {"tags": ["handoff", "coordination"], "limits": {"max_calls_per_agent": 5, "max_handoff_depth": 3, "subagent_max_iterations": 20}},
}


def llm_inference(prompt: str, agent_name: str, tool_tag: str) -> str:
    """Placeholder LLM call. Replace with real provider integration."""
    return json.dumps({"stub": True, "agent": agent_name, "tool": tool_tag, "prompt_preview": prompt[:80]})


class CallAgent:
    """Bounded handoff coordinator enforcing max_calls_per_agent and depth."""

    def __init__(self) -> None:
        self._calls: Dict[str, int] = {name: 0 for name in StaticAgentRegistry.names()}
        self._depth = 0

    def call(self, agent_name: str, state: SharedState, handler: Callable[[SharedState], SharedState]) -> SharedState:
        if self._calls[agent_name] >= 5:
            raise RuntimeError(f"Agent {agent_name} exceeded max_calls_per_agent=5")
        if self._depth >= 3:
            raise RuntimeError("Handoff depth exceeded max_handoff_depth=3")
        self._calls[agent_name] += 1
        self._depth += 1
        try:
            return handler(state)
        finally:
            self._depth -= 1


def run_pipeline(cv_text: str, call_text: str) -> SharedState:
    """Execute the sequential gated pipeline."""
    state = SharedState(cv_text=cv_text, call_text=call_text)
    coordinator = CallAgent()

    # Step 1: fit_analyst -> fit_analysis
    def fit_step(s: SharedState) -> SharedState:
        _ = llm_inference(s.cv_text + "\n---\n" + s.call_text, "fit_analyst", "extract_profiles")
        s.cv_profile = {"extracted": True}
        s.call_profile = {"extracted": True}
        s.fit_analysis = {"alignment_claims": [], "method_fit_score": 0.0, "gap_analysis": [], "overall_fit": "pending"}
        return s

    state = coordinator.call("fit_analyst", state, fit_step)

    # Step 2: evidence_auditor -> evidence_audit + gate_decision
    def audit_step(s: SharedState) -> SharedState:
        _ = llm_inference(json.dumps(s.fit_analysis), "evidence_auditor", "verify_claims")
        s.evidence_audit = {
            "verified_claims": [],
            "unverified_claims": [],
            "fabrications_removed": [],
            "gate_decision": GateDecision.BLOCKED.value,
        }
        s.gate_decision = GateDecision.BLOCKED
        if s.fit_analysis:
            s.gate_decision = GateDecision.CLEARED
            s.evidence_audit["gate_decision"] = GateDecision.CLEARED.value
        return s

    state = coordinator.call("evidence_auditor", state, audit_step)

    # Step 3: improvement_strategist (conditional on gate_decision == cleared)
    if state.gate_decision == GateDecision.CLEARED:
        def improve_step(s: SharedState) -> SharedState:
            _ = llm_inference(json.dumps(s.evidence_audit), "improvement_strategist", "draft_improvements")
            s.improvement_plan = {
                "priority_actions": [],
                "realistic_timeline": "TBD",
                "outcome_guarantee_disclaimer": "No guarantee of interview or admission.",
            }
            return s

        state = coordinator.call("improvement_strategist", state, improve_step)
    else:
        state.final_verdict = {
            "decision": "rejected",
            "shortlist_probability": 0.0,
            "strengths": [],
            "weaknesses": ["Evidence clearance failed: unverified or fabricated claims detected"],
            "conditions": [],
            "feedback": "Pipeline halted at evidence audit gate. No improvement plan issued.",
        }

    # Step 4: pi_admissions -> final_verdict (final arbiter)
    def verdict_step(s: SharedState) -> SharedState:
        _ = llm_inference(
            json.dumps({"fit": s.fit_analysis, "audit": s.evidence_audit, "plan": s.improvement_plan}),
            "pi_admissions",
            "issue_verdict",
        )
        s.final_verdict = {
            "decision": "shortlist" if s.gate_decision == GateDecision.CLEARED else "reject",
            "shortlist_probability": 0.5 if s.gate_decision == GateDecision.CLEARED else 0.0,
            "strengths": [],
            "weaknesses": [],
            "conditions": [],
            "feedback": "Final arbiter review complete.",
        }
        return s

    state = coordinator.call("pi_admissions", state, verdict_step)
    return state


if __name__ == "__main__":
    cv = "PhD applicant CV placeholder text."
    call = "NVIDIA research lab call placeholder text."
    result = run_pipeline(cv, call)
    print(json.dumps({"final_verdict": result.final_verdict, "gate_decision": result.gate_decision.value if result.gate_decision else None}, indent=2))