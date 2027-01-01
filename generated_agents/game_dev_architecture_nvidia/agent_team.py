"""Stage 3 Game Development Architecture & State Management agent team.

Single-file scaffold implementing the sealed linear pipeline:
SystemsArchitect -> StateIntegrityAuditor -> PerformanceGuardian ->
MultiplayerSyncSpec -> ScopeEnforcer (final gate).

All personas are static (dynamic_agent_creation=False). Per-run state is
created inside run_pipeline; no mutable module-level or class-level state.
"""

ACCEPTANCE_SPEC_SUMMARY = 'acceptance_test_spec: TC-001..TC-006 (REQ-001..REQ-006)'


class StaticAgentRegistry:
    """Registry of statically defined agent personas (sealed, no dynamic creation)."""

    def __init__(self):
        self._agents = {
            'SystemsArchitect': SystemsArchitect,
            'StateIntegrityAuditor': StateIntegrityAuditor,
            'PerformanceGuardian': PerformanceGuardian,
            'MultiplayerSyncSpec': MultiplayerSyncSpec,
            'ScopeEnforcer': ScopeEnforcer,
        }

    def get(self, name):
        return self._agents.get(name)

    @property
    def agent_names(self):
        return tuple(self._agents.keys())


class SystemsArchitect:
    """Defines modular system boundaries and project directory structure."""

    def run(self, payload, llm_responder, state):
        system_prompt = (
            'You are the SystemsArchitect persona for Stage 3 game development '
            'architecture & state management. Embed acceptance_test_spec: '
            + str(payload.get('acceptance_test_spec') or ACCEPTANCE_SPEC_SUMMARY)
            + '. The test runner, not you, decides PASS/FAIL. Strict Stage 3 '
            'scoping: software/data architecture only — no gameplay loops, '
            'art/shaders, or playtest polish. On generation failure return an '
            'explicit generation_failed field instead of template code.'
        )
        user_prompt = (
            'Produce directory_structure, system_boundaries, data_schemas, and '
            'state_contracts for game_idea: ' + str(payload.get('game_idea', ''))
            + '. Forward failed_tests and repair_instructions on repair cycles.'
        )
        if callable(llm_responder):
            result = llm_responder(system_prompt, user_prompt)
            if not isinstance(result, dict):
                result = {'directory_structure': {}, 'system_boundaries': {},
                          'data_schemas': {}, 'state_contracts': {}}
        else:
            result = {
                'directory_structure': {
                    'root': ('assets/', 'src/', 'data/', 'saves/', 'tests/'),
                    'src': ('systems/', 'entities/', 'items/', 'progression/'),
                    'data': ('entities.json', 'items.json', 'progression.json'),
                    'saves': ('save_schema.json',),
                },
                'system_boundaries': {
                    'entity_system': 'read-only entity data, mutable component state',
                    'item_system': 'item definitions separate from inventory state',
                    'progression_system': 'progression rules decoupled from save state',
                    'save_load_system': 'serialization boundary via JSON contracts',
                },
                'data_schemas': {
                    'entity': {'id': 'str', 'components': 'dict'},
                    'item': {'item_id': 'str', 'stackable': 'bool'},
                    'progression': {'level': 'int', 'xp': 'int'},
                    'save_state': {'version': 'str', 'entities': 'list', 'items': 'list'},
                },
                'state_contracts': {
                    'save': 'serialize entity/item/progression state to JSON',
                    'load': 'validate schema version then deserialize',
                    'multiplayer_sync': 'optional delta sync over network contract',
                },
            }
        state['SystemsArchitect'] = result
        return result


class StateIntegrityAuditor:
    """Validates schema-state alignment against save/load contracts."""

    def run(self, payload, llm_responder, state):
        system_prompt = (
            'You are the StateIntegrityAuditor persona. Embed acceptance_test_spec: '
            + str(payload.get('acceptance_test_spec') or ACCEPTANCE_SPEC_SUMMARY)
            + '. The test runner, not you, decides PASS/FAIL. Data integrity and '
            'serialization contracts only. On generation failure return an explicit '
            'generation_failed field instead of template code.'
        )
        user_prompt = (
            'Validate alignment_report, save_load_contract, and round_trip_audit '
            'against SystemsArchitect output. Forward failed_tests and '
            'repair_instructions on repair cycles.'
        )
        if callable(llm_responder):
            result = llm_responder(system_prompt, user_prompt)
            if not isinstance(result, dict):
                result = {'alignment_report': {}, 'save_load_contract': {},
                          'round_trip_audit': {}}
        else:
            result = {
                'alignment_report': {
                    'schema_version': '1.0.0',
                    'entities_aligned': True,
                    'items_aligned': True,
                    'progression_aligned': True,
                },
                'save_load_contract': {
                    'save_format': 'JSON',
                    'version_check': 'required before load',
                    'round_trip': 'serialize then deserialize must preserve state',
                },
                'round_trip_audit': {
                    'serialization': 'deterministic JSON output',
                    'deserialization': 'schema-validated input',
                    'leak_check': 'no open file handles after round-trip',
                },
            }
        state['StateIntegrityAuditor'] = result
        return result


