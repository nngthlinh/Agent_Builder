from __future__ import annotations

def game_architecture_producer(ctx):
    def _fail(reason):
        return {"generation_failed": True, "failure_reason": reason}

    game_idea = ctx.get("game_idea")
    if not game_idea:
        return _fail("missing game_idea")

    h = ctx.get("handoffs")
    if not h:
        return _fail("missing handoffs")

    design = h.get("design")
    if not design:
        return _fail("missing design handoff")

    if not isinstance(design, dict):
        return _fail("design handoff is not a dict")

    acceptance = ctx.get("acceptance_test_spec") or {}

    title = game_idea.get("title") if isinstance(game_idea, dict) else None
    title = title or design.get("title") or "Untitled Game"
    genre = game_idea.get("genre") if isinstance(game_idea, dict) else None
    genre = genre or design.get("genre") or "arcade"
    core_mechanic = game_idea.get("core_mechanic") if isinstance(game_idea, dict) else None
    core_mechanic = core_mechanic or design.get("core_mechanic") or "interaction"
    target_platform = game_idea.get("target_platform") if isinstance(game_idea, dict) else None
    target_platform = target_platform or design.get("target_platform") or "HTML5 Canvas"

    screen = design.get("screen") or {}
    if not isinstance(screen, dict):
        screen = {}
    canvas_width = screen.get("width", 800)
    canvas_height = screen.get("height", 600)
    background_color = screen.get("background_color", "#1a1a2e")

    entities = design.get("entities") or []
    if not isinstance(entities, list):
        entities = []
    entity_types = []
    for ent in entities:
        if not isinstance(ent, dict):
            continue
        entity_types.append({
            "id": ent.get("id") or ent.get("name") or "entity",
            "name": ent.get("name") or ent.get("id") or "Entity",
            "type": ent.get("type", "sprite"),
            "width": ent.get("width", 32),
            "height": ent.get("height", 32),
            "color": ent.get("color", "#ffffff"),
            "speed": ent.get("speed", 200),
            "collidable": ent.get("collidable", True),
            "render_layer": ent.get("render_layer", 0),
        })

    mechanics = design.get("mechanics") or []
    if not isinstance(mechanics, list):
        mechanics = []
    mechanics_map = {}
    for m in mechanics:
        if not isinstance(m, dict):
            continue
        mid = m.get("id", "mechanic")
        mechanics_map[mid] = {
            "id": mid,
            "name": m.get("name", "Mechanic"),
            "description": m.get("description", ""),
            "input": m.get("input", []),
            "effect": m.get("effect", ""),
        }

    rules = design.get("rules") or {}
    if not isinstance(rules, dict):
        rules = {}
    win_condition = rules.get("win_condition", "reach goal")
    lose_condition = rules.get("lose_condition", "collide with hazard")
    scoring = rules.get("scoring", {"points_per_action": 10})

    architecture = {
        "game_title": title,
        "genre": genre,
        "core_mechanic": core_mechanic,
        "target_platform": target_platform,
        "canvas": {
            "width": canvas_width,
            "height": canvas_height,
            "background_color": background_color,
        },
        "module_boundaries": {
            "input": {
                "responsibility": "Capture keyboard, mouse, and touch events; normalize to game actions.",
                "interface": {
                    "methods": ["init(canvas_element)", "on_key_down(key)", "on_key_up(key)", "on_mouse_move(x, y)", "on_mouse_down(button, x, y)", "on_touch_start(touches)", "on_touch_end(touches)", "get_actions()", "reset()"],
                    "events": ["keydown", "keyup", "mousemove", "mousedown", "mouseup", "touchstart", "touchend"],
                },
            },
            "update": {
                "responsibility": "Advance game state by delta time; apply mechanics, entity movement, and rule evaluation.",
                "interface": {
                    "methods": ["init(state)", "update(delta_time, input_actions)", "get_state()", "reset()"],
                    "state_fields": ["entities", "score", "lives", "level", "game_over", "won"],
                },
            },
            "rendering": {
                "responsibility": "Draw all entities and UI to the HTML5 Canvas in layer order.",
                "interface": {
                    "methods": ["init(canvas_context)", "render(state, delta_time)", "clear()", "draw_entity(entity)", "draw_ui(score, lives, level)"],
                    "render_layers": sorted(set(e["render_layer"] for e in entity_types)) if entity_types else [0],
                },
            },
            "collision": {
                "responsibility": "Detect and resolve collisions between collidable entities using AABB rules.",
                "interface": {
                    "methods": ["init(entities)", "check_collisions(entities)", "resolve_collision(a, b)", "get_collisions()"],
                    "algorithm": "axis_aligned_bounding_box",
                },
            },
        },
        "state_transitions": {
            "states": ["boot", "menu", "playing", "paused", "game_over", "victory"],
            "transitions": [
                {"from": "boot", "to": "menu", "trigger": "assets_loaded"},
                {"from": "menu", "to": "playing", "trigger": "start_game"},
                {"from": "playing", "to": "paused", "trigger": "pause_toggle"},
                {"from": "paused", "to": "playing", "trigger": "pause_toggle"},
                {"from": "playing", "to": "game_over", "trigger": lose_condition},
                {"from": "playing", "to": "victory", "trigger": win_condition},
                {"from": "game_over", "to": "menu", "trigger": "restart"},
                {"from": "victory", "to": "menu", "trigger": "restart"},
            ],
        },
        "entities": entity_types,
        "mechanics": mechanics_map,
        "collision_rules": {
            "algorithm": "AABB",
            "resolution": "separate_on_overlap",
            "collidable_pairs": [
                {"a": e["id"], "b": o["id"]}
                for e in entity_types
                for o in entity_types
                if e["collidable"] and o["collidable"] and e["id"] != o["id"]
            ],
        },
        "input_mapping": {
            "move_left": ["ArrowLeft", "KeyA"],
            "move_right": ["ArrowRight", "KeyD"],
            "move_up": ["ArrowUp", "KeyW"],
            "move_down": ["ArrowDown", "KeyS"],
            "action": ["Space", "KeyZ", "MouseLeft"],
            "pause": ["KeyP", "Escape"],
        },
        "rendering_pipeline": [
            "clear_canvas",
            "render_background",
            "render_entities_by_layer",
            "render_ui_overlay",
            "present_frame",
        ],
        "update_loop": [
            "collect_input_actions",
            "apply_entity_movement",
            "run_mechanics",
            "check_collisions",
            "evaluate_rules",
            "update_score_and_lives",
            "check_state_transitions",
        ],
        "acceptance_test_spec": acceptance,
        "handoff_source": {
            "design": design,
        },
    }

    return architecture
