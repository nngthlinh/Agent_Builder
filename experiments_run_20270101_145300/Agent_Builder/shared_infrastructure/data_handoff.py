"""Snapshot all data while preserving the original responder callable."""

from copy import deepcopy as _snapshot


def _make_context(inputs, state, responder):
    context = _snapshot({**inputs, **state.feedback, "handoffs": state.handoffs})
    context["llm_responder"] = responder
    return context
