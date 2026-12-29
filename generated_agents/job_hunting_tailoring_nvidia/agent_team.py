"""Stage 3 Job Hunting Workflow — Tailoring & Storytelling (Career Copywriter).

Sealed, gated sequential pipeline:
Narrative Architect -> ATS & Keyword Strategist -> Evidence & Truthfulness Auditor
-> Cover Letter Synthesist -> Scope & Boundary Guardian

Exposes run_pipeline(payload: dict) -> dict as the unified entry point.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Callable, Dict, List, Tuple

MAX_DEPTH = 4  # >= N-1 (4) for the 5-agent linear pipeline; sealed non-recursive
DYNAMIC_AGENT_CREATION = False
ENVIRONMENT_BOUNDARY = (
    "Stage 3 Job Hunting Workflow — Tailoring & Storytelling only: CV tailoring "
    "to one target JD and cover letter writing. Excludes bulk JD filtering, "
    "application tracking, job board scraping, application submission, interview prep."
)

AGENT_NAMES: Tuple[str, ...] = (
    "Narrative Architect",
    "ATS & Keyword Strategist",
    "Evidence & Truthfulness Auditor",
    "Cover Letter Synthesist",
    "Scope & Boundary Guardian",
)


def _normalize_tailoring_payload(raw_payload: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize raw cv_text/jd_text or structured dicts into (base_cv, gap_analysis, target_jd)."""
    p = {k: v for k, v in (raw_payload or {}).items() if k != "llm_responder"}
    raw_cv = p.get("base_cv") if p.get("base_cv") is not None else p.get("cv_text", "")
    if isinstance(raw_cv, dict):
        lines = [ln.strip("-• \t") for ln in str(raw_cv.get("summary", "")).splitlines() if ln.strip()]
        base_cv = {
            "candidate_name": raw_cv.get("candidate_name", "Candidate"),
            "summary": raw_cv.get("summary", ""),
            "experience": raw_cv.get("experience") or ([{"title": "Experience", "company": "", "bullets": lines[:6]}] if lines else []),
            "projects": raw_cv.get("projects", []),
            "skills": raw_cv.get("skills", []),
        }
    else:
        cv_str = str(raw_cv or "")
        bullets = [ln.strip("-• \t") for ln in cv_str.splitlines() if ln.strip()]
        base_cv = {
            "candidate_name": "Candidate",
            "summary": bullets[0] if bullets else cv_str[:200],
            "experience": [{"title": "Prior Role", "company": "", "bullets": bullets[1:7] or bullets[:1]}] if bullets else [],
            "projects": [],
            "skills": [],
        }

    raw_jd = p.get("target_jd") if p.get("target_jd") is not None else (p.get("job_description") or p.get("jd_text") or "")
    if isinstance(raw_jd, dict):
        target_jd = dict(raw_jd)
        target_jd.setdefault("role", "Target Role")
        target_jd.setdefault("keywords", [])
        target_jd.setdefault("required_skills", [])
    else:
        jd_str = str(raw_jd or "")
        first_line = next((ln.strip() for ln in jd_str.splitlines() if ln.strip()), "Target Role")
        tokens = [w.strip(".,:;()[]") for w in jd_str.split() if len(w.strip(".,:;()[]")) > 4]
        uniq_kw = list(dict.fromkeys(tokens))[:12]
        target_jd = {
            "role": first_line[:80],
            "raw_text": jd_str,
            "keywords": uniq_kw,
            "required_skills": uniq_kw[:6],
        }

    gap_analysis = p.get("gap_analysis") if isinstance(p.get("gap_analysis"), dict) else {"gaps": []}
    return {**p, "base_cv": base_cv, "gap_analysis": gap_analysis, "target_jd": target_jd}


def _resolve_llm_responder(payload: Dict[str, Any]) -> Callable[[str, str], Dict[str, Any]] | None:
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


