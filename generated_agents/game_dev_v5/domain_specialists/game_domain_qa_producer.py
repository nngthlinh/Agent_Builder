from __future__ import annotations

def game_domain_qa_producer(ctx):
    import re

    def _contrast_ratio(c1, c2):
        def _lum(c):
            c = c.lstrip('#')
            if len(c) == 3:
                c = ''.join(ch * 2 for ch in c)
            try:
                r, g, b = (int(c[i:i+2], 16) / 255.0 for i in (0, 2, 4))
            except ValueError:
                return 0.0
            def _s(channel):
                return channel / 12.92 if channel <= 0.03928 else ((channel + 0.055) / 1.055) ** 2.4
            return 0.2126 * _s(r) + 0.7152 * _s(g) + 0.0722 * _s(b)
        l1, l2 = _lum(c1), _lum(c2)
        return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)

    def _hex_from_style(style, prop):
        m = re.search(r'\b' + re.escape(prop) + r'\s*:\s*#([0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?)\b', style, re.I)
        return '#' + m.group(1).lower() if m else None

    checks = {}
    evidence = {}

    if not isinstance(ctx, dict) or not isinstance(ctx.get('game_idea'), str) or not ctx['game_idea']:
        return {'generation_failed': True, 'failure_reason': 'ctx["game_idea"] must be a non-empty str'}

    h = ctx.get('handoffs')
    if not isinstance(h, dict):
        return {'generation_failed': True, 'failure_reason': 'ctx["handoffs"] must be a dict'}

    integration = h.get('integration')
    if not isinstance(integration, dict):
        return {'generation_failed': True, 'failure_reason': 'handoffs["integration"] must be a dict'}

    html = integration.get('playable_html')
    if not isinstance(html, str) or not html:
        return {'generation_failed': True, 'failure_reason': 'integration["playable_html"] must be a non-empty str'}

    canvas_tags = re.findall(r'<canvas\b[^>]*>', html, re.I)
    if not canvas_tags:
        checks['canvas_exists'] = False
        evidence['canvas_exists'] = 'No <canvas> tag found in playable_html'
    else:
        checks['canvas_exists'] = True
        evidence['canvas_exists'] = 'Found %d canvas tag(s)' % len(canvas_tags)

    first_canvas = canvas_tags[0] if canvas_tags else ''
    style_m = re.search(r'\bstyle\s*=\s*["\']([^"\']*)["\']', first_canvas, re.I)
    canvas_style = style_m.group(1) if style_m else ''

    bg = _hex_from_style(canvas_style, 'background-color')
    border = _hex_from_style(canvas_style, 'border-color')
    outline = _hex_from_style(canvas_style, 'outline-color')

    border_width_m = re.search(r'border\s*:\s*\d+(?:\.\d+)?px\s+solid', canvas_style, re.I)
    outline_width_m = re.search(r'outline\s*:\s*\d+(?:\.\d+)?px\s+solid', canvas_style, re.I)
    border_width = float(border_width_m.group(0).split('px')[0].split()[-1]) if border_width_m else 0.0
    outline_width = float(outline_width_m.group(0).split('px')[0].split()[-1]) if outline_width_m else 0.0

    if not canvas_tags:
        checks['canvas_edge_style'] = False
        evidence['canvas_edge_style'] = 'No canvas tag to inspect'
    elif not canvas_style:
        checks['canvas_edge_style'] = False
        evidence['canvas_edge_style'] = 'First canvas has no inline style attribute'
    elif not bg:
        checks['canvas_edge_style'] = False
        evidence['canvas_edge_style'] = 'Missing background-color in inline canvas style'
    elif not border and not outline:
        checks['canvas_edge_style'] = False
        evidence['canvas_edge_style'] = 'Missing border-color or outline-color in inline canvas style'
    elif max(border_width, outline_width) < 2:
        checks['canvas_edge_style'] = False
        evidence['canvas_edge_style'] = 'Border/outline width %spx below 2px minimum' % max(border_width, outline_width)
    else:
        contrast_color = border if border else outline
        ratio = _contrast_ratio(bg, contrast_color)
        if ratio < 3.0:
            checks['canvas_edge_style'] = False
            evidence['canvas_edge_style'] = 'Contrast ratio %.2f below 3:1 between %s and %s' % (ratio, bg, contrast_color)
        else:
            checks['canvas_edge_style'] = True
            evidence['canvas_edge_style'] = 'Inline style background=%s border/outline=%s width=%spx contrast=%.2f:1' % (bg, contrast_color, max(border_width, outline_width), ratio)

    spec = ctx.get('acceptance_test_spec')
    if isinstance(spec, dict):
        checks_list = spec.get('checks')
        if isinstance(checks_list, list):
            for name in checks_list:
                if not isinstance(name, str) or not name:
                    continue
                if name in checks:
                    continue
                lowered = name.lower()
                if 'canvas' in lowered and 'exist' in lowered:
                    checks[name] = checks.get('canvas_exists', False)
                    evidence[name] = evidence.get('canvas_exists', 'Reused canvas_exists result')
                elif 'edge' in lowered and 'style' in lowered:
                    checks[name] = checks.get('canvas_edge_style', False)
                    evidence[name] = evidence.get('canvas_edge_style', 'Reused canvas_edge_style result')
                else:
                    checks[name] = False
                    evidence[name] = 'No domain check implemented for acceptance spec item: %s' % name

    if not checks:
        checks['domain_review_complete'] = True
        evidence['domain_review_complete'] = 'No applicable domain checks for this game_idea and acceptance_test_spec'

    evidence['limitation'] = 'Independent gameplay execution is external; this role only inspects HTML structure and inline canvas styles'

    return {'checks': checks, 'evidence': evidence}
