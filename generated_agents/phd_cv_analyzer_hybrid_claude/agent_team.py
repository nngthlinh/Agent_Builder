"""GAME scaffold: phd_cv_analyzer_hybrid_claude — sealed StaticAgentRegistry pipeline per
game_architecture_spec: admissions evaluator (1-level manager) -> methodology + integrity auditors
-> one gated rework pass -> improvement strategist -> post_research_agents HITL gate -> report.
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

MODEL = "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b"
INTEGRITY_THRESHOLD = 0.7
MAX_HANDOFF_DEPTH = 3
MAX_CALLS_PER_AGENT = 5
OUTPUT_KEYS = {"phd_admissions_evaluator": "admissions_assessment", "methodology_fit_auditor": "methodology_fit",
               "evidence_integrity_auditor": "integrity_report", "improvement_strategist": "final_report"}

_TOOLS: Dict[str, Dict[str, Any]] = {}
SHARED_STATE: Dict[str, str] = {}
BASELINE_FILES: Dict[str, str] = {}

def tool_register(name: str, tags: Tuple[str, ...]) -> Callable:
    def deco(fn: Callable) -> Callable:
        _TOOLS[name] = {"tags": tags, "fn": fn}
        return fn
    return deco

@tool_register("list_baseline_files", ("baseline_read",))
def list_baseline_files() -> str:
    return json.dumps(sorted(BASELINE_FILES))

@tool_register("read_baseline_file", ("baseline_read",))
def read_baseline_file(path: str) -> str:
    return BASELINE_FILES.get(path, "")

@tool_register("read_shared_artifact", ("shared_state_read",))
def read_shared_artifact(key: str) -> str:
    return SHARED_STATE.get(key, "")

@tool_register("read_all_shared_artifacts", ("shared_state_read",))
def read_all_shared_artifacts() -> str:
    return json.dumps(SHARED_STATE)

@tool_register("publish_shared_artifact", ("shared_state_write",))
def publish_shared_artifact(key: str, payload: str) -> str:
    SHARED_STATE[key] = payload
    return json.dumps({"published": key, "bytes": len(payload)})

@tool_register("request_hitl_confirmation", ("hitl", "safety"))
def request_hitl_confirmation(gate: str, context: str) -> str:
    if os.environ.get("GAME_HITL_AUTO_APPROVE") == "1":
        return "approved"
    try:
        return "approved" if input(f"[HITL:{gate}] {context}\napprove? [y/N]: ").strip().lower() in {"y", "yes"} else "rejected"
    except EOFError:
        return "rejected"

@dataclass(frozen=True)
class Persona:
    name: str
    goals: Tuple[str, ...]
    allowed_tool_tags: Tuple[str, ...]
    system_prompt: str

SAFETY = ("Never fabricate publications, skills, or contributions; every finding must quote the "
          "source CV or lab call verbatim; state calibrated confidence; never overpromise outcomes.")

PERSONA_SPECS = (
    ("phd_admissions_evaluator",
     ("Assess CV vs target lab call with real admissions criteria; emit calibrated shortlist verdict with evidence quotes",
      "Surface implicit lab criteria: supervisor fit, lab culture, unwritten expectations; act as 1-level manager routing auditors with one rework pass on integrity failure"),
     ("baseline_read", "shared_state_read", "shared_state_write", "handoff", "coordination", "hitl")),
    ("methodology_fit_auditor",
     ("Extract methodological toolkit and research paradigm from the CV",
      "Compare toolkit against the lab call's stated and implied requirements; rate methodology fit 0-1 with evidence-based findings and explicit toolkit gaps"),
     ("baseline_read", "shared_state_read", "shared_state_write")),
    ("evidence_integrity_auditor",
     ("Cross-reference every claim against source CV/lab-call text",
      "Flag hallucinations, fabrications, exaggerations; emit integrity_score 0-1 and fabrication_alerts, blocking synthesis when alerts are non-empty"),
     ("baseline_read", "shared_state_read", "shared_state_write")),
    ("improvement_strategist",
     ("Synthesize verified findings into prioritized improvements",
      "Draft concrete, time-bound action items targeting specific lab gaps; state realistic shortlist outlook without overpromising outcomes"),
     ("shared_state_read", "shared_state_write", "hitl")),
)

class StaticAgentRegistry:
    def __init__(self) -> None:
        self._agents: Dict[str, Persona] = {}
        self._sealed = False

    def register(self, persona: Persona) -> None:
        if self._sealed:
            raise RuntimeError("registry is sealed (dynamic_agent_creation=False)")
        self._agents[persona.name] = persona

    def seal(self) -> None:
        self._sealed = True

    def get(self, name: str) -> Persona:
        return self._agents[name]

def make_litellm_responder(model: str = MODEL) -> Callable[[str, str], str]:
    def responder(system: str, user: str) -> str:
        try:
            import litellm
        except ImportError:
            return json.dumps({"status": "llm_unavailable", "note": "install litellm; no analysis fabricated"})
        resp = litellm.completion(model=model, temperature=0.2, messages=[
            {"role": "system", "content": system}, {"role": "user", "content": user}])
        return resp.choices[0].message.content or ""
    return responder

RUNNER: Any = None

@tool_register("call_agent", ("handoff", "coordination"))
def call_agent(agent_name: str, message: str) -> str:
    return RUNNER.dispatch(agent_name, message, depth=1)

class LinearRunner:
    def __init__(self, registry: StaticAgentRegistry, responder: Callable[[str, str], str]) -> None:
        self.registry = registry
        self.responder = responder
        self.calls: Dict[str, int] = {}

    def dispatch(self, agent_name: str, message: str, depth: int = 0) -> str:
        if depth > MAX_HANDOFF_DEPTH or self.calls.get(agent_name, 0) >= MAX_CALLS_PER_AGENT:
            return json.dumps({"error": "limit exceeded", "agent": agent_name})
        self.calls[agent_name] = self.calls.get(agent_name, 0) + 1
        persona = self.registry.get(agent_name)
        payload = self._as_json(self.responder(persona.system_prompt, message))
        publish_shared_artifact(OUTPUT_KEYS[agent_name], json.dumps(payload))
        return json.dumps(payload)

    @staticmethod
    def _as_json(raw: str) -> Dict[str, Any]:
        start, end = raw.find("{"), raw.rfind("}")
        try:
            return json.loads(raw[start:end + 1]) if start >= 0 and end > start else {"raw": raw}
        except ValueError:
            return {"raw": raw}

    def run(self, applicant_cv: str, target_lab_call: str) -> Dict[str, Any]:
        if not applicant_cv.strip() or not target_lab_call.strip():
            raise ValueError("applicant_cv and target_lab_call are required")
        SHARED_STATE.update(applicant_cv=applicant_cv, target_lab_call=target_lab_call)
        self.dispatch("phd_admissions_evaluator", f"Assess this CV against the lab call.\nCV:\n{applicant_cv}\nLAB CALL:\n{target_lab_call}")
        self.dispatch("methodology_fit_auditor", "Audit methodology fit from admissions_assessment plus raw sources.")
        report = json.loads(self.dispatch("evidence_integrity_auditor", "Verify all claims against sources; emit integrity_report."))
        if float(report.get("integrity_score", 0.0)) < INTEGRITY_THRESHOLD or report.get("fabrication_alerts"):
            self.dispatch("phd_admissions_evaluator", f"REWORK: flagged_claims={report.get('fabrication_alerts')}; revise with evidence quotes only.")
            self.dispatch("methodology_fit_auditor", "REWORK: re-audit against the revised assessment.")
            report = json.loads(self.dispatch("evidence_integrity_auditor", "REWORK: re-verify; emit integrity_report."))
            if float(report.get("integrity_score", 0.0)) < INTEGRITY_THRESHOLD or report.get("fabrication_alerts"):
                return {"status": "blocked", "reason": "fabrication alerts persist after rework", "integrity_report": report}
        self.dispatch("improvement_strategist", "Synthesize verified artifacts into final_report: prioritized improvements, action items, realistic outlook.")
        if request_hitl_confirmation("post_research_agents", "Final report ready for delivery.") != "approved":
            return {"status": "blocked_by_hitl"}
        return json.loads(SHARED_STATE["final_report"])

def build() -> LinearRunner:
    global RUNNER
    registry = StaticAgentRegistry()
    for name, goals, tags in PERSONA_SPECS:
        registry.register(Persona(name, goals, tags, f"You are the {name.replace('_', ' ')}. " + " ".join(goals) + ". " + SAFETY))
    registry.seal()
    RUNNER = LinearRunner(registry, make_litellm_responder())
    return RUNNER

def main(argv: List[str]) -> None:
    if len(argv) != 3:
        raise SystemExit("usage: python agent_team.py <cv.txt> <lab_call.txt>")
    print(json.dumps(build().run(Path(argv[1]).read_text(encoding="utf-8"), Path(argv[2]).read_text(encoding="utf-8")), indent=2))

if __name__ == "__main__":
    main(sys.argv)
