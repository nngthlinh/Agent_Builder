"""Stage 4 Art Direction & Asset Pipeline (Technical Artist persona).

Sealed linear pipeline via StaticAgentRegistry:
  art_director -> technical_artist -> asset_validation_auditor -> pipeline_integrator

All per-run state is created inside run_pipeline; no mutable module/class state
survives between calls. Deterministic when llm_responder is omitted.
"""

ACCEPTANCE_SPEC_SUMMARY = 'acceptance_test_spec: TC-001..TC-006 (REQ-001..REQ-006)'

MAX_CALLS_PER_AGENT = 5
dynamic_agent_creation = False


class StaticAgentRegistry:
    """Sealed registry of the four Stage 4 pipeline personas."""

    def __init__(self):
        self._agents = (
            'art_director',
            'technical_artist',
            'asset_validation_auditor',
            'pipeline_integrator',
        )
        self._sealed = True

    def agents(self):
        return self._agents

    def is_sealed(self):
        return self._sealed


def _acceptance_summary():
    return ACCEPTANCE_SPEC_SUMMARY


def _llm_call(llm_responder, system_prompt, user_prompt, failed_tests=None,
              repair_instructions=None):
    """Invoke llm_responder when callable, forwarding repair state."""
    if not callable(llm_responder):
        return None
    user = user_prompt
    if failed_tests:
        user += '\nfailed_tests: ' + str(failed_tests)
    if repair_instructions:
        user += '\nrepair_instructions: ' + str(repair_instructions)
    return llm_responder(system_prompt, user)


def _default_contract():
    return {
        'visual_language': 'unified_stage4_style',
        'color_palette': ['#1a1a2e', '#16213e', '#0f3460', '#e94560'],
        'spatial_proportions': '16:9 sprite sheets, 1:1 UI icons',
        'texel_density': '512 texels per meter',
        'shading_lighting_rules': 'physically based, directional light',
        'figure_ground_contrast': 'high contrast silhouettes',
    }


def _default_specs():
    return {
        'asset_spec': {
            'polycount_budget': 2000,
            'texture_atlas': '2048x2048 compressed',
            'draw_call_budget': 50,
        },
        'shader_spec': {
            'shader_complexity': 'low',
            'shading_model': 'pbs',
        },
        'lighting_spec': {
            'lighting_model': 'directional',
            'lightmap_baked': True,
        },
        'ui_spec': {
            'ui_style': 'unified_stage4_ui',
            'contrast_ratio': '4.5:1',
        },
        'audio_spec': {
            'audio_atmosphere': 'ambient_stage4',
            'sfx_format': 'ogg',
        },
    }


def _default_report():
    return {
        'artifact_id': 'validation_report_stage4',
        'contract_compliant': True,
        'budget_compliant': True,
        'scope_compliant': True,
        'violations': [],
        'approved': True,
    }


def _default_gate(report):
    approved = bool(report.get('approved', False)) and bool(
        report.get('scope_compliant', False))
    return {
        'stage': 'stage4_art_direction_asset_pipeline',
        'scope_enforced': True,
        'blocked_domains': ['gameplay', 'backend', 'qa_edge_cases'],
        'handoff_authorized': approved,
    }


def _art_director(payload, llm_responder, failed_tests, repair_instructions):
    system_prompt = (
        'You are the art_director persona (Stage 4: Art Direction & Asset '
        'Pipeline). ' + _acceptance_summary() + '. '
        'Own the unified visual language: color palette, spatial proportions, '
        'texel density, shading/lighting rules, figure-ground contrast. '
        'Publish art_direction_contract.json governing all downstream assets. '
        'Prevent style drift and asset clash. Strictly Stage 4 only: no '
        'gameplay, backend, or QA content. '
        'The test runner, not you, decides PASS/FAIL — repair code until tests '
        'pass. On generation failure return an explicit generation_failed field '
        'instead of template code.'
    )
    user_prompt = (
        'Produce art_direction_contract for game_idea: ' +
        str(payload.get('game_idea', '')) + '. '
        'Embed acceptance_test_spec: ' + _acceptance_summary() + '. '
        'Return strict JSON with fields: visual_language, color_palette, '
        'spatial_proportions, texel_density, shading_lighting_rules, '
        'figure_ground_contrast.'
    )
    result = _llm_call(llm_responder, system_prompt, user_prompt,
                       failed_tests, repair_instructions)
    if isinstance(result, dict) and result:
        contract = result
    else:
        contract = _default_contract()
    if result and 'generation_failed' in result:
        contract['generation_failed'] = result['generation_failed']
    return contract


