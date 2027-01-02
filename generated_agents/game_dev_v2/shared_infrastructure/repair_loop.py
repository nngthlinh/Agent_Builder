"""Feed failed checks and the previous candidate to the next attempt."""


def _repair_feedback(state):
    candidate = state.handoffs.get("integration")
    if candidate is None and state.handoffs:
        candidate = next(reversed(state.handoffs.values()))
    return {
        "failed_tests": state.failed,
        "repair_cycle": len(state.history),
        "previous_candidate": candidate,
        "repair_instructions": f"Fix these failures and rerun all checks: {state.failed!r}",
    }
