"""Stage 2 Job Hunting: JD Decoding & Gap Analysis agent team.

Strictly scoped to JD forensic diagnosis and CV-vs-JD gap evaluation.
No CV/cover-letter rewriting, no application tracking.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from typing import Callable, Dict, List


# ---------------------------------------------------------------------------
# Tool registry
# ---------------------------------------------------------------------------

_TOOL_REGISTRY: Dict[str, Callable] = {}


def tool_register(func: Callable) -> Callable:
    """Decorator registering a callable as an agent tool."""
    _TOOL_REGISTRY[func.__name__] = func
    return func


def get_tool(name: str) -> Callable:
    if name not in _TOOL_REGISTRY:
        raise KeyError(f"Tool '{name}' is not registered.")
    return _TOOL_REGISTRY[name]


# ---------------------------------------------------------------------------
# Tools (verifiable evidence only)
# ---------------------------------------------------------------------------

@tool_register
def extract_jd_requirements(jd_text: str) -> List[dict]:
    """Decode a JD into explicit/implicit requirements with hiring-manager intent."""
    requirements = []
    for line in jd_text.splitlines():
        line = line.strip()
        if not line:
            continue
        if re.search(r"(must|required|should|responsib|experience|skill|proficient|familiar|deliver|own)", line, re.I):
            requirements.append({
                "requirement": line,
                "type": "explicit" if re.search(r"(must|required)", line, re.I) else "implicit",
                "evidence_in_jd": line,
            })
    return requirements


@tool_register
def extract_cv_evidence(cv_text: str) -> List[dict]:
    """Extract verifiable evidence chunks from a CV."""
    evidence = []
    for section in re.split(r"\n\s*\n", cv_text):
        section = section.strip()
        if section:
            evidence.append({"chunk": section[:400], "source": "cv"})
    return evidence


@tool_register
def match_requirement_to_evidence(requirement: str, evidence_chunks: List[dict]) -> dict:
    """Classify a single requirement against CV evidence into 3 buckets."""
    req_words = [w for w in requirement.lower().split() if len(w) > 3]
    hits = [c for c in evidence_chunks if any(w in c["chunk"].lower() for w in req_words)]
    if not hits:
        bucket = "missing"
    elif len(hits) == 1 and len(hits[0]["chunk"]) < 100:
        bucket = "unclear"
    else:
        bucket = "strong"
    return {"requirement": requirement, "bucket": bucket, "evidence": hits[:2]}


@tool_register
def compute_fit_score(matches: List[dict]) -> float:
    """Evidence-backed fit score 0-100."""
    if not matches:
        return 0.0
    weights = {"strong": 1.0, "unclear": 0.4, "missing": 0.0}
    total = sum(weights.get(m["bucket"], 0) for m in matches)
    return round(total / len(matches) * 100, 1)


# ---------------------------------------------------------------------------
# Agent & sealed registry
# ---------------------------------------------------------------------------

@dataclass
class Agent:
    name: str
    persona: str
    goals: List[str]
    tools: List[str] = field(default_factory=list)


class StaticAgentRegistry:
    """Sealed registry: agents fixed at import time; dynamic_agent_creation=False."""

    def __init__(self, agents: List[Agent]):
        self._agents: Dict[str, Agent] = {a.name: a for a in agents}
        self._sealed = True

    def get(self, name: str) -> Agent:
        if name not in self._agents:
            raise KeyError(f"Agent '{name}' not in sealed registry.")
        return self._agents[name]

    def names(self) -> List[str]:
        return list(self._agents.keys())

    def add(self, agent: Agent) -> None:
        if getattr(self, "_sealed", False):
            raise RuntimeError("Registry is sealed; dynamic agent creation is disabled.")
        self._agents[agent.name] = agent


# ---------------------------------------------------------------------------
# Agent team definition (sealed)
# ---------------------------------------------------------------------------

JD_DIAGNOSTICIAN = Agent(
    name="JD Forensic Diagnostician",
    persona=(
        "Technical Recruiter / Hiring Manager. Performs deep, objective, critical "
        "analysis of a shortlisted JD paired with a candidate CV. Reads between the "
        "lines to diagnose company pain points, real priorities, and implicit "
        "expectations. Never makes unsubstantiated claims."
    ),
    goals=[
        "Decode the JD into explicit and implicit requirements, pain points, and hiring-manager intent.",
        "Cross-examine the CV against the decoded JD using verifiable evidence only.",
        "Classify every requirement into: strong/evidenced, present-but-unclear, or completely missing.",
        "Assess whether missing skills can be compensated by transferable/equivalent skills.",
        "Produce an evidence-backed Fit Score and structured Gap Report.",
    ],
    tools=["extract_jd_requirements", "extract_cv_evidence", "match_requirement_to_evidence", "compute_fit_score"],
)

GAP_COMPILER = Agent(
    name="Gap Report Compiler",
    persona=(
        "Structured reporting specialist. Consolidates diagnostic findings into a "
        "machine-readable Gap Report and Fit Score without rewriting the CV or cover letter."
    ),
    goals=[
        "Compile bucketed requirement matches into a structured Gap Report.",
        "Attach transferable-skill compensation analysis for missing requirements.",
        "Emit final Fit Score and recommendation (interview / upskill / reject).",
    ],
    tools=["compute_fit_score"],
)

REGISTRY = StaticAgentRegistry([JD_DIAGNOSTICIAN, GAP_COMPILER])


# ---------------------------------------------------------------------------
# Linear runner
# ---------------------------------------------------------------------------

def run_linear(jd_text: str, cv_text: str) -> dict:
    """Execute the sealed agent team linearly: diagnose then compile."""
    diag = REGISTRY.get("JD Forensic Diagnostician")
    compiler = REGISTRY.get("Gap Report Compiler")

    extract_jd = get_tool("extract_jd_requirements")
    extract_cv = get_tool("extract_cv_evidence")
    match_tool = get_tool("match_requirement_to_evidence")
    score_tool = get_tool("compute_fit_score")

    # Stage 1: JD forensic diagnosis
    requirements = extract_jd(jd_text)
    evidence = extract_cv(cv_text)
    matches = [match_tool(r["requirement"], evidence) for r in requirements]

    # Stage 2: Gap report compilation
    fit_score = score_tool(matches)

    strong = [m for m in matches if m["bucket"] == "strong"]
    unclear = [m for m in matches if m["bucket"] == "unclear"]
    missing = [m for m in matches if m["bucket"] == "missing"]

    compensation = [
        {
            "missing": m["requirement"],
            "transferable_suggestion": "Check CV for adjacent/equivalent experience; no direct evidence found.",
            "compensatable": bool(unclear),
        }
        for m in missing
    ]

    report = {
        "fit_score": fit_score,
        "buckets": {"strong": len(strong), "unclear": len(unclear), "missing": len(missing)},
        "requirements": requirements,
        "matches": matches,
        "missing_compensation": compensation,
        "recommendation": (
            "interview" if fit_score >= 75 else "upskill" if fit_score >= 50 else "reject"
        ),
        "agents_involved": [diag.name, compiler.name],
    }
    return report


if __name__ == "__main__":
    jd = sys.argv[1] if len(sys.argv) > 1 else ""
    cv = sys.argv[2] if len(sys.argv) > 2 else ""
    print(json.dumps(run_linear(jd, cv), indent=2))
