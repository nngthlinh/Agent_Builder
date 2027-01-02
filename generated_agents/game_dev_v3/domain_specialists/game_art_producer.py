from __future__ import annotations

def game_art_producer(ctx):
    import hashlib

    def _sha256(text):
        return hashlib.sha256(text.encode('utf-8')).hexdigest()

    def _palette_from_idea(idea):
        digest = _sha256(idea)
        r = int(digest[0:2], 16) % 256
        g = int(digest[2:4], 16) % 256
        b = int(digest[4:6], 16) % 256
        return {
            'primary': f'rgb({r},{g},{b})',
            'secondary': f'rgb({255-r},{255-g},{255-b})',
            'accent': f'rgb({(r+128)%256},{g},{b})',
            'background': '#000000',
            'foreground': '#FFFFFF'
        }

    def _canvas_constraints():
        return {
            'width': 800,
            'height': 600,
            'renderer': '2d',
            'clear_color': '#000000',
            'pixel_ratio': 1,
            'antialiasing': True
        }

    def _composition():
        return {
            'layout': 'centered',
            'z_layers': ['background', 'gameplay', 'ui'],
            'safe_margin': 40,
            'aspect_ratio': '4:3'
        }

    def _assets(idea, design, architecture):
        asset_list = [
            {
                'id': 'player',
                'type': 'sprite',
                'description': 'Player-controlled entity',
                'dimensions': {'width': 32, 'height': 32},
                'color_source': 'palette.primary'
            },
            {
                'id': 'obstacle',
                'type': 'sprite',
                'description': 'Game obstacle entity',
                'dimensions': {'width': 24, 'height': 24},
                'color_source': 'palette.secondary'
            },
            {
                'id': 'background',
                'type': 'fill',
                'description': 'Background layer',
                'color_source': 'palette.background'
            },
            {
                'id': 'ui_text',
                'type': 'text',
                'description': 'Score and status text',
                'font': '16px monospace',
                'color_source': 'palette.foreground'
            }
        ]
        return {
            'sprite_count': len([a for a in asset_list if a['type'] == 'sprite']),
            'total_assets': len(asset_list),
            'asset_definitions': asset_list
        }

    def _rendering_instructions():
        return {
            'clear_each_frame': True,
            'draw_order': ['background', 'sprites', 'ui'],
            'update_loop': 'requestAnimationFrame',
            'input_handling': 'keyboard_and_mouse',
            'state_rendering': 'draw_current_state_only'
        }

    game_idea = ctx.get('game_idea')
    if not isinstance(game_idea, str) or not game_idea:
        return {'generation_failed': True, 'failure_reason': 'Missing or invalid game_idea'}

    handoffs = ctx.get('handoffs')
    if not isinstance(handoffs, dict):
        return {'generation_failed': True, 'failure_reason': 'Missing handoffs dict'}

    design = handoffs.get('design')
    architecture = handoffs.get('architecture')
    if not isinstance(design, dict) or not isinstance(architecture, dict):
        return {'generation_failed': True, 'failure_reason': 'Missing design or architecture handoff'}

    palette = _palette_from_idea(game_idea)
    constraints = _canvas_constraints()
    composition = _composition()
    assets = _assets(game_idea, design, architecture)
    rendering = _rendering_instructions()

    return {
        'palette': palette,
        'canvas_constraints': constraints,
        'composition': composition,
        'assets': assets,
        'rendering_instructions': rendering
    }
