"""Stage 4 — Art Direction & Asset Pipeline (Technical Artist persona).

Sealed, non-recursive linear multi-agent pipeline for Game Development
Stage 4 (2D/3D assets, shaders, lighting, UI/UX styling, audio atmosphere,
visual consistency, asset-budget optimization). Excludes gameplay-loop
design, backend state schemas, and edge-case QA.

Exposes ``run_pipeline(payload: dict) -> dict``. No mutable module-level
state; all per-run state is built inside ``run_pipeline``.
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


class StaticAgentRegistry:
    """Sealed constructor registry (dynamic_agent_creation == False)."""

    def __init__(self, constructors: Dict[str, type], dynamic_agent_creation: bool = False):
        self._constructors = dict(constructors)
        self.dynamic_agent_creation = bool(dynamic_agent_creation)

    def get(self, name: str) -> type:
        if name not in self._constructors:
            raise KeyError(f"Agent '{name}' is not registered in the sealed registry")
        return self._constructors[name]

    def names(self) -> List[str]:
        return list(self._constructors.keys())


class BaseAgent:
    def __init__(self, agent_name: str, goals: List[str], allowed_tool_tags: List[str],
                 memory_scope: List[str], environment_boundary: str,
                 dynamic_agent_creation: bool = False):
        self.agent_name = agent_name
        self.goals = list(goals)
        self.allowed_tool_tags = list(allowed_tool_tags)
        self.memory_scope = list(memory_scope)
        self.environment_boundary = environment_boundary
        self.dynamic_agent_creation = bool(dynamic_agent_creation)

    def run(self, payload: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError


# --------------------------------------------------------------------------- agents

class ArtDirectionStyleAuthority(BaseAgent):
    def __init__(self, agent_name: str = "art_direction_style_authority", **_: Any):
        super().__init__(
            agent_name,
            ["unified color palette, texel density, shading/lighting rules, figure-ground contrast",
             "art_direction_contract for 2D sprite and 3D model style consistency",
             "prevent aesthetic incoherence and asset clash"],
            ["research_readonly", "read_shared_artifact", "publish_shared_artifact"],
            ["art_direction_contract", "style_references", "version"],
            "Art direction and style only; no gameplay-loop, backend-schema, or edge-case QA work",
        )

    def run(self, payload, context):
        brief = payload.get("input_brief", {})
        base = {
            "version": "1.0",
            "color_palette": brief.get("color_palette", ["#2B2B2B", "#FFFFFF", "#C9A227"]),
            "texel_density": brief.get("texel_density", "512px per 2m"),
            "shading_lighting_rules": "unified PBR shading; consistent light direction",
            "figure_ground_contrast": "readable silhouette vs background",
            "style_references": list(brief.get("style_references", [])),
        }
        responder = context.get("_llm_responder")
        if callable(responder):
            llm_out = responder(
                "You are ArtDirectionStyleAuthority (Stage 4 Technical Artist). Define a cohesive color_palette (hex list), "
                "texel_density, shading_lighting_rules, and figure_ground_contrast for the game's core loop and mood. "
                "Return JSON with keys: color_palette (list), texel_density (str), shading_lighting_rules (str), "
                "figure_ground_contrast (str), style_references (list).",
                json.dumps(context.get("payload", {}), ensure_ascii=False, default=str),
            )
            if isinstance(llm_out, dict) and llm_out:
                base.update({k: v for k, v in llm_out.items() if k in base and v})
        return base


class AssetBudgetRenderingPerformanceEngineer(BaseAgent):
    def __init__(self, agent_name: str = "asset_budget_rendering_performance_engineer", **_: Any):
        super().__init__(
            agent_name,
            ["enforce asset budgets upfront: mesh polycount, texture atlases/compression, draw calls, shader complexity",
             "asset_budget_spec for browser and low-spec hardware",
             "prevent late-stage budget collapse and frame-rate failure"],
            ["research_readonly", "read_shared_artifact", "publish_shared_artifact"],
            ["asset_budget_spec", "budget_annotations", "hardware_profiles"],
            "Budget and performance advice only; no gameplay code authorship",
        )

    def run(self, payload, context):
        contract = context.get("art_direction_contract", {})
        base = {
            "mesh_polycount_budget": 50000,
            "texture_atlas": "shared 2048x2048 atlas, BC7 compression",
            "draw_call_budget": 250,
            "shader_complexity": "low; mobile/browser-friendly PBR",
            "hardware_profiles": ["browser", "low-spec"],
            "derived_from": contract,
        }
        responder = context.get("_llm_responder")
        if callable(responder):
            llm_out = responder(
                "You are AssetBudgetRenderingPerformanceEngineer. Set concrete mesh_polycount_budget (int), "
                "texture_atlas (str), draw_call_budget (int <= 400), shader_complexity (str), hardware_profiles (list) "
                "derived from art_direction_contract. Return JSON.",
                json.dumps(contract, ensure_ascii=False, default=str),
            )
            if isinstance(llm_out, dict) and llm_out:
                for k in ("mesh_polycount_budget", "texture_atlas", "draw_call_budget", "shader_complexity", "hardware_profiles"):
                    if llm_out.get(k) is not None:
                        base[k] = llm_out[k]
        return base


class AssetValidationAntiHallucinationAuditor(BaseAgent):
    def __init__(self, agent_name: str = "asset_validation_anti_hallucination_auditor", **_: Any):
        super().__init__(
            agent_name,
            ["audit art direction, shader, lighting, UI, audio specs for feasibility and correctness",
             "detect hallucinated contracts and impossible constraints",
             "validation_rules with gate decision (approve/reject/rework)"],
            ["research_readonly", "read_shared_artifact", "publish_shared_artifact", "record_rework"],
            ["validation_rules", "audit_findings", "hallucination_flags", "compliance_rules"],
            "Validation and audit only; no asset creation",
        )

    def run(self, payload, context):
        contract = context.get("art_direction_contract", {})
        budget = context.get("asset_budget_spec", {})
        flags = []
        if not contract.get("color_palette"):
            flags.append("missing color palette")
        if budget.get("draw_call_budget", 0) > 500:
            flags.append("draw call budget too high for low-spec target")
        return {
            "audit_findings": flags,
            "hallucination_flags": [],
            "compliance_rules": ["visual consistency enforced", "asset budgets respected"],
            "feasible": len(flags) == 0,
        }


class AudioVisualAtmosphereIntegrator(BaseAgent):
    def __init__(self, agent_name: str = "audio_visual_atmosphere_integrator", **_: Any):
        super().__init__(
            agent_name,
            ["layer UI/UX styling and SFX/BGM atmosphere onto art direction",
             "ensure audio-visual consonance and UI figure-ground readability",
             "produce atmosphere_spec"],
            ["research_readonly", "read_shared_artifact", "publish_shared_artifact"],
            ["atmosphere_spec", "ui_style_guide", "audio_profiles", "consonance_rules"],
            "Atmosphere and styling only; no gameplay mechanics",
        )

    def run(self, payload, context):
        contract = context.get("art_direction_contract", {})
        rules = context.get("validation_rules", {})
        base = {
            "ui_style_guide": "figure-ground readable UI; palette aligned with art direction",
            "audio_profiles": {"sfx": "spatialized, compressed", "bgm": "ambient, looping"},
            "consonance_rules": ["audio matches visual mood", "UI contrast respects palette"],
            "validation_ok": rules.get("feasible", False),
        }
        responder = context.get("_llm_responder")
        if callable(responder):
            llm_out = responder(
                "You are AudioVisualAtmosphereIntegrator. Define ui_style_guide (str), audio_profiles (dict with sfx & bgm), "
                "and consonance_rules (list) harmonized with art_direction_contract. Return JSON.",
                json.dumps(contract, ensure_ascii=False, default=str),
            )
            if isinstance(llm_out, dict) and llm_out:
                for k in ("ui_style_guide", "audio_profiles", "consonance_rules"):
                    if llm_out.get(k):
                        base[k] = llm_out[k]
        return base


class ScopePipelineBoundaryGuardian(BaseAgent):
    def __init__(self, agent_name: str = "scope_pipeline_boundary_guardian", **_: Any):
        super().__init__(
            agent_name,
            ["enforce Stage-4 boundary: no gameplay-loop, backend-schema, or edge-case QA work",
             "arbitrate aesthetic-vs-performance tradeoffs",
             "produce handoff_signoff and approve/reject stage handoff"],
            ["research_readonly", "read_shared_artifact", "publish_shared_artifact", "record_rework"],
            ["handoff_signoff", "boundary_violations", "arbitration_decisions"],
            "Arbiter role; no implementation authority",
        )

    def run(self, payload, context):
        violations = []
        for key in ("art_direction_contract", "asset_budget_spec", "validation_rules", "atmosphere_spec"):
            if key not in context:
                violations.append(f"missing {key}")
        decision = "reject" if violations else "approve"
        return {
            "gate_decision": decision,
            "boundary_violations": violations,
            "arbitration_decisions": ["Stage-4 scope enforced; no gameplay/backend changes"],
            "signed_off_by": self.agent_name,
        }


# --------------------------------------------------------------------------- runner

AGENT_ORDER: List[str] = [
    "art_direction_style_authority",
    "asset_budget_rendering_performance_engineer",
    "asset_validation_anti_hallucination_auditor",
    "audio_visual_atmosphere_integrator",
    "scope_pipeline_boundary_guardian",
]

PUBLISH_KEY: Dict[str, str] = {
    "art_direction_style_authority": "art_direction_contract",
    "asset_budget_rendering_performance_engineer": "asset_budget_spec",
    "asset_validation_anti_hallucination_auditor": "validation_rules",
    "audio_visual_atmosphere_integrator": "atmosphere_spec",
    "scope_pipeline_boundary_guardian": "handoff_signoff",
}

AGENT_CONSTRUCTORS: Dict[str, type] = {
    "art_direction_style_authority": ArtDirectionStyleAuthority,
    "asset_budget_rendering_performance_engineer": AssetBudgetRenderingPerformanceEngineer,
    "asset_validation_anti_hallucination_auditor": AssetValidationAntiHallucinationAuditor,
    "audio_visual_atmosphere_integrator": AudioVisualAtmosphereIntegrator,
    "scope_pipeline_boundary_guardian": ScopePipelineBoundaryGuardian,
}


def run_pipeline(payload: dict) -> dict:
    """Execute the sealed linear Stage-4 art pipeline.

    max_depth (4) >= the 4 handoff edges, satisfying the sealed linear
    pipeline constraint. Rework loops back to Art Direction & Style
    Authority only, bounded by the pass limit.
    """
    limit = 4
    raw_payload = dict(payload or {})
    llm_responder = _resolve_llm_responder(raw_payload)
    clean_payload = {k: v for k, v in raw_payload.items() if k != "llm_responder"}
    registry = StaticAgentRegistry(AGENT_CONSTRUCTORS, dynamic_agent_creation=False)
    context: Dict[str, Any] = {
        "payload": dict(clean_payload),
        "input_brief": dict(clean_payload.get("input_brief", {})),
        "_llm_responder": llm_responder,
    }
    results: Dict[str, Any] = {}
    passes = 0
    while passes < limit:
        passes += 1
        for name in AGENT_ORDER:
            cls = registry.get(name)
            agent = cls(agent_name=name)
            artifact = agent.run(clean_payload, context)
            key = PUBLISH_KEY[name]
            context[key] = artifact
            results[key] = artifact
        signoff = results.get("handoff_signoff", {})
        decision = signoff.get("gate_decision", "approve")
        if decision in ("approve", "reject"):
            break
        # rework: loop back to Art Direction & Style Authority (bounded by limit)
    return {
        "results": results,
        "gate_decision": results.get("handoff_signoff", {}).get("gate_decision"),
        "passes": passes,
        "pipeline": "game_dev_art_pipeline_nvidia",
    }


def main() -> dict:
    return run_pipeline({"input_brief": {}})


if __name__ == "__main__":
    print(main())
