"""Feed failed checks and the previous candidate to the next attempt."""


def _repair_feedback(state):
    return {
        "failed_tests": state.failed,
        "repair_cycle": len(state.history),
        "previous_candidate": state.handoffs.get("integration", state.handoffs.get("coding")),
        "repair_instructions": f"Fix these failures and rerun all checks: {state.failed!r}",
    }
