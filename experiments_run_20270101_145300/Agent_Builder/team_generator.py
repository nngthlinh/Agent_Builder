"""Compose the domain functions and the shared runtime into a portable Python module."""

from inspect import getsource

from .domain_specialists import TEAM_ROLES
from .shared_infrastructure.data_handoff import _make_context
from .shared_infrastructure.execution_engine import StaticAgentRegistry
from .shared_infrastructure.repair_loop import _repair_feedback
from .shared_infrastructure.state_management import _RunState
from .shared_infrastructure.test_runner import _record_checks


def runtime_suffix(plan):
    """Emit definitions without package-relative imports or a dependency on Agent_Builder."""
    names = ", ".join(plan["specialists"][role] for role in TEAM_ROLES)
    definitions = (_RunState, _make_context, _record_checks, _repair_feedback, StaticAgentRegistry)
    runtime = "\n\n".join(getsource(component).rstrip() for component in definitions)
    return (
        "\n\n# --- Builder-managed shared infrastructure ---\n"
        "from copy import deepcopy as _snapshot\n\n"
        + runtime
        + "\n\n\ndef run_pipeline(payload: dict) -> dict:\n"
        + f"    return StaticAgentRegistry({names}).run(payload)\n"
    )


def assemble_team_source(content, plan):
    suffix = runtime_suffix(plan)
    content = content.replace("\r\n", "\n")
    if content.rstrip().endswith(suffix.rstrip()):
        return content.rstrip() + "\n"
    return content.rstrip() + suffix
