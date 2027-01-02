from __future__ import annotations

def game_verification_producer(ctx):
    import re

    def _has_velocity_reversal(html_text):
        patterns = [
            r'\*\s*-\s*1',
            r'Math\.abs\b',
            r'-Math\.abs\b',
            r'velocity\s*[+\-*/]\s*-?\s*\d',
            r'speed\s*[+\-*/]\s*-?\s*\d',
            r'dx\s*[+\-*/]\s*-?\s*\d',
            r'dy\s*[+\-*/]\s*-?\s*\d',
            r'ballDX\s*[+\-*/]\s*-?\s*\d',
            r'ballDY\s*[+\-*/]\s*-?\s*\d',
            r'vx\s*[+\-*/]\s*-?\s*\d',
            r'vy\s*[+\-*/]\s*-?\s*\d',
        ]
        for pat in patterns:
            if re.search(pat, html_text, flags=re.IGNORECASE):
                return True
        return False

    checks = {}
    evidence = {}

    try:
        game_idea = ctx['game_idea']
    except (KeyError, TypeError):
        return {'generation_failed': True, 'failure_reason': "Missing required input: ctx['game_idea']"}

    if not isinstance(game_idea, str) or not game_idea.strip():
        return {'generation_failed': True, 'failure_reason': "ctx['game_idea'] must be a non-empty string"}

    try:
        handoffs = ctx['handoffs']
    except (KeyError, TypeError):
        return {'generation_failed': True, 'failure_reason': "Missing required input: ctx['handoffs']"}

    if not isinstance(handoffs, dict):
        return {'generation_failed': True, 'failure_reason': "ctx['handoffs'] must be a dict"}

    integration = handoffs.get('integration')
    if not isinstance(integration, dict):
        return {'generation_failed': True, 'failure_reason': "Missing upstream artifact: handoffs['integration']"}

    html = integration.get('playable_html')
    if not isinstance(html, str) or not html.strip():
        return {'generation_failed': True, 'failure_reason': "Missing or empty playable_html from integration"}

    acceptance_test_spec = ctx.get('acceptance_test_spec')
    if acceptance_test_spec is not None and not isinstance(acceptance_test_spec, dict):
        acceptance_test_spec = None

    requested_checks = []
    if acceptance_test_spec:
        spec_checks = acceptance_test_spec.get('checks')
        if isinstance(spec_checks, list):
            requested_checks = [c for c in spec_checks if isinstance(c, str)]

    quality_criteria = ctx.get('quality_criteria')
    if not isinstance(quality_criteria, list):
        quality_criteria = []

    relevant_rules = []
    for rule in quality_criteria:
        if not isinstance(rule, dict):
            continue
        roles = rule.get('roles')
        if isinstance(roles, list) and 'verification' in roles:
            relevant_rules.append(rule)

    structural = ctx['structural_checks']
    for name, result in structural.items():
        checks[name] = result['passed']
        evidence[name] = result['detail']
    if 'canvas_exists' in requested_checks:
        count = len(re.findall(r'<canvas\b', html, flags=re.IGNORECASE))
        checks['canvas_exists'] = count > 0
        evidence['canvas_exists'] = f'Found {count} canvas element(s)'

    # Check: paddle moves (input event handling) - structural only
    if requested_checks and 'paddle_moves' in requested_checks:
        has_input = bool(re.search(r'keydown|keyup|keypress|pointerdown|touchstart|mousemove', html, flags=re.IGNORECASE))
        checks['paddle_moves'] = has_input
        evidence['paddle_moves'] = 'Input event listeners detected (structural only)' if has_input else 'No input event listeners found in HTML'

    # Check: ball bounces (velocity reversal / collision logic) - structural only
    if requested_checks and 'ball_bounces' in requested_checks:
        has_bounce_logic = _has_velocity_reversal(html)
        checks['ball_bounces'] = has_bounce_logic
        evidence['ball_bounces'] = 'Velocity reversal or collision logic detected (structural only)' if has_bounce_logic else 'No velocity reversal or collision logic detected'

    # Manual checks are review instructions; record as limitation, not pass/fail
    manual_rules = [r for r in relevant_rules if r.get('verification') == 'manual']
    if manual_rules:
        evidence['manual_review_required'] = [r.get('id', 'unknown') for r in manual_rules]

    # External execution limitation
    evidence['external_execution'] = 'Not available in offline verification; gameplay execution is external'

    return {'checks': checks, 'evidence': evidence}
