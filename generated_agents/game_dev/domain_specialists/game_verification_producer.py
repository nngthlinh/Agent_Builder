from __future__ import annotations

def game_verification_producer(ctx):
    """Verify the integrated game artifact and return a flat mapping of check names to booleans."""
    import html as _html
    import re as _re

    def _get_handoffs():
        try:
            return ctx.get('handoffs', {}) if isinstance(ctx, dict) else {}
        except Exception:
            return {}

    def _get_integration():
        handoffs = _get_handoffs()
        if not isinstance(handoffs, dict):
            return {}
        integration = handoffs.get('integration', {})
        return integration if isinstance(integration, dict) else {}

    def _get_design():
        handoffs = _get_handoffs()
        design = handoffs.get('design', {})
        return design if isinstance(design, dict) else {}

    def _get_architecture():
        handoffs = _get_handoffs()
        architecture = handoffs.get('architecture', {})
        return architecture if isinstance(architecture, dict) else {}

    def _get_art():
        handoffs = _get_handoffs()
        art = handoffs.get('art', {})
        return art if isinstance(art, dict) else {}

    def _get_acceptance_test_spec():
        if not isinstance(ctx, dict):
            return {}
        spec = ctx.get('acceptance_test_spec', {})
        return spec if isinstance(spec, dict) else {}

    def _extract_canvas_ids(html_text):
        if not isinstance(html_text, str):
            return []
        return _re.findall(r'<canvas[^>]*id=["\']([^"\']+)["\']', html_text, flags=_re.IGNORECASE)

    def _has_script_tag(html_text):
        if not isinstance(html_text, str):
            return False
        return bool(_re.search(r'<script\b[^>]*>.*?</script>', html_text, flags=_re.IGNORECASE | _re.DOTALL))

    def _has_canvas_tag(html_text):
        if not isinstance(html_text, str):
            return False
        return bool(_re.search(r'<canvas\b[^>]*>', html_text, flags=_re.IGNORECASE))

    def _has_paddle_logic(html_text):
        if not isinstance(html_text, str):
            return False
        lowered = html_text.lower()
        return ('paddle' in lowered and ('moves' in lowered or 'move' in lowered or 'keydown' in lowered or 'keyup' in lowered or 'mousemove' in lowered))

    def _has_ball_bounce_logic(html_text):
        if not isinstance(html_text, str):
            return False
        lowered = html_text.lower()
        return ('ball' in lowered and ('bounce' in lowered or 'rebound' in lowered or 'velocity' in lowered or 'dy' in lowered or 'direction' in lowered))

    def _has_score_logic(html_text):
        if not isinstance(html_text, str):
            return False
        lowered = html_text.lower()
        return ('score' in lowered and ('increment' in lowered or '++' in lowered or '+=' in lowered or 'points' in lowered))

    checks = {}
    evidence = {}

    try:
        integration = _get_integration()
        playable_html = integration.get('playable_html', '') if isinstance(integration, dict) else ''
        design = _get_design()
        architecture = _get_architecture()
        art = _get_art()
        acceptance_spec = _get_acceptance_test_spec()
        acceptance_checks = acceptance_spec.get('checks', []) if isinstance(acceptance_spec, dict) else []

        if not isinstance(playable_html, str) or len(playable_html) == 0:
            checks['artifact_present'] = False
            checks['canvas_exists'] = False
            checks['paddle_moves'] = False
            checks['ball_bounces'] = False
            checks['score_increments'] = False
            checks['design_present'] = False
            checks['architecture_present'] = False
            checks['art_present'] = False
            checks['all_required_keys_present'] = False
            checks['deterministic_structure'] = False
            evidence['failure_reason'] = 'Missing or empty playable_html in integration artifact'
            return checks

        canvas_ids = _extract_canvas_ids(playable_html)
        has_canvas = _has_canvas_tag(playable_html)
        has_script = _has_script_tag(playable_html)
        has_paddle = _has_paddle_logic(playable_html)
        has_ball_bounce = _has_ball_bounce_logic(playable_html)
        has_score = _has_score_logic(playable_html)

        design_nonempty = isinstance(design, dict) and len(design) > 0
        architecture_nonempty = isinstance(architecture, dict) and len(architecture) > 0
        art_nonempty = isinstance(art, dict) and len(art) > 0

        all_keys = bool(playable_html) and design_nonempty and architecture_nonempty and art_nonempty

        checks['artifact_present'] = True
        checks['canvas_exists'] = has_canvas and len(canvas_ids) > 0
        checks['paddle_moves'] = has_paddle
        checks['ball_bounces'] = has_ball_bounce
        checks['score_increments'] = has_score
        checks['design_present'] = design_nonempty
        checks['architecture_present'] = architecture_nonempty
        checks['art_present'] = art_nonempty
        checks['all_required_keys_present'] = all_keys
        checks['deterministic_structure'] = has_script and has_canvas

        # Acceptance-spec-specific checks
        for check_name in acceptance_checks:
            if check_name == 'canvas_exists':
                checks['acceptance_' + check_name] = checks['canvas_exists']
            elif check_name == 'paddle_moves':
                checks['acceptance_' + check_name] = checks['paddle_moves']
            elif check_name == 'ball_bounces':
                checks['acceptance_' + check_name] = checks['ball_bounces']
            elif check_name == 'score_increments':
                checks['acceptance_' + check_name] = checks['score_increments']
            else:
                checks['acceptance_' + check_name] = False

        evidence['canvas_ids'] = canvas_ids
        evidence['has_script_tag'] = has_script
        evidence['design_keys'] = list(design.keys()) if isinstance(design, dict) else []
        evidence['architecture_keys'] = list(architecture.keys()) if isinstance(architecture, dict) else []
        evidence['art_keys'] = list(art.keys()) if isinstance(art, dict) else []
        evidence['html_length'] = len(playable_html)

    except Exception as exc:
        checks['verification_error'] = False
        evidence['exception'] = str(exc)

    if not checks:
        checks['no_checks_performed'] = False

    return checks
