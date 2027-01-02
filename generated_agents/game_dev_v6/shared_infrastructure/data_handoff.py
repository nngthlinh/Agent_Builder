"""Snapshot all data while preserving the original responder callable."""

from copy import deepcopy as _snapshot
import json
import math


def _json_handoff(role, output):
    """Copy a Game Dev result into deterministic JSON data before another role sees it."""
    active = set()

    def convert(value, path):
        if value is None or isinstance(value, (str, bool, int)):
            return value
        if isinstance(value, float):
            if not math.isfinite(value):
                raise ValueError(f"{path}: non-finite number in JSON handoff")
            return value
        if not isinstance(value, (dict, list, tuple, set, frozenset)):
            raise TypeError(f"{path}: {type(value).__name__} is not JSON data")
        if id(value) in active:
            raise ValueError(f"{path}: circular reference in JSON handoff")
        active.add(id(value))
        try:
            if isinstance(value, dict):
                result = {}
                for key, item in value.items():
                    if not isinstance(key, str):
                        raise TypeError(f"{path}: expected string key, got {type(key).__name__}")
                    result[key] = convert(item, f"{path}.{key}")
                return result
            items = [convert(item, f"{path}[{i}]") for i, item in enumerate(value)]
            if isinstance(value, (set, frozenset)):
                # Mixed element types may not compare directly. Use a stable JSON sort key.
                items.sort(key=lambda item: json.dumps(item, sort_keys=True, allow_nan=False))
            return items
        finally:
            active.remove(id(value))

    return convert(output, role)


def _make_context(inputs, state, responder):
    # Both views point at the same isolated copy. Input cannot impersonate a completed role.
    context = _snapshot({**inputs, **state.handoffs, **state.feedback, "handoffs": state.handoffs})
    context["llm_responder"] = responder
    return context
