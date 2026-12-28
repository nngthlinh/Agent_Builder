"""Acceptance Gate test suite for Agent_Builder generated agent teams (Run 2 TDD baseline).

Implements 3 acceptance gates over all `generated_agents/*/agent_team.py` modules:
1. ASTStaticGate     - Syntax check, duplicate dict-literal key detection, StaticAgentRegistry presence.
2. RuntimeSmokeGate  - Single execution with signature-matched fake inputs; asserts non-None result.
3. RepeatabilityGate - 6 consecutive runs on the SAME loaded module instance to expose global state leaks.
"""

from __future__ import annotations

import ast
import contextlib
import dataclasses
import enum
import importlib.util
import inspect
import io
from pathlib import Path
import re
import sys
from types import ModuleType
from typing import Any, Callable
import unittest


REPO_ROOT = Path(__file__).resolve().parents[1]
GENERATED_AGENTS_DIR = REPO_ROOT / "generated_agents"

# Exclude duplicate/draft folders such as "game_dev_prototype_nvidia (1)"
EXCLUDED_DIRS: list[re.Pattern[str]] = [
    re.compile(r"^game_dev_prototype_nvidia\s*\(\d+\)$"),
    re.compile(r".*\s+\(\d+\)$"),
]

# Modules requiring live interactive HITL input() and external LLM calls
SKIP_RUNTIME_AGENTS: dict[str, str] = {
    "phd_cv_analyzer_hybrid_claude": (
        "Requires interactive HITL input() and live litellm LLM completion"
    ),
}

# Candidate entry-point names across Run 2 generated agent teams (ordered from specific runner to main)
ENTRY_POINT_CANDIDATES: tuple[str, ...] = (
    "run_pipeline",
    "run_linear_pipeline",
    "run_linear_flow",
    "run_linear",
    "run_tailoring_pipeline",
    "run_team",
    "run",
    "main",
)

FAKE_CV_TEXT = (
    "Generic Marketing Specialist CV\n\n"
    "Summary: Marketing coordinator with 4 years of experience running social media "
    "campaigns, brand storytelling, newsletter copywriting, and trade-show events.\n\n"
    "Experience:\n"
    "- Managed social media calendars across LinkedIn and Instagram, increasing engagement by 35%.\n"
    "- Produced promotional brochures, landing page copy, and seasonal email campaigns.\n\n"
    "Skills: Content Marketing, Copywriting, HubSpot, Canva, Google Analytics, English."
)

FAKE_JD_TEXT = (
    "Senior Backend Systems Engineer (Remote - English required)\n"
    "Requirements:\n"
    "- Must have 5+ years of backend engineering experience with Python and Rust in production.\n"
    "- Required proficiency in Kubernetes cluster operations, Docker, gRPC, and distributed systems.\n"
    "- Experience designing high-throughput microservices, PostgreSQL storage, and CI/CD pipelines.\n"
    "- Responsible for owning service reliability, latency SLAs, and cloud infrastructure."
)

FAKE_DESIGN_PROMPT = "Responsive momentum-based movement and dash core mechanic"

FAKE_GAP_ANALYSIS: dict[str, Any] = {
    "fit_score": 15.0,
    "buckets": {"strong": 0, "unclear": 1, "missing": 3},
    "missing": [
        "Python and Rust distributed backend services",
        "Kubernetes cluster operations",
        "gRPC high-throughput microservices",
    ],
}


def _discover_agent_team_files() -> list[tuple[str, Path]]:
    """Return sorted (agent_dir_name, file_path) pairs excluding draft duplicate folders."""
    discovered: list[tuple[str, Path]] = []
    for file_path in sorted(GENERATED_AGENTS_DIR.glob("*/agent_team.py")):
        dir_name = file_path.parent.name
        if any(pattern.search(dir_name) for pattern in EXCLUDED_DIRS):
            continue
        discovered.append((dir_name, file_path))
    return discovered


@contextlib.contextmanager
def _loaded_agent_module(agent_name: str, file_path: Path):
    """Dynamically load an agent_team.py module with a unique sys.modules entry and clean up."""
    safe_suffix = re.sub(r"[^0-9a-zA-Z_]", "_", agent_name)
    module_name = f"gen_{safe_suffix}"
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to build module spec for {file_path}")

    module = importlib.util.module_from_spec(spec)
    # Must register in sys.modules BEFORE exec_module so @dataclass resolves cls.__module__
    sys.modules[module_name] = module
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            spec.loader.exec_module(module)
        yield module
    finally:
        sys.modules.pop(module_name, None)


