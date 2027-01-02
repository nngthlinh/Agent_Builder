from __future__ import annotations

def game_art_producer(ctx):
    import hashlib

    def _sha256(text):
        return hashlib.sha256(text.encode('utf-8')).hexdigest()

    def _is_dict(value):
        return isinstance(value, dict)

    def _is_str(value):
        return isinstance(value, str)

    def _is_nonempty_str(value):
        return _is_str(value) and len(value) > 0

    def _safe_get(d, key, default=None):
        if _is_dict(d):
            return d.get(key, default)
        return default

    def _derive_palette(idea_text):
        digest = _sha256(idea_text)
        r = int(digest[0:2], 16) % 256
        g = int(digest[2:4], 16) % 256
        b = int(digest[4:6], 16) % 256
        primary = '#{:02x}{:02x}{:02x}'.format(r, g, b)
        r2 = int(digest[6:8], 16) % 256
        g2 = int(digest[8:10], 16) % 256
        b2 = int(digest[10:12], 16) % 256
        secondary = '#{:02x}{:02x}{:02x}'.format(r2, g2, b2)
        return {
            'background': '#0a0a0a',
            'primary': primary,
            'secondary': secondary,
            'accent': '#ffffff',
            'text': '#e0e0e0',
            'ui_bg': '#1a1a1a',
            'ui_border': '#333333'
        }

    def _derive_composition(idea_text):
        digest = _sha256(idea_text)
        width = 800 + (int(digest[12:14], 16) % 400)
        height = 600 + (int(digest[14:16], 16) % 300)
        return {
            'canvas_width': width,
            'canvas_height': height,
            'center_x': width // 2,
            'center_y': height // 2,
            'safe_margin': min(width, height) // 20,
            'layers': ['background', 'gameplay', 'ui', 'overlay']
        }

    def _derive_assets(idea_text, design_handoff, architecture_handoff):
        assets = {
            'sprites': [],
            'sounds': [],
            'fonts': ['monospace'],
            'particle_systems': []
        }
        idea_lower = idea_text.lower()
        if 'paddle' in idea_lower or 'pong' in idea_lower:
            assets['sprites'].append({
                'id': 'paddle',
                'type': 'rectangle',
                'width': 100,
                'height': 15,
                'color_field': 'primary',
                'draw_method': 'fillRect'
            })
        if 'ball' in idea_lower:
            assets['sprites'].append({
                'id': 'ball',
                'type': 'circle',
                'radius': 10,
                'color_field': 'accent',
                'draw_method': 'arc'
            })
        if 'score' in idea_lower:
            assets['sprites'].append({
                'id': 'score_display',
                'type': 'text',
                'font': 'monospace',
                'size': 32,
                'color_field': 'text',
                'draw_method': 'fillText'
            })
        if design_handoff and _is_dict(design_handoff):
            mechanics = _safe_get(design_handoff, 'mechanics', [])
            if _is_dict(mechanics):
                mechanics = [mechanics]
            if isinstance(mechanics, list):
                for m in mechanics:
                    if _is_dict(m):
                        m_id = _safe_get(m, 'id', '')
                        if _is_str(m_id) and 'enemy' in m_id.lower():
                            assets['sprites'].append({
                                'id': m_id,
                                'type': 'rectangle',
                                'width': 40,
                                'height': 40,
                                'color_field': 'secondary',
                                'draw_method': 'fillRect'
                            })
        if architecture_handoff and _is_dict(architecture_handoff):
            tech_stack = _safe_get(architecture_handoff, 'tech_stack', {})
            if _is_dict(tech_stack):
                renderer = _safe_get(tech_stack, 'renderer', '')
                if _is_str(renderer) and 'canvas' in renderer.lower():
                    assets['render_context'] = '2d'
        return assets

    def _derive_rendering_constraints(composition, palette):
        return {
            'renderer': 'Canvas 2D',
            'clear_each_frame': True,
            'draw_order': composition.get('layers', ['background', 'gameplay', 'ui', 'overlay']),
            'anti_aliasing': True,
            'pixel_ratio': 1,
            'palette_reference': palette,
            'blend_mode': 'source-over',
            'global_alpha': 1.0
        }

    def _build_visual_contract(assets, constraints, composition):
        contract = {
            'canvas_id': 'gameCanvas',
            'width': composition.get('canvas_width', 800),
            'height': composition.get('canvas_height', 600),
            'required_sprites': [s.get('id') for s in assets.get('sprites', []) if _is_dict(s) and _is_str(s.get('id'))],
            'draw_calls_per_frame': len(assets.get('sprites', [])),
            'color_palette': constraints.get('palette_reference', {}),
            'layer_order': constraints.get('draw_order', [])
        }
        return contract

    try:
        if not _is_dict(ctx):
            return {'generation_failed': True, 'failure_reason': 'ctx must be a dict'}

        game_idea = ctx.get('game_idea')
        if not _is_nonempty_str(game_idea):
            return {'generation_failed': True, 'failure_reason': 'game_idea must be a non-empty string'}

        h = ctx.get('handoffs')
        if not _is_dict(h):
            return {'generation_failed': True, 'failure_reason': 'handoffs must be a dict'}

        design_handoff = _safe_get(h, 'design', {})
        architecture_handoff = _safe_get(h, 'architecture', {})

        if not _is_dict(design_handoff):
            design_handoff = {}
        if not _is_dict(architecture_handoff):
            architecture_handoff = {}

        palette = _derive_palette(game_idea)
        composition = _derive_composition(game_idea)
        assets = _derive_assets(game_idea, design_handoff, architecture_handoff)
        constraints = _derive_rendering_constraints(composition, palette)
        visual_contract = _build_visual_contract(assets, constraints, composition)

        artifact = {
            'palette': palette,
            'composition': composition,
            'assets': assets,
            'rendering_constraints': constraints,
            'visual_contract': visual_contract,
            'source_idea_hash': _sha256(game_idea)
        }

        if not artifact:
            return {'generation_failed': True, 'failure_reason': 'art artifact is empty'}

        return artifact

    except Exception as e:
        return {'generation_failed': True, 'failure_reason': str(e)}
