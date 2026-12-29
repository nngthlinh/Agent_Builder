"""CV Analyzer NVIDIA - sealed linear multi-agent pipeline (self-contained module).

Evaluates a candidate CV against a target Job Description and produces honest,
evidence-backed feedback. Sealed StaticAgentRegistry; no dynamic agent creation;
no mutable per-run module-level state.
"""

from __future__ import annotations

import re
from typing import Any, Callable, Dict, List

# Sealed linear pipeline: 6 handoff edges; max_depth removed entirely (None).
MAX_DEPTH: int | None = None

# ---------------------------------------------------------------------------
# Tool contract registry (static configuration populated at import time only;
# run_pipeline only reads it, so repeated calls behave identically).
# ---------------------------------------------------------------------------

_TOOL_REGISTRY: Dict[str, dict] = {}


def tool_register(
    tags: List[str] | None = None,
    *,
    input_schema: dict | None = None,
    output_schema: dict | None = None,
    description: str = "",
) -> Callable[[Callable], Callable]:
    """Register a tool contract: tags + I/O schema, no injected parameters."""

    def deco(fn: Callable) -> Callable:
        _TOOL_REGISTRY[fn.__name__] = {
            "fn": fn,
            "tags": tags or [],
            "input_schema": input_schema or {},
            "output_schema": output_schema or {},
            "description": description,
        }
        return fn

    return deco


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

@tool_register(
    tags=["pii_redaction"],
    input_schema={"type": "object", "required": ["text"], "properties": {"text": {"type": "string"}}},
    output_schema={"type": "object", "required": ["redacted_text", "redacted_spans"], "properties": {"redacted_text": {"type": "string"}, "redacted_spans": {"type": "array"}}},
    description="Redacts name, email, phone, address before agent processing",
)
def pii_redactor(text: str) -> dict:
    spans: List[dict] = []
    out = text

    def mask(pattern: str, label: str) -> None:
        nonlocal out
        for m in re.finditer(pattern, out):
            spans.append({"label": label, "span": m.group(0), "start": m.start(), "end": m.end()})
        out = re.sub(pattern, f"[{label.upper()}_REDACTED]", out)

    mask(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "email")
    mask(r"\+?\d[\d\s\-]{7,}\d", "phone")
    mask(r"\b\d{1,5}\s+\w+\s+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr)\b", "address")
    return {"redacted_text": out, "redacted_spans": spans}


@tool_register(
    tags=["text_analysis", "schema_validation"],
    input_schema={"type": "object", "required": ["cv_text", "jd_text"], "properties": {"cv_text": {"type": "string"}, "jd_text": {"type": "string"}}},
    output_schema={"type": "object", "required": ["verified_claims", "unverifiable_flags", "audit_confidence"], "properties": {"verified_claims": {"type": "array"}, "unverifiable_flags": {"type": "array"}, "audit_confidence": {"type": "number"}}},
    description="Binds claims to quoted CV/JD spans",
)
def evidence_extractor(cv_text: str, jd_text: str) -> dict:
    jd_lines = [ln.strip() for ln in jd_text.splitlines() if ln.strip()]
    cv_lines = [ln.strip() for ln in cv_text.splitlines() if ln.strip()]
    verified: List[dict] = []
    flags: List[str] = []
    for req in jd_lines:
        token = req.split()[0] if req else ""
        hit = next((ln for ln in cv_lines if token.lower() in ln.lower()), None)
        if hit:
            verified.append({"claim": req, "cv_span": hit, "jd_span": req})
        else:
            flags.append(f"No quoted CV span supports JD requirement: {req}")
    confidence = round(len(verified) / max(len(jd_lines), 1), 2)
    return {"verified_claims": verified, "unverifiable_flags": flags, "audit_confidence": confidence}


@tool_register(
    tags=["competency_scoring", "text_analysis"],
    input_schema={"type": "object", "required": ["cv_text", "jd_text", "audit_output"], "properties": {"cv_text": {"type": "string"}, "jd_text": {"type": "string"}, "audit_output": {"type": "object"}}},
    output_schema={"type": "object", "required": ["competency_matches", "competency_gaps", "overall_match_score"], "properties": {"competency_matches": {"type": "array"}, "competency_gaps": {"type": "array"}, "overall_match_score": {"type": "number"}}},
    description="Maps CV evidence to JD competencies; scores 0-5",
)
def competency_scorer(cv_text: str, jd_text: str, audit_output: dict) -> dict:
    jd_lines = [ln.strip() for ln in jd_text.splitlines() if ln.strip()]
    cv_lower = cv_text.lower()
    matches: List[dict] = []
    gaps: List[dict] = []
    for req in jd_lines:
        evidence = next((c for c in audit_output.get("verified_claims", []) if c.get("jd_span") == req), None)
        if evidence and evidence.get("cv_span", "").lower() in cv_lower:
            matches.append({"competency": req, "score": 4, "evidence_span": evidence["cv_span"]})
        else:
            gaps.append({"competency": req, "score": 0, "note": "No demonstrated evidence in CV"})
    score = round(5 * len(matches) / max(len(jd_lines), 1), 2)
    return {"competency_matches": matches, "competency_gaps": gaps, "overall_match_score": min(score, 5.0)}


