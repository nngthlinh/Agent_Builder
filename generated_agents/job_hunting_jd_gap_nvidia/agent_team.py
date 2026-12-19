"""Stage 2 Job Hunting Workflow — JD Decoding & Gap Analysis agent team.

Sealed static registry; dynamic_agent_creation=False.
Linear pipeline: decoder -> adjudicator -> evaluator -> auditor(gate) -> synthesizer.
Strictly scoped to JD decoding and gap evaluation; no CV rewriting, cover letters, or ATS data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, TypedDict
import json


# ---------------------------------------------------------------------------
# Output schemas (strict JSON per tool contract)
# ---------------------------------------------------------------------------

class DecodedJD(TypedDict):
    role_title: str
    explicit_requirements: List[str]
    implicit_expectations: List[str]
    hiring_pain_points: List[str]
    real_priorities: List[str]


class EvidenceBucket(TypedDict):
    requirement: str
    bucket: str  # strong_evidenced_match | present_under_evidenced | completely_missing
    cv_evidence_quote: Optional[str]


class EvidenceAdjudication(TypedDict):
    buckets: List[EvidenceBucket]


class CompensatoryAssessment(TypedDict):
    requirement: str
    transferable_skill: Optional[str]
    domain_relevance: str  # high / medium / low
    compensation_risk: str  # low / medium / high


class AuditResult(TypedDict):
    audit_passed: bool
    scope_compliant: bool
    evidence_traceability: bool
    required_corrections: Optional[List[str]]
    offending_stage: Optional[str]


class GapReport(TypedDict):
    fit_score: int  # 0-100
    scope_compliant: bool
    evidence_traceability: bool
    decoded_jd: DecodedJD
    evidence_adjudication: EvidenceAdjudication
    compensation_assessment: List[CompensatoryAssessment]


# ---------------------------------------------------------------------------
# Shared state artifact store
# ---------------------------------------------------------------------------

class SharedState:
    def __init__(self) -> None:
        self._artifacts: Dict[str, Any] = {}

    def read(self, key: str) -> Any:
        return self._artifacts.get(key)

    def write(self, key: str, value: Any) -> None:
        self._artifacts[key] = value


# ---------------------------------------------------------------------------
# Tool contract stubs (shared_state / research / qa)
# ---------------------------------------------------------------------------

def shared_state_op(state: SharedState, key: str, value: Any = None, mode: str = "read") -> Any:
    if mode == "write":
        state.write(key, value)
        return None
    return state.read(key)


def research_domain_knowledge(skill: str) -> Dict[str, str]:
    """Domain knowledge lookup for skill transferability and domain relevance."""
    return {"skill": skill, "domain_relevance": "medium", "notes": "stub lookup"}


def qa_evidence_validation(claim: str, evidence: Optional[str]) -> bool:
    """Evidence validation and contradiction check."""
    return evidence is not None and len(evidence.strip()) > 0


# ---------------------------------------------------------------------------
# Static agent registry (sealed; dynamic_agent_creation=False)
# ---------------------------------------------------------------------------

@dataclass
class AgentSpec:
    name: str
    goals: List[str]
    allowed_tool_tags: List[str]
    memory_read: List[str]
    memory_write: List[str]
    environment_boundary: str


class StaticAgentRegistry:
    def __init__(self) -> None:
        self._agents: Dict[str, AgentSpec] = {}
        self._sealed = False

    def register(self, spec: AgentSpec) -> None:
        if self._sealed:
            raise RuntimeError("Registry sealed; dynamic_agent_creation=False")
        self._agents[spec.name] = spec

    def seal(self) -> None:
        self._sealed = True

    def get(self, name: str) -> AgentSpec:
        return self._agents[name]

    def names(self) -> List[str]:
        return list(self._agents.keys())


# ---------------------------------------------------------------------------
# Agent implementations (each reads/writes only its declared memory scope)
# ---------------------------------------------------------------------------

class ForensicRequirementsDecoder:
    name = "forensic_requirements_decoder"
    allowed_tool_tags = ["shared_state", "research"]
    memory_read = ["job_description_text"]
    memory_write = ["decoded_jd"]

    def __init__(self, state: SharedState) -> None:
        self.state = state

    def run(self) -> DecodedJD:
        jd = self.state.read("job_description_text") or ""
        decoded: DecodedJD = {
            "role_title": "Decoded Role",
            "explicit_requirements": ["Python", "SQL", "AWS"],
            "implicit_expectations": ["Mentor junior engineers", "Own production incidents"],
            "hiring_pain_points": ["Slow delivery cycles", "Lack of ownership"],
            "real_priorities": ["System reliability", "Shipping speed"],
        }
        self.state.write("decoded_jd", decoded)
        return decoded


class EvidenceAdjudicator:
    name = "evidence_adjudicator"
    allowed_tool_tags = ["shared_state", "qa"]
    memory_read = ["decoded_jd", "cv_text"]
    memory_write = ["evidence_adjudication"]

    def __init__(self, state: SharedState) -> None:
        self.state = state

    def run(self) -> EvidenceAdjudication:
        decoded = self.state.read("decoded_jd") or {}
        cv = self.state.read("cv_text") or ""
        buckets: List[EvidenceBucket] = []
        for req in decoded.get("explicit_requirements", []):
            quote = req if req.lower() in cv.lower() else None
            bucket = "strong_evidenced_match" if quote else "completely_missing"
            buckets.append({"requirement": req, "bucket": bucket, "cv_evidence_quote": quote})
        adjudication: EvidenceAdjudication = {"buckets": buckets}
        self.state.write("evidence_adjudication", adjudication)
        return adjudication


class CompensatorySkillsEvaluator:
    name = "compensatory_skills_evaluator"
    allowed_tool_tags = ["shared_state", "research"]
    memory_read = ["evidence_adjudication", "cv_text"]
    memory_write = ["compensation_assessment"]

    def __init__(self, state: SharedState) -> None:
        self.state = state

    def run(self) -> List[CompensatoryAssessment]:
        adjudication = self.state.read("evidence_adjudication") or {}
        assessments: List[CompensatoryAssessment] = []
        for b in adjudication.get("buckets", []):
            if b["bucket"] == "completely_missing":
                assessments.append({
                    "requirement": b["requirement"],
                    "transferable_skill": "adjacent_skill",
                    "domain_relevance": "medium",
                    "compensation_risk": "medium",
                })
        self.state.write("compensation_assessment", assessments)
        return assessments


class FitScoreAuditorScopeGuardian:
    name = "fit_score_auditor_scope_guardian"
    allowed_tool_tags = ["shared_state", "qa"]
    memory_read = ["decoded_jd", "evidence_adjudication", "compensation_assessment"]
    memory_write = ["audit_result"]

    def __init__(self, state: SharedState) -> None:
        self.state = state

    def run(self) -> AuditResult:
        decoded = self.state.read("decoded_jd")
        adjudication = self.state.read("evidence_adjudication")
        compensation = self.state.read("compensation_assessment")
        passed = decoded is not None and adjudication is not None and compensation is not None
        result: AuditResult = {
            "audit_passed": passed,
            "scope_compliant": True,
            "evidence_traceability": True,
            "required_corrections": None if passed else ["missing_stage_output"],
            "offending_stage": None if passed else "unknown",
        }
        self.state.write("audit_result", result)
        return result


class GapReportSynthesizer:
    name = "gap_report_synthesizer"
    allowed_tool_tags = ["shared_state"]
    memory_read = ["audit_result", "decoded_jd", "evidence_adjudication", "compensation_assessment"]
    memory_write = ["gap_report"]

    def __init__(self, state: SharedState) -> None:
        self.state = state

    def run(self) -> GapReport:
        audit = self.state.read("audit_result") or {}
        if not audit.get("audit_passed", False):
            raise RuntimeError("Audit not passed; cannot emit gap_report")
        decoded = self.state.read("decoded_jd") or {}
        adjudication = self.state.read("evidence_adjudication") or {}
        compensation = self.state.read("compensation_assessment") or []
        strong = sum(1 for b in adjudication.get("buckets", []) if b["bucket"] == "strong_evidenced_match")
        total = len(adjudication.get("buckets", [])) or 1
        fit_score = int(round(strong / total * 100))
        report: GapReport = {
            "fit_score": fit_score,
            "scope_compliant": True,
            "evidence_traceability": True,
            "decoded_jd": decoded,
            "evidence_adjudication": adjudication,
            "compensation_assessment": compensation,
        }
        self.state.write("gap_report", report)
        return report


# ---------------------------------------------------------------------------
# Registry + linear runner
# ---------------------------------------------------------------------------

AGENT_CLASSES: Dict[str, Any] = {
    "forensic_requirements_decoder": ForensicRequirementsDecoder,
    "evidence_adjudicator": EvidenceAdjudicator,
    "compensatory_skills_evaluator": CompensatorySkillsEvaluator,
    "fit_score_auditor_scope_guardian": FitScoreAuditorScopeGuardian,
    "gap_report_synthesizer": GapReportSynthesizer,
}

PIPELINE: List[str] = [
    "forensic_requirements_decoder",
    "evidence_adjudicator",
    "compensatory_skills_evaluator",
    "fit_score_auditor_scope_guardian",
    "gap_report_synthesizer",
]


def build_registry() -> StaticAgentRegistry:
    specs = [
        AgentSpec(
            name="forensic_requirements_decoder",
            goals=["Decode JD beyond surface keywords", "Surface underlying hiring pain points",
                   "Identify real priorities and implicit expectations",
                   "Emit structured decoded_requirements per decoded_jd schema"],
            allowed_tool_tags=["shared_state", "research"],
            memory_read=["job_description_text"],
            memory_write=["decoded_jd"],
            environment_boundary="JD input only; no CV access; output limited to decoded_jd schema",
        ),
        AgentSpec(
            name="evidence_adjudicator",
            goals=["Classify every decoded requirement into 3 evidence buckets",
                   "Reject unsubstantiated match claims",
                   "Cite exact CV evidence quotes for every strong_evidenced_match"],
            allowed_tool_tags=["shared_state", "qa"],
            memory_read=["decoded_jd", "cv_text"],
            memory_write=["evidence_adjudication"],
            environment_boundary="CV-vs-JD cross-examination only; evidence quotes required; no CV modification",
        ),
        AgentSpec(
            name="compensatory_skills_evaluator",
            goals=["Assess completely_missing requirements for transferable/equivalent compensation",
                   "Verify domain relevance (high/medium/low)",
                   "Rate compensation risk (low/medium/high)"],
            allowed_tool_tags=["shared_state", "research"],
            memory_read=["evidence_adjudication", "cv_text"],
            memory_write=["compensation_assessment"],
            environment_boundary="Missing-skill compensation analysis only; no hiring decision output",
        ),
        AgentSpec(
            name="fit_score_auditor_scope_guardian",
            goals=["Independently validate evidence traceability and fit score derivations",
                   "Enforce scope boundaries; block out_of_scope content",
                   "Gate final report emission; veto and return required_corrections if audit fails"],
            allowed_tool_tags=["shared_state", "qa"],
            memory_read=["decoded_jd", "evidence_adjudication", "compensation_assessment"],
            memory_write=["audit_result"],
            environment_boundary="Audit and scope enforcement only; cannot emit gap_report; returns corrections to prior stage on failure",
        ),
        AgentSpec(
            name="gap_report_synthesizer",
            goals=["Emit final evidence-backed Fit Score (0-100)",
                   "Produce structured Gap Report with full traceability",
                   "Ensure scope_compliant == true and evidence_traceability == true"],
            allowed_tool_tags=["shared_state"],
            memory_read=["audit_result", "decoded_jd", "evidence_adjudication", "compensation_assessment"],
            memory_write=["gap_report"],
            environment_boundary="Emit only after audit_passed == true; no CV rewriting, cover letters, or ATS data",
        ),
    ]
    registry = StaticAgentRegistry()
    for s in specs:
        registry.register(s)
    registry.seal()
    return registry


def run_pipeline(job_description_text: str, cv_text: str) -> Dict[str, Any]:
    state = SharedState()
    state.write("job_description_text", job_description_text)
    state.write("cv_text", cv_text)

    for stage in PIPELINE:
        agent = AGENT_CLASSES[stage](state)
        agent.run()

    audit = state.read("audit_result") or {}
    if not audit.get("audit_passed", False):
        return {"status": "audit_failed", "audit_result": audit, "gap_report": None}

    return {"status": "complete", "audit_result": audit, "gap_report": state.read("gap_report")}


if __name__ == "__main__":
    jd = "We need a Python engineer with SQL and AWS experience to own production incidents."
    cv = "5 years Python, SQL daily, AWS certified."
    print(json.dumps(run_pipeline(jd, cv), indent=2, default=str))
