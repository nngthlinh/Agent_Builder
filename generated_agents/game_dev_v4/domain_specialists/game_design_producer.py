from __future__ import annotations

def game_design_producer(ctx):
    """Design domain rules, constraints, and acceptance criteria for an HTML5 Canvas game.

    Reads ctx['game_idea'] (plain text str) and optional ctx['acceptance_test_spec'] (dict),
    plus upstream handoffs from ctx['handoffs']. Returns a direct, nonempty dict of design
    fields. Never wraps in a 'design' key. Deterministic output for identical input.
    """
    import json

    def _is_dict(value):
        return isinstance(value, dict)

    def _is_str(value):
        return isinstance(value, str)

    def _is_list(value):
        return isinstance(value, list)

    def _safe_json_dumps(obj):
        return json.dumps(obj, sort_keys=True, separators=(',', ':'))

    # Validate required input contract
    if not _is_dict(ctx):
        return {'generation_failed': True, 'failure_reason': 'ctx must be a dict'}

    game_idea = ctx.get('game_idea')
    if not _is_str(game_idea) or not game_idea.strip():
        return {'generation_failed': True, 'failure_reason': "ctx['game_idea'] must be a non-empty str"}

    # Read upstream handoffs
    handoffs = ctx.get('handoffs')
    if not _is_dict(handoffs):
        handoffs = {}

    # Optional acceptance test spec
    acceptance_test_spec = ctx.get('acceptance_test_spec')
    if acceptance_test_spec is None:
        acceptance_test_spec = {}
    if not _is_dict(acceptance_test_spec):
        acceptance_test_spec = {}

    # Derive a stable, slug-like identifier from the game idea for namespacing
    idea_normalized = game_idea.strip().lower()
    idea_slug = ''.join(ch if ch.isalnum() else '-' for ch in idea_normalized)
    idea_slug = '-'.join(part for part in idea_slug.split('-') if part)[:60] or 'game'

    # Deterministic genre/theme inference from plain text keywords
    idea_lower = idea_normalized
    genre = 'arcade'
    theme = 'abstract'
    mechanics = []

    keyword_map = [
        (['pong', 'paddle', 'ball'], 'pong', 'retro sports', ['paddle_movement', 'ball_physics', 'scoring']),
        (['breakout', 'brick', 'block'], 'breakout', 'retro arcade', ['paddle_movement', 'ball_physics', 'brick_destruction', 'scoring']),
        (['snake'], 'snake', 'retro arcade', ['snake_movement', 'food_consumption', 'growth', 'collision']),
        (['tetris', 'block', 'falling'], 'puzzle', 'falling blocks', ['piece_rotation', 'line_clearing', 'stacking']),
        (['shooter', 'shoot', 'alien', 'invader'], 'shooter', 'space', ['player_movement', 'projectile_firing', 'enemy_spawning', 'collision']),
        (['platformer', 'jump', 'mario'], 'platformer', 'side-scrolling', ['player_movement', 'jumping', 'platform_collision', 'enemy_avoidance']),
        (['racing', 'car', 'drive'], 'racing', 'top-down', ['vehicle_movement', 'track_boundaries', 'lap_counting']),
        (['rpg', 'role', 'quest'], 'rpg', 'fantasy', ['character_movement', 'dialogue', 'inventory', 'combat']),
        (['puzzle', 'match', 'tile'], 'puzzle', 'abstract', ['tile_matching', 'board_manipulation', 'scoring']),
        (['card', 'poker', 'solitaire'], 'card', 'tabletop', ['card_dealing', 'hand_management', 'turn_taking']),
    ]

    for keywords, inferred_genre, inferred_theme, inferred_mechanics in keyword_map:
        if any(kw in idea_lower for kw in keywords):
            genre = inferred_genre
            theme = inferred_theme
            mechanics = list(inferred_mechanics)
            break

    # Domain rules derived from game idea and genre
    canvas_width = 800
    canvas_height = 600
    target_fps = 60
    fixed_timestep = 1.0 / target_fps

    rules = {
        'canvas': {'width': canvas_width, 'height': canvas_height},
        'timestep': fixed_timestep,
        'fps': target_fps,
        'input': ['keyboard', 'mouse', 'touch'],
        'rendering': 'html5_canvas_2d',
        'state_machine': ['boot', 'title', 'playing', 'paused', 'game_over'],
        'persistence': 'local_storage',
    }

    # Constraints
    constraints = {
        'single_file': True,
        'inline_javascript': True,
        'no_external_assets': True,
        'responsive': False,
        'accessibility': ['keyboard_navigation', 'aria_labels'],
        'max_file_size_kb': 256,
    }

    # Acceptance criteria derived from acceptance_test_spec when present
    acceptance_checks = []
    spec_checks = acceptance_test_spec.get('checks')
    if _is_list(spec_checks):
        for check in spec_checks:
            if _is_str(check) and check.strip():
                acceptance_checks.append(check.strip())

    # Default acceptance criteria if none supplied
    if not acceptance_checks:
        acceptance_checks = [
            'canvas_exists',
            'game_loads_without_errors',
            'title_screen_visible',
            'gameplay_starts_on_input',
            'core_mechanic_functions',
            'score_or_progress_tracked',
            'game_over_state_reachable',
            'restart_available',
        ]

    # Append genre-specific default checks
    if 'scoring' in mechanics and 'score_increments' not in acceptance_checks:
        acceptance_checks.append('score_increments')
    if 'paddle_movement' in mechanics and 'paddle_moves' not in acceptance_checks:
        acceptance_checks.append('paddle_moves')
    if 'ball_physics' in mechanics and 'ball_bounces' not in acceptance_checks:
        acceptance_checks.append('ball_bounces')

    # Build design artifact (direct, nonempty dict, no wrapper key)
    design = {
        'game_idea': game_idea.strip(),
        'idea_slug': idea_slug,
        'genre': genre,
        'theme': theme,
        'mechanics': mechanics,
        'rules': rules,
        'constraints': constraints,
        'acceptance_criteria': acceptance_checks,
        'handoffs_referenced': sorted(handoffs.keys()),
        'design_version': '1.0.0',
    }

    # Determinism check: ensure output is JSON-serializable and stable
    try:
        _safe_json_dumps(design)
    except (TypeError, ValueError):
        return {'generation_failed': True, 'failure_reason': 'design artifact is not JSON-serializable'}

    if not design:
        return {'generation_failed': True, 'failure_reason': 'design artifact is empty'}

    return design
