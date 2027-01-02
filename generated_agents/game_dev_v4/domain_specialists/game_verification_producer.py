from __future__ import annotations

def game_verification_producer(ctx):
    import re
    import json

    def _is_dict(value):
        return isinstance(value, dict)

    def _is_str(value):
        return isinstance(value, str)

    def _is_nonempty_str(value):
        return _is_str(value) and len(value) > 0

    def _extract_check_names(spec):
        if not _is_dict(spec):
            return []
        checks = spec.get('checks')
        if not isinstance(checks, list):
            return []
        names = []
        for item in checks:
            if _is_str(item) and len(item) > 0:
                names.append(item)
        return names

    def _find_canvas_ids(html_text):
        if not _is_str(html_text):
            return []
        pattern = r'<canvas\b[^>]*?\bid\s*=\s*["\']([^"\']+)["\']'
        return re.findall(pattern, html_text, flags=re.IGNORECASE)

    def _find_script_contents(html_text):
        if not _is_str(html_text):
            return []
        pattern = r'<script\b[^>]*>(.*?)</script>'
        return re.findall(pattern, html_text, flags=re.IGNORECASE | re.DOTALL)

    def _has_canvas_element(html_text):
        if not _is_str(html_text):
            return False
        return bool(re.search(r'<canvas\b', html_text, flags=re.IGNORECASE))

    def _has_inline_script(html_text):
        if not _is_str(html_text):
            return False
        return bool(re.search(r'<script\b[^>]*>.*?</script>', html_text, flags=re.IGNORECASE | re.DOTALL))

    def _keyword_present(html_text, keyword):
        if not _is_str(html_text) or not _is_nonempty_str(keyword):
            return False
        return keyword.lower() in html_text.lower()

    def _count_occurrences(html_text, keyword):
        if not _is_str(html_text) or not _is_nonempty_str(keyword):
            return 0
        return html_text.lower().count(keyword.lower())

    def _extract_attribute_values(html_text, tag, attribute):
        if not _is_str(html_text):
            return []
        pattern = r'<' + re.escape(tag) + r'\b[^>]*?' + re.escape(attribute) + r'\s*=\s*["\']([^"\']+)["\']'
        return re.findall(pattern, html_text, flags=re.IGNORECASE)

    checks = {}
    evidence = {}

    try:
        game_idea = ctx['game_idea']
    except (KeyError, TypeError):
        return {'generation_failed': True, 'failure_reason': "Missing required input: ctx['game_idea']"}

    if not _is_nonempty_str(game_idea):
        return {'generation_failed': True, 'failure_reason': "ctx['game_idea'] must be a non-empty string"}

    try:
        handoffs = ctx['handoffs']
    except (KeyError, TypeError):
        return {'generation_failed': True, 'failure_reason': "Missing required input: ctx['handoffs']"}

    if not _is_dict(handoffs):
        return {'generation_failed': True, 'failure_reason': "ctx['handoffs'] must be a dict"}

    required_role_keys = ['design', 'architecture', 'art', 'coding', 'integration']
    for role_key in required_role_keys:
        if role_key not in handoffs:
            return {'generation_failed': True, 'failure_reason': f"Missing upstream role result: {role_key}"}
        if not _is_dict(handoffs[role_key]):
            return {'generation_failed': True, 'failure_reason': f"Upstream role result '{role_key}' is not a dict"}

    try:
        integration_result = handoffs['integration']
        html = integration_result['playable_html']
    except (KeyError, TypeError):
        return {'generation_failed': True, 'failure_reason': "Missing integration.playable_html"}

    if not _is_str(html):
        return {'generation_failed': True, 'failure_reason': "integration.playable_html must be a string"}

    acceptance_test_spec = ctx.get('acceptance_test_spec')
    check_names = _extract_check_names(acceptance_test_spec)

    if not check_names:
        evidence['spec_status'] = 'No acceptance_test_spec checks provided; performing baseline structural verification only.'
        check_names = ['canvas_exists', 'inline_script_exists']

    for check_name in check_names:
        if not _is_nonempty_str(check_name):
            continue

        if check_name == 'canvas_exists':
            result = _has_canvas_element(html)
            checks[check_name] = bool(result)
            evidence[check_name] = f"canvas element present: {result}; canvas IDs found: {_find_canvas_ids(html)}"

        elif check_name == 'inline_script_exists':
            result = _has_inline_script(html)
            checks[check_name] = bool(result)
            evidence[check_name] = f"inline script block present: {result}; script blocks found: {len(_find_script_contents(html))}"

        elif check_name == 'paddle_moves':
            result = _keyword_present(html, 'paddle') and _keyword_present(html, 'move')
            checks[check_name] = bool(result)
            evidence[check_name] = f"keyword 'paddle' count: {_count_occurrences(html, 'paddle')}; keyword 'move' count: {_count_occurrences(html, 'move')}; heuristic match: {result}"

        elif check_name == 'ball_bounces':
            result = _keyword_present(html, 'ball') and (_keyword_present(html, 'bounce') or _keyword_present(html, 'reflect') or _keyword_present(html, 'wall'))
            checks[check_name] = bool(result)
            evidence[check_name] = f"keyword 'ball' count: {_count_occurrences(html, 'ball')}; bounce-related keywords present: {result}"

        elif check_name == 'score_increments':
            result = _keyword_present(html, 'score') and (_keyword_present(html, 'increment') or _keyword_present(html, '++') or _keyword_present(html, '+='))
            checks[check_name] = bool(result)
            evidence[check_name] = f"keyword 'score' count: {_count_occurrences(html, 'score')}; increment patterns present: {result}"

        elif check_name == 'self_contained_html':
            result = _has_canvas_element(html) and _has_inline_script(html) and not _keyword_present(html, '<script src=')
            checks[check_name] = bool(result)
            evidence[check_name] = f"canvas: {_has_canvas_element(html)}, inline script: {_has_inline_script(html)}, no external script src: {not _keyword_present(html, '<script src=')}"

        elif check_name == 'no_external_dependencies':
            result = not _keyword_present(html, '<script src=') and not _keyword_present(html, '<link rel="stylesheet"')
            checks[check_name] = bool(result)
            evidence[check_name] = f"external script src present: {_keyword_present(html, '<script src=')}; external stylesheet present: {_keyword_present(html, '<link rel=\"stylesheet\"')}"

        else:
            checks[check_name] = False
            evidence[check_name] = f"Unrecognized check name: {check_name}; no verification logic available"

    if not checks:
        checks['baseline_structure'] = bool(_has_canvas_element(html) and _has_inline_script(html))
        evidence['baseline_structure'] = f"canvas: {_has_canvas_element(html)}, inline script: {_has_inline_script(html)}"

    evidence['html_length'] = len(html)
    evidence['canvas_ids'] = _find_canvas_ids(html)
    evidence['script_block_count'] = len(_find_script_contents(html))

    return {'checks': checks, 'evidence': evidence}
