"""Builder-generated entry point. All specialists share one execution engine."""

from importlib import import_module
from pathlib import Path
from runpy import run_path
import sys
from types import ModuleType
from uuid import uuid4

_ROOT = Path(__file__).resolve().parent
_STEPS = (('design', 'game_design_producer'), ('architecture', 'game_architecture_producer'), ('art', 'game_art_producer'), ('coding', 'game_coding_producer'), ('integration', 'game_integration_producer'), ('verification', 'game_verification_producer'), ('domain_qa', 'game_domain_qa_producer'))


def _load_engine():
    # The Builder and standalone consumers may import this file by path.
    package = "_generated_team_" + uuid4().hex
    namespace = ModuleType(package)
    namespace.__path__ = [str(_ROOT)]
    sys.modules[package] = namespace
    try:
        return import_module(package + ".shared_infrastructure.execution_engine").ExecutionEngine
    finally:
        for name in tuple(sys.modules):
            if name == package or name.startswith(package + "."):
                sys.modules.pop(name, None)


class StaticAgentRegistry(_load_engine()):
    def __init__(self):
        # Read current source on every attempt to verify a freshly repaired file.
        steps = [(role, run_path(str(_ROOT / "domain_specialists" / (name + ".py")))[name])
                 for role, name in _STEPS]
        super().__init__(steps, game_profile=True)


def run_pipeline(payload: dict) -> dict:
    if True and (not isinstance(payload, dict) or not isinstance(payload.get("game_idea"), str)
                             or not payload["game_idea"].strip()):
        reason = "game_idea must be a non-empty string"
        return {"generation_failed": True, "failure_reason": reason, "execution_report": {
            "status": "failed", "cycles_executed": 0, "cycle_history": [], "passed": [],
            "failed": [{"id": "input.game_idea", "actual": reason}],
        }}
    return StaticAgentRegistry().run(payload)