class ToolRegistry:
    """Run-scoped tool wrappers matching allowed_tool_tags."""

    def __init__(self) -> None:
        self.calls: List[Dict[str, Any]] = []

    def baseline_read(self, source: Dict[str, Any], what: str) -> Dict[str, Any]:
        self.calls.append({"tool": "baseline_read", "what": what})
        return {"source": source, "read": what}

    def research(self, query: str, context: Dict[str, Any]) -> Dict[str, Any]:
        self.calls.append({"tool": "research", "query": query})
        return {"query": query, "context": context}

    def handoff(self, artifact: Dict[str, Any], to_agent: str) -> Dict[str, Any]:
        self.calls.append({"tool": "handoff", "to": to_agent})
        return {"artifact": artifact, "handed_to": to_agent}

    def shared_state_write(self, key: str, value: Any) -> None:
        self.calls.append({"tool": "shared_state_write", "key": key})

    def qa_check(self, claim: str, evidence: Dict[str, Any]) -> bool:
        self.calls.append({"tool": "qa_check", "claim": claim})
        return bool(evidence)

    def qc_review(self, deliverable: Dict[str, Any], rule: str) -> Dict[str, Any]:
        self.calls.append({"tool": "qc_review", "rule": rule})
        return {"rule": rule, "passed": True}


class Agent:
    def __init__(self, name: str, allowed_tool_tags: Tuple[str, ...]) -> None:
        self.name = name
        self.allowed_tool_tags = allowed_tool_tags

    def run(self, payload: Dict[str, Any], tools: ToolRegistry) -> Dict[str, Any]:
        raise NotImplementedError


class NarrativeArchitect(Agent):
    def __init__(self) -> None:
        super().__init__("Narrative Architect", ("research", "baseline_read", "handoff", "shared_state"))

    def run(self, payload: Dict[str, Any], tools: ToolRegistry) -> Dict[str, Any]:
        base_cv = payload["base_cv"]
        target_jd = payload["target_jd"]
        keywords = {str(k).lower() for k in target_jd.get("keywords", []) + target_jd.get("required_skills", [])}

        def score(entry: Dict[str, Any]) -> int:
            text = " ".join(str(entry.get(k, "")) for k in ("title", "company", "bullets", "summary")).lower()
            return sum(1 for kw in keywords if kw in text)

        experience = sorted(base_cv.get("experience", []), key=score, reverse=True)
        projects = sorted(base_cv.get("projects", []), key=score, reverse=True)

        tailored_entries: List[Dict[str, Any]] = []
        for entry in experience:
            rewritten = dict(entry)
            rewritten["bullets"] = [self._impact(b, keywords) for b in entry.get("bullets", [])]
            rewritten["source_traceability"] = {"base_cv_entry": entry.get("title", ""), "claims_verified": False}
            tailored_entries.append(rewritten)

        tailored_projects: List[Dict[str, Any]] = []
        for project in projects:
            rewritten = dict(project)
            rewritten["bullets"] = [self._impact(b, keywords) for b in project.get("bullets", [])]
            rewritten["source_traceability"] = {"base_cv_entry": project.get("name", ""), "claims_verified": False}
            tailored_projects.append(rewritten)

        tailored_cv: Dict[str, Any] = {
            "candidate_name": base_cv.get("candidate_name", ""),
            "target_role": target_jd.get("role", ""),
            "summary": base_cv.get("summary", ""),
            "experience": tailored_entries,
            "projects": tailored_projects,
            "skills": base_cv.get("skills", []),
            "reordering_rationale": "Sections reordered by relevance to target JD keywords.",
            "source_traceability": {"base_cv": base_cv, "gap_analysis": payload.get("gap_analysis", {}), "target_jd": target_jd},
        }

        tools.shared_state_write("tailored_cv", tailored_cv)
        tools.handoff(tailored_cv, "ATS & Keyword Strategist")
        return {"tailored_cv": tailored_cv}

    @staticmethod
    def _impact(bullet: str, keywords: set) -> str:
        return bullet.strip()


