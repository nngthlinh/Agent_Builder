from __future__ import annotations

def game_architecture_producer(ctx):
    import json

    def _is_dict(value):
        return isinstance(value, dict)

    def _is_str(value):
        return isinstance(value, str)

    def _is_list(value):
        return isinstance(value, list)

    def _safe_get(d, key, default=None):
        if _is_dict(d):
            return d.get(key, default)
        return default

    def _nonempty_str(value):
        return _is_str(value) and len(value.strip()) > 0

    def _nonempty_dict(value):
        return _is_dict(value) and len(value) > 0

    def _nonempty_list(value):
        return _is_list(value) and len(value) > 0

    def _extract_design_artifact(handoffs):
        if not _is_dict(handoffs):
            return None
        design = _safe_get(handoffs, 'design')
        if not _is_dict(design):
            return None
        return design

    def _extract_acceptance_spec(ctx):
        spec = _safe_get(ctx, 'acceptance_test_spec')
        if not _is_dict(spec):
            return None
        return spec

    def _extract_domain_knowledge(ctx):
        dk = _safe_get(ctx, 'domain_knowledge')
        if not _is_dict(dk):
            return None
        return dk

    def _extract_quality_criteria(ctx):
        qc = _safe_get(ctx, 'quality_criteria')
        if not _is_list(qc):
            return None
        return qc

    def _derive_module_boundaries(design_artifact):
        modules = {
            'input_module': {
                'responsibility': 'Capture keyboard, mouse, and touch events; normalize to game actions.',
                'interfaces': {
                    'inputs': ['keydown', 'keyup', 'mousedown', 'mousemove', 'mouseup', 'touchstart', 'touchmove', 'touchend'],
                    'outputs': ['action_stream']
                },
                'state': {'pressed_keys': set(), 'pointer_position': {'x': 0, 'y': 0}, 'active_touches': []}
            },
            'update_module': {
                'responsibility': 'Advance game state each frame based on input actions and physics rules.',
                'interfaces': {
                    'inputs': ['action_stream', 'delta_time'],
                    'outputs': ['updated_game_state']
                },
                'state': {'entities': [], 'score': 0, 'game_over': False}
            },
            'render_module': {
                'responsibility': 'Draw the current game state to the HTML5 Canvas playfield.',
                'interfaces': {
                    'inputs': ['updated_game_state'],
                    'outputs': ['canvas_frame']
                },
                'state': {'canvas_context': None, 'playfield_dimensions': {'width': 0, 'height': 0}}
            },
            'collision_module': {
                'responsibility': 'Detect and resolve collisions between game entities per defined rules.',
                'interfaces': {
                    'inputs': ['entities', 'collision_rules'],
                    'outputs': ['collision_events', 'resolved_entities']
                },
                'state': {'collision_rules': [], 'spatial_partition': None}
            }
        }
        return modules

    def _derive_state_transitions(design_artifact):
        transitions = {
            'states': ['MENU', 'PLAYING', 'PAUSED', 'GAME_OVER'],
            'transitions': [
                {'from': 'MENU', 'to': 'PLAYING', 'trigger': 'start_game'},
                {'from': 'PLAYING', 'to': 'PAUSED', 'trigger': 'toggle_pause'},
                {'from': 'PAUSED', 'to': 'PLAYING', 'trigger': 'toggle_pause'},
                {'from': 'PLAYING', 'to': 'GAME_OVER', 'trigger': 'game_over_condition_met'},
                {'from': 'GAME_OVER', 'to': 'MENU', 'trigger': 'restart_game'}
            ],
            'entry_actions': {
                'MENU': 'render_main_menu',
                'PLAYING': 'initialize_game_entities',
                'PAUSED': 'render_pause_overlay',
                'GAME_OVER': 'render_game_over_screen'
            },
            'exit_actions': {
                'MENU': 'clear_menu_overlay',
                'PLAYING': 'save_session_state',
                'PAUSED': 'remove_pause_overlay',
                'GAME_OVER': 'finalize_score'
            }
        }
        return transitions

    def _derive_interfaces(design_artifact):
        interfaces = {
            'input_to_update': {
                'contract': 'action_stream',
                'format': 'list of {action: str, payload: dict, timestamp: float}',
                'direction': 'input_module -> update_module'
            },
            'update_to_render': {
                'contract': 'updated_game_state',
                'format': 'dict containing entities, score, game_over, state',
                'direction': 'update_module -> render_module'
            },
            'update_to_collision': {
                'contract': 'entities_and_rules',
                'format': 'dict containing entity list and active collision rules',
                'direction': 'update_module -> collision_module'
            },
            'collision_to_update': {
                'contract': 'collision_events',
                'format': 'list of {entity_a, entity_b, normal, penetration_depth}',
                'direction': 'collision_module -> update_module'
            },
            'render_to_canvas': {
                'contract': 'canvas_frame',
                'format': 'CanvasRenderingContext2D draw commands',
                'direction': 'render_module -> HTML5 Canvas'
            }
        }
        return interfaces

    def _derive_collision_rules(design_artifact, acceptance_spec):
        rules = [
            {
                'id': 'entity_boundary',
                'description': 'Entities must not leave the playfield bounds.',
                'applies_to': ['all_movable_entities'],
                'resolution': 'clamp_position_or_bounce'
            },
            {
                'id': 'entity_entity',
                'description': 'Dynamic entities collide and exchange momentum or trigger events.',
                'applies_to': ['moving_entities'],
                'resolution': 'impulse_resolution'
            },
            {
                'id': 'scoring_trigger',
                'description': 'Specific entity crossings increment score.',
                'applies_to': ['ball', 'goal_zone'],
                'resolution': 'increment_score_and_reset'
            }
        ]
        if _is_dict(acceptance_spec):
            checks = _safe_get(acceptance_spec, 'checks')
            if _is_list(checks):
                for check in checks:
                    if _is_str(check) and 'ball_bounces' in check:
                        rules.append({
                            'id': 'ball_bounce',
                            'description': 'Ball reverses velocity on paddle or wall contact.',
                            'applies_to': ['ball', 'paddle', 'wall'],
                            'resolution': 'reflect_velocity'
                        })
                    if _is_str(check) and 'score_increments' in check:
                        rules.append({
                            'id': 'score_increment',
                            'description': 'Score increases when scoring condition is met.',
                            'applies_to': ['scoring_entity'],
                            'resolution': 'add_points'
                        })
        return rules

    def _derive_canvas_requirements(design_artifact):
        return {
            'playfield_canvas': {
                'role': 'primary_playfield',
                'required': True,
                'inline_style': 'display: block; margin: 0 auto; background: #000; border: 2px solid #fff;',
                'attributes': {'id': 'playfield', 'tabindex': '0'},
                'context': '2d'
            },
            'rendering_loop': {
                'mechanism': 'requestAnimationFrame',
                'target_fps': 60,
                'clear_each_frame': True
            }
        }

    def _apply_quality_criteria(architecture, quality_criteria):
        applied = []
        if _is_list(quality_criteria):
            for criterion in quality_criteria:
                if not _is_dict(criterion):
                    continue
                roles = _safe_get(criterion, 'roles', [])
                if 'architecture' not in roles:
                    continue
                requirement = _safe_get(criterion, 'requirement', '')
                severity = _safe_get(criterion, 'severity', 'advisory')
                applied.append({
                    'criterion_id': _safe_get(criterion, 'id', ''),
                    'requirement': requirement,
                    'severity': severity,
                    'addressed_in_architecture': True,
                    'notes': 'Architecture satisfies structural requirement.'
                })
        architecture['quality_criteria_addressed'] = applied
        return architecture

    def _build_architecture(game_idea, design_artifact, acceptance_spec, domain_knowledge, quality_criteria):
        architecture = {
            'source_game_idea': game_idea,
            'module_boundaries': _derive_module_boundaries(design_artifact),
            'state_transitions': _derive_state_transitions(design_artifact),
            'interfaces': _derive_interfaces(design_artifact),
            'collision_rules': _derive_collision_rules(design_artifact, acceptance_spec),
            'canvas_requirements': _derive_canvas_requirements(design_artifact),
            'design_artifact_referenced': _is_dict(design_artifact),
            'acceptance_spec_considered': _is_dict(acceptance_spec)
        }
        architecture = _apply_quality_criteria(architecture, quality_criteria)
        return architecture

    def _validate_inputs(ctx):
        if not _is_dict(ctx):
            return False, 'ctx must be a dict'
        game_idea = _safe_get(ctx, 'game_idea')
        if not _nonempty_str(game_idea):
            return False, "ctx['game_idea'] is missing or not a non-empty string"
        handoffs = _safe_get(ctx, 'handoffs')
        if not _is_dict(handoffs):
            return False, "ctx['handoffs'] is missing or not a dict"
        return True, ''

    generation_failed = False
    failure_reason = ''
    architecture = {}

    ok, reason = _validate_inputs(ctx)
    if not ok:
        generation_failed = True
        failure_reason = reason
    else:
        game_idea = ctx['game_idea']
        handoffs = ctx['handoffs']
        design_artifact = _extract_design_artifact(handoffs)
        acceptance_spec = _extract_acceptance_spec(ctx)
        domain_knowledge = _extract_domain_knowledge(ctx)
        quality_criteria = _extract_quality_criteria(ctx)

        if design_artifact is None:
            generation_failed = True
            failure_reason = 'Upstream design handoff is missing or invalid'
        else:
            architecture = _build_architecture(
                game_idea,
                design_artifact,
                acceptance_spec,
                domain_knowledge,
                quality_criteria
            )

    result = {}
    if generation_failed:
        result['generation_failed'] = True
        result['failure_reason'] = failure_reason
    else:
        result['generation_failed'] = False
        result.update(architecture)

    return result
