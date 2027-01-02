"""One execution engine and one run state for the whole discovered team."""

from pathlib import Path

from .data_handoff import _make_context, _snapshot
from .repair_loop import _repair_feedback
from .state_management import _RunState
from .test_runner import _assessment, _record_checks, _validate_game_handoff


class ExecutionEngine:
    __slots__ = ("_steps", "_game_profile")
    dynamic_agent_creation = False

    def __init__(self, steps, *, game_profile=False):
        self._game_profile = game_profile
        self._steps = tuple(steps)
        roles = [role for role, _ in self._steps]
        if (len(roles) < 4 or len(set(roles)) != len(roles)
                or roles[-3:] != ["integration", "verification", "domain_qa"]):
            raise ValueError("Expected producers followed by integration, verification and domain_qa")

    def run(self, payload, max_cycles=2):
        if max_cycles < 1:
            raise ValueError("max_cycles must be positive")
        inputs = dict(payload)
        responder = inputs.pop("llm_responder", None)
        runner = inputs.pop("artifact_test_runner", None)
        state = _RunState()
        for _ in range(max_cycles):
            state.begin_attempt()
            evidence_by_role = {}
            for role, specialist in self._steps:
                state.steps.append(role)
                try:
                    output = specialist(_make_context(inputs, state, responder))
                    if not isinstance(output, dict) or not output:
                        raise ValueError(f"{role} must return a non-empty dict")
                    if output.get("generation_failed"):
                        raise ValueError(str(output.get("failure_reason") or output.get("reason")
                                             or output["generation_failed"])[:500])
                    if self._game_profile and role in ("coding", "integration"):
                        _validate_game_handoff(role, output, state.handoffs)
                    if role in ("verification", "domain_qa"):
                        output, evidence = _assessment(role, output)
                        _record_checks(role, output, state, evidence)
                        evidence_by_role[role] = _snapshot(evidence)
                    state.handoffs[role] = _snapshot(output)
                    if role == "verification" and runner is not None:
                        try:
                            checks = runner(_snapshot(state.handoffs["integration"]))
                            _record_checks("artifact", checks, state)
                            state.handoffs["artifact_checks"] = _snapshot(checks)
                        except Exception as exc:
                            evidence = {"id": "artifact", "actual": f"{type(exc).__name__}: {exc}"}
                            state.failed.append(evidence)
                            state.handoffs["artifact_checks"] = {"runner_error": False}
                except Exception as exc:
                    detail = f"{type(exc).__name__}: {exc}"
                    # Include the innermost specialist location, never locals or the payload.
                    code = getattr(specialist, "__code__", None)
                    frame = exc.__traceback__
                    location = ""
                    while code is not None and frame is not None:
                        if frame.tb_frame.f_code.co_filename == code.co_filename:
                            location = f" ({Path(code.co_filename).name}:{frame.tb_lineno})"
                        frame = frame.tb_next
                    state.failed.append({"id": role, "actual": detail + location})
                    break
            report = state.finish_attempt()
            if not state.failed:
                return {
                    **state.handoffs["integration"],
                    "verification": {"checks": state.handoffs["verification"],
                                     "evidence": evidence_by_role["verification"]},
                    "domain_qa": {
                        "checks": state.handoffs["domain_qa"],
                        "evidence": {**evidence_by_role["domain_qa"], "passed": list(state.passed),
                                     "artifact_checks": state.handoffs.get("artifact_checks", {})},
                    },
                    "execution_report": report,
                }
            state.feedback = _repair_feedback(state)
        failure = state.failed[0]
        return {
            "generation_failed": True,
            "failure_reason": f"{failure['id']}: {failure['actual']}",
            "execution_report": report,
        }