def _locate_entry_point(module: ModuleType) -> tuple[str, Callable[..., Any]]:
    """Locate the primary runner function in a generated agent_team module."""
    for name in ENTRY_POINT_CANDIDATES:
        attr = getattr(module, name, None)
        if callable(attr) and inspect.isfunction(attr):
            return name, attr

    for name, attr in inspect.getmembers(module, inspect.isfunction):
        if name.startswith("run_") and attr.__module__ == module.__name__:
            return name, attr

    raise LookupError(f"No callable runner entry point found in {module.__name__}")


def _build_shared_state(module: ModuleType) -> Any:
    """Instantiate the module's SharedState if available and seed tracking records when supported."""
    state_cls = getattr(module, "SharedState", None)
    if state_cls is None or not callable(state_cls):
        return None

    state = state_cls()
    # Seed Stage-4 tracking state when SharedState exposes publish(key, payload)
    if hasattr(state, "publish") and callable(state.publish):
        state.publish(
            "pipeline_state",
            {
                "applications": [
                    {
                        "company": "CloudScale",
                        "role": "Senior Backend Systems Engineer",
                        "cv_version": "v1.0",
                        "stage": "applied",
                        "recruiter": "A. Taylor",
                        "submitted_date": "2026-01-10",
                        "follow_up_date": "2026-01-17",
                    }
                ]
            },
        )
    return state


def _build_registry(module: ModuleType, shared_state: Any = None) -> Any:
    """Build a registry via module factory (build_agent_team / build_registry) or StaticAgentRegistry."""
    for factory_name in ("build_agent_team", "build_registry"):
        factory = getattr(module, factory_name, None)
        if callable(factory):
            sig = inspect.signature(factory)
            params = list(sig.parameters.values())
            if params and shared_state is not None:
                return factory(shared_state)
            return factory()

    reg_cls = getattr(module, "StaticAgentRegistry", None)
    if callable(reg_cls):
        sig = inspect.signature(reg_cls)
        required = [
            p
            for p in sig.parameters.values()
            if p.default is inspect.Parameter.empty
            and p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        ]
        if not required:
            return reg_cls()

    if hasattr(module, "REGISTRY"):
        return getattr(module, "REGISTRY")

    raise LookupError(f"Cannot construct StaticAgentRegistry for {module.__name__}")


def _build_filtering_payload(module: ModuleType) -> dict[str, Any]:
    """Construct Stage-1 JD filtering payload matching job_hunting_filtering_nvidia schemas."""
    nn_cls = getattr(module, "CandidateNonNegotiables", None)
    jd_cls = getattr(module, "JDText", None)
    if callable(nn_cls) and callable(jd_cls):
        return {
            "candidate_non_negotiables": nn_cls(
                location_remote=["Remote"],
                compensation_floor=120000,
                required_languages=["English"],
                min_years_experience=3,
            ),
            "jd_text": [
                jd_cls(
                    jd_id="jd-backend-001",
                    title="Senior Backend Systems Engineer",
                    company="CloudScale",
                    text=FAKE_JD_TEXT,
                )
            ],
        }
    return {"cv_text": FAKE_CV_TEXT, "jd_text": FAKE_JD_TEXT}


def _build_fake_call_args(
    module: ModuleType, entry_fn: Callable[..., Any]
) -> tuple[list[Any], dict[str, Any]]:
    """Construct positional/keyword arguments matching entry_fn's signature."""
    sig = inspect.signature(entry_fn)
    params = list(sig.parameters.values())

    needs_state = any(
        p.default is inspect.Parameter.empty
        and (p.name == "state" or "SharedState" in str(p.annotation))
        for p in params
    )
    needs_registry = any(
        p.default is inspect.Parameter.empty
        and (p.name == "registry" or "StaticAgentRegistry" in str(p.annotation))
        for p in params
    )

    shared_state = _build_shared_state(module) if (needs_state or needs_registry) else None
    registry = _build_registry(module, shared_state) if needs_registry else None

    args: list[Any] = []
    kwargs: dict[str, Any] = {}

    for param in params:
        if param.default is not inspect.Parameter.empty:
            continue
        if param.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD):
            continue

        pname = param.name.lower()
        annot = str(param.annotation)

        if pname == "registry" or "StaticAgentRegistry" in annot:
            value: Any = registry
        elif pname == "state" or "SharedState" in annot:
            value = shared_state
        elif pname == "base_cv":
            value = {
                "summary": FAKE_CV_TEXT,
                "skills": ["Content Marketing", "Copywriting", "HubSpot", "Canva"],
            }
        elif "cv" in pname:
            value = FAKE_CV_TEXT
        elif "gap" in pname:
            value = dict(FAKE_GAP_ANALYSIS)
        elif "jd" in pname or "job_description" in pname or "call" in pname:
            value = FAKE_JD_TEXT
        elif "payload" in pname or "dict" in annot.lower():
            value = _build_filtering_payload(module)
        elif pname == "argv":
            value = ["agent_team.py"]
        else:
            value = FAKE_DESIGN_PROMPT

        if param.kind == inspect.Parameter.KEYWORD_ONLY:
            kwargs[param.name] = value
        else:
            args.append(value)

    return args, kwargs