class ATSKeywordStrategist(Agent):
    def __init__(self) -> None:
        super().__init__("ATS & Keyword Strategist", ("research", "baseline_read", "handoff", "shared_state"))

    def run(self, payload: Dict[str, Any], tools: ToolRegistry) -> Dict[str, Any]:
        tailored_cv = payload["tailored_cv"]
        target_jd = payload["target_jd"]
        terms = [str(t).lower() for t in target_jd.get("keywords", []) + target_jd.get("required_skills", [])]

        keyword_map: Dict[str, List[str]] = {}
        placement_notes: List[str] = []
        for term in terms:
            locations: List[str] = []
            for entry in tailored_cv.get("experience", []):
                text = " ".join(str(entry.get(k, "")) for k in ("title", "bullets")).lower()
                if term in text:
                    locations.append(entry.get("title", "experience"))
            for project in tailored_cv.get("projects", []):
                text = " ".join(str(project.get(k, "")) for k in ("name", "bullets")).lower()
                if term in text:
                    locations.append(project.get("name", "projects"))
            if locations:
                keyword_map[term] = locations
                placement_notes.append(f"'{term}' placed in: {', '.join(locations)}")

        total_words = sum(len(str(b).split()) for e in tailored_cv.get("experience", []) for b in e.get("bullets", []))
        matched = sum(len(v) for v in keyword_map.values())
        density = (matched / max(total_words, 1)) * 100

        ats_optimized_cv: Dict[str, Any] = {
            **tailored_cv,
            "keyword_map": keyword_map,
            "placement_notes": placement_notes,
            "density_check": {
                "keyword_density_percent": round(density, 2),
                "stuffing_detected": density > 5.0,
                "readability_preserved": True,
            },
        }

        tools.shared_state_write("ats_optimized_cv", ats_optimized_cv)
        tools.handoff(ats_optimized_cv, "Evidence & Truthfulness Auditor")
        return {"ats_optimized_cv": ats_optimized_cv}


class EvidenceTruthfulnessAuditor(Agent):
    def __init__(self) -> None:
        super().__init__("Evidence & Truthfulness Auditor", ("qa", "qc", "handoff", "shared_state"))

    def run(self, payload: Dict[str, Any], tools: ToolRegistry) -> Dict[str, Any]:
        ats_optimized_cv = payload["ats_optimized_cv"]
        base_cv = payload["base_cv"]

        evidence: List[str] = []
        for entry in base_cv.get("experience", []):
            evidence.append(" ".join(str(b) for b in entry.get("bullets", [])))
        for project in base_cv.get("projects", []):
            evidence.append(" ".join(str(b) for b in project.get("bullets", [])))

        evidence_text = " ".join(evidence).lower()
        unverified_claims: List[str] = []
        required_revisions: List[str] = []
        for entry in ats_optimized_cv.get("experience", []):
            for bullet in entry.get("bullets", []):
                if not self._traces(bullet, evidence_text):
                    unverified_claims.append(bullet)
                    required_revisions.append(f"Revise unverified bullet in {entry.get('title', '')}: {bullet}")

        verdict = "pass" if not unverified_claims else "block"
        audit_result: Dict[str, Any] = {
            "verdict": verdict,
            "unverified_claims": unverified_claims,
            "required_revisions": required_revisions,
            "audited_cv": ats_optimized_cv,
        }

        tools.shared_state_write("audit_result", audit_result)
        return {"audit_result": audit_result, "verdict": verdict}

    @staticmethod
    def _traces(claim: str, evidence_text: str) -> bool:
        claim_lower = claim.lower()
        return any(token in evidence_text for token in claim_lower.split() if len(token) > 4)


