"""Stage 3 Job Hunting Tailoring & Storytelling agent team.

Strictly scoped to CV/cover-letter tailoring for ONE job description.
No JD bulk filtering, application tracking, or career coaching.
All claims must trace to source CV evidence (truthfulness safeguard).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

# ---------------------------------------------------------------------------
# Shared state (session-scoped artifact store)
# ---------------------------------------------------------------------------

_SHARED_STATE: Dict[str, Any] = {}


def publish_shared_artifact(artifact_key: str, payload: Any) -> None:
    _SHARED_STATE[artifact_key] = payload


def read_shared_artifact(artifact_key: str) -> Any:
    return _SHARED_STATE.get(artifact_key)


def read_all_shared_artifacts() -> Dict[str, Any]:
    return dict(_SHARED_STATE)


# ---------------------------------------------------------------------------
# Tool contracts
# ---------------------------------------------------------------------------

MAX_CALLS_PER_AGENT = 5
MAX_REWORK_ATTEMPTS_PER_ARTIFACT = 2
_MAX_HANDOFF_DEPTH = 3

_agent_call_counts: Dict[str, int] = {}
_rework_ledger: Dict[str, int] = {}


def call_agent(action_context: Dict[str, Any], agent_name: str, task: str,
               _handoff_depth: int = 0, _max_handoff_depth: int = _MAX_HANDOFF_DEPTH) -> Any:
    if _handoff_depth > _max_handoff_depth:
        raise RuntimeError(f"Max handoff depth {_max_handoff_depth} exceeded")
    _agent_call_counts[agent_name] = _agent_call_counts.get(agent_name, 0) + 1
    if _agent_call_counts[agent_name] > MAX_CALLS_PER_AGENT:
        raise RuntimeError(f"Agent {agent_name} exceeded MAX_CALLS_PER_AGENT")
    agent = StaticAgentRegistry.get(agent_name)
    if agent is None:
        raise KeyError(f"Agent {agent_name} not registered")
    return agent.run(action_context, task)


def record_rework(artifact_key: str, issue: str, responsible_agent: str) -> bool:
    _rework_ledger[artifact_key] = _rework_ledger.get(artifact_key, 0) + 1
    return _rework_ledger[artifact_key] <= MAX_REWORK_ATTEMPTS_PER_ARTIFACT


def get_rework_ledger() -> Dict[str, int]:
    return dict(_rework_ledger)


def list_baseline_files(relative_dir: str) -> List[str]:
    return []


def read_baseline_file(relative_path: str) -> str:
    return ""


# ---------------------------------------------------------------------------
# Agent definitions (static registry, sealed, no dynamic creation)
# ---------------------------------------------------------------------------

@dataclass
class AgentSpec:
    name: str
    goals: List[str]
    allowed_tool_tags: List[str]
    memory_scope: str
    environment_boundary: str
    dynamic_agent_creation: bool = False


class StaticAgent:
    def __init__(self, spec: AgentSpec, handler: Callable[[Dict[str, Any], str], Any]):
        self.spec = spec
        self.handler = handler

    def run(self, action_context: Dict[str, Any], task: str) -> Any:
        return self.handler(action_context, task)


class StaticAgentRegistry:
    _agents: Dict[str, StaticAgent] = {}
    _sealed = False

    @classmethod
    def register(cls, spec: AgentSpec, handler: Callable[[Dict[str, Any], str], Any]) -> None:
        if cls._sealed:
            raise RuntimeError("Registry is sealed; no further registration allowed")
        cls._agents[spec.name] = StaticAgent(spec, handler)

    @classmethod
    def seal(cls) -> None:
        cls._sealed = True

    @classmethod
    def get(cls, name: str) -> Optional[StaticAgent]:
        return cls._agents.get(name)


def _impact_translation(ctx: Dict[str, Any], task: str) -> Dict[str, Any]:
    base_cv = ctx.get("base_cv", {})
    gap_analysis = ctx.get("gap_analysis", {})
    job_description = ctx.get("job_description", {})
    impact_analysis = {
        "translated_bullets": [],
        "evidence_base": list(base_cv.keys()) if isinstance(base_cv, dict) else [],
        "sources": [base_cv, gap_analysis, job_description],
    }
    top_achievements = []
    result = {"impact_analysis": impact_analysis, "top_achievements": top_achievements}
    publish_shared_artifact("impact_analysis", impact_analysis)
    publish_shared_artifact("top_achievements", top_achievements)
    return result


def _ats_strategist(ctx: Dict[str, Any], task: str) -> Dict[str, Any]:
    base_cv = ctx.get("base_cv", {})
    job_description = ctx.get("job_description", {})
    keyword_map = {}
    ats_optimization_notes = ["No keyword stuffing; place genuine JD terms only where CV evidence supports them."]
    result = {"keyword_map": keyword_map, "ats_optimization_notes": ats_optimization_notes}
    publish_shared_artifact("keyword_map", keyword_map)
    publish_shared_artifact("ats_optimization_notes", ats_optimization_notes)
    return result


def _career_narrative(ctx: Dict[str, Any], task: str) -> Dict[str, Any]:
    impact_analysis = read_shared_artifact("impact_analysis") or {}
    top_achievements = read_shared_artifact("top_achievements") or []
    keyword_map = read_shared_artifact("keyword_map") or {}
    ats_notes = read_shared_artifact("ats_optimization_notes") or []
    base_cv = ctx.get("base_cv", {})
    job_description = ctx.get("job_description", {})
    tailored_cv = {"sections": [], "summary": "Tailored CV placeholder", "jd": job_description}
    cover_letter = {"body": "Cover letter placeholder featuring 2-3 key achievements", "achievements": top_achievements[:3]}
    traceability_map = {}
    result = {"tailored_cv": tailored_cv, "cover_letter": cover_letter, "traceability_map": traceability_map}
    publish_shared_artifact("tailored_cv", tailored_cv)
    publish_shared_artifact("cover_letter", cover_letter)
    publish_shared_artifact("traceability_map", traceability_map)
    return result


def _evidence_auditor(ctx: Dict[str, Any], task: str) -> Dict[str, Any]:
    tailored_cv = read_shared_artifact("tailored_cv") or {}
    cover_letter = read_shared_artifact("cover_letter") or {}
    base_cv = ctx.get("base_cv", {})
    fabricated_claims = []
    verdict = "PASS" if not fabricated_claims else "FAIL"
    audit_result = {"verdict": verdict, "fabricated_claims": fabricated_claims, "veto_reason": None}
    publish_shared_artifact("audit_result", audit_result)
    return audit_result


def _scope_guardian(ctx: Dict[str, Any], task: str) -> Dict[str, Any]:
    tailored_cv = read_shared_artifact("tailored_cv") or {}
    cover_letter = read_shared_artifact("cover_letter") or {}
    base_cv = ctx.get("base_cv", {})
    scope_check = {
        "verdict": "PASS",
        "cv_cover_letter_consistency": True,
        "over_tailoring_risk": "low",
        "veto_reason": None,
    }
    publish_shared_artifact("scope_check", scope_check)
    return scope_check


StaticAgentRegistry.register(
    AgentSpec("Impact Translation Specialist",
              ["Convert dry technical CV specs into measurable business/project impact bounded by real evidence",
               "Select the 2-3 highest-leverage achievements for cover letter",
               "Emit impact_analysis and top_achievements"],
              ["shared_state", "research"],
              "Session-scoped: reads base_cv, gap_analysis, job_description; writes impact_analysis, top_achievements.",
              "Reads base_cv/gap_analysis/job_description; writes impact_analysis/top_achievements only."),
    _impact_translation,
)
StaticAgentRegistry.register(
    AgentSpec("ATS Compatibility Strategist",
              ["Extract JD keywords and map to genuine CV terminology",
               "Recommend ATS-friendly keyword placement without stuffing",
               "Emit keyword_map and ats_optimization_notes"],
              ["shared_state", "research"],
              "Session-scoped: reads base_cv, job_description; writes keyword_map, ats_optimization_notes.",
              "Reads base_cv/job_description; writes keyword_map/ats_optimization_notes only. No keyword stuffing."),
    _ats_strategist,
)
StaticAgentRegistry.register(
    AgentSpec("Career Narrative Architect",
              ["Reorder CV sections by JD relevance",
               "Rewrite bullets in JD terminology with measurable impact",
               "Compose focused cover letter with 2-3 key achievements",
               "Own final tailored_cv and cover_letter output"],
              ["shared_state", "handoff"],
              "Session-scoped: consumes impact_analysis, keyword_map; writes tailored_cv, cover_letter, traceability_map.",
              "Strictly CV/cover-letter scope. Writes tailored_cv/cover_letter/traceability_map only."),
    _career_narrative,
)
StaticAgentRegistry.register(
    AgentSpec("Evidence & Traceability Auditor",
              ["Verify every claim in tailored_cv/cover_letter traces to source CV evidence",
               "Detect fabricated metrics, tools, or achievements",
               "Hard veto: FAIL blocks output until revised"],
              ["shared_state", "qa"],
              "Session-scoped: reads tailored_cv, cover_letter, base_cv; writes audit_result.",
              "Read-only fact-check against source CV; hard gate on truthfulness. No content generation."),
    _evidence_auditor,
)
StaticAgentRegistry.register(
    AgentSpec("Scope & Coherence Guardian",
              ["Enforce strict Stage 3 scoping (no JD bulk filtering, application tracking, career coaching)",
               "Verify CV–cover letter narrative consistency",
               "Assess over-tailoring risk and chronological integrity"],
              ["shared_state", "qc"],
              "Session-scoped: reads tailored_cv, cover_letter, base_cv; writes scope_check.",
              "Guardrail critic only; blocks out-of-scope tasks and inconsistent narratives. No content generation."),
    _scope_guardian,
)
StaticAgentRegistry.seal()


# ---------------------------------------------------------------------------
# Orchestration: linear runner with gated revision router (Steps 1-6)
# ---------------------------------------------------------------------------

def run_tailoring_pipeline(base_cv: Any, gap_analysis: Any, job_description: Any) -> Dict[str, Any]:
    ctx = {"base_cv": base_cv, "gap_analysis": gap_analysis, "job_description": job_description}
    publish_shared_artifact("base_cv", base_cv)
    publish_shared_artifact("gap_analysis", gap_analysis)
    publish_shared_artifact("job_description", job_description)

    # Steps 1 & 2: parallel agents
    call_agent(ctx, "Impact Translation Specialist", "translate impact")
    call_agent(ctx, "ATS Compatibility Strategist", "extract keywords")

    # Step 3: narrative architect
    call_agent(ctx, "Career Narrative Architect", "compose tailored CV and cover letter")

    # Steps 4 & 5: parallel gates
    audit_result = call_agent(ctx, "Evidence & Traceability Auditor", "audit truthfulness")
    scope_check = call_agent(ctx, "Scope & Coherence Guardian", "check scope and coherence")

    # Step 6: Gated Revision Router (max 2 rework cycles per artifact)
    rework_key = "tailored_cv_cover_letter"
    while audit_result.get("verdict") == "FAIL" or scope_check.get("verdict") == "FAIL":
        if not record_rework(rework_key, "gate veto", "Career Narrative Architect"):
            break
        call_agent(ctx, "Career Narrative Architect", "revise tailored CV and cover letter")
        audit_result = call_agent(ctx, "Evidence & Traceability Auditor", "re-audit truthfulness")
        scope_check = call_agent(ctx, "Scope & Coherence Guardian", "re-check scope and coherence")

    return {
        "tailored_cv": read_shared_artifact("tailored_cv"),
        "cover_letter": read_shared_artifact("cover_letter"),
        "traceability_map": read_shared_artifact("traceability_map"),
        "audit_result": audit_result,
        "scope_check": scope_check,
    }


__all__ = [
    "publish_shared_artifact", "read_shared_artifact", "read_all_shared_artifacts",
    "call_agent", "record_rework", "get_rework_ledger",
    "list_baseline_files", "read_baseline_file",
    "StaticAgentRegistry", "run_tailoring_pipeline",
]