def _extract_structure(obj: Any) -> Any:
    """Extract recursive type-and-shape signature to detect state-leak growth across runs."""
    if obj is None or isinstance(obj, (bool, int, float, enum.Enum)):
        return ("scalar", type(obj).__qualname__)
    if isinstance(obj, (str, bytes)):
        return (type(obj).__qualname__, len(obj))
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return (
            "dataclass",
            type(obj).__qualname__,
            tuple(
                (field.name, _extract_structure(getattr(obj, field.name)))
                for field in dataclasses.fields(obj)
            ),
        )
    if isinstance(obj, dict):
        return (
            "dict",
            len(obj),
            tuple(
                (str(k), _extract_structure(v))
                for k, v in sorted(obj.items(), key=lambda item: str(item[0]))
            ),
        )
    if isinstance(obj, (list, tuple)):
        return (
            type(obj).__qualname__,
            len(obj),
            tuple(_extract_structure(item) for item in obj),
        )
    if isinstance(obj, (set, frozenset)):
        return (
            type(obj).__qualname__,
            len(obj),
            tuple(sorted(repr(_extract_structure(item)) for item in obj)),
        )
    if hasattr(obj, "__dict__"):
        return (
            "object",
            type(obj).__qualname__,
            tuple(
                (k, _extract_structure(v))
                for k, v in sorted(vars(obj).items(), key=lambda item: item[0])
            ),
        )
    return ("other", type(obj).__qualname__)


class ASTStaticGate(unittest.TestCase):
    """Gate 1: Static AST verification without executing generated code."""

    def setUp(self) -> None:
        self.agent_files = _discover_agent_team_files()
        self.assertGreater(
            len(self.agent_files),
            0,
            f"No agent_team.py files discovered under {GENERATED_AGENTS_DIR}",
        )
        discovered_names = {name for name, _ in self.agent_files}
        self.assertNotIn(
            "game_dev_prototype_nvidia (1)",
            discovered_names,
            "Duplicate draft folder 'game_dev_prototype_nvidia (1)' must be filtered out",
        )

    def test_parses_without_syntax_error(self) -> None:
        """Every generated agent_team.py must parse cleanly with ast.parse."""
        for agent_name, file_path in self.agent_files:
            with self.subTest(agent=agent_name):
                source = file_path.read_text(encoding="utf-8")
                try:
                    ast.parse(source, filename=str(file_path))
                except SyntaxError as exc:
                    self.fail(
                        f"[{agent_name}] SyntaxError at line {exc.lineno}: {exc.msg}"
                    )

    def test_no_duplicate_dict_keys(self) -> None:
        """No dict literal may contain duplicate constant keys (silent overwrite bug)."""
        for agent_name, file_path in self.agent_files:
            with self.subTest(agent=agent_name):
                source = file_path.read_text(encoding="utf-8")
                try:
                    tree = ast.parse(source, filename=str(file_path))
                except SyntaxError as exc:
                    self.fail(
                        f"[{agent_name}] Cannot check dict keys due to SyntaxError at line {exc.lineno}: {exc.msg}"
                    )

                duplicates: list[str] = []
                for node in ast.walk(tree):
                    if not isinstance(node, ast.Dict):
                        continue
                    seen_keys: dict[tuple[type[Any], Any], int] = {}
                    for key_node in node.keys:
                        if not isinstance(key_node, ast.Constant):
                            continue
                        typed_key = (type(key_node.value), key_node.value)
                        if typed_key in seen_keys:
                            duplicates.append(
                                f"key {key_node.value!r} at line {key_node.lineno} "
                                f"(first defined at line {seen_keys[typed_key]})"
                            )
                        else:
                            seen_keys[typed_key] = key_node.lineno

                if duplicates:
                    self.fail(
                        f"[{agent_name}] Duplicate dict literal key(s) detected: "
                        + "; ".join(duplicates)
                    )

    def test_static_agent_registry_defined(self) -> None:
        """Every generated agent_team.py must define class StaticAgentRegistry."""
        for agent_name, file_path in self.agent_files:
            with self.subTest(agent=agent_name):
                source = file_path.read_text(encoding="utf-8")
                try:
                    tree = ast.parse(source, filename=str(file_path))
                except SyntaxError as exc:
                    self.fail(
                        f"[{agent_name}] Cannot check StaticAgentRegistry due to SyntaxError at line {exc.lineno}: {exc.msg}"
                    )

                has_registry = any(
                    isinstance(node, ast.ClassDef) and node.name == "StaticAgentRegistry"
                    for node in ast.walk(tree)
                )
                if not has_registry:
                    self.fail(
                        f"[{agent_name}] Missing required ClassDef 'StaticAgentRegistry'"
                    )