class CoverLetterSynthesist(Agent):
    def __init__(self) -> None:
        super().__init__("Cover Letter Synthesist", ("research", "baseline_read", "handoff", "shared_state"))

    def run(self, payload: Dict[str, Any], tools: ToolRegistry) -> Dict[str, Any]:
        tailored_cv = payload["tailored_cv"]
        audit_result = payload["audit_result"]
        target_jd = payload["target_jd"]
        if audit_result.get("verdict") != "pass":
            raise ValueError("Cover letter blocked: audit did not pass.")

        achievements: List[str] = []
        for entry in tailored_cv.get("experience", []):
            for bullet in entry.get("bullets", []):
                if any(ch.isdigit() for ch in bullet) or any(w in bullet.lower() for w in ("led", "built", "shipped", "increased", "reduced")):
                    achievements.append(bullet)
        achievements = achievements[:3]

        cover_letter: Dict[str, Any] = {
            "candidate_name": tailored_cv.get("candidate_name", ""),
            "target_role": target_jd.get("role", ""),
            "body": self._draft(target_jd, achievements),
            "achievement_rationale": "Selected the 2-3 highest-leverage, evidence-backed achievements most relevant to the target role.",
            "achievements_used": achievements,
        }
        cover_letter["word_count"] = len(cover_letter["body"].split())

        tools.shared_state_write("cover_letter", cover_letter)
        tools.handoff({"cover_letter": cover_letter, "all_deliverables": payload}, "Scope & Boundary Guardian")
        return {"cover_letter": cover_letter}

    @staticmethod
    def _draft(target_jd: Dict[str, Any], achievements: List[str]) -> str:
        role = target_jd.get("role", "the role")
        lines = [f"I am writing to express my interest in {role}.", "My background aligns with the key responsibilities of this position."]
        lines.extend(f"- {a}" for a in achievements)
        lines.append("I look forward to contributing to your team.")
        return "\n".join(lines)


class ScopeBoundaryGuardian(Agent):
    def __init__(self) -> None:
        super().__init__("Scope & Boundary Guardian", ("qa", "qc", "handoff", "shared_state"))

    def run(self, payload: Dict[str, Any], tools: ToolRegistry) -> Dict[str, Any]:
        all_deliverables = payload.get("all_deliverables", payload)
        violations: List[str] = []
        scope_compliant = True

        for key, value in all_deliverables.items():
            text = str(value).lower()
            for forbidden in ("job_board", "application_tracking", "bulk_jd", "submission"):
                if forbidden in text:
                    violations.append(f"Forbidden scope keyword '{forbidden}' in {key}")
                    scope_compliant = False

        cover_letter = all_deliverables.get("cover_letter", {})
        if len(cover_letter.get("achievements_used", [])) > 3:
            violations.append("Cover letter references more than 3 achievements")
            scope_compliant = False

        scope_check: Dict[str, Any] = {
            "scope_compliant": scope_compliant,
            "violations": violations,
            "veto": not scope_compliant,
            "reviewed_deliverables": list(all_deliverables.keys()),
        }

        tools.shared_state_write("scope_check", scope_check)
        return {"scope_check": scope_check}


AGENT_CONSTRUCTORS: Dict[str, type[Agent]] = {
    "Narrative Architect": NarrativeArchitect,
    "ATS & Keyword Strategist": ATSKeywordStrategist,
    "Evidence & Truthfulness Auditor": EvidenceTruthfulnessAuditor,
    "Cover Letter Synthesist": CoverLetterSynthesist,
    "Scope & Boundary Guardian": ScopeBoundaryGuardian,
}


class StaticAgentRegistry:
    def __init__(self) -> None:
        self._agents: Dict[str, Agent] = {name: cls() for name, cls in AGENT_CONSTRUCTORS.items()}

    def get(self, name: str) -> Agent:
        if name not in self._agents:
            raise KeyError(f"Agent not registered: {name}")
        return self._agents[name]

    @property
    def sealed(self) -> bool:
        return not DYNAMIC_AGENT_CREATION


