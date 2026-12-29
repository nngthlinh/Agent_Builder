"""Stage-4 Job Hunting Tracking & Follow-up agent team.

Self-contained implementation of the StaticAgentRegistry (sealed,
dynamic_agent_creation=False) and the linear runner from
game_architecture_spec. Strictly scoped to application tracking,
follow-up scheduling, and phone-screen prep.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
import re
from typing import Any, Callable, Dict, List, Optional

FORBIDDEN_OPS = {"JD filtering", "gap scoring", "CV rewriting"}

AGENT_META: Dict[str, dict] = {
    "Team Coordinator": {
        "goals": ["Orchestrate Stage-4 workflow: route pipeline state to auditor, "
                  "dispatch outreach and briefing tasks, sequence compliance review, "
                  "deliver approved output to user"],
        "tags": {"shared_state_read", "shared_state_publish", "call_agent"},
        "scope": {"coordination_directive", "workflow_step", "target_agent", "delivery_log"},
        "boundary": "generated_agents/job_hunting_tracking_nvidia/coordinator.py",
    },
    "Pipeline Integrity Auditor": {
        "goals": ["Own single source of truth for application records; audit "
                  "pipeline_state for staleness, duplicates, version consistency; "
                  "emit clean_state"],
        "tags": {"shared_state_read", "shared_state_publish"},
        "scope": {"pipeline_state", "audit_result", "audit history"},
        "boundary": "generated_agents/job_hunting_tracking_nvidia/auditor.py",
    },
    "Outreach Cadence & Tone Specialist": {
        "goals": ["Schedule follow-ups at appropriate cadence; draft polite, "
                  "context-aware follow-up emails tied to application stage and recruiter"],
        "tags": {"shared_state_read", "shared_state_publish"},
        "scope": {"clean_state", "follow_up_plan", "cadence rules"},
        "boundary": "generated_agents/job_hunting_tracking_nvidia/outreach_specialist.py",
    },
    "Phone-Screen Briefing Analyst": {
        "goals": ["Build concise, role-specific talking points and phone-screen "
                  "cheat sheets from pipeline-recorded context only"],
        "tags": {"shared_state_read", "shared_state_publish"},
        "scope": {"clean_state", "phone_screen_brief", "context isolation rules"},
        "boundary": "generated_agents/job_hunting_tracking_nvidia/briefing_analyst.py",
    },
    "Scope Compliance Officer": {
        "goals": ["Review all agent outputs against strict Stage-4 boundary; veto "
                  "JD filtering, gap scoring, or CV rewriting; emit compliance_review"],
        "tags": {"shared_state_read", "shared_state_publish"},
        "scope": {"compliance_review", "scope boundary rules", "veto log"},
        "boundary": "generated_agents/job_hunting_tracking_nvidia/compliance_officer.py",
    },
}


class SharedState:
    """In-memory stand-in for the cross-environment shared state."""

    def __init__(self) -> None:
        self._store: Dict[str, Any] = {}

    def read(self, key: str) -> Any:
        return self._store.get(key)

    def publish(self, key: str, payload: Any) -> str:
        self._store[key] = payload
        return "published"


class ToolBroker:
    def __init__(self, state: SharedState, registry: "StaticAgentRegistry") -> None:
        self.state = state
        self.registry = registry
        self.calls: List[Dict[str, Any]] = []

    def shared_state_read(self, key: str) -> Any:
        return self.state.read(key)

    def shared_state_publish(self, key: str, payload: Any) -> str:
        return self.state.publish(key, payload)

    def call_agent(self, agent_name: str, task: str, input_reference: str) -> Any:
        if len(self.calls) >= 15:
            raise RuntimeError("call_agent budget exhausted")
        agent = self.registry.get(agent_name)
        if agent is None:
            raise ValueError(f"Unknown agent: {agent_name}")
        self.calls.append({"agent": agent_name, "task": task, "ref": input_reference})
        return agent.run(task, input_reference, self)


@dataclass
class StaticAgent:
    name: str
    goals: List[str]
    allowed_tool_tags: set
    memory_scope: set
    environment_boundary: str
    dynamic_agent_creation: bool = False

    def run(self, task: str, input_reference: str, broker: ToolBroker) -> Any:
        raise NotImplementedError


class Coordinator(StaticAgent):
    def run(self, task: str, input_reference: str, broker: ToolBroker) -> Any:
        broker.shared_state_publish("coordination_directive", {
            "workflow_step": 1,
            "target_agent": "Pipeline Integrity Auditor",
            "directive": "audit pipeline_state and emit clean_state",
        })
        return {"status": "directive_emitted", "target": "Pipeline Integrity Auditor"}


class Auditor(StaticAgent):
    def run(self, task: str, input_reference: str, broker: ToolBroker) -> Any:
        pipeline_state = broker.shared_state_read("pipeline_state") or {}
        apps = pipeline_state.get("applications", [])
        seen, clean = set(), []
        for app in apps:
            key = (app.get("company"), app.get("role"), app.get("cv_version"))
            if key in seen:
                continue
            seen.add(key)
            clean.append(app)
        clean_state = {"applications": clean, "audited_at": "step-2"}
        broker.shared_state_publish("audit_result", {"clean_state": clean_state, "stale_flagged": []})
        broker.shared_state_publish("clean_state", clean_state)
        return clean_state


class OutreachSpecialist(StaticAgent):
    def run(self, task: str, input_reference: str, broker: ToolBroker) -> Any:
        clean_state = broker.shared_state_read("clean_state") or {}
        plan = []
        for app in clean_state.get("applications", []):
            plan.append({
                "company": app.get("company"),
                "role": app.get("role"),
                "follow_up_date": app.get("follow_up_date"),
                "draft": ("Hi {recruiter}, following up on my {role} application "
                          "submitted {date}.").format(
                          recruiter=app.get("recruiter", "Recruiter"),
                          role=app.get("role"),
                          date=app.get("submitted_date")),
            })
        follow_up_plan = {"plan": plan, "cadence_rule": "7-10 days post-submission"}
        broker.shared_state_publish("follow_up_plan", follow_up_plan)
        return follow_up_plan


class BriefingAnalyst(StaticAgent):
    def run(self, task: str, input_reference: str, broker: ToolBroker) -> Any:
        clean_state = broker.shared_state_read("clean_state") or {}
        briefs = []
        for app in clean_state.get("applications", []):
            briefs.append({
                "role": app.get("role"),
                "company": app.get("company"),
                "talking_points": [app.get("cv_version"), app.get("stage"), "availability"],
                "cheat_sheet": ("Phone screen for {role} at {company}: reference "
                                "CV version {cv}.").format(
                                role=app.get("role"),
                                company=app.get("company"),
                                cv=app.get("cv_version")),
            })
        phone_screen_brief = {"briefs": briefs}
        broker.shared_state_publish("phone_screen_brief", phone_screen_brief)
        return phone_screen_brief


class ComplianceOfficer(StaticAgent):
    def run(self, task: str, input_reference: str, broker: ToolBroker) -> Any:
        plan = broker.shared_state_read("follow_up_plan") or {}
        brief = broker.shared_state_read("phone_screen_brief") or {}
        payload = str(plan) + str(brief)
        vetoed = any(op in payload for op in FORBIDDEN_OPS)
        review = {
            "compliant": not vetoed,
            "veto_reason": "Stage-4 boundary violation" if vetoed else None,
            "approved_output": {"follow_up_plan": plan, "phone_screen_brief": brief} if not vetoed else None,
        }
        broker.shared_state_publish("compliance_review", review)
        return review


class StaticAgentRegistry:
    """Sealed registry; dynamic_agent_creation is always False."""

    def __init__(self) -> None:
        self._agents: Dict[str, StaticAgent] = {}
        self._sealed = False
        self.dynamic_agent_creation = False

    def register(self, agent: StaticAgent) -> None:
        if self._sealed:
            raise RuntimeError("Registry is sealed")
        self._agents[agent.name] = agent

    def seal(self) -> None:
        self._sealed = True

    def get(self, name: str) -> Optional[StaticAgent]:
        return self._agents.get(name)

    def names(self) -> List[str]:
        return list(self._agents)


_CONSTRUCTORS = {
    "Team Coordinator": Coordinator,
    "Pipeline Integrity Auditor": Auditor,
    "Outreach Cadence & Tone Specialist": OutreachSpecialist,
    "Phone-Screen Briefing Analyst": BriefingAnalyst,
    "Scope Compliance Officer": ComplianceOfficer,
}


def build_registry() -> StaticAgentRegistry:
    registry = StaticAgentRegistry()
    for name, meta in AGENT_META.items():
        cls = _CONSTRUCTORS[name]
        registry.register(cls(
            name=name,
            goals=meta["goals"],
            allowed_tool_tags=meta["tags"],
            memory_scope=meta["scope"],
            environment_boundary=meta["boundary"],
        ))
    registry.seal()
    return registry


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


def run_pipeline(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Unified Stage-4 entry point. Run-scoped; no mutable module-level state."""
    raw_payload = dict(payload or {})
    llm_responder = _resolve_llm_responder(raw_payload)
    apps = raw_payload.get("applications")
    if not isinstance(apps, list) or not apps:
        pipeline_state = raw_payload.get("pipeline_state")
        if isinstance(pipeline_state, dict) and isinstance(pipeline_state.get("applications"), list):
            apps = pipeline_state["applications"]
        else:
            apps = [
                {
                    "company": str(raw_payload.get("company", "TargetEmployer")),
                    "role": str(raw_payload.get("role", "Software / Research Engineer")),
                    "cv_version": str(raw_payload.get("cv_version", "v1.0")),
                    "stage": str(raw_payload.get("stage", "shortlisted")),
                    "recruiter": str(raw_payload.get("recruiter", "Hiring Team")),
                    "submitted_date": str(raw_payload.get("submitted_date", "2026-12-28")),
                    "follow_up_date": str(raw_payload.get("follow_up_date", "2027-01-05")),
                }
            ]

    state = SharedState()
    state.publish("pipeline_state", {"applications": apps})
    registry = build_registry()
    flow_out = run_linear_flow(state, registry)

    if callable(llm_responder):
        approved = (flow_out.get("compliance_review") or {}).get("approved_output") or {}
        llm_out = llm_responder(
            "You are Stage-4 Outreach & Phone-Screen Specialist. Given audited application records, produce "
            "context-aware follow-up email drafts (7-10 day cadence) and concise phone-screen talking points. "
            "Do NOT perform JD filtering, gap scoring, or CV rewriting. Return JSON: "
            "{follow_up_plan: {plan: [{company, role, follow_up_date, draft}], cadence_rule: str}, "
            "phone_screen_brief: {briefs: [{company, role, talking_points: [str], cheat_sheet: str}]}}.",
            json.dumps({"applications": apps, "baseline": approved}, ensure_ascii=False, default=str),
        )
        if isinstance(llm_out, dict):
            if isinstance(llm_out.get("follow_up_plan"), dict):
                state.publish("follow_up_plan", llm_out["follow_up_plan"])
            if isinstance(llm_out.get("phone_screen_brief"), dict):
                state.publish("phone_screen_brief", llm_out["phone_screen_brief"])
            review = registry.get("Scope Compliance Officer").run(
                "step-5-llm", "follow_up_plan + phone_screen_brief", ToolBroker(state, registry)
            )
            flow_out["compliance_review"] = review

    return {
        "log": flow_out["log"],
        "compliance_review": flow_out["compliance_review"],
        "follow_up_plan": state.read("follow_up_plan"),
        "phone_screen_brief": state.read("phone_screen_brief"),
    }


