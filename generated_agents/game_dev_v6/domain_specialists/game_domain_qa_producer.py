from __future__ import annotations

def game_domain_qa_producer(ctx):
    import re

    def _is_str(v):
        return isinstance(v, str)

    def _is_dict(v):
        return isinstance(v, dict)

    def _is_list(v):
        return isinstance(v, list)

    def _extract_canvas_tags(html_text):
        return re.findall(r'<canvas\b[^>]*>', html_text, flags=re.IGNORECASE)

    def _extract_attr(tag_text, attr_name):
        m = re.search(r'\b' + re.escape(attr_name) + r'\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s>]+))', tag_text, flags=re.IGNORECASE)
        if not m:
            return None
        return m.group(1) if m.group(1) is not None else (m.group(2) if m.group(2) is not None else m.group(3))

    def _extract_style(tag_text):
        return _extract_attr(tag_text, 'style') or ''

    def _sanitize_check_name(name):
        return re.sub(r'[^a-z0-9_]', '_', name.lower())

    def _extract_script_bodies(html_text):
        bodies = []
        for m in re.finditer(r'<script\b[^>]*>(.*?)</script>', html_text, flags=re.IGNORECASE | re.DOTALL):
            bodies.append(m.group(1))
        return bodies

    def _has_velocity_reversal(js_text):
        patterns = [
            r'\*\s*-\s*1\b',
            r'Math\.abs\b',
            r'-\s*Math\.abs\b',
            r'=\s*-\s*[A-Za-z_$][A-Za-z0-9_$]*\b',
        ]
        return any(re.search(p, js_text) for p in patterns)

    def _has_keyboard_input(js_text):
        return bool(re.search(r'addEventListener\s*\(\s*["\']keydown["\']', js_text)) or bool(re.search(r'addEventListener\s*\(\s*["\']keyup["\']', js_text))

    def _has_collision_condition(js_text):
        return bool(re.search(r'&&', js_text)) and bool(re.search(r'(<=|>=|<|>)', js_text))

    checks = {}
    evidence = {}

    try:
        game_idea = ctx['game_idea']
    except (KeyError, TypeError):
        return {'generation_failed': True, 'failure_reason': "ctx['game_idea'] is missing"}

    if not _is_str(game_idea) or not game_idea.strip():
        return {'generation_failed': True, 'failure_reason': "ctx['game_idea'] must be a non-empty string"}

    try:
        handoffs = ctx['handoffs']
    except (KeyError, TypeError):
        return {'generation_failed': True, 'failure_reason': "ctx['handoffs'] is missing"}

    if not _is_dict(handoffs):
        return {'generation_failed': True, 'failure_reason': "ctx['handoffs'] must be a dict"}

    integration = handoffs.get('integration')
    if not _is_dict(integration):
        return {'generation_failed': True, 'failure_reason': "handoffs['integration'] is missing or not a dict"}

    html = integration.get('playable_html')
    if not _is_str(html):
        return {'generation_failed': True, 'failure_reason': "integration['playable_html'] is missing or not a string"}

    domain_knowledge = ctx.get('domain_knowledge')
    if not _is_list(domain_knowledge):
        domain_knowledge = []

    acceptance_test_spec = ctx.get('acceptance_test_spec')
    if acceptance_test_spec is not None and not _is_dict(acceptance_test_spec):
        acceptance_test_spec = None

    canvas_tags = _extract_canvas_tags(html)
    first_canvas_style = _extract_style(canvas_tags[0]) if canvas_tags else ''
    script_bodies = _extract_script_bodies(html)
    all_js = '\n'.join(script_bodies)
    lower_html = html.lower()

    structural = ctx['structural_checks']
    if 'canvas_edge_style' in structural:
        edge = structural['canvas_edge_style']
        checks['canvas_edge_style'] = edge['passed']
        evidence['canvas_edge_style'] = edge['detail']

    # Acceptance test spec checks: evaluate actual HTML only; behavior checks are structural only
    if acceptance_test_spec and _is_dict(acceptance_test_spec):
        spec_checks = acceptance_test_spec.get('checks')
        if _is_list(spec_checks):
            for check_name in spec_checks:
                if not _is_str(check_name) or not check_name.strip():
                    continue
                name = check_name.strip()
                name_l = name.lower()
                observed = None
                passed = None
                basis = 'actual_html_inspection'
                if name in structural:
                    checks[name] = structural[name]['passed']
                    evidence[name] = structural[name]['detail']
                    continue
                if name == 'canvas_exists':
                    observed = len(canvas_tags)
                    passed = observed > 0
                elif name == 'canvas_has_inline_style':
                    observed = bool(first_canvas_style)
                    passed = observed
                elif name == 'has_inline_script':
                    observed = bool(re.search(r'<script\b[^>]*>', html, flags=re.IGNORECASE))
                    passed = observed
                elif name == 'self_contained_html':
                    observed = bool(re.search(r'<html\b[^>]*>', html, flags=re.IGNORECASE) and re.search(r'</html>', html, flags=re.IGNORECASE))
                    passed = observed
                elif name_l == 'paddle_moves':
                    observed = _has_keyboard_input(all_js)
                    passed = bool(observed)
                    basis = 'structural_only_keyboard_input_not_gameplay_proof'
                elif name_l == 'ball_bounces':
                    observed = _has_velocity_reversal(all_js)
                    passed = bool(observed)
                    basis = 'structural_only_velocity_reversal_not_gameplay_proof'
                elif name_l == 'game_loop':
                    observed = bool(re.search(r'requestAnimationFrame\b', all_js)) or bool(re.search(r'setInterval\b', all_js))
                    passed = bool(observed)
                    basis = 'structural_only_loop_not_gameplay_proof'
                elif name_l == 'input_handling':
                    observed = _has_keyboard_input(all_js)
                    passed = bool(observed)
                    basis = 'structural_only_input_not_gameplay_proof'
                elif name_l == 'collision_detection':
                    observed = _has_collision_condition(all_js)
                    passed = bool(observed)
                    basis = 'structural_only_collision_not_gameplay_proof'
                else:
                    observed = name_l in lower_html
                    passed = bool(observed)
                checks[name] = bool(passed)
                evidence[name] = {'observed': observed, 'basis': basis}

    # Domain knowledge principles relevant to domain_qa
    for dk in domain_knowledge:
        if not _is_dict(dk):
            continue
        principle = dk.get('principle')
        avoid = dk.get('avoid')
        if not _is_str(principle) or not _is_str(avoid):
            continue
        avoid_terms = [t.strip() for t in avoid.split(',') if t.strip()]
        found = [t for t in avoid_terms if t.lower() in html.lower()]
        check_name = 'dk_avoid_' + _sanitize_check_name(str(dk.get('id', principle))[:40])
        checks[check_name] = len(found) == 0
        evidence[check_name] = {'principle': principle, 'avoid': avoid, 'found_in_html': found}

    return {'checks': checks, 'evidence': evidence}
