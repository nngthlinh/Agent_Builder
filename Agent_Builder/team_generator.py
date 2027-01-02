"""Build the files of a single team from discovered specialists and trusted runtime sources."""

import ast
import json
from pathlib import Path

from .capability_discovery import INFRASTRUCTURE
from .shared_infrastructure.domain_knowledge import CATALOG

ROOT = Path(__file__).resolve().parent


def _json(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def _specialist_files(source, plan):
    """Split a single model response into independent, importable domain functions."""
    tree = ast.parse(source)
    names = set(plan["specialists"].values())
    imports = []
    functions = {}
    for node in tree.body:
        if isinstance(node, (ast.ImportFrom, ast.Import)):
            statement = ast.get_source_segment(source, node)
            if statement not in imports:
                imports.append(statement)
        elif isinstance(node, ast.FunctionDef) and node.name in names and not node.decorator_list:
            if node.name in functions:
                raise ValueError(f"Duplicate specialist {node.name}")
            functions[node.name] = ast.get_source_segment(source, node)
        elif not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                  and isinstance(node.value.value, str)):
            raise ValueError(f"Line {node.lineno}: submit imports and named specialists only. Nest helpers inside their owner.")
    missing = names - functions.keys()
    if missing:
        raise ValueError(f"Missing specialist functions: {sorted(missing)}")
    header = "\n".join(imports) + "\n\n" if imports else ""
    return {f"domain_specialists/{name}.py": header + functions[name] + "\n" for name in sorted(names)}


def read_specialists(root, plan):
    """Reconstruct only the editable functions for a repair request."""
    imports, functions = [], []
    for name in plan["specialists"].values():
        source = (root / "domain_specialists" / (name + ".py")).read_text(encoding="utf-8")
        for node in ast.parse(source).body:
            part = ast.get_source_segment(source, node)
            if isinstance(node, (ast.ImportFrom, ast.Import)):
                if part not in imports:
                    imports.append(part)
            else:
                functions.append(part)
    return "\n\n".join(imports + functions) + "\n"


def render_team(source, arch, spec, probes):
    plan = arch["team_plan"]
    steps = tuple((role, plan["specialists"][role]) for role in plan["execution_order"])
    files = _specialist_files(source, plan)
    for name in ("__init__", *INFRASTRUCTURE):
        rel = f"shared_infrastructure/{name}.py"
        files[rel] = (ROOT / rel).read_text(encoding="utf-8")
    if plan.get("profile") == "game_dev":
        files["knowledge_base/game_dev.json"] = CATALOG.read_text(encoding="utf-8")
    templates = ROOT / "templates"
    files.update({
        "__init__.py": "",
        "domain_specialists/__init__.py": "",
        "agent_team.py": (templates / "agent_team.py.tmpl").read_text(encoding="utf-8").replace(
            "__SPECIALIST_STEPS__", repr(steps)).replace("__GAME_PROFILE__", repr(plan.get("profile") == "game_dev")),
        "run.py": (templates / "run.py.tmpl").read_text(encoding="utf-8").replace(
            "__GAME_PROFILE__", repr(plan.get("profile") == "game_dev")),
        "requirements.json": _json(arch["requirements"]),
        "capabilities.json": _json(plan["capabilities"]),
        "team_config.json": _json(plan),
        "tests/acceptance/team.json": _json(spec),
        "tests/integration/contracts.json": _json({"cases": [c for c in probes if c["id"] != "tdd.contract.delivery_gate"]}),
        "tests/regression/delivery.json": _json({"cases": [c for c in probes if c["id"] == "tdd.contract.delivery_gate"]}),
    })
    return files


def write_team(root, files):
    # Only paths chosen by Builder can be written. Reject links out of the team folder.
    paths = [(root / rel, content) for rel, content in files.items()]
    for path, _ in paths:
        if path.resolve() != path or (path.exists() and not path.is_file()):
            raise ValueError(f"Unsafe team path: {path}")
    for path, content in paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode("utf-8"))