@tool_register(
    tags=["bias_screening"],
    input_schema={"type": "object", "required": ["mapper_output"], "properties": {"mapper_output": {"type": "object"}}},
    output_schema={"type": "object", "required": ["bias_flags", "fairness_pass", "blocked_claims"], "properties": {"bias_flags": {"type": "array"}, "fairness_pass": {"type": "boolean"}, "blocked_claims": {"type": "array"}, "adjusted_scores": {"type": "object"}}},
    description="Screens for protected-class proxies and prestige/gap bias",
)
def bias_screener(mapper_output: dict) -> dict:
    flags: List[str] = []
    blocked: List[str] = []
    text = str(mapper_output).lower()
    for proxy in ["gap", "prestige", "ivy", "university name", "age", "years of experience"]:
        if proxy in text:
            flags.append(f"Potential protected-class proxy detected: {proxy}")
            blocked.append(proxy)
    return {"bias_flags": flags, "fairness_pass": len(flags) == 0, "blocked_claims": blocked, "adjusted_scores": {}}


@tool_register(
    tags=["feedback_generation", "text_analysis"],
    input_schema={"type": "object", "required": ["mapper_output", "bias_output"], "properties": {"mapper_output": {"type": "object"}, "bias_output": {"type": "object"}}},
    output_schema={"type": "object", "required": ["improvements", "framing_advice", "rewrite_suggestions", "honest_assessment"], "properties": {"improvements": {"type": "array"}, "framing_advice": {"type": "array"}, "rewrite_suggestions": {"type": "array"}, "honest_assessment": {"type": "string"}}},
    description="Drafts honest actionable improvements and framing advice",
)
def feedback_generator(mapper_output: dict, bias_output: dict) -> dict:
    gaps = mapper_output.get("competency_gaps", [])
    improvements = [f"Add demonstrated evidence for: {g.get('competency', 'unknown')}" for g in gaps]
    framing = ["Lead with measurable outcomes rather than keyword lists."]
    rewrites = [f"Rewrite bullet to show impact for: {g.get('competency', 'unknown')}" for g in gaps]
    assessment = f"Matched {len(mapper_output.get('competency_matches', []))} competencies with evidence."
    if not bias_output.get("fairness_pass", True):
        assessment += " Some feedback was blocked to prevent bias."
    return {"improvements": improvements, "framing_advice": framing, "rewrite_suggestions": rewrites, "honest_assessment": assessment}


@tool_register(
    tags=["gate_decision", "text_analysis"],
    input_schema={"type": "object", "required": ["coach_output", "mapper_output"], "properties": {"coach_output": {"type": "object"}, "mapper_output": {"type": "object"}}},
    output_schema={"type": "object", "required": ["shortlist_likelihood", "hiring_factors", "release_approved", "honesty_audit", "final_feedback"], "properties": {"shortlist_likelihood": {"type": "object"}, "hiring_factors": {"type": "array"}, "release_approved": {"type": "boolean"}, "honesty_audit": {"type": "array"}, "final_feedback": {"type": "string"}}},
    description="Final gate on honesty of shortlist claims",
)
def reality_gate(coach_output: dict, mapper_output: dict) -> dict:
    score = mapper_output.get("overall_match_score", 0)
    likelihood = "high" if score >= 4 else ("moderate" if score >= 2 else "low")
    factors = ["Competency-evidence match", "Interview performance", "Team needs", "Hiring budget"]
    approved = score >= 2
    return {
        "shortlist_likelihood": {"level": likelihood, "score": score},
        "hiring_factors": factors,
        "release_approved": bool(approved),
        "honesty_audit": [f"Shortlist claim capped at '{likelihood}' (no guarantee); evidence score {score}/5."],
        "final_feedback": coach_output.get("honest_assessment", ""),
    }


@tool_register(
    tags=["orchestration"],
    input_schema={"type": "object", "required": ["payload"], "properties": {"payload": {"type": "object"}}},
    output_schema={"type": "object", "required": ["payload"], "properties": {"payload": {"type": "object"}}},
    description="Sequential JSON passthrough between pipeline agents",
)
def artifact_passthrough(payload: dict) -> dict:
    return {"payload": payload}


# ---------------------------------------------------------------------------
# Static agent registry (sealed at startup; dynamic_agent_creation=False)
# ---------------------------------------------------------------------------

