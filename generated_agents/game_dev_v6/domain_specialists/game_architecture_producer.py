from __future__ import annotations

def game_architecture_producer(ctx):
    import json

    def _is_dict(value):
        return isinstance(value, dict)

    def _is_list(value):
        return isinstance(value, list)

    def _is_str(value):
        return isinstance(value, str)

    def _safe_get(d, key, default=None):
        if _is_dict(d):
            return d.get(key, default)
        return default

    def _ensure_str(value, default=''):
        return value if _is_str(value) else default

    def _ensure_list(value, default=None):
        if value is None:
            return default if default is not None else []
        return value if _is_list(value) else []

    def _ensure_dict(value, default=None):
        if value is None:
            return default if default is not None else {}
        return value if _is_dict(value) else {}

    def _sorted_unique_strings(items):
        result = []
        for item in items:
            if _is_str(item) and item not in result:
                result.append(item)
        result.sort()
        return result

    def _extract_domain_knowledge(domain_knowledge):
        principles = []
        avoids = []
        if _is_list(domain_knowledge):
            for entry in domain_knowledge:
                if _is_dict(entry):
                    principle = _ensure_str(_safe_get(entry, 'principle', ''))
                    avoid = _ensure_str(_safe_get(entry, 'avoid', ''))
                    if principle:
                        principles.append(principle)
                    if avoid:
                        avoids.append(avoid)
        return _sorted_unique_strings(principles), _sorted_unique_strings(avoids)

    def _extract_quality_rules(quality_criteria):
        rules = []
        if _is_list(quality_criteria):
            for rule in quality_criteria:
                if _is_dict(rule):
                    rule_id = _ensure_str(_safe_get(rule, 'id', ''))
                    roles = _ensure_list(_safe_get(rule, 'roles', []))
                    requirement = _ensure_str(_safe_get(rule, 'requirement', ''))
                    severity = _ensure_str(_safe_get(rule, 'severity', ''))
                    source = _ensure_str(_safe_get(rule, 'source', ''))
                    if rule_id:
                        rules.append({
                            'id': rule_id,
                            'roles': _sorted_unique_strings(roles),
                            'requirement': requirement,
                            'severity': severity,
                            'source': source
                        })
        rules.sort(key=lambda r: r['id'])
        return rules

    def _filter_architecture_rules(rules):
        filtered = []
        for rule in rules:
            roles = rule.get('roles', [])
            if 'architecture' in roles:
                filtered.append(rule)
        return filtered

    def _derive_module_boundaries(game_idea, design_handoff):
        modules = [
            {
                'name': 'input',
                'responsibility': 'Capture keyboard and pointer events, normalize pressed_keys as a sorted list of strings.',
                'interfaces': ['pressed_keys: list[str]']
            },
            {
                'name': 'update',
                'responsibility': 'Advance game state each frame based on input and collision rules.',
                'interfaces': ['state: dict', 'pressed_keys: list[str]', 'dt: number']
            },
            {
                'name': 'rendering',
                'responsibility': 'Draw the first canvas playfield and all game entities using inline classic script.',
                'interfaces': ['canvas: HTMLCanvasElement', 'state: dict']
            },
            {
                'name': 'collision',
                'responsibility': 'Detect and resolve entity collisions according to game rules.',
                'interfaces': ['entities: list[dict]', 'bounds: dict']
            }
        ]
        if _is_dict(design_handoff):
            design_modules = _ensure_list(_safe_get(design_handoff, 'modules', []))
            for module in design_modules:
                if _is_dict(module):
                    name = _ensure_str(_safe_get(module, 'name', ''))
                    if name and not any(m['name'] == name for m in modules):
                        modules.append({
                            'name': name,
                            'responsibility': _ensure_str(_safe_get(module, 'responsibility', '')),
                            'interfaces': _ensure_list(_safe_get(module, 'interfaces', []))
                        })
        return modules

    def _derive_state_transitions(game_idea, design_handoff):
        transitions = [
            {
                'from': 'menu',
                'to': 'playing',
                'trigger': 'start_game',
                'guard': 'canvas_ready'
            },
            {
                'from': 'playing',
                'to': 'paused',
                'trigger': 'pause_toggle',
                'guard': 'game_active'
            },
            {
                'from': 'paused',
                'to': 'playing',
                'trigger': 'pause_toggle',
                'guard': 'game_active'
            },
            {
                'from': 'playing',
                'to': 'game_over',
                'trigger': 'terminal_condition',
                'guard': 'score_limit_reached_or_lives_zero'
            },
            {
                'from': 'game_over',
                'to': 'menu',
                'trigger': 'restart',
                'guard': 'true'
            }
        ]
        if _is_dict(design_handoff):
            design_states = _ensure_list(_safe_get(design_handoff, 'state_transitions', []))
            for transition in design_states:
                if _is_dict(transition):
                    frm = _ensure_str(_safe_get(transition, 'from', ''))
                    to = _ensure_str(_safe_get(transition, 'to', ''))
                    trigger = _ensure_str(_safe_get(transition, 'trigger', ''))
                    if frm and to and trigger:
                        transitions.append({
                            'from': frm,
                            'to': to,
                            'trigger': trigger,
                            'guard': _ensure_str(_safe_get(transition, 'guard', 'true'))
                        })
        return transitions

    def _derive_collision_rules(game_idea, design_handoff):
        rules = [
            {
                'pair': ['player', 'boundary'],
                'behavior': 'clamp_position',
                'resolution': 'prevent_exit_from_playfield'
            },
            {
                'pair': ['ball', 'boundary'],
                'behavior': 'reflect_velocity',
                'resolution': 'bounce_off_walls'
            },
            {
                'pair': ['ball', 'paddle'],
                'behavior': 'reflect_velocity',
                'resolution': 'bounce_off_paddle'
            }
        ]
        if _is_dict(design_handoff):
            design_collisions = _ensure_list(_safe_get(design_handoff, 'collision_rules', []))
            for rule in design_collisions:
                if _is_dict(rule):
                    pair = _ensure_list(_safe_get(rule, 'pair', []))
                    if len(pair) == 2:
                        rules.append({
                            'pair': [str(pair[0]), str(pair[1])],
                            'behavior': _ensure_str(_safe_get(rule, 'behavior', '')),
                            'resolution': _ensure_str(_safe_get(rule, 'resolution', ''))
                        })
        return rules

    def _derive_interfaces(game_idea, design_handoff):
        interfaces = {
            'input': {
                'provides': ['pressed_keys: list[str]'],
                'consumes': ['keydown_event', 'keyup_event']
            },
            'update': {
                'provides': ['next_state: dict'],
                'consumes': ['state: dict', 'pressed_keys: list[str]', 'dt: number']
            },
            'rendering': {
                'provides': ['frame_rendered: boolean'],
                'consumes': ['canvas: HTMLCanvasElement', 'state: dict']
            },
            'collision': {
                'provides': ['resolved_entities: list[dict]'],
                'consumes': ['entities: list[dict]', 'bounds: dict']
            }
        }
        if _is_dict(design_handoff):
            design_interfaces = _safe_get(design_handoff, 'interfaces', {})
            if _is_dict(design_interfaces):
                for key, value in design_interfaces.items():
                    if _is_str(key) and key not in interfaces:
                        interfaces[key] = _ensure_dict(value, {})
        return interfaces

    def _derive_acceptance_mapping(acceptance_test_spec):
        mapping = []
        if _is_dict(acceptance_test_spec):
            checks = _ensure_list(_safe_get(acceptance_test_spec, 'checks', []))
            for check in checks:
                if _is_str(check):
                    mapping.append({
                        'check': check,
                        'architecture_component': _map_check_to_component(check),
                        'verified_by': 'coding_and_integration'
                    })
        return mapping

    def _map_check_to_component(check):
        check_lower = check.lower()
        if 'canvas' in check_lower:
            return 'rendering'
        if 'paddle' in check_lower and 'move' in check_lower:
            return 'input'
        if 'ball' in check_lower and 'bounce' in check_lower:
            return 'collision'
        if 'score' in check_lower:
            return 'update'
        return 'update'

    def _validate_required_html_rules(rules):
        for rule in rules:
            if rule.get('verification') == 'html_structure' and rule.get('severity') == 'required':
                return True
        return False

    try:
        if not _is_dict(ctx):
            return {
                'generation_failed': True,
                'failure_reason': 'ctx must be a dict'
            }

        game_idea = _safe_get(ctx, 'game_idea', '')
        if not _is_str(game_idea) or not game_idea:
            return {
                'generation_failed': True,
                'failure_reason': "ctx['game_idea'] is required and must be a non-empty str"
            }

        handoffs = _safe_get(ctx, 'handoffs', {})
        if not _is_dict(handoffs):
            return {
                'generation_failed': True,
                'failure_reason': "ctx['handoffs'] must be a dict"
            }

        design_handoff = _safe_get(handoffs, 'design', {})
        if not _is_dict(design_handoff):
            design_handoff = {}

        domain_knowledge = _ensure_list(_safe_get(ctx, 'domain_knowledge', []))
        quality_criteria = _ensure_list(_safe_get(ctx, 'quality_criteria', []))
        acceptance_test_spec = _safe_get(ctx, 'acceptance_test_spec', None)

        principles, avoids = _extract_domain_knowledge(domain_knowledge)
        all_rules = _extract_quality_rules(quality_criteria)
        architecture_rules = _filter_architecture_rules(all_rules)
        html_structure_required = _validate_required_html_rules(architecture_rules)

        architecture = {
            'game_idea': game_idea,
            'module_boundaries': _derive_module_boundaries(game_idea, design_handoff),
            'state_transitions': _derive_state_transitions(game_idea, design_handoff),
            'collision_rules': _derive_collision_rules(game_idea, design_handoff),
            'interfaces': _derive_interfaces(game_idea, design_handoff),
            'domain_principles': principles,
            'domain_avoids': avoids,
            'applicable_quality_rules': architecture_rules,
            'html_structure_required': html_structure_required,
            'acceptance_mapping': _derive_acceptance_mapping(acceptance_test_spec) if acceptance_test_spec is not None else [],
            'first_canvas_is_playfield': True,
            'pressed_keys_type': 'list[str]',
            'unordered_collections': 'sorted_lists'
        }

        return architecture

    except Exception as e:
        return {
            'generation_failed': True,
            'failure_reason': str(e)
        }
