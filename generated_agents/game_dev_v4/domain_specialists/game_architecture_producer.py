from __future__ import annotations

def game_architecture_producer(ctx):
    import hashlib
    import json

    def _safe_str(value):
        if isinstance(value, str):
            return value
        return ""

    def _safe_dict(value):
        if isinstance(value, dict):
            return value
        return {}

    def _safe_list(value):
        if isinstance(value, list):
            return value
        return []

    def _slugify(text):
        text = _safe_str(text).strip().lower()
        out = []
        for ch in text:
            if ch.isalnum() or ch in ("-", "_"):
                out.append(ch)
            else:
                out.append("-")
        slug = "".join(out).strip("-")
        while "--" in slug:
            slug = slug.replace("--", "-")
        return slug or "game"

    def _deterministic_hash(text):
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]

    try:
        game_idea = ctx["game_idea"]
    except (KeyError, TypeError):
        return {
            "generation_failed": True,
            "failure_reason": "missing required input: game_idea",
        }

    if not isinstance(game_idea, str) or not game_idea.strip():
        return {
            "generation_failed": True,
            "failure_reason": "game_idea must be a non-empty string",
        }

    handoffs = _safe_dict(ctx.get("handoffs"))
    design = _safe_dict(handoffs.get("design"))

    acceptance_test_spec = _safe_dict(ctx.get("acceptance_test_spec"))
    checks = _safe_list(acceptance_test_spec.get("checks"))

    idea_hash = _deterministic_hash(game_idea.strip())
    slug = _slugify(game_idea.strip())
    module_id = f"{slug}-{idea_hash}"

    architecture = {
        "module_id": module_id,
        "game_idea": game_idea.strip(),
        "source_idea_hash": idea_hash,
        "technology_stack": {
            "runtime": "browser",
            "markup": "HTML5",
            "canvas_api": "2D rendering context",
            "scripting": "inline JavaScript (ES5-compatible, no build step)",
            "packaging": "single self-contained HTML file",
        },
        "module_boundaries": {
            "index_html": {
                "responsibility": "document shell, canvas element, inline script, viewport meta tag",
                "interface": {
                    "canvas_id": "gameCanvas",
                    "canvas_width": 800,
                    "canvas_height": 600,
                    "script_placement": "before closing body tag",
                },
            },
            "input_module": {
                "responsibility": "keyboard and pointer event capture, normalized input state",
                "interface": {
                    "events": ["keydown", "keyup", "mousemove", "mousedown", "mouseup"],
                    "state_shape": {"keys": {}, "mouse": {"x": 0, "y": 0, "pressed": False}},
                    "exposed_api": "getInputState()",
                },
            },
            "update_module": {
                "responsibility": "fixed-timestep game state advancement, entity movement, rule application",
                "interface": {
                    "timestep_ms": 16,
                    "input": "getInputState()",
                    "state_shape": {
                        "entities": [],
                        "score": 0,
                        "game_over": False,
                        "paused": False,
                    },
                    "exposed_api": "update(dt, inputState)",
                },
            },
            "render_module": {
                "responsibility": "clear canvas and draw all entities and HUD",
                "interface": {
                    "context": "CanvasRenderingContext2D",
                    "clear_color": "#000000",
                    "draw_order": ["background", "entities", "hud"],
                    "exposed_api": "render(ctx, state)",
                },
            },
            "collision_module": {
                "responsibility": "AABB and circle collision detection, response rules",
                "interface": {
                    "shapes_supported": ["aabb", "circle"],
                    "detection_api": "checkCollision(entityA, entityB)",
                    "response_api": "resolveCollision(entityA, entityB, state)",
                },
            },
        },
        "state_transitions": {
            "states": ["boot", "title", "playing", "paused", "game_over"],
            "transitions": [
                {"from": "boot", "to": "title", "trigger": "assets_ready"},
                {"from": "title", "to": "playing", "trigger": "start_input"},
                {"from": "playing", "to": "paused", "trigger": "pause_input"},
                {"from": "paused", "to": "playing", "trigger": "resume_input"},
                {"from": "playing", "to": "game_over", "trigger": "terminal_condition"},
                {"from": "game_over", "to": "title", "trigger": "restart_input"},
            ],
        },
        "interfaces": {
            "input_to_update": {
                "contract": "update receives normalized input state each tick",
                "schema": {
                    "type": "object",
                    "properties": {
                        "keys": {"type": "object"},
                        "mouse": {
                            "type": "object",
                            "properties": {
                                "x": {"type": "number"},
                                "y": {"type": "number"},
                                "pressed": {"type": "boolean"},
                            },
                        },
                    },
                },
            },
            "update_to_render": {
                "contract": "render receives immutable snapshot of game state",
                "schema": {
                    "type": "object",
                    "properties": {
                        "entities": {"type": "array"},
                        "score": {"type": "number"},
                        "game_over": {"type": "boolean"},
                        "paused": {"type": "boolean"},
                    },
                },
            },
            "collision_to_update": {
                "contract": "collision module mutates state via resolved response rules",
                "schema": {
                    "type": "object",
                    "properties": {
                        "colliding": {"type": "boolean"},
                        "normal": {"type": "array", "items": {"type": "number"}},
                        "depth": {"type": "number"},
                    },
                },
            },
        },
        "collision_rules": {
            "broad_phase": "bounding box overlap check",
            "narrow_phase": "AABB vs AABB and circle vs circle exact tests",
            "resolution": "position correction plus velocity reflection based on surface normal",
            "entity_pairs": [
                {"pair": "ball vs paddle", "response": "reflect vertical velocity, slight angle variation"},
                {"pair": "ball vs wall", "response": "reflect corresponding velocity component"},
                {"pair": "ball vs score zone", "response": "increment opposing score, reset ball to center"},
            ],
        },
        "rendering_pipeline": {
            "steps": [
                "clear full canvas",
                "draw background layer",
                "update entity transforms",
                "draw entities in z-order",
                "draw HUD overlay (score, status)",
                "present frame",
            ],
            "deterministic_seed": idea_hash,
        },
        "acceptance_mapping": {
            "checks": checks if checks else [],
            "coverage": {
                "canvas_exists": "index_html module provides canvas element with id gameCanvas",
                "paddle_moves": "input_module captures movement keys; update_module applies velocity to paddle entity",
                "ball_bounces": "collision_module detects ball vs wall/paddle; update_module reflects velocity",
                "score_increments": "collision_module detects ball vs score zone; update_module increments score",
            },
        },
        "handoff_references": {
            "design": design if design else {},
        },
        "deterministic": True,
    }

    return architecture
