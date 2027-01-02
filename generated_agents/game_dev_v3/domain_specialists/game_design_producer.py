from __future__ import annotations

def game_design_producer(ctx):
    """Design artifact producer for self-contained HTML5 Canvas games.

    Derives domain rules, constraints, and acceptance criteria from
    ctx['game_idea'] and any upstream handoffs. Returns a plain dict of
    design fields (never wrapped in a 'design' key).
    """
    import hashlib
    import json

    def _stable_hash(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode('utf-8')).hexdigest()

    def _is_dict(obj):
        return isinstance(obj, dict)

    def _is_str(obj):
        return isinstance(obj, str)

    def _is_list(obj):
        return isinstance(obj, list)

    def _nonempty_str(obj):
        return _is_str(obj) and len(obj.strip()) > 0

    # Validate required input contract
    if not _is_dict(ctx):
        return {'generation_failed': True, 'failure_reason': 'ctx must be a dict'}

    game_idea = ctx.get('game_idea')
    if not _nonempty_str(game_idea):
        return {'generation_failed': True, 'failure_reason': "ctx['game_idea'] must be a non-empty string"}

    # Read upstream handoffs
    handoffs = ctx.get('handoffs', [])
    if not _is_list(handoffs):
        handoffs = []

    upstream_artifacts = {}
    for item in handoffs:
        if _is_dict(item):
            for key, value in item.items():
                if _is_dict(value):
                    upstream_artifacts[key] = value

    # Optional acceptance test spec
    acceptance_test_spec = ctx.get('acceptance_test_spec')
    if acceptance_test_spec is not None and not _is_dict(acceptance_test_spec):
        acceptance_test_spec = None

    # Derive domain fields deterministically from game_idea
    idea_normalized = game_idea.strip().lower()
    idea_hash = _stable_hash(idea_normalized)

    # Title derivation: first meaningful phrase, capped length
    title_candidates = [seg.strip() for seg in idea_normalized.replace(';', ',').split(',') if seg.strip()]
    title = title_candidates[0] if title_candidates else 'untitled game'
    title = title[:60]

    # Genre inference from keywords
    genre_keywords = {
        'pong': 'arcade',
        'breakout': 'arcade',
        'snake': 'arcade',
        'tetris': 'puzzle',
        'platformer': 'platformer',
        'rpg': 'role-playing',
        'shooter': 'shooter',
        'racing': 'racing',
        'puzzle': 'puzzle',
        'strategy': 'strategy',
        'simulation': 'simulation',
        'adventure': 'adventure',
    }
    genre = 'arcade'
    for keyword, mapped_genre in genre_keywords.items():
        if keyword in idea_normalized:
            genre = mapped_genre
            break

    # Core mechanics from idea text
    mechanics = []
    mechanic_keywords = {
        'paddle': 'paddle movement',
        'ball': 'ball physics',
        'score': 'scoring system',
        'jump': 'jumping',
        'shoot': 'shooting',
        'race': 'racing',
        'match': 'match-3',
        'build': 'building',
        'explore': 'exploration',
        'fight': 'combat',
    }
    for keyword, mechanic in mechanic_keywords.items():
        if keyword in idea_normalized:
            mechanics.append(mechanic)
    if not mechanics:
        mechanics.append('core interaction')

    # Constraints for self-contained HTML5 Canvas games
    constraints = [
        'Single HTML file with inline CSS and JavaScript',
        'HTML5 Canvas rendering (2D context)',
        'No external dependencies or network requests',
        'Keyboard and/or mouse/touch input support',
        'Responsive canvas within viewport bounds',
        'Deterministic game loop using requestAnimationFrame',
    ]

    # Acceptance criteria derived from spec or defaults
    acceptance_criteria = []
    if _is_dict(acceptance_test_spec):
        checks = acceptance_test_spec.get('checks', [])
        if _is_list(checks):
            for check in checks:
                if _nonempty_str(check):
                    acceptance_criteria.append(check.strip())
    if not acceptance_criteria:
        acceptance_criteria = [
            'Canvas element exists and is visible',
            'Game initializes without errors',
            'Primary game object is rendered',
            'User input affects game state',
            'Game loop runs continuously',
        ]

    # Stage rules derived from idea and upstream artifacts
    stage_rules = {
        'canvas_required': True,
        'inline_javascript_required': True,
        'external_assets_forbidden': True,
        'input_handling_required': True,
        'score_tracking_optional': 'score' in idea_normalized or 'scoring' in idea_normalized,
    }

    # Preserve any stage1_gdd-like artifact from handoffs if present
    preserved_artifacts = {}
    for key, value in upstream_artifacts.items():
        if key in ('stage1_gdd', 'gdd', 'game_design_document'):
            preserved_artifacts[key] = value

    # Compose deterministic design artifact
    design = {
        'title': title,
        'genre': genre,
        'game_idea': game_idea.strip(),
        'idea_hash': idea_hash,
        'core_mechanics': mechanics,
        'constraints': constraints,
        'acceptance_criteria': acceptance_criteria,
        'stage_rules': stage_rules,
        'upstream_handoffs': list(upstream_artifacts.keys()),
        'preserved_artifacts': preserved_artifacts,
        'output_format': 'self_contained_html5_canvas',
    }

    return design
