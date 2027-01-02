from __future__ import annotations

def game_integration_producer(ctx):
    import json

    def _is_dict(value):
        return isinstance(value, dict)

    def _is_nonempty_str(value):
        return isinstance(value, str) and len(value) > 0

    try:
        if not _is_dict(ctx):
            return {
                "generation_failed": True,
                "failure_reason": "ctx must be a dict",
            }

        if "handoffs" not in ctx:
            return {
                "generation_failed": True,
                "failure_reason": "missing required input: ctx['handoffs']",
            }

        h = ctx["handoffs"]
        if not _is_dict(h):
            return {
                "generation_failed": True,
                "failure_reason": "ctx['handoffs'] must be a dict",
            }

        required_role_keys = ["design", "architecture", "art", "coding"]
        for key in required_role_keys:
            if key not in h:
                return {
                    "generation_failed": True,
                    "failure_reason": f"missing required handoff: {key}",
                }
            if not _is_dict(h[key]):
                return {
                    "generation_failed": True,
                    "failure_reason": f"handoff '{key}' must be a dict",
                }

        coding = h["coding"]
        if "playable_html" not in coding:
            return {
                "generation_failed": True,
                "failure_reason": "missing required field: coding['playable_html']",
            }

        playable_html = coding["playable_html"]
        if not _is_nonempty_str(playable_html):
            return {
                "generation_failed": True,
                "failure_reason": "coding['playable_html'] must be a non-empty string",
            }

        design = h["design"]
        architecture = h["architecture"]
        art = h["art"]

        return {
            "generation_failed": False,
            "failure_reason": None,
            "playable_html": playable_html,
            "design": design,
            "architecture": architecture,
            "art": art,
        }

    except Exception as exc:  # noqa: BLE001 - preserve failures as required
        return {
            "generation_failed": True,
            "failure_reason": f"integration failed: {exc}",
        }
