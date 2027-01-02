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
                'generation_failed': True,
                'failure_reason': 'ctx must be a dict'
            }

        game_idea = ctx.get('game_idea')
        if not _is_nonempty_str(game_idea):
            return {
                'generation_failed': True,
                'failure_reason': 'ctx["game_idea"] is required and must be a non-empty string'
            }

        handoffs = ctx.get('handoffs')
        if not _is_dict(handoffs):
            return {
                'generation_failed': True,
                'failure_reason': 'ctx["handoffs"] is required and must be a dict'
            }

        required_roles = ['design', 'architecture', 'art', 'coding']
        missing_roles = [role for role in required_roles if role not in handoffs]
        if missing_roles:
            return {
                'generation_failed': True,
                'failure_reason': 'Missing required handoff roles: ' + ', '.join(missing_roles)
            }

        design = handoffs['design']
        architecture = handoffs['architecture']
        art = handoffs['art']
        coding = handoffs['coding']

        if not _is_dict(design):
            return {
                'generation_failed': True,
                'failure_reason': 'handoffs["design"] must be a dict'
            }
        if not _is_dict(architecture):
            return {
                'generation_failed': True,
                'failure_reason': 'handoffs["architecture"] must be a dict'
            }
        if not _is_dict(art):
            return {
                'generation_failed': True,
                'failure_reason': 'handoffs["art"] must be a dict'
            }
        if not _is_dict(coding):
            return {
                'generation_failed': True,
                'failure_reason': 'handoffs["coding"] must be a dict'
            }

        playable_html = coding.get('playable_html')
        if not _is_nonempty_str(playable_html):
            return {
                'generation_failed': True,
                'failure_reason': 'handoffs["coding"]["playable_html"] is required and must be a non-empty string'
            }

        acceptance_test_spec = ctx.get('acceptance_test_spec')
        if acceptance_test_spec is not None and not _is_dict(acceptance_test_spec):
            return {
                'generation_failed': True,
                'failure_reason': 'ctx["acceptance_test_spec"] must be a dict if present'
            }

        return {
            'generation_failed': False,
            'playable_html': playable_html,
            'design': design,
            'architecture': architecture,
            'art': art
        }

    except Exception as exc:
        return {
            'generation_failed': True,
            'failure_reason': 'Unexpected error during integration: ' + str(exc)
        }
