"""Job Hunting Workflow Stage 1 - Sourcing & Filtering (Gatekeeper).

Self-contained, runnable module implementing the approved architecture spec.
Five sealed agents run a fixed linear pipeline; no dynamic agent creation.
Strictly scoped to rapid JD triage (~15-30s/JD), hard-constraint filtering,
evidence-cited rejection reasons, and shortlist generation (~80% elimination).
Out of scope: CV-JD gap scoring, CV rewriting, application tracking.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
import re
from typing import Any, Callable, Dict, List, Optional

# ---------------------------------------------------------------------------
# Shared-state tool contracts (in-memory backing; enforced by
# Agent_Builder/tools.py in the host environment)
# ---------------------------------------------------------------------------

_SHARED_STATE: Dict[str, Any] = {}


def read_shared_artifact(artifact_key: str) -> Any:
    if artifact_key not in _SHARED_STATE:
        raise KeyError(f"Artifact '{artifact_key}' not found in shared state.")
    return _SHARED_STATE[artifact_key]


def publish_shared_artifact(artifact_key: str, payload: Any) -> str:
    _SHARED_STATE[artifact_key] = payload
    return f"published:{artifact_key}"


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

@dataclass
class CandidateNonNegotiables:
    location_remote: List[str] = field(default_factory=list)
    compensation_floor: Optional[int] = None
    required_languages: List[str] = field(default_factory=list)
    min_years_experience: int = 0
    visa_work_auth: List[str] = field(default_factory=list)
    mandatory_certs_degrees: List[str] = field(default_factory=list)


@dataclass
class ConstraintPolicy:
    hard_constraints: Dict[str, Any] = field(default_factory=dict)
    elimination_target: float = 0.80
    conflict_resolution: str = "strict"


@dataclass
class JDText:
    jd_id: str
    title: str
    company: str
    text: str


@dataclass
class EvidenceCitedDecision:
    jd_id: str
    decision: str  # "qualify" | "reject" | "flag_for_review"
    rejection_reason: Optional[str] = None
    reason_type: Optional[str] = None  # "hard_deal_breaker" | "missing_ambiguous"
    evidence_quotes: List[str] = field(default_factory=list)
    auditor_sign_off: bool = False


@dataclass
class CritiqueAndReviewFlags:
    jd_id: str
    original_decision: str
    overridden: bool = False
    critique: str = ""
    flag_for_review: bool = False


@dataclass
class StructuredShortlist:
    qualifying: List[Dict[str, Any]] = field(default_factory=list)
    rejected: List[Dict[str, Any]] = field(default_factory=list)
    total_processed: int = 0
    elimination_rate: float = 0.0


@dataclass
class ScopeComplianceVerdict:
    compliant: bool = True
    violations: List[str] = field(default_factory=list)
    verdict: str = "PASS"


# ---------------------------------------------------------------------------
# Tool register + sealed static registry
# ---------------------------------------------------------------------------

def tool_register(tags: List[str]):
    def deco(fn: Callable) -> Callable:
        fn._tool_tags = tags  # type: ignore[attr-defined]
        return fn
    return deco


class StaticAgentRegistry:
    """Sealed registry; dynamic_agent_creation is fixed False."""

    def __init__(self) -> None:
        self._agents: Dict[str, Callable] = {}
        self.dynamic_agent_creation = False
        self._sealed = False

    def register(self, name: str, fn: Callable) -> None:
        if self._sealed:
            raise RuntimeError("Registry sealed; no further registration allowed.")
        self._agents[name] = fn

    def seal(self) -> None:
        self._sealed = True

    def get(self, name: str) -> Callable:
        if name not in self._agents:
            raise KeyError(f"Agent '{name}' not registered.")
        return self._agents[name]


REGISTRY = StaticAgentRegistry()


# ---------------------------------------------------------------------------
# Agents
# ---------------------------------------------------------------------------

@tool_register(["read_shared_artifact", "publish_shared_artifact"])
def constraint_triage_strategist(payload: Dict[str, Any]) -> Dict[str, Any]:
    nn: CandidateNonNegotiables = read_shared_artifact("candidate_non_negotiables")
    policy = ConstraintPolicy(
        hard_constraints={
            "location_remote": nn.location_remote,
            "compensation_floor": nn.compensation_floor,
            "required_languages": nn.required_languages,
            "min_years_experience": nn.min_years_experience,
            "visa_work_auth": nn.visa_work_auth,
            "mandatory_certs_degrees": nn.mandatory_certs_degrees,
        },
    )
    publish_shared_artifact("constraint_policy", policy)
    return {"artifact": "constraint_policy", "payload": policy}


@tool_register(["read_shared_artifact", "publish_shared_artifact"])
def jd_evidence_auditor(payload: Dict[str, Any]) -> Dict[str, Any]:
    policy: ConstraintPolicy = read_shared_artifact("constraint_policy")
    jds: List[JDText] = read_shared_artifact("jd_text")
    decisions: List[EvidenceCitedDecision] = []
    for jd in jds:
        tl = jd.text.lower()
        decision, reason, rtype, quotes = "qualify", None, None, []
        locs = policy.hard_constraints.get("location_remote") or []
        if locs and not any(l.lower() in tl for l in locs):
            decision, reason, rtype = "reject", "Location/remote not eligible.", "hard_deal_breaker"
            quotes = [jd.text[:100]]
        if decision == "qualify":
            langs = policy.hard_constraints.get("required_languages") or []
            if langs and not any(g.lower() in tl for g in langs):
                decision, reason, rtype = "reject", "Required language not stated.", "missing_ambiguous"
                quotes = [jd.text[:100]]
        decisions.append(EvidenceCitedDecision(jd.jd_id, decision, reason, rtype, quotes, auditor_sign_off=True))
    publish_shared_artifact("evidence_cited_decision", decisions)
    return {"artifact": "evidence_cited_decision", "payload": decisions}


@tool_register(["read_shared_artifact", "publish_shared_artifact"])
def bias_and_false_negative_critic(payload: Dict[str, Any]) -> Dict[str, Any]:
    decisions: List[EvidenceCitedDecision] = read_shared_artifact("evidence_cited_decision")
    flags: List[CritiqueAndReviewFlags] = []
    for d in decisions:
        original = d.decision
        overridden = False
        critique = ""
        if d.decision == "reject" and d.reason_type == "missing_ambiguous":
            overridden = True
            critique = "Possible false negative from ambiguity; flag for human review."
            d.decision = "flag_for_review"
        flags.append(CritiqueAndReviewFlags(d.jd_id, original, overridden, critique, d.decision == "flag_for_review"))
    publish_shared_artifact("critique_and_review_flags", flags)
    return {"artifact": "critique_and_review_flags", "payload": flags}


@tool_register(["read_shared_artifact", "publish_shared_artifact"])
def synthesis_and_shortlist_formatter(payload: Dict[str, Any]) -> Dict[str, Any]:
    decisions: List[EvidenceCitedDecision] = read_shared_artifact("evidence_cited_decision")
    qualifying, rejected = [], []
    for d in decisions:
        entry = {
            "jd_id": d.jd_id,
            "decision": d.decision,
            "rejection_reason": d.rejection_reason,
            "reason_type": d.reason_type,
            "evidence_quotes": d.evidence_quotes,
        }
        (qualifying if d.decision == "qualify" else rejected).append(entry)
    shortlist = StructuredShortlist(
        qualifying=qualifying,
        rejected=rejected,
        total_processed=len(decisions),
        elimination_rate=len(rejected) / max(len(decisions), 1),
    )
    publish_shared_artifact("structured_shortlist", shortlist)
    return {"artifact": "structured_shortlist", "payload": shortlist}


@tool_register(["read_shared_artifact", "publish_shared_artifact"])
def scope_guardian(payload: Dict[str, Any]) -> Dict[str, Any]:
    shortlist: StructuredShortlist = read_shared_artifact("structured_shortlist")
    all_outputs: Dict[str, Any] = read_shared_artifact("all_agent_outputs")
    violations: List[str] = []
    for key, value in all_outputs.items():
        text = str(value).lower()
        if any(t in text for t in ("cv_score", "rewrite", "application_tracking")):
            violations.append(f"Stage-1 drift in {key}")
    verdict = ScopeComplianceVerdict(
        compliant=len(violations) == 0,
        violations=violations,
        verdict="PASS" if not violations else "FAIL",
    )
    publish_shared_artifact("scope_compliance_verdict", verdict)
    return {"artifact": "scope_compliance_verdict", "payload": verdict}


# ---------------------------------------------------------------------------
# Register agents (sealed) and linear runner
# ---------------------------------------------------------------------------

for _name, _fn in [
    ("constraint_triage_strategist", constraint_triage_strategist),
    ("jd_evidence_auditor", jd_evidence_auditor),
    ("bias_and_false_negative_critic", bias_and_false_negative_critic),
    ("synthesis_and_shortlist_formatter", synthesis_and_shortlist_formatter),
    ("scope_guardian", scope_guardian),
]:
    REGISTRY.register(_name, _fn)
REGISTRY.seal()

EDGES = [
    ("constraint_triage_strategist", "jd_evidence_auditor"),
    ("jd_evidence_auditor", "bias_and_false_negative_critic"),
    ("bias_and_false_negative_critic", "synthesis_and_shortlist_formatter"),
    ("synthesis_and_shortlist_formatter", "scope_guardian"),
]


def _resolve_llm_responder(payload: Dict[str, Any]) -> Optional[Callable[[str, str], Dict[str, Any]]]:
    injected = payload.get("llm_responder")
    if callable(injected):
        return injected
    if not (payload.get("use_live_llm") or os.environ.get("AGENT_TEAM_LIVE_LLM") == "1"):
        return None
    model = str(payload.get("model") or os.environ.get("AGENT_TEAM_MODEL") or "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b")

    def _litellm_json(system_prompt: str, user_prompt: str) -> Dict[str, Any]:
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


def run_pipeline(initial_payload: Dict[str, Any]) -> Dict[str, Any]:
    """Run the sealed linear Stage 1 pipeline through the static registry."""
    _SHARED_STATE.clear()
    raw = dict(initial_payload or {})
    llm_responder = _resolve_llm_responder(raw)
    clean = {k: v for k, v in raw.items() if k != "llm_responder"}

    if "candidate_non_negotiables" not in clean:
        clean["candidate_non_negotiables"] = CandidateNonNegotiables(
            location_remote=list(clean.get("location_remote", [])),
            compensation_floor=clean.get("compensation_floor"),
            required_languages=list(clean.get("required_languages", [])),
            min_years_experience=int(clean.get("min_years_experience", 0)),
        )
    if "jd_text" not in clean or isinstance(clean["jd_text"], str):
        jd_str = str(clean.get("jd_text") or "")
        clean["jd_text"] = [
            JDText(
                jd_id=str(clean.get("jd_id", "jd-001")),
                title=str(clean.get("title", "Target Position")),
                company=str(clean.get("company", "Employer")),
                text=jd_str,
            )
        ]

    for key, value in clean.items():
        publish_shared_artifact(key, value)
    state = dict(clean)
    all_outputs: Dict[str, Any] = {}
    current = "constraint_triage_strategist"
    while current != "terminal":
        result = REGISTRY.get(current)(state)
        if current == "jd_evidence_auditor" and callable(llm_responder):
            policy = read_shared_artifact("constraint_policy")
            jds = read_shared_artifact("jd_text")
            llm_out = llm_responder(
                "You are Stage-1 JD Gatekeeper & False-Negative Critic. Triage JDs against hard constraints ONLY. "
                "Cite verbatim JD quotes for any reject; mark missing/ambiguous constraints as 'flag_for_review'. "
                "Return JSON: {decisions: [{jd_id, decision: 'qualify'|'reject'|'flag_for_review', rejection_reason, reason_type, evidence_quotes: [str]}]}.",
                json.dumps(
                    {
                        "hard_constraints": policy.hard_constraints,
                        "jds": [{"jd_id": j.jd_id, "title": j.title, "company": j.company, "text": j.text[:3000]} for j in jds],
                    },
                    ensure_ascii=False,
                ),
            )
            if isinstance(llm_out, dict) and isinstance(llm_out.get("decisions"), list) and llm_out["decisions"]:
                decisions = [
                    EvidenceCitedDecision(
                        jd_id=str(d.get("jd_id", "jd-001")),
                        decision=str(d.get("decision", "qualify")),
                        rejection_reason=d.get("rejection_reason"),
                        reason_type=d.get("reason_type"),
                        evidence_quotes=list(d.get("evidence_quotes") or []),
                        auditor_sign_off=True,
                    )
                    for d in llm_out["decisions"]
                    if isinstance(d, dict)
                ]
                if decisions:
                    publish_shared_artifact("evidence_cited_decision", decisions)
                    result = {"artifact": "evidence_cited_decision", "payload": decisions}
        all_outputs[current] = result
        publish_shared_artifact("all_agent_outputs", all_outputs)
        nxt = [t for s, t in EDGES if s == current]
        if not nxt:
            break
        current = nxt[0]
    return {
        "all_agent_outputs": all_outputs,
        "shortlist": read_shared_artifact("structured_shortlist"),
        "final": all_outputs.get("scope_guardian"),
    }