class RuntimeSmokeGate(unittest.TestCase):
    """Gate 2: Execute each generated team once with fake inputs and assert non-None output."""

    def setUp(self) -> None:
        self.agent_files = _discover_agent_team_files()
        self.assertGreater(len(self.agent_files), 0)

    def test_single_run_smoke(self) -> None:
        """Each agent_team entry point must run once without exception and return non-None."""
        for agent_name, file_path in self.agent_files:
            with self.subTest(agent=agent_name):
                if agent_name in SKIP_RUNTIME_AGENTS:
                    self.skipTest(SKIP_RUNTIME_AGENTS[agent_name])

                try:
                    with _loaded_agent_module(agent_name, file_path) as module:
                        entry_name, entry_fn = _locate_entry_point(module)
                        args, kwargs = _build_fake_call_args(module, entry_fn)
                        with contextlib.redirect_stdout(io.StringIO()):
                            result = entry_fn(*args, **kwargs)
                except unittest.SkipTest:
                    raise
                except Exception as exc:
                    self.fail(
                        f"[{agent_name}] Smoke run failed in {entry_name if 'entry_name' in locals() else '<import>'}() "
                        f"with {type(exc).__name__}: {exc}"
                    )

                self.assertIsNotNone(
                    result,
                    f"[{agent_name}] Entry point '{entry_name}()' returned None instead of pipeline output",
                )


class RepeatabilityGate(unittest.TestCase):
    """Gate 3: Execute each generated team 6 consecutive times on the SAME module instance."""

    REPEAT_COUNT = 6

    def setUp(self) -> None:
        self.agent_files = _discover_agent_team_files()
        self.assertGreater(len(self.agent_files), 0)

    def test_six_consecutive_runs_without_state_leak(self) -> None:
        """Running 6 times without re-importing must not crash or bloat output structure."""
        for agent_name, file_path in self.agent_files:
            with self.subTest(agent=agent_name):
                if agent_name in SKIP_RUNTIME_AGENTS:
                    self.skipTest(SKIP_RUNTIME_AGENTS[agent_name])

                try:
                    with _loaded_agent_module(agent_name, file_path) as module:
                        entry_name, entry_fn = _locate_entry_point(module)
                        results: list[Any] = []
                        for run_idx in range(1, self.REPEAT_COUNT + 1):
                            try:
                                args, kwargs = _build_fake_call_args(module, entry_fn)
                                with contextlib.redirect_stdout(io.StringIO()):
                                    res = entry_fn(*args, **kwargs)
                                results.append(res)
                            except Exception as exc:
                                self.fail(
                                    f"[{agent_name}] {entry_name}() crashed on run "
                                    f"{run_idx}/{self.REPEAT_COUNT} with {type(exc).__name__}: {exc}"
                                )
                except (unittest.SkipTest, AssertionError):
                    raise
                except Exception as exc:
                    self.fail(
                        f"[{agent_name}] Module load/setup failed with {type(exc).__name__}: {exc}"
                    )

                self.assertIsNotNone(
                    results[0],
                    f"[{agent_name}] {entry_name}() returned None on run 1/{self.REPEAT_COUNT}; "
                    "cannot verify output structure against state leakage",
                )

                struct_first = _extract_structure(results[0])
                struct_last = _extract_structure(results[-1])
                self.assertEqual(
                    struct_first,
                    struct_last,
                    f"[{agent_name}] Output structure diverged/bloated between run 1 and "
                    f"run {self.REPEAT_COUNT} in {entry_name}()",
                )


if __name__ == "__main__":
    unittest.main()
