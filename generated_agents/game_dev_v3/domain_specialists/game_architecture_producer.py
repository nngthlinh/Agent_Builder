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
        slug = "".join(ch if ch.isalnum() else "-" for ch in text.lower()).strip("-")
        while "--" in slug:
            slug = slug.replace("--", "-")
        return slug or "game"

    def _stable_hash(obj):
        return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:16]

    try:
        game_idea = ctx["game_idea"]
    except (KeyError, TypeError):
        return {"generation_failed": True, "failure_reason": "missing game_idea"}

    if not isinstance(game_idea, str) or not game_idea.strip():
        return {"generation_failed": True, "failure_reason": "game_idea must be a non-empty string"}

    handoffs = _safe_dict(ctx.get("handoffs"))
    design = _safe_dict(handoffs.get("design"))

    acceptance_test_spec = _safe_dict(ctx.get("acceptance_test_spec"))
    checks = _safe_list(acceptance_test_spec.get("checks"))

    idea_normalized = " ".join(game_idea.split()).lower()
    idea_hash = _stable_hash(idea_normalized)

    design_summary = {
        "title": _safe_str(design.get("title")) if design else "",
        "genre": _safe_str(design.get("genre")) if design else "",
        "core_mechanics": _safe_list(design.get("core_mechanics")) if design else [],
    }

    architecture = {
        "game_idea": game_idea,
        "idea_hash": idea_hash,
        "module_boundaries": {
            "input": {
                "module": "input_module",
                "responsibilities": ["keyboard state tracking", "mouse/touch state tracking", "normalized action mapping"],
                "interfaces": {
                    "poll_input": "() -> InputState",
                    "map_action": "(InputState) -> ActionSet",
                },
                "collision_rules": [],
            },
            "update": {
                "module": "update_module",
                "responsibilities": ["game state advancement", "entity movement", "rule enforcement"],
                "interfaces": {
                    "update": "(GameState, ActionSet, delta_ms) -> GameState",
                    "apply_physics": "(GameState) -> GameState",
                },
                "collision_rules": ["resolve_entity_bounds", "resolve_entity_overlap"],
            },
            "rendering": {
                "module": "render_module",
                "responsibilities": ["HTML5 Canvas setup", "draw loop", "sprite/text rendering"],
                "interfaces": {
                    "init_canvas": "(width, height) -> CanvasContext",
                    "render_frame": "(CanvasContext, GameState) -> None",
                },
                "collision_rules": [],
            },
            "collision": {
                "module": "collision_module",
                "responsibilities": ["AABB overlap detection", "circle overlap detection", "response impulse calculation"],
                "interfaces": {
                    "check_overlap": "(EntityA, EntityB) -> bool",
                    "resolve_collision": "(EntityA, EntityB, GameState) -> GameState",
                },
                "collision_rules": ["static_vs_dynamic", "dynamic_vs_dynamic"],
            },
        },
        "state_transitions": {
            "states": ["MENU", "PLAYING", "PAUSED", "GAME_OVER"],
            "transitions": [
                {"from": "MENU", "to": "PLAYING", "trigger": "start_game"},
                {"from": "PLAYING", "to": "PAUSED", "trigger": "toggle_pause"},
                {"from": "PAUSED", "to": "PLAYING", "trigger": "toggle_pause"},
                {"from": "PLAYING", "to": "GAME_OVER", "trigger": "terminal_condition"},
                {"from": "GAME_OVER", "to": "MENU", "trigger": "restart_game"},
            ],
            "initial_state": "MENU",
        },
        "interfaces": {
            "input": {
                "input": "raw DOM events",
                "output": "InputState {keys: Set[str], mouse: {x, y, pressed}, actions: Set[str]}",
            },
            "update": {
                "input": "GameState, ActionSet, delta_ms",
                "output": "GameState",
            },
            "rendering": {
                "input": "CanvasRenderingContext2D, GameState",
                "output": "None (side effect: canvas draw)",
            },
            "collision": {
                "input": "EntityA, EntityB, optional GameState",
                "output": "collision bool or resolved GameState",
            },
        },
        "collision_rules": [
            {
                "name": "aabb_overlap",
                "applies_to": ["rectangular entities"],
                "condition": "min_x_a < max_x_b and max_x_a > min_x_b and min_y_a < max_y_b and max_y_a > min_y_b",
            },
            {
                "name": "circle_overlap",
                "applies_to": ["circular entities"],
                "condition": "distance(center_a, center_b) < radius_a + radius_b",
            },
            {
                "name": "boundary_clamp",
                "applies_to": ["all movable entities"],
                "condition": "entity position outside canvas bounds",
                "response": "clamp position and invert velocity if bounce enabled",
            },
        ],
        "design_inputs": design_summary,
        "acceptance_checks": checks,
        "architecture_id": _stable_hash({
            "idea_hash": idea_hash,
            "design": design_summary,
            "checks": checks,
        }),
    }

    return architecture
