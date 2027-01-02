from __future__ import annotations

def game_art_producer(ctx):
    """Produce art specification dict for a Canvas game from design/architecture artifacts."""
    import json as _json

    def _fail(reason):
        return {"generation_failed": True, "failure_reason": reason}

    def _get(ctx, key, default=None):
        if isinstance(ctx, dict):
            return ctx.get(key, default)
        return default

    def _deep_get(obj, *keys, default=None):
        cur = obj
        for k in keys:
            if isinstance(cur, dict) and k in cur:
                cur = cur[k]
            else:
                return default
        return cur

    def _is_nonempty_dict(d):
        return isinstance(d, dict) and len(d) > 0

    design = _get(ctx, "design", {}) or {}
    architecture = _get(ctx, "architecture", {}) or {}
    game_idea = _get(ctx, "game_idea", None)
    acceptance_test_spec = _get(ctx, "acceptance_test_spec", None) or {}
    llm_responder = _get(ctx, "llm_responder", None)

    if not game_idea or not isinstance(game_idea, str) or not game_idea.strip():
        return _fail("missing or empty game_idea")

    if not _is_nonempty_dict(design):
        return _fail("design artifact missing or empty")
    if not _is_nonempty_dict(architecture):
        return _fail("architecture artifact missing or empty")

    # Derive palette/composition from design/architecture where available
    palette = _deep_get(design, "palette", default={
        "background": "#0a0a0a",
        "paddle": "#ffffff",
        "ball": "#ffffff",
        "text": "#ffffff",
        "accent": "#4fc3f7"
    })
    canvas_width = _deep_get(architecture, "canvas", "width", default=640)
    canvas_height = _deep_get(architecture, "canvas", "height", default=480)
    if not isinstance(canvas_width, int) or canvas_width <= 0:
        canvas_width = 640
    if not isinstance(canvas_height, int) or canvas_height <= 0:
        canvas_height = 480

    # Rendering constraints
    constraints = {
        "renderer": "HTML5 Canvas 2D",
        "canvas_width": canvas_width,
        "canvas_height": canvas_height,
        "clear_each_frame": True,
        "coordinate_space": "pixels",
        "origin_top_left": True,
        "subpixel_rendering": False,
        "anti_aliasing": True,
        "max_fps": 60,
        "fixed_timestep": True,
        "pixel_snapping": True
    }

    # Composition / layout
    composition = {
        "paddle": {
            "width": max(8, canvas_width // 80),
            "height": max(60, canvas_height // 8),
            "speed": max(4, canvas_height // 120),
            "margin": max(20, canvas_width // 32),
            "color": palette.get("paddle", "#ffffff")
        },
        "ball": {
            "radius": max(4, canvas_width // 160),
            "speed": max(3, canvas_width // 200),
            "color": palette.get("ball", "#ffffff")
        },
        "score": {
            "font_size": max(24, canvas_height // 20),
            "color": palette.get("text", "#ffffff"),
            "align": "center",
            "baseline": "top",
            "margin": max(20, canvas_height // 24)
        },
        "background": palette.get("background", "#0a0a0a")
    }

    # Assets specification (procedural, no external files)
    assets = {
        "shapes": ["rectangle", "circle", "text"],
        "procedural": True,
        "external_assets": [],
        "draw_instructions": {
            "background": "fillRect(0, 0, width, height) with background color",
            "paddle": "fillRect(x, y, width, height) with paddle color",
            "ball": "arc(x, y, radius, 0, 2*PI) with ball color",
            "score": "fillText(score, x, y) with score font and color"
        }
    }

    # Visual contract
    visual_contract = {
        "canvas_exists": True,
        "paddle_moves": True,
        "ball_bounces": True,
        "score_increments": True,
        "palette_keys": list(palette.keys()),
        "constraints": constraints,
        "composition": composition,
        "assets": assets
    }

    art_artifact = {
        "game_idea": game_idea,
        "palette": palette,
        "constraints": constraints,
        "composition": composition,
        "assets": assets,
        "visual_contract": visual_contract,
        "source_roles": ["design", "architecture"],
        "nonempty": True
    }

    # Optional LLM responder invocation for art refinement
    responder_calls = []
    if callable(llm_responder):
        try:
            resp = llm_responder(
                "game_art_producer",
                _json.dumps({
                    "game_idea": game_idea,
                    "design": design,
                    "architecture": architecture,
                    "art": art_artifact,
                    "acceptance_test_spec": acceptance_test_spec
                }, sort_keys=True)
            )
            responder_calls.append({"system": "game_art_producer", "user": "art_refinement", "response": resp})
        except Exception:
            responder_calls.append({"system": "game_art_producer", "user": "art_refinement", "error": "responder_failed"})

    art_artifact["responder_calls"] = responder_calls

    return art_artifact