def run_linear_flow(state: SharedState, registry: StaticAgentRegistry) -> Dict[str, Any]:
    """Execute orchestration_flow steps 1-6."""
    broker = ToolBroker(state, registry)
    log: List[Dict[str, Any]] = []

    registry.get("Team Coordinator").run("step-1", "pipeline_state", broker)
    log.append({"step": 1, "actor": "Team Coordinator", "result": "coordination_directive emitted"})

    registry.get("Pipeline Integrity Auditor").run("step-2", "coordination_directive", broker)
    log.append({"step": 2, "actor": "Pipeline Integrity Auditor", "result": "clean_state emitted"})

    registry.get("Outreach Cadence & Tone Specialist").run("step-3", "clean_state", broker)
    log.append({"step": 3, "actor": "Outreach Cadence & Tone Specialist", "result": "follow_up_plan emitted"})

    registry.get("Phone-Screen Briefing Analyst").run("step-4", "clean_state", broker)
    log.append({"step": 4, "actor": "Phone-Screen Briefing Analyst", "result": "phone_screen_brief emitted"})

    review = registry.get("Scope Compliance Officer").run("step-5", "follow_up_plan + phone_screen_brief", broker)
    log.append({"step": 5, "actor": "Scope Compliance Officer", "result": review})

    if review.get("compliant"):
        broker.shared_state_publish("delivery_log", {
            "workflow_step": 6,
            "approved_output": review.get("approved_output"),
            "delivered_to": "user",
        })
        log.append({"step": 6, "actor": "Team Coordinator", "action": "delivered approved output to user"})
    else:
        log.append({"step": 6, "actor": "Team Coordinator", "action": "halted: vetoed by compliance"})

    return {"log": log, "compliance_review": review}


if __name__ == "__main__":
    state = SharedState()
    state.publish("pipeline_state", {
        "applications": [
            {"company": "NVIDIA", "role": "Software Engineer", "cv_version": "v2.1",
             "stage": "applied", "recruiter": "R. Smith", "submitted_date": "2024-01-10",
             "follow_up_date": "2024-01-17"},
        ]
    })
    registry = build_registry()
    for entry in run_linear_flow(state, registry)["log"]:
        print(entry)
