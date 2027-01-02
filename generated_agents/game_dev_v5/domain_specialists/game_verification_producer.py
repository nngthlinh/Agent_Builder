from __future__ import annotations

def game_verification_producer(ctx):
    import html as html_mod
    import re

    def _get_text(node, path):
        if not isinstance(node, dict):
            return None
        cur = node
        for key in path:
            if not isinstance(cur, dict) or key not in cur:
                return None
            cur = cur[key]
        return cur if isinstance(cur, str) else None

    def _extract_inline_scripts(html_text):
        scripts = []
        for m in re.finditer(r'<script\b[^>]*>(.*?)</script>', html_text, flags=re.DOTALL | re.IGNORECASE):
            body = m.group(1)
            if body.strip():
                scripts.append(body)
        return scripts

    def _extract_canvas_tags(html_text):
        canvases = []
        for m in re.finditer(r'<canvas\b([^>]*)>', html_text, flags=re.IGNORECASE):
            attrs = m.group(1)
            style_m = re.search(r'style\s*=\s*["\']([^"\']*)["\']', attrs, flags=re.IGNORECASE)
            style = style_m.group(1) if style_m else ''
            canvases.append({'tag': m.group(0), 'attrs': attrs, 'style': style})
        return canvases

    def _parse_style_declarations(style_text):
        decls = {}
        for part in style_text.split(';'):
            if ':' not in part:
                continue
            name, value = part.split(':', 1)
            decls[name.strip().lower()] = value.strip()
        return decls

    def _hex_to_rgb(hex_color):
        hex_color = hex_color.lstrip('#')
        if len(hex_color) == 3:
            hex_color = ''.join(ch * 2 for ch in hex_color)
        if len(hex_color) != 6:
            return None
        try:
            return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
        except ValueError:
            return None

    def _contrast_ratio(rgb1, rgb2):
        def lum(c):
            s = [x / 255.0 for x in c]
            lin = []
            for v in s:
                lin.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
            return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
        l1 = lum(rgb1)
        l2 = lum(rgb2)
        return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)

    checks = {}
    evidence = {}

    try:
        game_idea = ctx['game_idea']
    except (KeyError, TypeError):
        return {'generation_failed': True, 'failure_reason': "ctx['game_idea'] is missing or not a mapping"}

    if not isinstance(game_idea, str) or not game_idea.strip():
        return {'generation_failed': True, 'failure_reason': "ctx['game_idea'] must be a non-empty string"}

    try:
        handoffs = ctx['handoffs']
    except (KeyError, TypeError):
        return {'generation_failed': True, 'failure_reason': "ctx['handoffs'] is missing"}

    if not isinstance(handoffs, dict):
        return {'generation_failed': True, 'failure_reason': "ctx['handoffs'] must be a mapping"}

    integration = handoffs.get('integration')
    if not isinstance(integration, dict):
        return {'generation_failed': True, 'failure_reason': "integration artifact is missing or not a dict"}

    html = integration.get('playable_html')
    if not isinstance(html, str) or not html.strip():
        return {'generation_failed': True, 'failure_reason': "integration.playable_html is missing or empty"}

    acceptance_spec = ctx.get('acceptance_test_spec')
    if acceptance_spec is not None and not isinstance(acceptance_spec, dict):
        acceptance_spec = None

    canvas_tags = _extract_canvas_tags(html)
    inline_scripts = _extract_inline_scripts(html)

    checks['canvas_exists'] = len(canvas_tags) > 0
    evidence['canvas_exists'] = f"found {len(canvas_tags)} canvas tag(s)" if canvas_tags else "no canvas tag found"

    checks['nonempty_inline_script'] = len(inline_scripts) > 0
    evidence['nonempty_inline_script'] = f"found {len(inline_scripts)} nonempty inline script block(s)" if inline_scripts else "no nonempty inline script block found"

    if canvas_tags:
        first = canvas_tags[0]
        decls = _parse_style_declarations(first['style'])
        bg = decls.get('background-color', '')
        border = decls.get('border', '')
        outline = decls.get('outline', '')

        has_bg = bool(bg)
        has_border_or_outline = bool(border or outline)

        border_px = 0
        for m in re.finditer(r'(\d+(?:\.\d+)?)\s*px', border + ' ' + outline, flags=re.IGNORECASE):
            try:
                val = float(m.group(1))
                if val > border_px:
                    border_px = val
            except ValueError:
                pass

        meets_border = has_border_or_outline and border_px >= 2

        contrast_ok = True
        contrast_detail = 'no contrasting colors to evaluate'
        if bg and (border or outline):
            bg_rgb = _hex_to_rgb(bg)
            edge_rgb = None
            for token in re.findall(r'#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})', border + ' ' + outline):
                candidate = _hex_to_rgb(token)
                if candidate is not None:
                    edge_rgb = candidate
                    break
            if bg_rgb is not None and edge_rgb is not None:
                ratio = _contrast_ratio(bg_rgb, edge_rgb)
                contrast_ok = ratio >= 3.0
                contrast_detail = f"contrast {ratio:.2f}:1 between {bg} and edge color"
            else:
                contrast_ok = False
                contrast_detail = f"could not parse colors: bg={bg}, edge={border or outline}"

        checks['canvas_edge_style'] = has_bg and meets_border and contrast_ok
        evidence['canvas_edge_style'] = (
            f"first canvas style='{first['style']}'; "
            f"background-color={'present' if has_bg else 'missing'}; "
            f"border/outline={'present' if has_border_or_outline else 'missing'} ({border_px}px); "
            f"{contrast_detail}"
        )
    else:
        checks['canvas_edge_style'] = False
        evidence['canvas_edge_style'] = "no canvas tag to inspect"

    if acceptance_spec:
        spec_checks = acceptance_spec.get('checks')
        if isinstance(spec_checks, list):
            for name in spec_checks:
                if not isinstance(name, str) or not name.strip():
                    continue
                name = name.strip()
                if name in checks:
                    continue
                lowered = name.lower()
                html_lower = html.lower()
                if 'canvas' in lowered:
                    checks[name] = len(canvas_tags) > 0
                    evidence[name] = f"found {len(canvas_tags)} canvas tag(s)" if canvas_tags else "no canvas tag found"
                elif 'script' in lowered:
                    checks[name] = len(inline_scripts) > 0
                    evidence[name] = f"found {len(inline_scripts)} inline script block(s)" if inline_scripts else "no inline script block found"
                else:
                    checks[name] = bool(re.search(re.escape(name), html_lower))
                    evidence[name] = f"keyword '{name}' {'found' if checks[name] else 'not found'} in HTML (heuristic only, not proof of gameplay)"

    return {'checks': checks, 'evidence': evidence}
