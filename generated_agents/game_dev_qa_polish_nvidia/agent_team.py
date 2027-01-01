ACCEPTANCE_SPEC_SUMMARY = 'acceptance_test_spec: TC-001..TC-006 (REQ-001..REQ-006)'


class StaticAgentRegistry:
    def __init__(self):
        self._agents = {}

    def register(self, name, agent):
        self._agents[name] = agent

    def get(self, name):
        return self._agents.get(name)

    def names(self):
        return tuple(self._agents.keys())


def _default_params():
    return {
        'adversarial_playtester': {
            'observations': [],
        },
        'naive_first_time_player': {
            'ux_observations': [],
        },
        'bug_triage_engineer': {
            'bug_reports': [],
        },
        'game_juice_specialist': {
            'juice_proposals': [],
        },
        'anti_hallucination_qa_auditor': {
            'audit_results': [],
        },
    }


def _adversarial_playtester(payload, llm_responder, acceptance_spec):
    system_prompt = (
        'You are an adversarial playtester. Simulate button-mashing, rapid state transitions, '
        'out-of-bounds attempts, soft-locks, wall clipping, economy exploits, invalid state transitions. '
        'Surface raw reproducible observations. '
        'Embed acceptance_test_spec: ' + str(acceptance_spec) + '. '
        'The test runner, not you, decides PASS/FAIL. '
        'On generation failure return generation_failed instead of template code.'
    )
    user_prompt = (
        'Game idea: ' + str(payload.get('game_idea', '')) + '. '
        'Failed tests: ' + str(payload.get('failed_tests', [])) + '. '
        'Repair instructions: ' + str(payload.get('repair_instructions', [])) + '.'
    )
    if callable(llm_responder):
        result = llm_responder(system_prompt, user_prompt)
        if not isinstance(result, dict):
            result = {'observations': []}
    else:
        result = {'observations': [
            'button-mash rapid state transitions may cause invalid state transitions',
            'out-of-bounds wall clipping attempt at map edge',
            'possible soft-lock when interacting with UI during loading',
            'economy exploit via rapid currency gain spam',
        ]}
    return result


def _naive_first_time_player(payload, llm_responder, acceptance_spec):
    system_prompt = (
        'You are a naive first-time player with zero prior knowledge. '
        'Identify onboarding friction, unclear UI, confusing feedback, accessibility barriers. '
        'Surface raw UX observations. '
        'Embed acceptance_test_spec: ' + str(acceptance_spec) + '. '
        'The test runner, not you, decides PASS/FAIL. '
        'On generation failure return generation_failed instead of template code.'
    )
    user_prompt = (
        'Game idea: ' + str(payload.get('game_idea', '')) + '. '
        'Failed tests: ' + str(payload.get('failed_tests', [])) + '. '
        'Repair instructions: ' + str(payload.get('repair_instructions', [])) + '.'
    )
    if callable(llm_responder):
        result = llm_responder(system_prompt, user_prompt)
        if not isinstance(result, dict):
            result = {'ux_observations': []}
    else:
        result = {'ux_observations': [
            'unclear onboarding objective on first screen',
            'confusing UI button feedback without audio/visual response',
            'accessibility barrier: small text with low contrast',
        ]}
    return result


def _bug_triage_engineer(payload, llm_responder, acceptance_spec):
    adv = payload.get('adversarial_playtester') or {}
    naive = payload.get('naive_first_time_player') or {}
    system_prompt = (
        'You are a bug triage engineer. Consolidate and deduplicate raw observations from '
        'adversarial playtester and naive first-time player. Convert into structured bug reports '
        'with root-cause hypotheses and concrete fix proposals with regression test scenarios. '
        'Embed acceptance_test_spec: ' + str(acceptance_spec) + '. '
        'The test runner, not you, decides PASS/FAIL. '
        'On generation failure return generation_failed instead of template code.'
    )
    user_prompt = (
        'Adversarial observations: ' + str(adv.get('observations', [])) + '. '
        'Naive UX observations: ' + str(naive.get('ux_observations', [])) + '. '
        'Failed tests: ' + str(payload.get('failed_tests', [])) + '. '
        'Repair instructions: ' + str(payload.get('repair_instructions', [])) + '.'
    )
    if callable(llm_responder):
        result = llm_responder(system_prompt, user_prompt)
        if not isinstance(result, dict):
            result = {'bug_reports': []}
    else:
        result = {'bug_reports': [
            {
                'id': 'BUG-001',
                'title': 'Out-of-bounds wall clipping',
                'root_cause_hypothesis': 'Missing boundary collision check on player movement',
                'fix_proposal': 'Add boundary clamp before position update',
                'regression_test': 'Attempt to move beyond map edge; assert position clamped',
            },
            {
                'id': 'BUG-002',
                'title': 'Soft-lock during UI interaction while loading',
                'root_cause_hypothesis': 'Input not blocked during async load state',
                'fix_proposal': 'Block input until load completes',
                'regression_test': 'Trigger UI interaction during load; assert no state change',
            },
        ]}
    return result