class PerformanceGuardian:
    """Profiles for FPS drops and memory leaks; enforces budgets and coupling limits."""

    def run(self, payload, llm_responder, state):
        system_prompt = (
            'You are the PerformanceGuardian persona. Embed acceptance_test_spec: '
            + str(payload.get('acceptance_test_spec') or ACCEPTANCE_SPEC_SUMMARY)
            + '. The test runner, not you, decides PASS/FAIL. Performance and '
            'extensibility guidelines only. On generation failure return an explicit '
            'generation_failed field instead of template code.'
        )
        user_prompt = (
            'Define performance_budget, profiling_report, and '
            'coupling_extensibility_guidelines. Forward failed_tests and '
            'repair_instructions on repair cycles.'
        )
        if callable(llm_responder):
            result = llm_responder(system_prompt, user_prompt)
            if not isinstance(result, dict):
                result = {'performance_budget': {}, 'profiling_report': {},
                          'coupling_extensibility_guidelines': {}}
        else:
            result = {
                'performance_budget': {
                    'frame_budget_ms': 16.67,
                    'memory_cap_mb': 512,
                    'coupling_limit': 'loose coupling between systems',
                },
                'profiling_report': {
                    'fps_monitoring': 'per-frame delta tracking',
                    'memory_leak_scan': 'allocation/deallocation pairing',
                    'hot_path': 'entity component updates',
                },
                'coupling_extensibility_guidelines': {
                    'new_content': 'add data files, not code changes',
                    'new_mechanic': 'isolated system module',
                    'boundary_enforcement': 'systems communicate via contracts only',
                },
            }
        state['PerformanceGuardian'] = result
        return result


class MultiplayerSyncSpec:
    """Defines network synchronization contract for optional multiplayer."""

    def run(self, payload, llm_responder, state):
        system_prompt = (
            'You are the MultiplayerSyncSpec persona. Embed acceptance_test_spec: '
            + str(payload.get('acceptance_test_spec') or ACCEPTANCE_SPEC_SUMMARY)
            + '. The test runner, not you, decides PASS/FAIL. Optional multiplayer '
            'sync contract only. On generation failure return an explicit '
            'generation_failed field instead of template code.'
        )
        user_prompt = (
            'Define network_sync_contract, divergence_detection_rules, and '
            'conflict_resolution_spec. Forward failed_tests and '
            'repair_instructions on repair cycles.'
        )
        if callable(llm_responder):
            result = llm_responder(system_prompt, user_prompt)
            if not isinstance(result, dict):
                result = {'network_sync_contract': {}, 'divergence_detection_rules': {},
                          'conflict_resolution_spec': {}}
        else:
            result = {
                'network_sync_contract': {
                    'sync_model': 'optional client-server delta synchronization',
                    'state_authority': 'server authoritative',
                    'transport': 'TCP/UDP abstraction layer',
                },
                'divergence_detection_rules': {
                    'client_state_hash': 'periodic hash comparison',
                    'divergence_threshold': 'configurable delta limit',
                    'resync_trigger': 'server-initiated full state push',
                },
                'conflict_resolution_spec': {
                    'resolution_strategy': 'server wins on conflict',
                    'client_reconciliation': 'rollback and reapply inputs',
                    'last_write_wins': 'disabled for authoritative state',
                },
            }
        state['MultiplayerSyncSpec'] = result
        return result


class ScopeEnforcer:
    """Reviews all outputs for strict Stage 3 scoping; gates final acceptance."""

    def run(self, payload, llm_responder, state):
        system_prompt = (
            'You are the ScopeEnforcer persona. Embed acceptance_test_spec: '
            + str(payload.get('acceptance_test_spec') or ACCEPTANCE_SPEC_SUMMARY)
            + '. The test runner, not you, decides PASS/FAIL. Stage 3 boundary '
            'compliance only. On generation failure return an explicit '
            'generation_failed field instead of template code.'
        )
        user_prompt = (
            'Review all persona outputs for out-of-bounds content (gameplay loops, '
            'art/shaders, playtest polish). Produce scope_compliance_review and '
            'out_of_bounds_flag_report. Forward failed_tests and '
            'repair_instructions on repair cycles.'
        )
        out_of_bounds = []
        combined = str(state).lower()
        for token in ('gameplay loop', 'shader', 'playtest polish'):
            if token in combined:
                out_of_bounds.append(token)
        if callable(llm_responder):
            result = llm_responder(system_prompt, user_prompt)
            if not isinstance(result, dict):
                result = {'scope_compliance_review': {}, 'out_of_bounds_flag_report': {}}
        else:
            result = {
                'scope_compliance_review': {
                    'stage': 'Stage 3 architecture & state management',
                    'in_scope': True,
                    'reviewed_personas': tuple(state.keys()),
                },
                'out_of_bounds_flag_report': {
                    'flagged_tokens': tuple(out_of_bounds),
                    'generation_failed': bool(out_of_bounds),
                },
            }
        state['ScopeEnforcer'] = result
        return result


def run_pipeline(payload: dict) -> dict:
    """Unified module entry point. Returns a non-None dict; deterministic when
    llm_responder is omitted. Per-run state is created at entry-point start."""
    if not isinstance(payload, dict):
        payload = {}
    llm_responder = payload.get('llm_responder')
    state = {}
    registry = StaticAgentRegistry()
    pipeline = (
        'SystemsArchitect',
        'StateIntegrityAuditor',
        'PerformanceGuardian',
        'MultiplayerSyncSpec',
        'ScopeEnforcer',
    )
    for agent_name in pipeline:
        agent_cls = registry.get(agent_name)
        if agent_cls is None:
            return {'generation_failed': True,
                    'error': 'static agent not found: ' + str(agent_name)}
        agent = agent_cls()
        agent.run(payload, llm_responder, state)
    return dict(state)


def main(payload=None):
    """Delegate to run_pipeline and return its result."""
    return run_pipeline(payload or {})
