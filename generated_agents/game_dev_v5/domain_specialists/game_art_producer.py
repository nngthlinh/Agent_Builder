from __future__ import annotations

def game_art_producer(ctx):
    import hashlib

    def _sha256(text):
        return hashlib.sha256(text.encode('utf-8')).hexdigest()

    def _safe_get(obj, key, default=None):
        if isinstance(obj, dict):
            return obj.get(key, default)
        return default

    def _is_nonempty_str(value):
        return isinstance(value, str) and len(value) > 0

    def _derive_palette(idea):
        digest = _sha256(idea)
        r = int(digest[0:2], 16)
        g = int(digest[2:4], 16)
        b = int(digest[4:6], 16)
        bg = '#{:02x}{:02x}{:02x}'.format(
            max(0, min(255, r // 3 + 16)),
            max(0, min(255, g // 3 + 24)),
            max(0, min(255, b // 3 + 32))
        )
        border = '#{:02x}{:02x}{:02x}'.format(
            max(0, min(255, (r + 128) % 256)),
            max(0, min(255, (g + 128) % 256)),
            max(0, min(255, (b + 128) % 256))
        )
        fg = '#{:02x}{:02x}{:02x}'.format(
            max(0, min(255, 255 - r // 2)),
            max(0, min(255, 255 - g // 2)),
            max(0, min(255, 255 - b // 2))
        )
        return {
            'background': bg,
            'border': border,
            'foreground': fg,
            'accent': '#65e9ff'
        }

    def _derive_composition(idea, design_handoff, architecture_handoff):
        composition = {
            'canvas_count': 1,
            'first_canvas_role': 'playfield',
            'playfield_visible': True,
            'edges_visible': True,
            'aspect_ratio': '4:3',
            'scaling': 'letterbox',
            'anchor': 'center'
        }
        if isinstance(design_handoff, dict):
            canvas_spec = _safe_get(design_handoff, 'canvas_spec')
            if isinstance(canvas_spec, dict):
                if _safe_get(canvas_spec, 'width'):
                    composition['playfield_width'] = canvas_spec['width']
                if _safe_get(canvas_spec, 'height'):
                    composition['playfield_height'] = canvas_spec['height']
        if isinstance(architecture_handoff, dict):
            renderer = _safe_get(architecture_handoff, 'renderer')
            if renderer == 'canvas':
                composition['renderer'] = 'canvas2d'
        return composition

    def _derive_assets(idea, design_handoff):
        assets = {
            'playfield_background': 'solid_fill',
            'playfield_border': 'solid_stroke',
            'entities': [],
            'ui_overlay': 'none'
        }
        if isinstance(design_handoff, dict):
            entities = _safe_get(design_handoff, 'entities')
            if isinstance(entities, list):
                for entity in entities:
                    if isinstance(entity, dict) and _is_nonempty_str(_safe_get(entity, 'name')):
                        assets['entities'].append({
                            'name': entity['name'],
                            'shape': _safe_get(entity, 'shape', 'rectangle'),
                            'fill': 'palette_foreground',
                            'stroke': 'palette_border',
                            'animated': bool(_safe_get(entity, 'animated', False))
                        })
        return assets

    def _check_visual_contract(palette, composition):
        issues = []
        bg = palette.get('background', '')
        border = palette.get('border', '')
        if not bg or not border:
            issues.append('missing_palette_colors')
        if not composition.get('playfield_visible'):
            issues.append('playfield_not_visible')
        if not composition.get('edges_visible'):
            issues.append('edges_not_visible')
        return issues

    if not isinstance(ctx, dict):
        return {'generation_failed': True, 'failure_reason': 'ctx must be a dict'}

    game_idea = _safe_get(ctx, 'game_idea')
    if not _is_nonempty_str(game_idea):
        return {'generation_failed': True, 'failure_reason': 'game_idea is required and must be a non-empty string'}

    handoffs = _safe_get(ctx, 'handoffs')
    if not isinstance(handoffs, dict):
        return {'generation_failed': True, 'failure_reason': 'ctx.handoffs is required and must be a dict'}

    design_handoff = _safe_get(handoffs, 'design')
    architecture_handoff = _safe_get(handoffs, 'architecture')

    if not isinstance(design_handoff, dict):
        design_handoff = {}
    if not isinstance(architecture_handoff, dict):
        architecture_handoff = {}

    palette = _derive_palette(game_idea)
    composition = _derive_composition(game_idea, design_handoff, architecture_handoff)
    assets = _derive_assets(game_idea, design_handoff)

    visual_issues = _check_visual_contract(palette, composition)

    artifact = {
        'palette': palette,
        'composition': composition,
        'assets': assets,
        'visual_contract': {
            'canvas_edge_style_required': True,
            'background_consistent': True,
            'issues': visual_issues
        },
        'rendering_constraints': {
            'first_canvas_is_playfield': True,
            'inline_style_required': True,
            'background_color': palette['background'],
            'border_style': '3px solid ' + palette['border'],
            'keep_boundary_visible': True
        }
    }

    if not artifact:
        return {'generation_failed': True, 'failure_reason': 'art artifact is empty'}

    return artifact
