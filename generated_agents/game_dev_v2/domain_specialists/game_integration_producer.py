from __future__ import annotations

def game_integration_producer(ctx):
    def _validate_required(obj, path):
        if obj is None:
            return False, f"Missing required input: {path}"
        return True, None

    try:
        game_idea = ctx.get('game_idea')
        ok, reason = _validate_required(game_idea, "ctx['game_idea']")
        if not ok:
            return {"generation_failed": True, "failure_reason": reason}

        acceptance_test_spec = ctx.get('acceptance_test_spec')

        h = ctx.get('handoffs')
        ok, reason = _validate_required(h, "ctx['handoffs']")
        if not ok:
            return {"generation_failed": True, "failure_reason": reason}

        required_keys = ['design', 'architecture', 'art', 'coding']
        for key in required_keys:
            if key not in h:
                return {"generation_failed": True, "failure_reason": f"Missing handoff: {key}"}

        design = h['design']
        architecture = h['architecture']
        art = h['art']
        coding = h['coding']

        ok, reason = _validate_required(design, "h['design']")
        if not ok:
            return {"generation_failed": True, "failure_reason": reason}
        ok, reason = _validate_required(architecture, "h['architecture']")
        if not ok:
            return {"generation_failed": True, "failure_reason": reason}
        ok, reason = _validate_required(art, "h['art']")
        if not ok:
            return {"generation_failed": True, "failure_reason": reason}
        ok, reason = _validate_required(coding, "h['coding']")
        if not ok:
            return {"generation_failed": True, "failure_reason": reason}

        playable_html = coding.get('playable_html')
        ok, reason = _validate_required(playable_html, "h['coding']['playable_html']")
        if not ok:
            return {"generation_failed": True, "failure_reason": reason}

        return {
            "playable_html": playable_html,
            "design": design,
            "architecture": architecture,
            "art": art
        }

    except Exception as e:
        return {"generation_failed": True, "failure_reason": str(e)}
