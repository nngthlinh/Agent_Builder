from __future__ import annotations

def game_domain_qa_producer(ctx):
    """Domain QA agent: compare integrated output with user intent and domain invariants.

    Returns a dict with keys:
      - checks: nonempty flat mapping of check names to booleans
      - evidence: dict with supporting details
    """
    import json

    checks = {}
    evidence = {}

    def _get(obj, *path, default=None):
        cur = obj
        for p in path:
            if not isinstance(cur, dict):
                return default
            cur = cur.get(p, default)
            if cur is default and p not in (cur or {}):
                pass
        return cur

    try:
        handoffs = ctx.get('handoffs') if isinstance(ctx, dict) else None
        integration = handoffs.get('integration') if isinstance(handoffs, dict) else None
        game_idea = ctx.get('game_idea') if isinstance(ctx, dict) else None
        acceptance_test_spec = ctx.get('acceptance_test_spec') if isinstance(ctx, dict) else None

        if not isinstance(game_idea, str) or not game_idea.strip():
            checks['input_valid'] = False
            evidence['reason'] = 'missing or empty game_idea'
            return {'checks': checks, 'evidence': evidence}

        if not isinstance(integration, dict):
            checks['integration_present'] = False
            evidence['reason'] = 'missing integration artifact'
            return {'checks': checks, 'evidence': evidence}

        playable_html = integration.get('playable_html')
        design = integration.get('design')
        architecture = integration.get('architecture')
        art = integration.get('art')

        # Domain invariant: self-contained HTML5 Canvas game document
        checks['canvas_exists'] = isinstance(playable_html, str) and '<canvas' in playable_html and len(playable_html) > 0
        checks['design_is_dict'] = isinstance(design, dict) and len(design) > 0
        checks['architecture_is_dict'] = isinstance(architecture, dict) and len(architecture) > 0
        checks['art_is_dict'] = isinstance(art, dict) and len(art) > 0

        # Adversarial scenario: acceptance checks must be reflected in the game mechanics
        expected_checks = []
        if isinstance(acceptance_test_spec, dict):
            expected_checks = acceptance_test_spec.get('checks', []) or []

        html_lower = (playable_html or '').lower()
        checks['paddle_moves'] = ('paddle' in html_lower and ('keydown' in html_lower or 'keyup' in html_lower or 'mousemove' in html_lower))
        checks['ball_bounces'] = ('bounce' in html_lower or 'reflect' in html_lower or 'velocity' in html_lower or 'dy' in html_lower)
        checks['score_increments'] = ('score' in html_lower and ('++' in html_lower or '+=' in html_lower or 'score +' in html_lower))

        # All acceptance checks must pass for domain QA to consider the game valid
        all_acceptance_passed = all(checks.get(c, False) for c in expected_checks) if expected_checks else True
        checks['acceptance_spec_satisfied'] = bool(all_acceptance_passed)

        # Overall domain QA verdict
        checks['domain_qa_passed'] = all(
            checks.get(k, False) for k in [
                'canvas_exists', 'design_is_dict', 'architecture_is_dict', 'art_is_dict',
                'paddle_moves', 'ball_bounces', 'score_increments', 'acceptance_spec_satisfied'
            ]
        )

        evidence['game_idea'] = game_idea
        evidence['expected_checks'] = expected_checks
        evidence['html_length'] = len(playable_html) if isinstance(playable_html, str) else 0
        evidence['has_canvas_tag'] = '<canvas' in (playable_html or '')
        evidence['checks_evaluated'] = list(checks.keys())

    except Exception as exc:  # noqa: BLE001
        checks['domain_qa_passed'] = False
        evidence['error'] = str(exc)

    if not checks:
        checks['domain_qa_passed'] = False
        evidence['reason'] = 'no checks produced'

    return {'checks': checks, 'evidence': evidence}
