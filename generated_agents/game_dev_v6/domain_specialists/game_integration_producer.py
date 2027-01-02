from __future__ import annotations

def game_integration_producer(ctx):
    import json

    def _is_plain_dict(value):
        return isinstance(value, dict)

    def _is_plain_list(value):
        return isinstance(value, list)

    def _is_nonempty_str(value):
        return isinstance(value, str) and len(value) > 0

    def _is_json_compatible(value):
        if value is None or isinstance(value, bool) or isinstance(value, (int, float)):
            return True
        if isinstance(value, str):
            return True
        if isinstance(value, list):
            return all(_is_json_compatible(item) for item in value)
        if isinstance(value, dict):
            return all(isinstance(k, str) and _is_json_compatible(v) for k, v in value.items())
        return False

    def _validate_required_fields():
        if not _is_plain_dict(ctx):
            return False, "ctx must be a dict"
        if 'game_idea' not in ctx:
            return False, "missing required field: game_idea"
        if not _is_nonempty_str(ctx['game_idea']):
            return False, "game_idea must be a non-empty string"
        if 'handoffs' not in ctx:
            return False, "missing required field: handoffs"
        if not _is_plain_dict(ctx['handoffs']):
            return False, "handoffs must be a dict"
        return True, None

    def _validate_handoffs():
        h = ctx['handoffs']
        required_keys = ['design', 'architecture', 'art', 'coding']
        for key in required_keys:
            if key not in h:
                return False, f"missing handoff: {key}"
            if not _is_plain_dict(h[key]):
                return False, f"handoff {key} must be a dict"
        coding = h['coding']
        if 'playable_html' not in coding:
            return False, "missing coding.playable_html"
        if not _is_nonempty_str(coding['playable_html']):
            return False, "coding.playable_html must be a non-empty string"
        return True, None

    def _validate_acceptance_test_spec():
        spec = ctx.get('acceptance_test_spec')
        if spec is None:
            return True, None
        if not _is_plain_dict(spec):
            return False, "acceptance_test_spec must be a dict if present"
        return True, None

    def _validate_domain_knowledge():
        dk = ctx.get('domain_knowledge')
        if dk is None:
            return True, None
        if not _is_plain_list(dk):
            return False, "domain_knowledge must be a list if present"
        for item in dk:
            if not _is_plain_dict(item):
                return False, "each domain_knowledge item must be a dict"
        return True, None

    def _validate_quality_criteria():
        qc = ctx.get('quality_criteria')
        if qc is None:
            return True, None
        if not _is_plain_list(qc):
            return False, "quality_criteria must be a list if present"
        for item in qc:
            if not _is_plain_dict(item):
                return False, "each quality_criteria item must be a dict"
        return True, None

    ok, reason = _validate_required_fields()
    if not ok:
        return {"generation_failed": True, "failure_reason": reason}

    ok, reason = _validate_handoffs()
    if not ok:
        return {"generation_failed": True, "failure_reason": reason}

    ok, reason = _validate_acceptance_test_spec()
    if not ok:
        return {"generation_failed": True, "failure_reason": reason}

    ok, reason = _validate_domain_knowledge()
    if not ok:
        return {"generation_failed": True, "failure_reason": reason}

    ok, reason = _validate_quality_criteria()
    if not ok:
        return {"generation_failed": True, "failure_reason": reason}

    h = ctx['handoffs']
    design = h['design']
    architecture = h['architecture']
    art = h['art']
    playable_html = h['coding']['playable_html']

    result = {
        "playable_html": playable_html,
        "design": design,
        "architecture": architecture,
        "art": art
    }

    if not _is_json_compatible(result):
        return {"generation_failed": True, "failure_reason": "assembled result is not JSON-compatible"}

    return result
