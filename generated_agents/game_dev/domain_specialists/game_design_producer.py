from __future__ import annotations

def game_design_producer(ctx):
    """Design-domain producer: define domain rules, constraints, acceptance criteria,
    and preserve supplied design artifacts. Returns a nonempty dict directly."""
    import json

    def _fail(reason):
        return {"generation_failed": True, "failure_reason": reason}

    try:
        if not isinstance(ctx, dict):
            return _fail("ctx must be a dict")

        game_idea = ctx.get("game_idea")
        if not game_idea or not isinstance(game_idea, str) or not game_idea.strip():
            return _fail("missing or empty game_idea")

        acceptance_test_spec = ctx.get("acceptance_test_spec") or {}
        if not isinstance(acceptance_test_spec, dict):
            acceptance_test_spec = {}

        handoffs = ctx.get("handoffs") or {}
        stage1_gdd = handoffs.get("stage1_gdd") if isinstance(handoffs, dict) else None

        # Domain rules / constraints derived from game_idea + acceptance_test_spec
        domain_rules = {
            "canvas_required": True,
            "input_handling": True,
            "scoring": "score_increments" in (acceptance_test_spec.get("checks") or []),
            "physics": "ball_bounces" in (acceptance_test_spec.get("checks") or []),
            "interaction": "paddle_moves" in (acceptance_test_spec.get("checks") or []),
        }

        constraints = {
            "self_contained_html": True,
            "inline_javascript": True,
            "no_external_assets": True,
            "deterministic_output": True,
        }

        acceptance_criteria = {
            "canvas_exists": "canvas_exists" in (acceptance_test_spec.get("checks") or []),
            "paddle_moves": "paddle_moves" in (acceptance_test_spec.get("checks") or []),
            "ball_bounces": "ball_bounces" in (acceptance_test_spec.get("checks") or []),
            "score_increments": "score_increments" in (acceptance_test_spec.get("checks") or []),
        }

        design = {
            "game_idea": game_idea,
            "domain_rules": domain_rules,
            "constraints": constraints,
            "acceptance_criteria": acceptance_criteria,
            "stage1_gdd_preserved": stage1_gdd if stage1_gdd is not None else {},
        }

        architecture = {
            "layers": ["html", "css", "javascript"],
            "canvas_api": "2d",
            "game_loop": "requestAnimationFrame",
            "state": {"paddle": {}, "ball": {}, "score": 0},
        }

        art = {
            "theme": "classic_arcade",
            "colors": {"background": "#000", "paddle": "#fff", "ball": "#fff", "text": "#fff"},
            "shapes": {"paddle": "rectangle", "ball": "circle"},
        }

        return {
            "design": design,
            "architecture": architecture,
            "art": art,
        }

    except Exception as exc:  # pragma: no cover - defensive
        return _fail(f"production failure: {exc}")