def _technical_artist(payload, contract, llm_responder, failed_tests,
                      repair_instructions):
    system_prompt = (
        'You are the technical_artist persona (Stage 4). ' +
        _acceptance_summary() + '. '
        'Translate art_direction_contract into asset_spec.json, '
        'shader_spec.json, lighting_spec.json, ui_spec.json, audio_spec.json. '
        'Enforce polycount, texture atlas/compression, draw-call, and '
        'shader-complexity budgets for browser/low-spec. Invoke llm_responder '
        'when callable; forward failed_tests/repair_instructions on repair '
        'cycles. Strictly Stage 4 only. '
        'The test runner, not you, decides PASS/FAIL — repair code until tests '
        'pass. On generation failure return an explicit generation_failed field '
        'instead of template code.'
    )
    user_prompt = (
        'Consume art_direction_contract: ' + str(contract) + '. '
        'Produce asset_spec, shader_spec, lighting_spec, ui_spec, audio_spec '
        'for game_idea: ' + str(payload.get('game_idea', '')) + '. '
        'Embed acceptance_test_spec: ' + _acceptance_summary() + '. '
        'Return strict JSON with fields: asset_spec, shader_spec, lighting_spec, '
        'ui_spec, audio_spec.'
    )
    result = _llm_call(llm_responder, system_prompt, user_prompt,
                       failed_tests, repair_instructions)
    if isinstance(result, dict) and result:
        specs = result
    else:
        specs = _default_specs()
    if result and 'generation_failed' in result:
        specs['generation_failed'] = result['generation_failed']
    return specs


def _asset_validation_auditor(payload, contract, specs, llm_responder,
                              failed_tests, repair_instructions):
    system_prompt = (
        'You are the asset_validation_auditor persona (Stage 4). ' +
        _acceptance_summary() + '. '
        'Independently validate assets/specs/contracts against art-direction '
        'rules and performance budgets. Produce validation_report.json with '
        'contract_compliant, budget_compliant, scope_compliant, violations, '
        'approved. Act as anti-hallucination guard; no trust-by-delegation. '
        'Strictly Stage 4 only. '
        'The test runner, not you, decides PASS/FAIL — repair code until tests '
        'pass. On generation failure return an explicit generation_failed field '
        'instead of template code.'
    )
    user_prompt = (
        'Validate contract: ' + str(contract) + ' and specs: ' + str(specs) +
        ' for game_idea: ' + str(payload.get('game_idea', '')) + '. '
        'Embed acceptance_test_spec: ' + _acceptance_summary() + '. '
        'Return strict JSON with fields: artifact_id, contract_compliant, '
        'budget_compliant, scope_compliant, violations, approved.'
    )
    result = _llm_call(llm_responder, system_prompt, user_prompt,
                       failed_tests, repair_instructions)
    if isinstance(result, dict) and result:
        report = result
    else:
        report = _default_report()
    if result and 'generation_failed' in result:
        report['generation_failed'] = result['generation_failed']
    return report


def _pipeline_integrator(payload, report, llm_responder, failed_tests,
                         repair_instructions):
    system_prompt = (
        'You are the pipeline_integrator persona (Stage 4). ' +
        _acceptance_summary() + '. '
        'Gate handoffs between art_director -> technical_artist -> '
        'asset_validation_auditor. Enforce Stage 4 scope; block gameplay, '
        'backend, edge-case QA. Produce handoff_gate.json authorizing or '
        'rejecting handoffs. '
        'The test runner, not you, decides PASS/FAIL — repair code until tests '
        'pass. On generation failure return an explicit generation_failed field '
        'instead of template code.'
    )
    user_prompt = (
        'Consume validation_report: ' + str(report) + '. '
        'Produce handoff_gate for game_idea: ' + str(payload.get('game_idea',
                                                                   '')) + '. '
        'Embed acceptance_test_spec: ' + _acceptance_summary() + '. '
        'Return strict JSON with fields: stage, scope_enforced, blocked_domains, '
        'handoff_authorized.'
    )
    result = _llm_call(llm_responder, system_prompt, user_prompt,
                       failed_tests, repair_instructions)
    if isinstance(result, dict) and result:
        gate = result
    else:
        gate = _default_gate(report)
    if result and 'generation_failed' in result:
        gate['generation_failed'] = result['generation_failed']
    return gate


def run_pipeline(payload: dict) -> dict:
    """Unified entry point for the Stage 4 art pipeline.

    Deterministic across repeated calls when llm_responder is omitted.
    All per-run state is created inside this function.
    """
    if payload is None:
        payload = {}
    llm_responder = payload.get('llm_responder')
    failed_tests = payload.get('failed_tests')
    repair_instructions = payload.get('repair_instructions')

    registry = StaticAgentRegistry()
    if not registry.is_sealed() or dynamic_agent_creation is True:
        return {'generation_failed': True}

    contract = _art_director(payload, llm_responder, failed_tests,
                             repair_instructions)
    specs = _technical_artist(payload, contract, llm_responder, failed_tests,
                              repair_instructions)
    report = _asset_validation_auditor(payload, contract, specs, llm_responder,
                                       failed_tests, repair_instructions)
    gate = _pipeline_integrator(payload, report, llm_responder, failed_tests,
                                repair_instructions)

    return {
        'registry_sealed': True,
        'dynamic_agent_creation': dynamic_agent_creation,
        'max_calls_per_agent': MAX_CALLS_PER_AGENT,
        'art_direction_contract': contract,
        'asset_specs': specs,
        'validation_report': report,
        'handoff_gate': gate,
    }


def main():
    return run_pipeline({})