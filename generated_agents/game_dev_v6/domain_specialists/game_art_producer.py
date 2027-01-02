from __future__ import annotations

def game_art_producer(ctx):
    import hashlib

    def _sha256(text):
        return hashlib.sha256(text.encode('utf-8')).hexdigest()

    def _is_dict(value):
        return isinstance(value, dict)

    def _is_list(value):
        return isinstance(value, list)

    def _is_str(value):
        return isinstance(value, str)

    def _is_nonempty_str(value):
        return _is_str(value) and len(value) > 0

    def _safe_get(d, key, default=None):
        if _is_dict(d):
            return d.get(key, default)
        return default

    def _clamp(value, low, high):
        if value < low:
            return low
        if value > high:
            return high
        return value

    def _contrast_ratio(hex1, hex2):
        def _lum(c):
            c = c / 255.0
            if c <= 0.03928:
                return c / 12.92
            return ((c + 0.055) / 1.055) ** 2.4

        def _hex_to_rgb(h):
            h = h.lstrip('#')
            if len(h) == 3:
                h = ''.join([ch * 2 for ch in h])
            return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

        r1, g1, b1 = _hex_to_rgb(hex1)
        r2, g2, b2 = _hex_to_rgb(hex2)
        l1 = _lum(r1) * 0.2126 + _lum(g1) * 0.7152 + _lum(b1) * 0.0722
        l2 = _lum(r2) * 0.2126 + _lum(g2) * 0.7152 + _lum(b2) * 0.0722
        if l1 > l2:
            return (l1 + 0.05) / (l2 + 0.05)
        return (l2 + 0.05) / (l1 + 0.05)

    def _validate_hex_color(color):
        if not _is_str(color):
            return False
        c = color.lstrip('#')
        return len(c) in (3, 6) and all(ch in '0123456789abcdefABCDEF' for ch in c)

    def _derive_seed(text):
        return int(_sha256(text)[:16], 16)

    def _seeded_choice(seed, options):
        if not options:
            return None
        return options[seed % len(options)]

    def _seeded_int(seed, low, high):
        return low + (seed % (high - low + 1))

    def _extract_quality_rules(ctx_value):
        rules = _safe_get(ctx_value, 'quality_criteria', [])
        if not _is_list(rules):
            return []
        valid = []
        for rule in rules:
            if _is_dict(rule):
                valid.append(rule)
        return valid

    def _extract_domain_knowledge(ctx_value):
        knowledge = _safe_get(ctx_value, 'domain_knowledge', [])
        if not _is_list(knowledge):
            return []
        valid = []
        for item in knowledge:
            if _is_dict(item):
                valid.append(item)
        return valid

    def _extract_handoffs(ctx_value):
        handoffs = _safe_get(ctx_value, 'handoffs', {})
        if not _is_dict(handoffs):
            return {}
        return handoffs

    def _extract_design_artifact(handoffs):
        design = _safe_get(handoffs, 'design', {})
        if not _is_dict(design):
            return {}
        return design

    def _extract_architecture_artifact(handoffs):
        architecture = _safe_get(handoffs, 'architecture', {})
        if not _is_dict(architecture):
            return {}
        return architecture

    def _check_required_rule(rule, game_idea_text):
        rule_id = _safe_get(rule, 'id', '')
        roles = _safe_get(rule, 'roles', [])
        if not _is_list(roles):
            roles = []
        if 'art' not in roles:
            return None
        requirement = _safe_get(rule, 'requirement', '')
        severity = _safe_get(rule, 'severity', '')
        source = _safe_get(rule, 'source', '')
        verification = _safe_get(rule, 'verification', '')
        return {
            'id': rule_id,
            'requirement': requirement,
            'severity': severity,
            'source': source,
            'verification': verification,
            'applied_to': game_idea_text[:64]
        }

    def _build_palette(seed, game_idea_text):
        base_palettes = [
            {
                'background': '#101820',
                'border': '#65e9ff',
                'primary': '#ff6b6b',
                'secondary': '#4ecdc4',
                'accent': '#ffe66d',
                'text': '#ffffff'
            },
            {
                'background': '#0f172a',
                'border': '#38bdf8',
                'primary': '#fb7185',
                'secondary': '#22d3ee',
                'accent': '#fde047',
                'text': '#f8fafc'
            },
            {
                'background': '#1e1b4b',
                'border': '#818cf8',
                'primary': '#f472b6',
                'secondary': '#a5f3fc',
                'accent': '#fcd34d',
                'text': '#ffffff'
            }
        ]
        palette = _seeded_choice(seed, base_palettes)
        if not palette:
            palette = base_palettes[0]
        return dict(palette)

    def _build_composition(seed, game_idea_text, design_artifact, architecture_artifact):
        canvas_width = _safe_get(design_artifact, 'canvas_width', 800)
        canvas_height = _safe_get(design_artifact, 'canvas_height', 600)
        if not isinstance(canvas_width, (int, float)) or isinstance(canvas_width, bool):
            canvas_width = 800
        if not isinstance(canvas_height, (int, float)) or isinstance(canvas_height, bool):
            canvas_height = 600
        canvas_width = int(_clamp(canvas_width, 320, 1920))
        canvas_height = int(_clamp(canvas_height, 240, 1080))

        playfield = {
            'width': canvas_width,
            'height': canvas_height,
            'background_color': '#101820',
            'border_style': '3px solid #65e9ff',
            'border_radius': 0,
            'margin': 'auto',
            'display': 'block'
        }

        layers = [
            {'name': 'background', 'z_index': 0, 'description': 'Solid playfield background'},
            {'name': 'gameplay', 'z_index': 1, 'description': 'Primary game entities'},
            {'name': 'ui_overlay', 'z_index': 2, 'description': 'Score and HUD elements'}
        ]

        composition = {
            'canvas': playfield,
            'layers': layers,
            'responsive': True,
            'aspect_ratio': round(canvas_width / canvas_height, 4) if canvas_height > 0 else 1.3333
        }
        return composition

    def _build_assets(seed, game_idea_text, design_artifact, architecture_artifact):
        asset_types = ['sprite', 'shape', 'text', 'particle']
        assets = []
        asset_count = _seeded_int(seed, 3, 7)
        for i in range(asset_count):
            asset = {
                'id': 'asset_' + str(i),
                'type': _seeded_choice(seed + i, asset_types),
                'width': _seeded_int(seed + i + 100, 16, 128),
                'height': _seeded_int(seed + i + 200, 16, 128),
                'color': '#' + _sha256(str(seed + i))[:6],
                'draw_method': 'fillRect',
                'layer': 'gameplay'
            }
            assets.append(asset)
        return assets

    def _build_rendering_constraints(seed, game_idea_text, quality_rules):
        constraints = {
            'renderer': 'Canvas2D',
            'clear_each_frame': True,
            'preserve_playfield_boundary': True,
            'inline_canvas_style_required': True,
            'min_border_width_px': 2,
            'contrast_ratio_min': 3.0,
            'background_consistency': True,
            'edge_visibility': 'all_four_edges_visible',
            'viewport_sizes': ['desktop', 'small']
        }
        applied_rules = []
        for rule in quality_rules:
            applied = _check_required_rule(rule, game_idea_text)
            if applied:
                applied_rules.append(applied)
        constraints['applied_quality_rules'] = applied_rules
        return constraints

    def _build_art_artifact(game_idea_text, ctx_value):
        if not _is_nonempty_str(game_idea_text):
            return {
                'generation_failed': True,
                'failure_reason': 'Missing or invalid game_idea'
            }

        seed = _derive_seed(game_idea_text)
        handoffs = _extract_handoffs(ctx_value)
        design_artifact = _extract_design_artifact(handoffs)
        architecture_artifact = _extract_architecture_artifact(handoffs)
        quality_rules = _extract_quality_rules(ctx_value)
        domain_knowledge = _extract_domain_knowledge(ctx_value)

        palette = _build_palette(seed, game_idea_text)
        composition = _build_composition(seed, game_idea_text, design_artifact, architecture_artifact)
        assets = _build_assets(seed, game_idea_text, design_artifact, architecture_artifact)
        constraints = _build_rendering_constraints(seed, game_idea_text, quality_rules)

        artifact = {
            'palette': palette,
            'composition': composition,
            'assets': assets,
            'rendering_constraints': constraints,
            'domain_knowledge_references': [
                _safe_get(item, 'id', '') for item in domain_knowledge if _is_dict(item)
            ],
            'generation_failed': False,
            'failure_reason': None
        }
        return artifact

    game_idea = _safe_get(ctx, 'game_idea', None)
    if not _is_nonempty_str(game_idea):
        return {
            'generation_failed': True,
            'failure_reason': 'Missing or invalid game_idea'
        }

    return _build_art_artifact(game_idea, ctx)
