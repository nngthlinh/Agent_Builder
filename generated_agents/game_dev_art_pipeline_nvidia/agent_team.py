"""
Game Development Stage 4 - Art Direction & Asset Pipeline (Technical Artist persona).

Self-contained agent team module implementing a sealed StaticAgentRegistry with a
linear pipeline runner. Strictly scoped to art direction, rendering, UI/audio
atmosphere, and asset optimization. No gameplay loops, backend schemas, or QA.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional


def tool_register(tags: List[str]):
    """Decorator marking a callable as a registered tool with given tags."""

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        fn._tool_tags = list(tags)  # type: ignore[attr-defined]
        return fn

    return decorator


@dataclass
class ActionContext:
    agent_id: str
    artifact_key: str
    payload: Any


@dataclass
class Persona:
    name: str
    agent_id: str
    role: str
    goals: List[str]
    consumes: List[str]
    produces: List[str]
    allowed_tool_tags: List[str]
    successor: Optional[str] = None
    output_schema: Optional[Dict[str, Any]] = None


class SharedState:
    """In-memory shared artifact store mirroring publish/read semantics."""

    def __init__(self) -> None:
        self._artifacts: Dict[str, str] = {}

    def publish_shared_artifact(self, artifact_key: str, payload: str) -> None:
        self._artifacts[artifact_key] = payload

    def read_shared_artifact(self, artifact_key: str) -> Optional[str]:
        return self._artifacts.get(artifact_key)

    def read_all_shared_artifacts(self) -> Dict[str, str]:
        return dict(self._artifacts)


class StyleConsistencyAuthority:
    """Art direction guardian enforcing a unified visual language."""

    def __init__(self, state: SharedState) -> None:
        self.state = state
        self.persona = Persona(
            name="Style Consistency Authority",
            agent_id="style_consistency_authority",
            role="Art direction guardian enforcing unified visual language",
            goals=[
                "Define unified visual language: color palettes, spatial proportions, texel density, shading/lighting rules, figure-ground contrast",
                "Prevent aesthetic fragmentation and style drift across 2D sprites, 3D models, UI, and audio atmosphere",
                "Publish visual_language_contract for downstream pipeline consumption",
            ],
            consumes=[],
            produces=["visual_language_contract"],
            allowed_tool_tags=["publish_shared_artifact", "read_shared_artifact"],
            successor="pipeline_contract_validation_engineer",
            output_schema={
                "type": "object",
                "required": [
                    "visual_language_id",
                    "color_palette",
                    "spatial_proportions",
                    "texel_density_texels_per_unit",
                    "shading_lighting_rules",
                    "figure_ground_contrast_rules",
                    "style_reference_assets",
                ],
                "additionalProperties": False,
            },
        )

    @tool_register(tags=["publish_shared_artifact", "read_shared_artifact"])
    def run(self, context: ActionContext) -> Dict[str, Any]:
        contract = {
            "visual_language_id": f"vlc-{uuid.uuid4().hex[:8]}",
            "color_palette": ["#1A1A2E", "#16213E", "#0F3460", "#E94560", "#533483"],
            "spatial_proportions": {
                "character_to_environment_ratio": 0.35,
                "ui_element_padding_ratio": 0.05,
                "figure_ground_minimum_contrast": 4.5,
            },
            "texel_density_texels_per_unit": 64.0,
            "shading_lighting_rules": {
                "shading_model": "unlit_toon",
                "light_direction": [0.5, -1.0, 0.5],
                "ambient_occlusion": "baked",
                "max_dynamic_lights": 2,
            },
            "figure_ground_contrast_rules": {
                "min_luminance_delta": 0.3,
                "edge_outline_width_px": 2,
                "readable_silhouette": True,
            },
            "style_reference_assets": [
                "references/2d/sprite_sheet_main.png",
                "references/3d/character_base.fbx",
                "references/ui/hud_style_guide.psd",
            ],
        }
        self.state.publish_shared_artifact("visual_language_contract", json.dumps(contract))
        return contract


class PipelineContractValidationEngineer:
    """Codifies the visual language into contracts, specs, and validation rules."""

    def __init__(self, state: SharedState) -> None:
        self.state = state
        self.persona = Persona(
            name="Pipeline Contract & Validation Engineer",
            agent_id="pipeline_contract_validation_engineer",
            role="Codifies visual language into contracts, specs, and validation rules; enforces scope boundaries",
            goals=[
                "Codify visual language into art direction contract, shader/lighting spec, UI/audio spec, and asset validation rules",
                "Enforce strict scope boundaries excluding gameplay loops and backend state schemas",
                "Publish consumable contracts and specs for performance and compatibility agents",
            ],
            consumes=["visual_language_contract"],
            produces=[
                "art_direction_contract",
                "shader_lighting_spec",
                "ui_audio_spec",
                "asset_validation_rules",
            ],
            allowed_tool_tags=["publish_shared_artifact", "read_shared_artifact", "call_agent"],
            successor="performance_budget_auditor",
            output_schema={
                "type": "object",
                "required": [
                    "contract_id",
                    "visual_language_id",
                    "art_direction_contract",
                    "shader_lighting_spec",
                    "ui_audio_spec",
                    "asset_validation_rules",
                    "scope_boundary_confirmation",
                ],
                "additionalProperties": False,
            },
        )

    @tool_register(tags=["publish_shared_artifact", "read_shared_artifact", "call_agent"])
    def run(self, context: ActionContext) -> Dict[str, Any]:
        vlc_raw = self.state.read_shared_artifact("visual_language_contract")
        if vlc_raw is None:
            raise RuntimeError("visual_language_contract not found; pipeline order violated")
        vlc = json.loads(vlc_raw)

        outputs = {
            "contract_id": f"adc-{uuid.uuid4().hex[:8]}",
            "visual_language_id": vlc["visual_language_id"],
            "art_direction_contract": {
                "scope": "art_direction_only",
                "in_scope": ["2D sprites", "3D models", "shaders", "lighting", "UI/UX styling", "audio atmosphere"],
                "out_of_scope": ["core gameplay loops", "backend state schemas", "edge-case QA"],
                "visual_language_id": vlc["visual_language_id"],
            },
            "shader_lighting_spec": {
                "shading_model": vlc["shading_lighting_rules"]["shading_model"],
                "max_dynamic_lights": vlc["shading_lighting_rules"]["max_dynamic_lights"],
                "ambient_occlusion": vlc["shading_lighting_rules"]["ambient_occlusion"],
                "light_direction": vlc["shading_lighting_rules"]["light_direction"],
            },
            "ui_audio_spec": {
                "ui_style": "flat_vector_consistent_with_palette",
                "audio_atmosphere": "ambient_layers_matched_to_lighting_mood",
                "sfx_visual_sync": "figure_ground_contrast_preserved",
            },
            "asset_validation_rules": {
                "texel_density_texels_per_unit": vlc["texel_density_texels_per_unit"],
                "figure_ground_minimum_contrast": vlc["figure_ground_contrast_rules"]["min_luminance_delta"],
                "allowed_texture_formats": ["png", "webp", "ktx2"],
                "allowed_model_formats": ["glb", "gltf"],
            },
            "scope_boundary_confirmation": True,
        }
        self.state.publish_shared_artifact("art_direction_contract", json.dumps(outputs["art_direction_contract"]))
        self.state.publish_shared_artifact("shader_lighting_spec", json.dumps(outputs["shader_lighting_spec"]))
        self.state.publish_shared_artifact("ui_audio_spec", json.dumps(outputs["ui_audio_spec"]))
        self.state.publish_shared_artifact("asset_validation_rules", json.dumps(outputs["asset_validation_rules"]))
        return outputs


class PerformanceBudgetAuditor:
    """Technical constraint enforcer for mesh polycount, texture atlases, draw calls, shader complexity."""

    def __init__(self, state: SharedState) -> None:
        self.state = state
        self.persona = Persona(
            name="Performance Budget Auditor",
            agent_id="performance_budget_auditor",
            role="Technical constraint enforcer for mesh polycount, texture atlases/compression, draw calls, shader complexity",
            goals=[
                "Set mesh polycount, texture atlas/compression, draw call, and shader complexity budgets for browser and low-spec targets",
                "Prevent runtime performance degradation and asset bloat",
                "Publish performance_budget for compatibility validation",
            ],
            consumes=["art_direction_contract", "shader_lighting_spec"],
            produces=["performance_budget"],
            allowed_tool_tags=["publish_shared_artifact", "read_shared_artifact", "call_agent"],
            successor="cross_platform_rendering_compatibility_specialist",
            output_schema={
                "type": "object",
                "required": [
                    "budget_id",
                    "visual_language_id",
                    "mesh_polycount_limits",
                    "texture_atlas_specs",
                    "texture_compression_formats",
                    "draw_call_budget",
                    "shader_complexity_caps",
                    "target_platforms",
                ],
                "additionalProperties": False,
            },
        )

    @tool_register(tags=["publish_shared_artifact", "read_shared_artifact", "call_agent"])
    def run(self, context: ActionContext) -> Dict[str, Any]:
        adc_raw = self.state.read_shared_artifact("art_direction_contract")
        sls_raw = self.state.read_shared_artifact("shader_lighting_spec")
        if adc_raw is None or sls_raw is None:
            raise RuntimeError("art_direction_contract or shader_lighting_spec missing")
        adc = json.loads(adc_raw)
        sls = json.loads(sls_raw)

        budget = {
            "budget_id": f"pb-{uuid.uuid4().hex[:8]}",
            "visual_language_id": adc["visual_language_id"],
            "mesh_polycount_limits": {
                "character_max_tris": 5000,
                "environment_prop_max_tris": 2000,
                "ui_element_max_tris": 100,
            },
            "texture_atlas_specs": {
                "max_atlas_size_px": 2048,
                "padding_px": 4,
                "atlas_per_category": True,
            },
            "texture_compression_formats": ["webp", "ktx2"],
            "draw_call_budget": 150,
            "shader_complexity_caps": {
                "max_instructions": 64,
                "max_texture_samplers": 4,
                "max_dynamic_lights": sls["max_dynamic_lights"],
            },
            "target_platforms": ["web_browser", "low_spec_desktop", "mobile_web"],
        }
        self.state.publish_shared_artifact("performance_budget", json.dumps(budget))
        return budget


class CrossPlatformRenderingCompatibilitySpecialist:
    """Validates shader, lighting, and asset compatibility across targets."""

    def __init__(self, state: SharedState) -> None:
        self.state = state
        self.persona = Persona(
            name="Cross-Platform Rendering Compatibility Specialist",
            agent_id="cross_platform_rendering_compatibility_specialist",
            role="Validates shader, lighting, and asset compatibility across target browsers and low-spec hardware",
            goals=[
                "Validate shader, lighting, and asset compatibility across target browsers and low-spec hardware",
                "Confirm deployment feasibility and surface blocking issues",
                "Publish final compatibility_report as pipeline terminal artifact",
            ],
            consumes=["performance_budget", "shader_lighting_spec"],
            produces=["compatibility_report"],
            allowed_tool_tags=["publish_shared_artifact", "read_shared_artifact"],
            successor=None,
            output_schema={
                "type": "object",
                "required": [
                    "report_id",
                    "visual_language_id",
                    "budget_id",
                    "browser_compatibility",
                    "low_spec_compatibility",
                    "shader_compatibility_matrix",
                    "lighting_compatibility_matrix",
                    "deployment_feasibility",
                    "blocking_issues",
                ],
                "additionalProperties": False,
            },
        )

    @tool_register(tags=["publish_shared_artifact", "read_shared_artifact"])
    def run(self, context: ActionContext) -> Dict[str, Any]:
        pb_raw = self.state.read_shared_artifact("performance_budget")
        sls_raw = self.state.read_shared_artifact("shader_lighting_spec")
        if pb_raw is None or sls_raw is None:
            raise RuntimeError("performance_budget or shader_lighting_spec missing")
        pb = json.loads(pb_raw)
        sls = json.loads(sls_raw)

        report = {
            "report_id": f"cr-{uuid.uuid4().hex[:8]}",
            "visual_language_id": pb["visual_language_id"],
            "budget_id": pb["budget_id"],
            "browser_compatibility": {
                "chrome": "supported",
                "firefox": "supported",
                "safari": "supported",
                "edge": "supported",
            },
            "low_spec_compatibility": {
                "target_fps": 30,
                "max_draw_calls": pb["draw_call_budget"],
                "estimated_frame_budget_ms": 33.3,
            },
            "shader_compatibility_matrix": {
                "unlit_toon": {"webgl2": True, "webgl1": True},
                "max_dynamic_lights": sls["max_dynamic_lights"],
            },
            "lighting_compatibility_matrix": {
                "baked_ao": True,
                "dynamic_lights_limited": sls["max_dynamic_lights"] <= 2,
            },
            "deployment_feasibility": True,
            "blocking_issues": [],
        }
        self.state.publish_shared_artifact("compatibility_report", json.dumps(report))
        return report


class StaticAgentRegistry:
    """Fixed, sealed registry of pre-registered agents. No runtime creation."""

    def __init__(self, agents: List[Any], dynamic_agent_creation: bool = False) -> None:
        if dynamic_agent_creation:
            raise ValueError("dynamic_agent_creation must be False for this sealed registry")
        self._agents: Dict[str, Any] = {a.persona.agent_id: a for a in agents}
        self._order: List[str] = [a.persona.agent_id for a in agents]
        self._sealed = True

    @property
    def agents(self) -> Dict[str, Any]:
        return dict(self._agents)

    @property
    def execution_order(self) -> List[str]:
        return list(self._order)

    def get(self, agent_id: str) -> Any:
        if agent_id not in self._agents:
            raise KeyError(f"Agent {agent_id} not registered in sealed registry")
        return self._agents[agent_id]

    def successor(self, agent_id: str) -> Optional[str]:
        return self._agents[agent_id].persona.successor


def build_agent_team(state: Optional[SharedState] = None) -> StaticAgentRegistry:
    """Instantiate the fixed, sealed agent team in linear execution order."""
    if state is None:
        state = SharedState()
    agents = [
        StyleConsistencyAuthority(state),
        PipelineContractValidationEngineer(state),
        PerformanceBudgetAuditor(state),
        CrossPlatformRenderingCompatibilitySpecialist(state),
    ]
    return StaticAgentRegistry(agents, dynamic_agent_creation=False)


def run_linear_pipeline(registry: StaticAgentRegistry, state: SharedState) -> Dict[str, Any]:
    """Execute agents in fixed linear order, handing off via shared artifacts."""
    results: Dict[str, Any] = {}
    current: Optional[str] = registry.execution_order[0] if registry.execution_order else None
    calls: Dict[str, int] = {aid: 0 for aid in registry.execution_order}
    max_calls = 5
    depth = 0
    max_depth = 3

    while current is not None:
        calls[current] = calls.get(current, 0) + 1
        if calls[current] > max_calls:
            raise RuntimeError(f"Agent {current} exceeded max_calls_per_agent={max_calls}")
        depth += 1
        if depth > max_depth:
            raise RuntimeError(f"Handoff depth exceeded max_handoff_depth={max_depth}")

        agent = registry.get(current)
        context = ActionContext(agent_id=current, artifact_key="", payload=None)
        results[current] = agent.run(context)
        current = registry.successor(current)

    return results


def main() -> None:
    """Entry point: build the sealed team and run the linear pipeline."""
    state = SharedState()
    registry = build_agent_team(state)
    results = run_linear_pipeline(registry, state)
    print("Pipeline complete. Artifacts produced:")
    for key in [
        "visual_language_contract",
        "art_direction_contract",
        "shader_lighting_spec",
        "ui_audio_spec",
        "asset_validation_rules",
        "performance_budget",
        "compatibility_report",
    ]:
        val = state.read_shared_artifact(key)
        print(f"  - {key}: {'present' if val else 'MISSING'}")
    return results


if __name__ == "__main__":
    main()