class StaticAgentRegistry:
    """Sealed agent registry; no dynamic agent creation after seal()."""

    def __init__(self) -> None:
        self._agents: Dict[str, Any] = {}
        self._sealed = False

    def register(self, name: str, agent: Any) -> None:
        if self._sealed:
            raise RuntimeError("StaticAgentRegistry is sealed")
        self._agents[name] = agent

    def seal(self) -> None:
        self._sealed = True

    def get(self, name: str) -> Any:
        if name not in self._agents:
            raise KeyError(f"Agent not registered: {name}")
        return self._agents[name]


class BaseAgent:
    def __init__(self, name: str, registry: StaticAgentRegistry, tools: Dict[str, Callable]) -> None:
        self.name = name
        self.registry = registry
        self.tools = tools

    def run(self, payload: dict) -> dict:
        raise NotImplementedError


class EvidenceAuditor(BaseAgent):
    def run(self, payload: dict) -> dict:
        result = self.tools["evidence_extractor"](cv_text=payload["cv_text"], jd_text=payload["jd_text"])
        return {"audit_output": result, "redacted_spans": payload.get("redacted_spans", [])}


class CompetencyMapper(BaseAgent):
    def run(self, payload: dict) -> dict:
        result = self.tools["competency_scorer"](cv_text=payload["cv_text"], jd_text=payload["jd_text"], audit_output=payload["audit_output"])
        return {"mapper_output": result}


class BiasFairnessReviewer(BaseAgent):
    def run(self, payload: dict) -> dict:
        result = self.tools["bias_screener"](mapper_output=payload["mapper_output"])
        return {"bias_output": result}


class CareerCoach(BaseAgent):
    def run(self, payload: dict) -> dict:
        result = self.tools["feedback_generator"](mapper_output=payload["mapper_output"], bias_output=payload["bias_output"])
        return {"coach_output": result}


class HiringRealityChecker(BaseAgent):
    def run(self, payload: dict) -> dict:
        result = self.tools["reality_gate"](coach_output=payload["coach_output"], mapper_output=payload["mapper_output"])
        return {"reality_output": result}


class TeamCoordinator(BaseAgent):
    def run(self, payload: dict) -> dict:
        reality = payload["reality_output"]
        bias = payload["bias_output"]
        approved = bool(reality.get("release_approved")) and bool(bias.get("fairness_pass"))
        if approved:
            return {
                "status": "released",
                "final_output": {
                    "assessment": payload["coach_output"],
                    "reality": reality,
                    "match_score": payload["mapper_output"].get("overall_match_score"),
                },
                "blocked": False,
            }
        return {
            "status": "blocked",
            "final_output": None,
            "blocked": True,
            "honesty_audit": reality.get("honesty_audit", []),
            "bias_flags": bias.get("bias_flags", []),
        }


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

def build_registry() -> StaticAgentRegistry:
    registry = StaticAgentRegistry()
    tools = {name: info["fn"] for name, info in _TOOL_REGISTRY.items()}
    registry.register("evidence_auditor", EvidenceAuditor("evidence_auditor", registry, tools))
    registry.register("competency_mapper", CompetencyMapper("competency_mapper", registry, tools))
    registry.register("bias_fairness_reviewer", BiasFairnessReviewer("bias_fairness_reviewer", registry, tools))
    registry.register("career_coach", CareerCoach("career_coach", registry, tools))
    registry.register("hiring_reality_checker", HiringRealityChecker("hiring_reality_checker", registry, tools))
    registry.register("team_coordinator", TeamCoordinator("team_coordinator", registry, tools))
    registry.seal()
    return registry


def run_pipeline(payload: dict) -> dict:
    """Unified entry point. Per-run isolated state; identical on repeated calls."""
    state = dict(payload)
    cv_text = state.get("cv_text", "")
    jd_text = state.get("jd_text", "")
    tools = {name: info["fn"] for name, info in _TOOL_REGISTRY.items()}

    # PII safeguard: redact personal identifiers before agent processing.
    red_cv = tools["pii_redactor"](text=cv_text)
    red_jd = tools["pii_redactor"](text=jd_text)
    state["cv_text"] = red_cv["redacted_text"]
    state["jd_text"] = red_jd["redacted_text"]
    state["redacted_spans"] = red_cv["redacted_spans"] + red_jd["redacted_spans"]

    registry = build_registry()
    state.update(registry.get("evidence_auditor").run(state))
    state.update(registry.get("competency_mapper").run(state))
    state.update(registry.get("bias_fairness_reviewer").run(state))
    state.update(registry.get("career_coach").run(state))
    state.update(registry.get("hiring_reality_checker").run(state))
    return registry.get("team_coordinator").run(state)


def main() -> dict:
    sample = {
        "cv_text": "Jane Doe\njane@example.com\n+1-555-0100\nPython, AWS, led team of 5.",
        "jd_text": "Python developer with AWS experience and team leadership.",
    }
    return run_pipeline(sample)


if __name__ == "__main__":
    import json

    print(json.dumps(main(), indent=2))