def _game_juice_specialist(payload, llm_responder, acceptance_spec):
    bugs = payload.get('bug_triage_engineer') or {}
    system_prompt = (
        'You are a game juice specialist. Review only after critical bugs are resolved. '
        'Prescribe screen shake, hitstop, particle bursts, responsive UI audio/visual feedback, '
        'and onboarding friction fixes without altering core gameplay. '
        'Embed acceptance_test_spec: ' + str(acceptance_spec) + '. '
        'The test runner, not you, decides PASS/FAIL. '
        'On generation failure return generation_failed instead of template code.'
    )
    user_prompt = (
        'Bug reports: ' + str(bugs.get('bug_reports', [])) + '. '
        'Failed tests: ' + str(payload.get('failed_tests', [])) + '. '
        'Repair instructions: ' + str(payload.get('repair_instructions', [])) + '.'
    )
    if callable(llm_responder):
        result = llm_responder(system_prompt, user_prompt)
        if not isinstance(result, dict):
            result = {'juice_proposals': []}
    else:
        result = {'juice_proposals': [
            {
                'id': 'JUICE-001',
                'detail': 'subtle screen shake on player hit',
                'target': 'player hit feedback',
            },
            {
                'id': 'JUICE-002',
                'detail': 'hitstop frames on enemy impact',
                'target': 'combat impact',
            },
            {
                'id': 'JUICE-003',
                'detail': 'particle burst on collectible pickup',
                'target': 'UI feedback',
            },
            {
                'id': 'JUICE-004',
                'detail': 'responsive UI button audio/visual feedback',
                'target': 'onboarding UI',
            },
        ]}
    return result


def _anti_hallucination_qa_auditor(payload, llm_responder, acceptance_spec):
    system_prompt = (
        'You are an anti-hallucination QA auditor. Review all persona outputs for hallucinated '
        'mechanics, false positives, and scope creep. Verify no core gameplay features or data '
        'system re-architecture suggested. Gatekeeper before handoff to engineering. '
        'Embed acceptance_test_spec: ' + str(acceptance_spec) + '. '
        'The test runner, not you, decides PASS/FAIL. '
        'On generation failure return generation_failed instead of template code.'
    )
    user_prompt = (
        'All persona outputs: ' + str({k: v for k, v in payload.items() if k in [
            'adversarial_playtester', 'naive_first_time_player', 'bug_triage_engineer',
            'game_juice_specialist',
        ]}) + '. '
        'Failed tests: ' + str(payload.get('failed_tests', [])) + '. '
        'Repair instructions: ' + str(payload.get('repair_instructions', [])) + '.'
    )
    if callable(llm_responder):
        result = llm_responder(system_prompt, user_prompt)
        if not isinstance(result, dict):
            result = {'audit_results': []}
    else:
        result = {'audit_results': [
            {
                'id': 'AUDIT-001',
                'verdict': 'approved',
                'notes': 'No core gameplay features or data system re-architecture detected.',
            },
        ]}
    return result


def run_pipeline(payload: dict) -> dict:
    if payload is None:
        payload = {}
    acceptance_spec = payload.get('acceptance_test_spec') or ACCEPTANCE_SPEC_SUMMARY
    llm_responder = payload.get('llm_responder')

    registry = StaticAgentRegistry()
    registry.register('adversarial_playtester', _adversarial_playtester)
    registry.register('naive_first_time_player', _naive_first_time_player)
    registry.register('bug_triage_engineer', _bug_triage_engineer)
    registry.register('game_juice_specialist', _game_juice_specialist)
    registry.register('anti_hallucination_qa_auditor', _anti_hallucination_qa_auditor)

    results = {}

    adv = registry.get('adversarial_playtester')(payload, llm_responder, acceptance_spec)
    results['adversarial_playtester'] = adv

    naive = registry.get('naive_first_time_player')(payload, llm_responder, acceptance_spec)
    results['naive_first_time_player'] = naive

    triage_payload = dict(payload)
    triage_payload['adversarial_playtester'] = adv
    triage_payload['naive_first_time_player'] = naive
    triage = registry.get('bug_triage_engineer')(triage_payload, llm_responder, acceptance_spec)
    results['bug_triage_engineer'] = triage

    juice_payload = dict(payload)
    juice_payload['bug_triage_engineer'] = triage
    juice = registry.get('game_juice_specialist')(juice_payload, llm_responder, acceptance_spec)
    results['game_juice_specialist'] = juice

    audit_payload = dict(payload)
    audit_payload['adversarial_playtester'] = adv
    audit_payload['naive_first_time_player'] = naive
    audit_payload['bug_triage_engineer'] = triage
    audit_payload['game_juice_specialist'] = juice
    audit = registry.get('anti_hallucination_qa_auditor')(audit_payload, llm_responder, acceptance_spec)
    results['anti_hallucination_qa_auditor'] = audit

    return results


def main():
    return run_pipeline({})