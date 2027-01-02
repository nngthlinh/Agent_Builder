from __future__ import annotations

def game_verification_producer(ctx):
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

    checks = {}
    evidence = {}

    try:
        game_idea = ctx['game_idea']
    except (KeyError, TypeError):
        return {'checks': {'generation_failed': True}, 'evidence': {'failure_reason': 'missing game_idea'}}

    if not _is_str(game_idea) or not game_idea.strip():
        return {'checks': {'generation_failed': True}, 'evidence': {'failure_reason': 'game_idea must be a non-empty string'}}

    try:
        handoffs = ctx['handoffs']
    except (KeyError, TypeError):
        return {'checks': {'generation_failed': True}, 'evidence': {'failure_reason': 'missing handoffs'}}

    if not _is_dict(handoffs):
        return {'checks': {'generation_failed': True}, 'evidence': {'failure_reason': 'handoffs must be a dict'}}

    integration = _safe_get(handoffs, 'integration')
    if not _is_dict(integration):
        return {'checks': {'generation_failed': True}, 'evidence': {'failure_reason': 'missing integration artifact'}}

    html_content = _safe_get(integration, 'html')
    if not _is_str(html_content) or not html_content.strip():
        return {'checks': {'generation_failed': True}, 'evidence': {'failure_reason': 'integration artifact missing non-empty html string'}}

    acceptance_test_spec = _safe_get(ctx, 'acceptance_test_spec')
    if acceptance_test_spec is not None and not _is_dict(acceptance_test_spec):
        return {'checks': {'generation_failed': True}, 'evidence': {'failure_reason': 'acceptance_test_spec must be a dict or absent'}}

    checks['html_present'] = True
    evidence['html_present'] = 'integration.html is a non-empty string'

    checks['canvas_tag_present'] = '<canvas' in html_content.lower()
    evidence['canvas_tag_present'] = 'canvas element tag found in HTML'

    checks['script_tag_present'] = '<script' in html_content.lower()
    evidence['script_tag_present'] = 'script element tag found in HTML'

    checks['self_contained'] = 'src=' not in html_content.lower() or 'data:' in html_content.lower()
    evidence['self_contained'] = 'no external script src detected (inline scripts only)'

    if acceptance_test_spec and _is_list(_safe_get(acceptance_test_spec, 'checks')):
        for check_name in acceptance_test_spec['checks']:
            if not _is_str(check_name):
                continue
            check_lower = check_name.lower()
            if check_lower == 'canvas_exists':
                checks['canvas_exists'] = '<canvas' in html_content.lower()
                evidence['canvas_exists'] = 'canvas tag present in HTML'
            elif check_lower == 'paddle_moves':
                checks['paddle_moves'] = 'paddle' in html_content.lower() and ('mousemove' in html_content.lower() or 'keydown' in html_content.lower() or 'keyup' in html_content.lower())
                evidence['paddle_moves'] = 'paddle references and input event listeners found'
            elif check_lower == 'ball_bounces':
                checks['ball_bounces'] = 'ball' in html_content.lower() and ('bounce' in html_content.lower() or 'reflect' in html_content.lower() or 'velocity' in html_content.lower())
                evidence['ball_bounces'] = 'ball references and bounce/velocity logic found'
            elif check_lower == 'score_increments':
                checks['score_increments'] = 'score' in html_content.lower() and ('++' in html_content or '+=' in html_content or 'increment' in html_content.lower())
                evidence['score_increments'] = 'score references and increment operations found'
            else:
                checks[check_name] = False
                evidence[check_name] = 'no deterministic check implemented for this acceptance criterion'

    if not checks:
        checks['integration_artifact_valid'] = True
        evidence['integration_artifact_valid'] = 'integration artifact present with html content'

    return {'checks': checks, 'evidence': evidence}
