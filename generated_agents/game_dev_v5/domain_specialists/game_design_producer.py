from __future__ import annotations

def game_design_producer(ctx):
    """Design role: define domain rules, constraints, and acceptance criteria from game_idea and acceptance_test_spec."""
    import hashlib

    def _sha256(text):
        return hashlib.sha256(text.encode('utf-8')).hexdigest()

    def _is_dict(value):
        return isinstance(value, dict)

    def _is_str(value):
        return isinstance(value, str)

    def _is_list(value):
        return isinstance(value, list)

    def _normalize_checks(checks):
        if not _is_list(checks):
            return []
        normalized = []
        for item in checks:
            if _is_str(item):
                normalized.append(item.strip().lower())
        return normalized

    def _derive_genre(idea_text):
        text = idea_text.lower()
        keywords = {
            'pong': ['pong', 'paddle', 'ball', 'scoring'],
            'breakout': ['breakout', 'brick', 'paddle', 'ball'],
            'snake': ['snake', 'apple', 'grow'],
            'tetris': ['tetris', 'block', 'tetromino', 'line'],
            'platformer': ['platformer', 'jump', 'gravity', 'level'],
            'shooter': ['shooter', 'shoot', 'alien', 'enemy'],
            'rpg': ['rpg', 'role-playing', 'quest', 'character'],
            'puzzle': ['puzzle', 'match', 'tile'],
            'racing': ['racing', 'car', 'track', 'speed'],
            'fighting': ['fighting', 'fight', 'combat', 'versus'],
        }
        for genre, words in keywords.items():
            for word in words:
                if word in text:
                    return genre
        return 'arcade'

    def _derive_core_mechanics(idea_text, genre):
        text = idea_text.lower()
        mechanics = []
        if 'paddle' in text:
            mechanics.append('paddle movement')
        if 'ball' in text:
            mechanics.append('ball physics')
        if 'score' in text or 'scoring' in text:
            mechanics.append('score tracking')
        if 'brick' in text:
            mechanics.append('brick destruction')
        if 'snake' in text:
            mechanics.append('snake growth')
        if 'jump' in text:
            mechanics.append('platform jumping')
        if 'shoot' in text:
            mechanics.append('projectile shooting')
        if not mechanics:
            mechanics.append('player interaction')
        return mechanics

    def _derive_acceptance_criteria(spec, genre, mechanics):
        criteria = []
        if _is_dict(spec):
            checks = _normalize_checks(spec.get('checks'))
            for check in checks:
                criteria.append({
                    'id': _sha256(check)[:12],
                    'description': check,
                    'type': 'functional',
                    'source': 'acceptance_test_spec',
                })
        # Domain-derived criteria based on genre and mechanics
        if 'canvas' in str(mechanics) or genre in ('pong', 'breakout', 'arkanoid'):
            criteria.append({
                'id': _sha256('canvas_exists')[:12],
                'description': 'HTML5 canvas element exists for rendering',
                'type': 'structural',
                'source': 'domain_rules',
            })
        if 'paddle movement' in mechanics:
            criteria.append({
                'id': _sha256('paddle_moves')[:12],
                'description': 'Paddle responds to player input',
                'type': 'functional',
                'source': 'domain_rules',
            })
        if 'ball physics' in mechanics:
            criteria.append({
                'id': _sha256('ball_bounces')[:12],
                'description': 'Ball bounces off walls and paddles',
                'type': 'functional',
                'source': 'domain_rules',
            })
        if 'score tracking' in mechanics:
            criteria.append({
                'id': _sha256('score_increments')[:12],
                'description': 'Score increments on game events',
                'type': 'functional',
                'source': 'domain_rules',
            })
        if not criteria:
            criteria.append({
                'id': _sha256('game_loads')[:12],
                'description': 'Game loads and is playable',
                'type': 'structural',
                'source': 'domain_rules',
            })
        return criteria

    def _derive_constraints(genre, mechanics):
        constraints = []
        constraints.append({
            'id': _sha256('ux-spatial-001')[:12],
            'description': 'Keep the full playfield boundary visible with contrasting canvas border',
            'type': 'visual',
            'severity': 'required',
            'source': 'bounded_play_area',
        })
        constraints.append({
            'id': _sha256('self-contained-html')[:12],
            'description': 'Self-contained HTML5 Canvas game with inline JavaScript',
            'type': 'technical',
            'severity': 'required',
            'source': 'project_brief',
        })
        if 'paddle movement' in mechanics:
            constraints.append({
                'id': _sha256('input-responsive')[:12],
                'description': 'Paddle must respond to keyboard or mouse input within 16ms',
                'type': 'performance',
                'severity': 'required',
                'source': 'domain_rules',
            })
        return constraints

    # Main function body
    try:
        game_idea = ctx.get('game_idea')
        if not _is_str(game_idea) or not game_idea.strip():
            return {
                'generation_failed': True,
                'failure_reason': 'game_idea is missing or empty',
            }

        handoffs = ctx.get('handoffs', [])
        if not _is_list(handoffs):
            handoffs = []

        acceptance_test_spec = ctx.get('acceptance_test_spec')
        if acceptance_test_spec is not None and not _is_dict(acceptance_test_spec):
            acceptance_test_spec = None

        genre = _derive_genre(game_idea)
        mechanics = _derive_core_mechanics(game_idea, genre)
        acceptance_criteria = _derive_acceptance_criteria(acceptance_test_spec, genre, mechanics)
        constraints = _derive_constraints(genre, mechanics)

        design_artifact = {
            'game_idea': game_idea.strip(),
            'genre': genre,
            'core_mechanics': mechanics,
            'acceptance_criteria': acceptance_criteria,
            'constraints': constraints,
            'design_version': '1.0',
            'role': 'design',
            'upstream_handoffs': len(handoffs),
        }

        return design_artifact

    except Exception as e:
        return {
            'generation_failed': True,
            'failure_reason': f'Design production failed: {str(e)}',
        }
