"""Snapshot all data while preserving the original responder callable."""

from copy import deepcopy as _snapshot


def _make_context(inputs, state, responder):
    # Both views point at the same isolated copy. Input cannot impersonate a completed role.
    context = _snapshot({**inputs, **state.handoffs, **state.feedback, "handoffs": state.handoffs})
    context["llm_responder"] = responder
    return context
