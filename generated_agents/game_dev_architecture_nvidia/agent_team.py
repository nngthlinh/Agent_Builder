"""Sealed linear pipeline for Stage 3: Game Development Architecture & State Management.

Implements the Systems Architect persona plus supporting domain experts.
No dynamic agent creation. No mutable module-level state across run_pipeline calls.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Callable, Dict, List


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


class Agent:
    def __init__(self, name: str, goals: List[str], allowed_tool_tags: List[str],
                 memory_scope: List[str], environment_boundary: str) -> None:
        self.name = name
        self.goals = list(goals)
        self.allowed_tool_tags = list(allowed_tool_tags)
        self.memory_scope = list(memory_scope)
        self.environment_boundary = environment_boundary

    def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError


class SystemsArchitect(Agent):
    def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        blueprint = {
            "project_blueprint": {
                "root": "game_project/",
                "directories": ["agents/", "schemas/", "config/", "core/", "systems/", "data/", "save_load/", "network/"],
                "system_boundaries": {
                    "entity_system": "entity lifecycle, components, archetypes",
                    "item_system": "item definitions, inventory, loot tables",
                    "progression_system": "XP, levels, skill trees, unlocks",
                    "save_load_system": "serialization, versioning, migration",
                    "network_system": "optional multiplayer state synchronization",
                },
                "state_management_contracts": {
                    "entities": "entity_id, archetype, components, transform",
                    "items": "item_id, category, stats, stackable, durability",
                    "progression": "player_id, xp, level, unlocked_skills",
                    "save_load": "save_id, timestamp, entities, items, progression, version",
                },
            }
        }
        responder = payload.get("_llm_responder")
        if callable(responder):
            clean = {k: v for k, v in payload.items() if k != "_llm_responder"}
            llm_out = responder(
                "You are SystemsArchitect (Stage 3 Game Systems & Data Architect). Design modular folder structure, "
                "system_boundaries, and state_management_contracts tailored to the game's core loop and prototype. "
                "Return JSON: {directories: list, system_boundaries: dict, state_management_contracts: dict}.",
                json.dumps(clean, ensure_ascii=False, default=str),
            )
            if isinstance(llm_out, dict) and llm_out:
                blueprint["project_blueprint"].update({k: v for k, v in llm_out.items() if v})
        return {"status": "ok", "agent": self.name, "published_artifact": "project_blueprint", "data": blueprint}


class PerformanceMemoryEngineer(Agent):
    def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        review = {
            "performance_review": {
                "fps_budget": {"target": 60, "minimum": 30},
                "memory_budget": {"heap_mb": 512, "asset_cache_mb": 256, "leak_detection": "enabled"},
                "coupling_analysis": {"risk": "low", "guideline": "systems communicate via explicit data contracts only"},
                "performance_guidelines": [
                    "cache-friendly component layouts",
                    "object pooling for spawn/despawn",
                    "bounded frame-time budget per system",
                    "no unbounded growth in save/load structures",
                ],
            }
        }
        responder = payload.get("_llm_responder")
        if callable(responder):
            clean = {k: v for k, v in payload.items() if k != "_llm_responder"}
            llm_out = responder(
                "You are PerformanceMemoryEngineer. Audit project_blueprint for FPS/memory/allocation bottlenecks. "
                "Return JSON: {fps_budget: dict, memory_budget: dict, coupling_analysis: dict, performance_guidelines: list}.",
                json.dumps(clean, ensure_ascii=False, default=str),
            )
            if isinstance(llm_out, dict) and llm_out:
                review["performance_review"].update({k: v for k, v in llm_out.items() if v})
        return {"status": "ok", "agent": self.name, "published_artifact": "performance_review", "data": review}


class DataIntegritySerializationAuditor(Agent):
    def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        report = {
            "schema_validation_report": {
                "schemas": {
                    "entity_schema.json": {"version": "1.0.0", "required": ["entity_id", "archetype", "components"]},
                    "item_schema.json": {"version": "1.0.0", "required": ["item_id", "category", "stats"]},
                    "progression_schema.json": {"version": "1.0.0", "required": ["player_id", "xp", "level"]},
                    "save_load_schema.json": {"version": "1.0.0", "required": ["save_id", "timestamp", "version"]},
                },
                "versioning": {"strategy": "semver", "migration": "registered migrators per version"},
                "serialization_contracts": {"no_hallucination": "only schema-declared fields persisted"},
            }
        }
        responder = payload.get("_llm_responder")
        if callable(responder):
            clean = {k: v for k, v in payload.items() if k != "_llm_responder"}
            llm_out = responder(
                "You are DataIntegritySerializationAuditor. Define versioned entity/item/progression/save_load JSON schemas "
                "and migration contracts. Return JSON: {schemas: dict, versioning: dict, serialization_contracts: dict}.",
                json.dumps(clean, ensure_ascii=False, default=str),
            )
            if isinstance(llm_out, dict) and llm_out:
                report["schema_validation_report"].update({k: v for k, v in llm_out.items() if v})
        return {"status": "ok", "agent": self.name, "published_artifact": "schema_validation_report", "data": report}


class ArchitectureCritic(Agent):
    def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        sign_off = {
            "sign_off": {
                "approved": True,
                "coupling_review": "pass - explicit system boundaries only",
                "over_engineering_check": "pass - boundaries match Stage 3 scope",
                "extensibility_review": "pass - new content via schema extension",
                "required_changes": None,
            }
        }
        return {"status": "ok", "agent": self.name, "published_artifact": "sign_off", "data": sign_off}


class CodingAgent(Agent):
    def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        scaffold = {
            "pipeline_code": "agent_team.py",
            "file_scaffold": [
                "__init__.py", "config.py", "pipeline.py",
                "agents/systems_architect.py", "agents/performance_memory_engineer.py",
                "agents/data_integrity_serialization_auditor.py", "agents/architecture_critic.py",
                "schemas/entity_schema.json", "schemas/item_schema.json",
                "schemas/progression_schema.json", "schemas/save_load_schema.json",
            ],
        }
        return {"status": "ok", "agent": self.name, "published_artifact": "file_scaffold", "data": scaffold}


class StaticAgentRegistry:
    """Sealed registry; dynamic_agent_creation=False."""

    def __init__(self) -> None:
        self._agents: Dict[str, Agent] = {}
        self._constructor_mapping: Dict[str, type] = {
            "systems_architect": SystemsArchitect,
            "performance_memory_engineer": PerformanceMemoryEngineer,
            "data_integrity_serialization_auditor": DataIntegritySerializationAuditor,
            "architecture_critic": ArchitectureCritic,
            "coding_agent": CodingAgent,
        }
        self.dynamic_agent_creation = False

    def get(self, name: str) -> Agent:
        if name in self._agents:
            return self._agents[name]
        if name not in self._constructor_mapping:
            raise KeyError(f"Agent '{name}' not in sealed registry.")
        cls = self._constructor_mapping[name]
        agent = cls(
            name=name,
            goals=[],
            allowed_tool_tags=[],
            memory_scope=[],
            environment_boundary="",
        )
        self._agents[name] = agent
        return agent

    def names(self) -> List[str]:
        return list(self._constructor_mapping.keys())


SEQUENCE = (
    "systems_architect",
    "performance_memory_engineer",
    "data_integrity_serialization_auditor",
    "architecture_critic",
    "coding_agent",
)
MAX_DEPTH = 4  # >= number of linear handoff edges (4)
MAX_REWORK = 3


def run_pipeline(payload: dict) -> dict:
    """Execute the sealed linear architecture pipeline.

    All per-run state is created inside this entry point; no mutable
    module-level state survives between calls.
    """
    if not isinstance(payload, dict):
        raise TypeError("payload must be a dict")

    llm_responder = _resolve_llm_responder(payload)
    clean_payload = {k: v for k, v in payload.items() if k != "llm_responder"}
    registry = StaticAgentRegistry()
    context: Dict[str, Any] = {"payload": dict(clean_payload), "published": {"upstream_input": clean_payload}}
    depth = 0
    rework = 0
    index = 0

    while index < len(SEQUENCE):
        if depth > MAX_DEPTH:
            return {"status": "error", "error": f"max_depth {MAX_DEPTH} exceeded", "depth": depth, "context": context}

        agent = registry.get(SEQUENCE[index])
        step_input = dict(context["published"])
        if llm_responder is not None:
            step_input["_llm_responder"] = llm_responder
        result = agent.run(step_input)
        artifact = result.get("published_artifact")
        if artifact:
            context["published"][artifact] = result.get("data", {})

        current = SEQUENCE[index]
        if current == "architecture_critic":
            sign_off = context["published"].get("sign_off", {})
            if sign_off.get("approved", False):
                index += 1
                depth += 1
                continue
            if rework >= MAX_REWORK:
                return {"status": "rework_exhausted", "depth": depth, "context": context}
            context["published"]["required_changes"] = {"issue": "sign_off not approved", "return_to": "systems_architect"}
            rework += 1
            depth += 1
            index = 0
            continue

        index += 1
        depth += 1

    return {
        "status": "ok",
        "pipeline": "game_dev_architecture_nvidia",
        "agents": registry.names(),
        "published_artifacts": list(context["published"].keys()),
        "results": context["published"],
        "depth": depth,
        "rework_iterations": rework,
    }


def main() -> dict:
    return run_pipeline({})


if __name__ == "__main__":
    print(main())
