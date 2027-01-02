from __future__ import annotations

def game_domain_qa_producer(ctx):
    import json

    def _is_dict(value):
        return isinstance(value, dict)

    def _is_str(value):
        return isinstance(value, str)

    def _is_list(value):
        return isinstance(value, list)

    def _find_tag(html_text, tag_name):
        if not _is_str(html_text) or not _is_str(tag_name):
            return []
        lower = html_text.lower()
        open_tag = '<' + tag_name.lower()
        close_tag = '</' + tag_name.lower() + '>'
        results = []
        start = 0
        while True:
            idx = lower.find(open_tag, start)
            if idx == -1:
                break
            end_idx = lower.find('>', idx)
            if end_idx == -1:
                break
            results.append(html_text[idx:end_idx + 1])
            start = end_idx + 1
        return results

    def _find_attribute(html_text, attr_name):
        if not _is_str(html_text) or not _is_str(attr_name):
            return []
        lower = html_text.lower()
        attr_lower = attr_name.lower()
        results = []
        start = 0
        while True:
            idx = lower.find(attr_lower + '=', start)
            if idx == -1:
                break
            eq_idx = idx + len(attr_lower)
            if eq_idx < len(html_text) and html_text[eq_idx] in ('"', "'"):
                quote = html_text[eq_idx]
                end_quote = html_text.find(quote, eq_idx + 1)
                if end_quote == -1:
                    break
                results.append(html_text[eq_idx + 1:end_quote])
                start = end_quote + 1
            else:
                space_idx = len(html_text)
                for ch in (' ', '>', '\t', '\n', '\r'):
                    found = html_text.find(ch, eq_idx)
                    if found != -1 and found < space_idx:
                        space_idx = found
                if space_idx == len(html_text):
                    results.append(html_text[eq_idx:])
                    break
                results.append(html_text[eq_idx:space_idx])
                start = space_idx
        return results

    def _has_inline_script(html_text):
        if not _is_str(html_text):
            return False
        lower = html_text.lower()
        return '<script' in lower and '</script>' in lower

    def _has_canvas_element(html_text):
        if not _is_str(html_text):
            return False
        lower = html_text.lower()
        return ('<canvas' in lower and '</canvas>' in lower) or ('<canvas ' in lower and '/>' in lower)

    def _count_occurrences(html_text, substring):
        if not _is_str(html_text) or not _is_str(substring) or substring == '':
            return 0
        return html_text.lower().count(substring.lower())

    def _extract_script_content(html_text):
        if not _is_str(html_text):
            return ''
        lower = html_text.lower()
        start_tag = '<script'
        end_tag = '</script>'
        parts = []
        search_from = 0
        while True:
            start_idx = lower.find(start_tag, search_from)
            if start_idx == -1:
                break
            gt_idx = html_text.find('>', start_idx)
            if gt_idx == -1:
                break
            end_idx = lower.find(end_tag, gt_idx + 1)
            if end_idx == -1:
                break
            parts.append(html_text[gt_idx + 1:end_idx])
            search_from = end_idx + len(end_tag)
        return '\n'.join(parts)

    def _extract_canvas_ids(html_text):
        if not _is_str(html_text):
            return []
        ids = []
        for tag in _find_tag(html_text, 'canvas'):
            ids.extend(_find_attribute(tag, 'id'))
        return ids

    def _extract_script_srcs(html_text):
        if not _is_str(html_text):
            return []
        srcs = []
        for tag in _find_tag(html_text, 'script'):
            srcs.extend(_find_attribute(tag, 'src'))
        return srcs

    def _extract_link_hrefs(html_text):
        if not _is_str(html_text):
            return []
        hrefs = []
        for tag in _find_tag(html_text, 'link'):
            hrefs.extend(_find_attribute(tag, 'href'))
        return hrefs

    def _keyword_present(html_text, keyword):
        if not _is_str(html_text) or not _is_str(keyword):
            return False
        return keyword.lower() in html_text.lower()

    def _keyword_in_script(script_content, keyword):
        if not _is_str(script_content) or not _is_str(keyword):
            return False
        return keyword.lower() in script_content.lower()

    checks = {}
    evidence = {}

    game_idea = ctx.get('game_idea')
    if not _is_str(game_idea) or game_idea.strip() == '':
        return {'generation_failed': True, 'failure_reason': 'ctx["game_idea"] must be a non-empty string'}

    handoffs = ctx.get('handoffs')
    if not _is_dict(handoffs):
        return {'generation_failed': True, 'failure_reason': 'ctx["handoffs"] must be a dict'}

    integration = handoffs.get('integration')
    if not _is_dict(integration):
        return {'generation_failed': True, 'failure_reason': 'handoffs["integration"] must be a dict'}

    html = integration.get('playable_html')
    if not _is_str(html) or html.strip() == '':
        return {'generation_failed': True, 'failure_reason': 'integration["playable_html"] must be a non-empty string'}

    acceptance_test_spec = ctx.get('acceptance_test_spec')
    requested_checks = None
    if _is_dict(acceptance_test_spec):
        checks_spec = acceptance_test_spec.get('checks')
        if _is_list(checks_spec):
            requested_checks = [c for c in checks_spec if _is_str(c)]

    script_content = _extract_script_content(html)
    canvas_ids = _extract_canvas_ids(html)
    script_srcs = _extract_script_srcs(html)
    link_hrefs = _extract_link_hrefs(html)

    def evaluate_check(name):
        if name == 'canvas_exists':
            present = _has_canvas_element(html)
            checks['canvas_exists'] = present
            evidence['canvas_exists'] = 'canvas element present' if present else 'no canvas element found in playable_html'
        elif name == 'inline_script':
            present = _has_inline_script(html)
            checks['inline_script'] = present
            evidence['inline_script'] = 'inline script block present' if present else 'no inline script block found in playable_html'
        elif name == 'self_contained_html':
            has_html = '<html' in html.lower() and '</html>' in html.lower()
            has_head_or_body = '<head' in html.lower() or '<body' in html.lower()
            result = has_html and has_head_or_body and _has_inline_script(html)
            checks['self_contained_html'] = result
            evidence['self_contained_html'] = 'self-contained HTML structure detected' if result else 'missing html/head/body structure or inline script'
        elif name == 'no_external_dependencies':
            result = not script_srcs and not link_hrefs
            checks['no_external_dependencies'] = result
            evidence['no_external_dependencies'] = 'no external script or link references found' if result else 'external references detected: scripts=' + ', '.join(script_srcs) + ' links=' + ', '.join(link_hrefs)
        elif name == 'canvas_id_present':
            result = len(canvas_ids) > 0
            checks['canvas_id_present'] = result
            evidence['canvas_id_present'] = 'canvas id(s): ' + ', '.join(canvas_ids) if result else 'no canvas id attribute found'
        elif name == 'script_tag_count':
            count = len(_find_tag(html, 'script'))
            checks['script_tag_count'] = count > 0
            evidence['script_tag_count'] = 'inline script tag count: ' + str(count)
        elif name == 'canvas_tag_count':
            count = len(_find_tag(html, 'canvas'))
            checks['canvas_tag_count'] = count > 0
            evidence['canvas_tag_count'] = 'canvas tag count: ' + str(count)
        elif name == 'dom_content_loaded_listener':
            result = _keyword_present(html, 'domcontentloaded') or _keyword_present(html, 'onload')
            checks['dom_content_loaded_listener'] = result
            evidence['dom_content_loaded_listener'] = 'DOMContentLoaded or onload listener found' if result else 'no DOMContentLoaded or onload listener found'
        elif name == 'game_loop_present':
            result = _keyword_present(html, 'requestanimationframe') or _keyword_present(html, 'setinterval') or _keyword_present(html, 'settimeout')
            checks['game_loop_present'] = result
            evidence['game_loop_present'] = 'game loop mechanism found' if result else 'no game loop mechanism found'
        elif name == 'input_handling':
            result = (_keyword_present(html, 'keydown') or _keyword_present(html, 'keyup') or
                      _keyword_present(html, 'mousedown') or _keyword_present(html, 'mousemove') or
                      _keyword_present(html, 'touchstart'))
            checks['input_handling'] = result
            evidence['input_handling'] = 'input event handling found' if result else 'no input event handling found'
        elif name == 'rendering_context':
            result = _keyword_present(html, 'getcontext')
            checks['rendering_context'] = result
            evidence['rendering_context'] = 'canvas rendering context found' if result else 'no canvas rendering context found'
        elif name == 'clear_rect_call':
            result = _keyword_present(html, 'clearrect')
            checks['clear_rect_call'] = result
            evidence['clear_rect_call'] = 'clearRect call found' if result else 'no clearRect call found'
        elif name == 'score_variable':
            result = _keyword_in_script(script_content, 'score')
            checks['score_variable'] = result
            evidence['score_variable'] = 'score reference found in inline script' if result else 'no score reference found in inline script'
        elif name == 'game_over_logic':
            result = _keyword_in_script(script_content, 'gameover') or _keyword_in_script(script_content, 'game over')
            checks['game_over_logic'] = result
            evidence['game_over_logic'] = 'game over logic found in inline script' if result else 'no game over logic found in inline script'
        elif name == 'collision_detection':
            result = (_keyword_in_script(script_content, 'intersects') or
                      _keyword_in_script(script_content, 'collision') or
                      _keyword_in_script(script_content, 'overlap'))
            checks['collision_detection'] = result
            evidence['collision_detection'] = 'collision detection reference found in inline script' if result else 'no collision detection reference found in inline script'
        elif name == 'paddle_moves':
            result = (_keyword_in_script(script_content, 'paddle') and
                      (_keyword_in_script(script_content, 'keydown') or _keyword_in_script(script_content, 'keyup') or
                       _keyword_in_script(script_content, 'mousemove') or _keyword_in_script(script_content, 'touchstart')))
            checks['paddle_moves'] = result
            evidence['paddle_moves'] = 'paddle and input handling found in inline script' if result else 'paddle movement not evidenced in inline script'
        elif name == 'ball_bounces':
            result = (_keyword_in_script(script_content, 'ball') and
                      (_keyword_in_script(script_content, 'bounce') or _keyword_in_script(script_content, 'reflect') or
                       _keyword_in_script(script_content, 'reverse') or _keyword_in_script(script_content, 'collision')))
            checks['ball_bounces'] = result
            evidence['ball_bounces'] = 'ball and bounce/collision logic found in inline script' if result else 'ball bounce behavior not evidenced in inline script'
        elif name == 'score_increments':
            result = (_keyword_in_script(script_content, 'score') and
                      (_keyword_in_script(script_content, 'score++') or _keyword_in_script(script_content, 'score +=') or
                       _keyword_in_script(script_content, 'score = score +') or _keyword_in_script(script_content, 'increment')))
            checks['score_increments'] = result
            evidence['score_increments'] = 'score increment logic found in inline script' if result else 'score increment behavior not evidenced in inline script'
        else:
            checks[name] = False
            evidence[name] = 'unsupported check name: ' + str(name)

    if requested_checks:
        for check_name in requested_checks:
            evaluate_check(check_name)
    else:
        default_checks = ['canvas_exists', 'inline_script', 'self_contained_html', 'no_external_dependencies']
        for check_name in default_checks:
            evaluate_check(check_name)

    if not checks:
        return {'generation_failed': True, 'failure_reason': 'no checks could be evaluated'}

    return {'checks': checks, 'evidence': evidence}
