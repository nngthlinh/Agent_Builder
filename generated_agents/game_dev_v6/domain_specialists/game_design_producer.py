from __future__ import annotations

def game_design_producer(ctx):
    """Design role: define domain rules, constraints, and acceptance criteria from game_idea and acceptance_test_spec."""
    import json

    def _is_plain_dict(value):
        return isinstance(value, dict)

    def _is_list(value):
        return isinstance(value, list)

    def _is_str(value):
        return isinstance(value, str)

    def _is_bool(value):
        return isinstance(value, bool)

    def _is_number(value):
        return isinstance(value, (int, float)) and not isinstance(value, bool)

    def _is_finite_number(value):
        if not _is_number(value):
            return False
        try:
            import math
            return math.isfinite(value)
        except Exception:
            return False

    def _clean_string(value):
        if not _is_str(value):
            return None
        return value.strip() or None

    def _clean_list_strings(values):
        if not _is_list(values):
            return []
        result = []
        for item in values:
            cleaned = _clean_string(item)
            if cleaned is not None:
                result.append(cleaned)
        return sorted(set(result))

    def _extract_acceptance_checks(spec):
        if not _is_plain_dict(spec):
            return []
        checks = spec.get('checks')
        if not _is_list(checks):
            return []
        return _clean_list_strings(checks)

    def _extract_domain_knowledge(domain_knowledge):
        if not _is_list(domain_knowledge):
            return []
        principles = []
        avoids = []
        for entry in domain_knowledge:
            if not _is_plain_dict(entry):
                continue
            principle = _clean_string(entry.get('principle'))
            avoid = _clean_string(entry.get('avoid'))
            if principle:
                principles.append(principle)
            if avoid:
                avoids.append(avoid)
        return {'principles': sorted(set(principles)), 'avoids': sorted(set(avoids))}

    def _extract_quality_rules(quality_criteria):
        if not _is_list(quality_criteria):
            return []
        rules = []
        for rule in quality_criteria:
            if not _is_plain_dict(rule):
                continue
            rule_id = _clean_string(rule.get('id'))
            requirement = _clean_string(rule.get('requirement'))
            severity = _clean_string(rule.get('severity'))
            roles = _clean_list_strings(rule.get('roles'))
            verification = _clean_string(rule.get('verification'))
            source = _clean_string(rule.get('source'))
            if rule_id and requirement:
                rules.append({
                    'id': rule_id,
                    'requirement': requirement,
                    'severity': severity,
                    'roles': roles,
                    'verification': verification,
                    'source': source,
                })
        return rules

    def _infer_game_type(game_idea_text):
        text = (game_idea_text or '').lower()
        indicators = {
            'pong': ['pong', 'paddle', 'ball', 'scoring'],
            'breakout': ['breakout', 'brick', 'paddle', 'ball'],
            'snake': ['snake'],
            'tetris': ['tetris', 'block'],
            'platformer': ['platformer', 'jump', 'player'],
            'shooter': ['shooter', 'shoot', 'alien'],
            'maze': ['maze'],
            'memory': ['memory', 'match'],
        }
        for game_type, keywords in indicators.items():
            for keyword in keywords:
                if keyword in text:
                    return game_type
        return 'generic'

    def _infer_core_mechanics(game_type):
        mechanics_map = {
            'pong': ['paddle movement', 'ball physics', 'wall collision', 'scoring'],
            'breakout': ['paddle movement', 'ball physics', 'brick destruction', 'scoring'],
            'snake': ['snake movement', 'food consumption', 'growth', 'collision avoidance'],
            'tetris': ['block spawning', 'rotation', 'line clearing', 'gravity'],
            'platformer': ['player movement', 'jumping', 'platform collision'],
            'shooter': ['player movement', 'shooting', 'enemy spawning', 'collision detection'],
            'maze': ['navigation', 'pathfinding', 'goal reaching'],
            'memory': ['card flipping', 'matching pairs', 'turn tracking'],
            'generic': ['player input', 'game loop', 'state management'],
        }
        return mechanics_map.get(game_type, mechanics_map['generic'])

    def _infer_entities(game_type):
        entities_map = {
            'pong': ['paddle_left', 'paddle_right', 'ball', 'score_display'],
            'breakout': ['paddle', 'ball', 'bricks', 'score_display'],
            'snake': ['snake', 'food', 'score_display'],
            'tetris': ['tetromino', 'game_board', 'next_piece', 'score_display'],
            'platformer': ['player', 'platforms', 'enemies', 'collectibles'],
            'shooter': ['player', 'enemies', 'projectiles', 'score_display'],
            'maze': ['player', 'walls', 'goal'],
            'memory': ['cards', 'score_display'],
            'generic': ['player', 'ui_elements'],
        }
        return entities_map.get(game_type, entities_map['generic'])

    def _infer_controls(game_type):
        controls_map = {
            'pong': {'up': 'W/S or Up/Down', 'down': 'W/S or Up/Down'},
            'breakout': {'left': 'Left/Right arrow', 'right': 'Left/Right arrow'},
            'snake': {'up': 'Arrow keys or WASD', 'down': 'Arrow keys or WASD', 'left': 'Arrow keys or WASD', 'right': 'Arrow keys or WASD'},
            'tetris': {'left': 'Left arrow', 'right': 'Right arrow', 'down': 'Down arrow', 'rotate': 'Up arrow'},
            'platformer': {'left': 'Left arrow or A', 'right': 'Right arrow or D', 'jump': 'Space or Up arrow'},
            'shooter': {'move': 'Arrow keys or WASD', 'shoot': 'Space or mouse click'},
            'maze': {'move': 'Arrow keys or WASD'},
            'memory': {'select': 'Mouse click'},
            'generic': {'interact': 'Keyboard or mouse'},
        }
        return controls_map.get(game_type, controls_map['generic'])

    def _infer_win_lose_conditions(game_type):
        conditions_map = {
            'pong': {'win': 'Reach target score first', 'lose': 'Opponent reaches target score first'},
            'breakout': {'win': 'Destroy all bricks', 'lose': 'Ball falls below paddle'},
            'snake': {'win': 'Survive as long as possible', 'lose': 'Collide with wall or self'},
            'tetris': {'win': 'Clear target lines', 'lose': 'Blocks reach top of board'},
            'platformer': {'win': 'Reach level end', 'lose': 'Fall or collide with enemy'},
            'shooter': {'win': 'Defeat all enemies', 'lose': 'Player health reaches zero'},
            'maze': {'win': 'Reach goal', 'lose': 'Time runs out'},
            'memory': {'win': 'Match all pairs', 'lose': 'Move limit exceeded'},
            'generic': {'win': 'Achieve game objective', 'lose': 'Fail game objective'},
        }
        return conditions_map.get(game_type, conditions_map['generic'])

    def _infer_technical_constraints(game_type):
        constraints_map = {
            'pong': ['canvas_600x400', 'fixed_timestep', 'aabb_collision'],
            'breakout': ['canvas_600x400', 'fixed_timestep', 'aabb_collision'],
            'snake': ['canvas_400x400', 'grid_based_movement', 'fixed_timestep'],
            'tetris': ['canvas_300x600', 'grid_based_movement', 'fixed_timestep'],
            'platformer': ['canvas_800x600', 'physics_integration', 'camera_follow'],
            'shooter': ['canvas_800x600', 'sprite_rendering', 'object_pooling'],
            'maze': ['canvas_500x500', 'grid_based_movement'],
            'memory': ['canvas_600x600', 'card_flip_animation'],
            'generic': ['canvas_600x400', 'game_loop', 'input_handling'],
        }
        return constraints_map.get(game_type, constraints_map['generic'])

    def _build_acceptance_criteria(game_idea_text, acceptance_test_spec, quality_rules):
        explicit_checks = _extract_acceptance_checks(acceptance_test_spec)
        criteria = []
        for check in explicit_checks:
            criteria.append({
                'id': 'AT-' + check.upper().replace(' ', '_'),
                'description': check,
                'type': 'functional',
                'source': 'acceptance_test_spec',
                'mandatory': True,
            })
        for rule in quality_rules:
            if rule.get('severity') == 'required':
                criteria.append({
                    'id': 'QC-' + rule.get('id', ''),
                    'description': rule.get('requirement', ''),
                    'type': 'quality',
                    'source': 'quality_criteria',
                    'mandatory': True,
                    'verification': rule.get('verification'),
                })
        return criteria

    def _serialize_value(value):
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, list):
            return [_serialize_value(item) for item in value]
        if isinstance(value, dict):
            return {str(k): _serialize_value(v) for k, v in value.items()}
        return str(value)

    def _validate_json_compatible(value):
        try:
            json.dumps(value)
            return True
        except (TypeError, ValueError):
            return False

    try:
        if not _is_plain_dict(ctx):
            return {'generation_failed': True, 'failure_reason': 'ctx must be a dict'}

        game_idea = ctx.get('game_idea')
        if not _is_str(game_idea) or not game_idea.strip():
            return {'generation_failed': True, 'failure_reason': "ctx['game_idea'] is required and must be a non-empty string"}

        acceptance_test_spec = ctx.get('acceptance_test_spec')
        domain_knowledge = ctx.get('domain_knowledge', [])
        quality_criteria = ctx.get('quality_criteria', [])
        handoffs = ctx.get('handoffs', [])

        if not _is_list(handoffs):
            handoffs = []

        game_type = _infer_game_type(game_idea)
        core_mechanics = _infer_core_mechanics(game_type)
        entities = _infer_entities(game_type)
        controls = _infer_controls(game_type)
        win_lose = _infer_win_lose_conditions(game_type)
        technical_constraints = _infer_technical_constraints(game_type)
        domain = _extract_domain_knowledge(domain_knowledge)
        quality_rules = _extract_quality_rules(quality_criteria)
        acceptance_criteria = _build_acceptance_criteria(game_idea, acceptance_test_spec, quality_rules)

        design = {
            'game_type': game_type,
            'core_mechanics': core_mechanics,
            'entities': entities,
            'controls': controls,
            'win_condition': win_lose.get('win'),
            'lose_condition': win_lose.get('lose'),
            'technical_constraints': technical_constraints,
            'domain_principles': domain.get('principles', []),
            'domain_avoids': domain.get('avoids', []),
            'acceptance_criteria': acceptance_criteria,
            'quality_rules': quality_rules,
            'upstream_handoffs': handoffs,
        }

        design = _serialize_value(design)
        if not _validate_json_compatible(design):
            return {'generation_failed': True, 'failure_reason': 'design artifact is not JSON-compatible'}

        return design

    except Exception as exc:
        return {'generation_failed': True, 'failure_reason': str(exc)}