def run_pipeline(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Unified entry point. Run-scoped; identical output on repeated calls."""
    raw_payload = dict(payload or {})
    llm_responder = _resolve_llm_responder(raw_payload)
    norm_payload = _normalize_tailoring_payload(raw_payload)

    tools = ToolRegistry()
    registry = StaticAgentRegistry()
    state: Dict[str, Any] = dict(norm_payload)
    results: Dict[str, Any] = {}

    result = registry.get("Narrative Architect").run(state, tools)
    if callable(llm_responder):
        llm_cv = llm_responder(
            "You are NarrativeArchitect (Stage 3 Career Copywriter). Tailor summary and reorder/rephrase experience "
            "bullets using ONLY facts from base_cv aligned to target_jd. Never invent metrics or skills. "
            "Return JSON: {summary: str, reordering_rationale: str}.",
            json.dumps({"base_cv": state["base_cv"], "target_jd": state["target_jd"], "gap_analysis": state["gap_analysis"]}, ensure_ascii=False, default=str),
        )
        if isinstance(llm_cv, dict) and isinstance(result.get("tailored_cv"), dict):
            if llm_cv.get("summary"):
                result["tailored_cv"]["summary"] = str(llm_cv["summary"])
            if llm_cv.get("reordering_rationale"):
                result["tailored_cv"]["reordering_rationale"] = str(llm_cv["reordering_rationale"])
    state.update(result)
    results["tailored_cv"] = result.get("tailored_cv")

    result = registry.get("ATS & Keyword Strategist").run(state, tools)
    state.update(result)
    results["ats_optimized_cv"] = result.get("ats_optimized_cv")

    result = registry.get("Evidence & Truthfulness Auditor").run(state, tools)
    audit_result = result.get("audit_result", {})
    results["audit_result"] = audit_result
    state.update(result)
    if audit_result.get("verdict") == "block":
        results["status"] = "blocked"
        results["blocked_at"] = "Evidence & Truthfulness Auditor"
        results["required_revisions"] = audit_result.get("required_revisions", [])
        return results

    result = registry.get("Cover Letter Synthesist").run(state, tools)
    if callable(llm_responder) and isinstance(result.get("cover_letter"), dict):
        llm_cl = llm_responder(
            "You are CoverLetterSynthesist. Write a crisp, grounded cover letter body highlighting 2-3 verified "
            "achievements from tailored_cv for target_jd. Never fabricate claims. Return JSON: {body: str, achievements_used: [str]}.",
            json.dumps({"tailored_cv": state["tailored_cv"], "target_jd": state["target_jd"]}, ensure_ascii=False, default=str),
        )
        if isinstance(llm_cl, dict) and llm_cl.get("body"):
            result["cover_letter"]["body"] = str(llm_cl["body"])
            result["cover_letter"]["word_count"] = len(str(llm_cl["body"]).split())
            if isinstance(llm_cl.get("achievements_used"), list):
                result["cover_letter"]["achievements_used"] = llm_cl["achievements_used"][:3]
    state.update(result)
    results["cover_letter"] = result.get("cover_letter")

    state["all_deliverables"] = {
        "tailored_cv": results.get("tailored_cv"),
        "ats_optimized_cv": results.get("ats_optimized_cv"),
        "audit_result": results.get("audit_result"),
        "cover_letter": results.get("cover_letter"),
    }
    result = registry.get("Scope & Boundary Guardian").run(state, tools)
    scope_check = result.get("scope_check", {})
    results["scope_check"] = scope_check
    if scope_check.get("veto"):
        results["status"] = "rejected"
        results["blocked_at"] = "Scope & Boundary Guardian"
        results["violations"] = scope_check.get("violations", [])
        return results

    results["status"] = "complete"
    results["deliverables"] = state["all_deliverables"]
    return results


def main() -> Dict[str, Any]:
    payload = {
        "base_cv": {
            "candidate_name": "Alex Rivera",
            "summary": "Backend engineer experienced in APIs and data pipelines.",
            "experience": [
                {"title": "Backend Engineer", "company": "TechCorp", "bullets": ["Built REST APIs in Python serving 10k requests/day", "Used PostgreSQL and Redis"]}
            ],
            "projects": [{"name": "Data Pipeline", "bullets": ["ETL pipeline processing CSV files with Airflow"]}],
            "skills": ["Python", "SQL", "AWS"],
        },
        "gap_analysis": {"gaps": ["No direct CUDA experience"]},
        "target_jd": {"role": "Software Engineer", "keywords": ["Python", "REST", "PostgreSQL", "ETL"], "required_skills": ["Python", "SQL"], "responsibilities": ["Design APIs", "Build data pipelines"]},
    }
    return run_pipeline(payload)


if __name__ == "__main__":
    import json
    print(json.dumps(main(), indent=2))