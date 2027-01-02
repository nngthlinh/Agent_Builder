from __future__ import annotations

def game_integration_producer(ctx):
    import json

    def _is_dict(value):
        return isinstance(value, dict)

    def _is_non_empty_str(value):
        return isinstance(value, str) and len(value) > 0

    try:
        if not _is_dict(ctx):
            return {
                'generation_failed': True,
                'failure_reason': 'ctx must be a dict'
            }

        game_idea = ctx.get('game_idea')
        if not _is_non_empty_str(game_idea):
            return {
                'generation_failed': True,
                'failure_reason': 'game_idea is required and must be a non-empty string'
            }

        handoffs = ctx.get('handoffs')
        if not _is_dict(handoffs):
            return {
                'generation_failed': True,
                'failure_reason': 'ctx["handoffs"] is required and must be a dict'
            }

        required_roles = ['design', 'architecture', 'art', 'coding']
        for role in required_roles:
            if role not in handoffs:
                return {
                    'generation_failed': True,
                    'failure_reason': f'Missing required handoff: {role}'
                }
            if not _is_dict(handoffs[role]):
                return {
                    'generation_failed': True,
                    'failure_reason': f'Handoff "{role}" must be a dict'
                }

        coding = handoffs['coding']
        if 'playable_html' not in coding:
            return {
                'generation_failed': True,
                'failure_reason': 'coding handoff missing playable_html'
            }

        playable_html = coding['playable_html']
        if not isinstance(playable_html, str):
            return {
                'generation_failed': True,
                'failure_reason': 'playable_html must be a string'
            }

        design = handoffs['design']
        architecture = handoffs['architecture']
        art = handoffs['art']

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
            'failure_reason': f'Integration failed: {exc}'
        }
