from __future__ import annotations

def game_verification_producer(ctx):
    import re

    def _is_dict(value):
        return isinstance(value, dict)

    def _is_str(value):
        return isinstance(value, str)

    def _get_nested(d, *keys):
        current = d
        for key in keys:
            if not _is_dict(current) or key not in current:
                return None
            current = current[key]
        return current

    def _extract_html_from_artifact(artifact):
        if not _is_dict(artifact):
            return None
        html = artifact.get('html') or artifact.get('content') or artifact.get('file_content')
        if _is_str(html) and html.strip():
            return html
        files = artifact.get('files') or artifact.get('artifacts')
        if _is_dict(files):
            for file_info in files.values():
                if _is_dict(file_info):
                    content = file_info.get('content') or file_info.get('html') or file_info.get('file_content')
                    if _is_str(content) and content.strip():
                        return content
        return None

    def _has_canvas_element(html):
        if not _is_str(html):
            return False
        return bool(re.search(r'<canvas\b[^>]*>', html, re.IGNORECASE))

    def _has_script_tag(html):
        if not _is_str(html):
            return False
        return bool(re.search(r'<script\b[^>]*>', html, re.IGNORECASE))

    def _has_inline_javascript(html):
        if not _is_str(html):
            return False
        return bool(re.search(r'<script[^>]*>[\s\S]*?</script>', html, re.IGNORECASE))

    def _extract_script_contents(html):
        if not _is_str(html):
            return []
        return re.findall(r'<script[^>]*>([\s\S]*?)</script>', html, re.IGNORECASE)

    def _has_canvas_api_usage(scripts):
        canvas_patterns = [
            r'getContext\s*\(',
            r'HTMLCanvasElement',
            r'querySelector\s*\(\s*["\']canvas',
            r'getElementById\s*\(\s*["\'][^"\']*canvas',
        ]
        combined = '\n'.join(scripts)
        return any(bool(re.search(pattern, combined, re.IGNORECASE)) for pattern in canvas_patterns)

    def _has_game_loop(scripts):
        patterns = [
            r'requestAnimationFrame',
            r'setInterval\s*\(',
            r'setTimeout\s*\(',
            r'while\s*\([^)]*\)\s*\{',
        ]
        combined = '\n'.join(scripts)
        return any(bool(re.search(pattern, combined, re.IGNORECASE)) for pattern in patterns)

    def _has_input_handling(scripts):
        patterns = [
            r'addEventListener\s*\(\s*["\'](keydown|keyup|keypress|mousedown|mouseup|mousemove|click|touchstart|touchend|pointerdown|pointerup)',
            r'onkeydown\s*=',
            r'onkeyup\s*=',
            r'onmousedown\s*=',
            r'onclick\s*=',
        ]
        combined = '\n'.join(scripts)
        return any(bool(re.search(pattern, combined, re.IGNORECASE)) for pattern in patterns)

    def _has_rendering(scripts):
        patterns = [
            r'\.fillRect\s*\(',
            r'\.drawImage\s*\(',
            r'\.clearRect\s*\(',
            r'\.beginPath\s*\(',
            r'\.stroke\s*\(',
            r'\.fill\s*\(',
        ]
        combined = '\n'.join(scripts)
        return any(bool(re.search(pattern, combined, re.IGNORECASE)) for pattern in patterns)

    def _has_state_management(scripts):
        patterns = [
            r'\blet\s+\w+\s*=',
            r'\bconst\s+\w+\s*=',
            r'\bvar\s+\w+\s*=',
            r'\{\s*[\w\s,]+\s*:\s*[^}]+\s*\}',  # object literal
        ]
        combined = '\n'.join(scripts)
        return any(bool(re.search(pattern, combined, re.IGNORECASE)) for pattern in patterns)

    def _evaluate_acceptance_tests(html, scripts, spec):
        if not _is_dict(spec):
            return {}, {}
        checks = {}
        evidence = {}
        test_cases = spec.get('test_cases') or spec.get('tests') or []
        if not isinstance(test_cases, list):
            test_cases = [test_cases]
        combined_code = (html or '') + '\n' + '\n'.join(scripts or [])
        for i, test_case in enumerate(test_cases):
            if not _is_dict(test_case):
                continue
            test_name = test_case.get('name') or test_case.get('id') or f'test_{i}'
            required_elements = test_case.get('required_elements') or []
            required_patterns = test_case.get('required_patterns') or []
            forbidden_patterns = test_case.get('forbidden_patterns') or []
            min_script_length = test_case.get('min_script_length')
            max_script_length = test_case.get('max_script_length')
            passed = True
            details = []
            for elem in required_elements:
                if _is_str(elem) and elem not in combined_code:
                    passed = False
                    details.append(f'missing required element: {elem}')
            for pattern in required_patterns:
                if _is_str(pattern) and not re.search(pattern, combined_code, re.IGNORECASE):
                    passed = False
                    details.append(f'missing required pattern: {pattern}')
            for pattern in forbidden_patterns:
                if _is_str(pattern) and re.search(pattern, combined_code, re.IGNORECASE):
                    passed = False
                    details.append(f'contains forbidden pattern: {pattern}')
            if min_script_length is not None:
                total_js = sum(len(s) for s in (scripts or []))
                if total_js < min_script_length:
                    passed = False
                    details.append(f'script length {total_js} below minimum {min_script_length}')
            if max_script_length is not None:
                total_js = sum(len(s) for s in (scripts or []))
                if total_js > max_script_length:
                    passed = False
                    details.append(f'script length {total_js} exceeds maximum {max_script_length}')
            checks[f'acceptance_{test_name}'] = passed
            evidence[f'acceptance_{test_name}'] = '; '.join(details) if details else 'all acceptance criteria met'
        return checks, evidence

    checks = {}
    evidence = {}

    game_idea = ctx.get('game_idea')
    if not game_idea:
        return {'checks': {'generation_failed': True}, 'evidence': {'failure_reason': 'missing game_idea in ctx'}}

    handoffs = ctx.get('handoffs')
    if not _is_dict(handoffs):
        return {'checks': {'generation_failed': True}, 'evidence': {'failure_reason': 'missing handoffs in ctx'}}

    integration = _get_nested(handoffs, 'integration')
    if not _is_dict(integration):
        return {'checks': {'generation_failed': True}, 'evidence': {'failure_reason': 'missing integration artifact in handoffs'}}

    html = _extract_html_from_artifact(integration)
    if not html:
        return {'checks': {'generation_failed': True}, 'evidence': {'failure_reason': 'no HTML content found in integration artifact'}}

    scripts = _extract_script_contents(html)

    checks['has_html_structure'] = bool(html.strip())
    evidence['has_html_structure'] = f'HTML content length: {len(html)} characters'

    checks['has_canvas_element'] = _has_canvas_element(html)
    evidence['has_canvas_element'] = 'canvas element found in HTML' if _has_canvas_element(html) else 'no canvas element found'

    checks['has_script_tag'] = _has_script_tag(html)
    evidence['has_script_tag'] = 'script tag found in HTML' if _has_script_tag(html) else 'no script tag found'

    checks['has_inline_javascript'] = _has_inline_javascript(html)
    evidence['has_inline_javascript'] = 'inline JavaScript found' if _has_inline_javascript(html) else 'no inline JavaScript found'

    checks['uses_canvas_api'] = _has_canvas_api_usage(scripts)
    evidence['uses_canvas_api'] = 'Canvas API usage detected in scripts' if _has_canvas_api_usage(scripts) else 'no Canvas API usage detected'

    checks['has_game_loop'] = _has_game_loop(scripts)
    evidence['has_game_loop'] = 'game loop mechanism detected' if _has_game_loop(scripts) else 'no game loop mechanism detected'

    checks['has_input_handling'] = _has_input_handling(scripts)
    evidence['has_input_handling'] = 'input event handling detected' if _has_input_handling(scripts) else 'no input event handling detected'

    checks['has_rendering_code'] = _has_rendering(scripts)
    evidence['has_rendering_code'] = 'canvas rendering operations detected' if _has_rendering(scripts) else 'no canvas rendering operations detected'

    checks['has_state_management'] = _has_state_management(scripts)
    evidence['has_state_management'] = 'game state variables detected' if _has_state_management(scripts) else 'no game state variables detected'

    acceptance_spec = ctx.get('acceptance_test_spec')
    if acceptance_spec:
        acc_checks, acc_evidence = _evaluate_acceptance_tests(html, scripts, acceptance_spec)
        checks.update(acc_checks)
        evidence.update(acc_evidence)

    all_passed = all(checks.values()) if checks else False
    checks['all_checks_passed'] = all_passed
    evidence['all_checks_passed'] = 'all verification checks passed' if all_passed else 'some verification checks failed'

    return {'checks': checks, 'evidence': evidence}