def module_contract_cases(arch_spec, example_payload=None):
    """Run probes in the same timeout-bounded subprocess as QA, with fresh imports per case."""
    probe = "exec:p = {'game_idea': 'deterministic_contract_probe', 'input': 'probe'}"
    if arch_spec.get("team_plan"):
        probe = f"exec:p = {example_payload!r}"
    repeatability = ["first == second"]
    if (arch_spec.get("team_plan") or {}).get("profile") == "game_dev":
        # Identical failures are not repeatable deliveries.
        repeatability = [
            "first.get('execution_report', {}).get('status') == 'passed'",
            "second.get('execution_report', {}).get('status') == 'passed'",
            *repeatability,
        ]
    cases = [
        {
            "id": "tdd.contract.return_dict",
            "target_artifact_kind": "python_module",
            "given": [probe],
            "when": ["exec:r = run_pipeline(p)"],
            "assertions": ["isinstance(r, dict) and bool(r)"],
        },
        {
            "id": "tdd.contract.repeatability",
            "target_artifact_kind": "python_module",
            "given": [probe],
            # Compare a snapshot so returning the same mutated dictionary cannot mask a leak.
            "when": [
                "exec:from copy import deepcopy",
                "exec:first = deepcopy(run_pipeline(dict(p)))",
                "exec:second = run_pipeline(dict(p))",
            ],
            "assertions": repeatability,
        },
    ]
    if any(key in arch_spec for key in ("requirements", "coding_prompt_requirements", "tool_contracts")):
        cases.append({
            "id": "tdd.contract.llm_responder_forwarded",
            "target_artifact_kind": "python_module",
            "given": [probe, "exec:calls = []", "exec:p['llm_responder'] = lambda s, u: calls.append((s, u)) or {}"],
            "when": ["exec:r = run_pipeline(p)"],
            "assertions": ["isinstance(r, dict)", "len(calls) >= 1"],
        })
    if arch_spec.get("team_plan"):
        cases.append({
            "id": "tdd.contract.delivery_gate",
            "target_artifact_kind": "python_module",
            "given": [probe, "exec:seen = []"],
            "when": [
                "exec:good = run_pipeline(p)",
                "exec:bad = run_pipeline(dict(p, artifact_test_runner=lambda x: {'external': False}))",
                "exec:def retry_check(product):\n    seen.append(product)\n    return {'external': len(seen) == 2}",
                "exec:p['artifact_test_runner'] = retry_check",
                "exec:fixed = run_pipeline(p)",
            ],
            "assertions": [
                "good['execution_report']['status'] == 'passed' and not good.get('generation_failed')",
                "bad.get('generation_failed') is True and bad['execution_report']['status'] == 'failed'",
                "bad['execution_report']['cycles_executed'] == 2",
                "len(seen) == 2 and fixed['execution_report']['status'] == 'passed'",
                f"fixed['execution_report']['cycle_history'][-1]['steps'] == {arch_spec['team_plan']['execution_order']!r}",
            ],
        })
    if (arch_spec.get("team_plan") or {}).get("profile") == "game_dev":
        cases.append({
            "id": "tdd.contract.integrated_game",
            "target_artifact_kind": "python_module",
            "given": [probe],
            "when": ["exec:product = run_pipeline(p)"],
            "assertions": [
                "all(product.get(key) for key in ('design', 'architecture', 'art', 'playable_html'))",
                "isinstance(product['playable_html'], str)",
                "json.loads(json.dumps(product, allow_nan=False)) == product",
                "bool(product['execution_report']['quality']['quality_criteria'])",
                "any(q['id'] == 'GAME-HTML-001' and q['status'] == 'passed' for q in product['execution_report']['quality']['results'])",
                "'<canvas' in product['playable_html'].lower() and '<script' in product['playable_html'].lower()",
            ],
        })
    return cases
