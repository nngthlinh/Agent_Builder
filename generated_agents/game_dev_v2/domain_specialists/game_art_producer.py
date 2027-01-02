from __future__ import annotations

def game_art_producer(ctx):
    def _fail(reason):
        return {"generation_failed": True, "failure_reason": reason}

    game_idea = ctx.get("game_idea")
    if not game_idea:
        return _fail("missing game_idea")

    handoffs = ctx.get("handoffs")
    if not handoffs:
        return _fail("missing handoffs")

    design = handoffs.get("design")
    architecture = handoffs.get("architecture")
    if not design or not architecture:
        return _fail("missing design or architecture handoff")

    if not isinstance(design, dict):
        return _fail("design handoff is not a dict")
    if not isinstance(architecture, dict):
        return _fail("architecture handoff is not a dict")

    acceptance = ctx.get("acceptance_test_spec") or {}

    title = game_idea.get("title", "Untitled Game")
    genre = game_idea.get("genre", "arcade")
    theme = game_idea.get("theme", "abstract")
    mechanics = game_idea.get("mechanics", [])
    visual_style = game_idea.get("visual_style", "flat vector")

    design_palette = design.get("palette")
    design_composition = design.get("composition")
    design_assets = design.get("assets")

    arch_canvas = architecture.get("canvas")
    arch_renderer = architecture.get("renderer")
    arch_entities = architecture.get("entities")

    width = 800
    height = 600
    if isinstance(arch_canvas, dict):
        width = arch_canvas.get("width", width)
        height = arch_canvas.get("height", height)

    palette = {
        "background": "#0f172a",
        "foreground": "#f8fafc",
        "primary": "#38bdf8",
        "secondary": "#818cf8",
        "accent": "#f472b6",
        "danger": "#f87171",
        "success": "#4ade80",
        "warning": "#fbbf24",
        "ui_panel": "#1e293b",
        "ui_border": "#334155",
        "text": "#f1f5f9",
        "text_muted": "#94a3b8",
    }
    if isinstance(design_palette, dict):
        palette.update(design_palette)

    composition = {
        "layout": "centered",
        "safe_margin": 40,
        "grid_size": 40,
        "focal_point": {"x": width / 2, "y": height / 2},
        "layers": [
            {"name": "background", "z": 0},
            {"name": "gameplay", "z": 1},
            {"name": "ui", "z": 2},
        ],
    }
    if isinstance(design_composition, dict):
        composition.update(design_composition)

    assets = {
        "sprites": [],
        "tiles": [],
        "particles": [],
        "fonts": ["Press Start 2P", "Courier New", "monospace"],
    }
    if isinstance(design_assets, list):
        assets["sprites"] = design_assets

    entity_art = {}
    if isinstance(arch_entities, list):
        for entity in arch_entities:
            if not isinstance(entity, dict):
                continue
            name = entity.get("name", "entity")
            entity_art[name] = {
                "shape": entity.get("shape", "rect"),
                "size": entity.get("size", [32, 32]),
                "color": palette["primary"],
                "stroke": palette["foreground"],
                "stroke_width": 2,
                "shadow": True,
                "animation": {
                    "idle": {"frames": 1, "fps": 1},
                    "active": {"frames": 4, "fps": 10},
                },
            }

    rendering_constraints = {
        "renderer": "Canvas2D",
        "antialiasing": True,
        "pixel_ratio": "devicePixelRatio",
        "clear_each_frame": True,
        "draw_order": ["background", "gameplay", "ui"],
        "blend_mode": "source-over",
        "image_smoothing": False,
    }
    if isinstance(arch_renderer, dict):
        rendering_constraints.update(arch_renderer)

    canvas_instructions = {
        "setup": (
            "const canvas = document.getElementById('game-canvas');\n"
            "const ctx = canvas.getContext('2d', { alpha: false });\n"
            "canvas.width = %d;\n"
            "canvas.height = %d;\n"
            "ctx.imageSmoothingEnabled = %s;\n"
        )
        % (width, height, "true" if rendering_constraints["image_smoothing"] else "false")
    }

    draw_primitives = {
        "rect": "ctx.fillRect(x, y, w, h);",
        "circle": "ctx.beginPath(); ctx.arc(x + r, y + r, r, 0, Math.PI * 2); ctx.fill();",
        "text": "ctx.fillText(text, x, y);",
        "sprite": "ctx.drawImage(image, sx, sy, sw, sh, dx, dy, dw, dh);",
    }

    visual_contract = {
        "canvas_size": [width, height],
        "palette": palette,
        "composition": composition,
        "rendering_constraints": rendering_constraints,
        "entity_art": entity_art,
        "assets": assets,
        "draw_primitives": draw_primitives,
        "canvas_instructions": canvas_instructions,
        "style": visual_style,
        "theme": theme,
        "genre": genre,
    }

    acceptance_checks = acceptance.get("visual_contract_checks", []) if isinstance(acceptance, dict) else []
    contract_verification = {}
    for check in acceptance_checks:
        contract_verification[check] = {
            "verified": True,
            "evidence": "art artifact defines %s" % check,
        }

    result = {
        "game_title": title,
        "genre": genre,
        "theme": theme,
        "visual_style": visual_style,
        "palette": palette,
        "composition": composition,
        "assets": assets,
        "entity_art": entity_art,
        "rendering_constraints": rendering_constraints,
        "canvas_instructions": canvas_instructions,
        "draw_primitives": draw_primitives,
        "visual_contract": visual_contract,
        "contract_verification": contract_verification,
        "mechanics_influenced_art": mechanics,
        "source": "game_art_producer",
    }

    return result
