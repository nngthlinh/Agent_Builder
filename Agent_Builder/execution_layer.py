"""Deterministic Execution & Verification Layer for Agent_Builder (W3).

Pure deterministic test execution — zero LLM calls inside this module.
- Computes SHA-256 over `tests/acceptance/` before/after runs and hard-fails
  with `"test_tampering"` if any test file changed during a repair cycle.
- Executes `"html5_canvas"` acceptance cases headlessly via Node's `vm` module
  using `Agent_Builder/execution_layer/js_harness.js`.
- Executes `"python_module"` acceptance cases in an isolated Python subprocess
  (pytest or declarative assertions).
- Formats repair prompts from `Agent_Builder/prompts/repair_prompt.md` embedding
  the raw structured JSON failure evidence verbatim.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Union

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ACCEPTANCE_DIR = REPO_ROOT / "tests" / "acceptance"
JS_HARNESS_PATH = Path(__file__).resolve().parent / "execution_layer" / "js_harness.js"
REPAIR_PROMPT_TEMPLATE_PATH = Path(__file__).resolve().parent / "prompts" / "repair_prompt.md"

_PYTHON_SUBPROCESS_RUNNER = r"""
import ast
import importlib.util
import inspect
import json
import math
import pathlib
import re
import sys
import traceback

payload = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
mod_path = pathlib.Path(payload["module_path"]).resolve()
cases = payload.get("cases") or []


def _failure_phase(exc, default):
    # A NameError raised inside run_pipeline is an implementation failure.
    frames = traceback.extract_tb(exc.__traceback__)
    if isinstance(exc, (NameError, SyntaxError)) and not any(f.filename == str(mod_path) for f in frames):
        return "test_expression"
    return default


def _as_list(val):
    if val is None:
        return []
    if isinstance(val, str):
        stripped = val.strip()
        return [stripped] if stripped else []
    return list(val)


def _pipeline_evidence(expression, namespace):
    # Report the rejected product referenced by this assertion. Ignore unrelated negative probes.
    try:
        tree = ast.parse(expression, mode="eval")
        referenced = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    except SyntaxError:
        return {}
    # A callback counter can fail before the pipeline ever reaches the callback.
    # Attribute it only when the case has a single unambiguous pipeline result.
    if any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "len"
           and len(n.args) == 1 and isinstance(n.args[0], ast.Name)
           and isinstance(namespace.get(n.args[0].id), list) and not namespace[n.args[0].id]
           for n in ast.walk(tree)):
        candidates = [key for key, value in namespace.items()
                      if isinstance(value, dict) and isinstance(value.get("execution_report"), dict)]
        if len(candidates) == 1:
            referenced.add(candidates[0])
    results = {}
    for name in sorted(referenced):
        value = namespace.get(name)
        if not isinstance(value, dict):
            continue
        report = value.get("execution_report")
        if not isinstance(report, dict) or report.get("status") != "failed":
            continue
        failures = report.get("failed") or []
        results[name] = {
            "reason": str(value.get("failure_reason", ""))[:500],
            "failures": [
                {"id": str(item.get("id", "")), "actual": str(item.get("actual", ""))[:500],
                 **({"detail": str(item["detail"])[:300]} if item.get("detail") else {})}
                for item in failures[:10] if isinstance(item, dict)
            ],
        }
    return {"pipeline_failures": results} if results else {}


spec = importlib.util.spec_from_file_location("target_artifact_mod", str(mod_path))
if spec is None or spec.loader is None:
    print(json.dumps({
        "passed": [],
        "failed": [{
            "id": "python_runner.import_failed",
            "scenario": f"Import Python module {mod_path.name}",
            "expected": "Importable Python module",
            "actual": "Could not create module spec",
            "evidence": {"module_path": str(mod_path)},
        }],
    }))
    sys.exit(0)

passed = []
failed = []

# Reserve stdout for the report. Generated modules may print during import or execution.
report_stream = sys.stdout
sys.stdout = sys.stderr
source = mod_path.read_bytes()

for case in cases:
    cid = str(case.get("id") or case.get("case_id") or "unnamed_py_case")
    given_steps = _as_list(case.get("given"))
    when_steps = _as_list(case.get("when"))
    scenario = str(case.get("scenario") or "; ".join(str(x) for x in given_steps + when_steps))
    module = importlib.util.module_from_spec(spec)
    sys.modules["target_artifact_mod"] = module
    try:
        # A same-size repair within one second can leave a stale .pyc cache hit.
        exec(compile(source, str(mod_path), "exec"), module.__dict__)
    except Exception as exc:
        failed.append({
            "id": cid,
            "scenario": scenario,
            "expected": "Module imports without exception",
            "actual": f"{type(exc).__name__}: {exc}",
            "evidence": {"phase": "import", "module_path": str(mod_path)},
        })
        continue

    ns = {
        "module": module,
        "__builtins__": __builtins__,
        "inspect": inspect,
        "json": json,
        "math": math,
        "re": re,
    }
    ns.update({k: getattr(module, k) for k in dir(module) if not k.startswith("__")})

    step_error = None
    for step in given_steps + when_steps:
        code = None
        if isinstance(step, dict) and step.get("action") in ("exec", "eval"):
            code = step.get("code")
        elif isinstance(step, str) and step.strip().startswith(("exec:", "eval:")):
            code = step.strip().split(":", 1)[1]
        if code:
            try:
                exec(code.strip(), ns, ns)
            except Exception as exc:
                step_phase = _failure_phase(exc, "steps")
                step_error = f"{type(exc).__name__}: {exc}"
                break

    if step_error is not None:
        failed.append({
            "id": cid,
            "scenario": scenario,
            "expected": "Given/When setup executes cleanly",
            "actual": step_error,
            "evidence": {"phase": step_phase},
        })
        continue

    assertions = _as_list(case.get("assertions"))
    if not assertions:
        failed.append({
            "id": cid,
            "scenario": scenario,
            "expected": "At least one executable assertion",
            "actual": "0 assertions",
            "evidence": {"phase": "assertions_missing"},
        })
        continue

    case_failed = False
    for a_spec in assertions:
        if isinstance(a_spec, dict):
            expr = str(a_spec.get("expr") or "")
            desc = str(a_spec.get("description") or expr)
            expected = a_spec.get("expected", True)
            actual_expr = a_spec.get("actual_expr")
        else:
            expr = str(a_spec)
            desc = expr
            expected = True
            actual_expr = None

        expr_stripped = expr.strip()
        try:
            ok = bool(eval(expr_stripped, ns, ns))
        except SyntaxError as syn_exc:
            # Allow valid Python `assert ...` blocks if ast.parse(..., mode='exec') contains an Assert node
            ran_exec_assert = False
            try:
                parsed_stmt = ast.parse(expr_stripped, mode="exec")
                if any(isinstance(n, ast.Assert) for n in ast.walk(parsed_stmt)):
                    ran_exec_assert = True
                    exec(compile(parsed_stmt, "<assertion>", "exec"), ns, ns)
                    ok = True
            except AssertionError as ass_exc:
                ok = False
                actual = f"AssertionError: {ass_exc}" if str(ass_exc) else False
                failed.append({
                    "id": cid,
                    "scenario": scenario,
                    "expected": expected,
                    "actual": actual,
                    "evidence": {"failed_assertion": desc, "expression": expr, **_pipeline_evidence(expr, ns)},
                })
                case_failed = True
                break
            except Exception as exec_exc:
                if ran_exec_assert:
                    ok = False
                    failed.append({
                        "id": cid,
                        "scenario": scenario,
                        "expected": expected,
                        "actual": f"{type(exec_exc).__name__}: {exec_exc}",
                        "evidence": {"failed_assertion": desc, "expression": expr, **_pipeline_evidence(expr, ns)},
                    })
                    case_failed = True
                    break
            if not ran_exec_assert:
                failed.append({
                    "id": cid,
                    "scenario": scenario,
                    "expected": expected,
                    "actual": f"SyntaxError: {syn_exc}",
                    "evidence": {"phase": "test_expression", "failed_assertion": desc, "expression": expr},
                })
                case_failed = True
                break
        except Exception as exc:
            ok = False
            actual = f"{type(exc).__name__}: {exc}"
            failed.append({
                "id": cid,
                "scenario": scenario,
                "expected": expected,
                "actual": actual,
                "evidence": {"phase": _failure_phase(exc, "assertions"), "failed_assertion": desc, "expression": expr, **_pipeline_evidence(expr, ns)},
            })
            case_failed = True
            break

        if not ok:
            if actual_expr:
                try:
                    actual = eval(actual_expr, ns, ns)
                except Exception as exc:
                    actual = f"{type(exc).__name__}: {exc}"
            else:
                actual = False
            failed.append({
                "id": cid,
                "scenario": scenario,
                "expected": expected,
                "actual": actual,
                "evidence": {"failed_assertion": desc, "expression": expr, **_pipeline_evidence(expr, ns)},
            })
            case_failed = True
            break

    if not case_failed:
        passed.append(cid)

print(json.dumps({"passed": passed, "failed": failed}, default=str), file=report_stream)
"""


def compute_tests_hash(
    acceptance_dir: Optional[Union[str, Path]] = None,
    extra_test_files: Optional[Iterable[Union[str, Path]]] = None,
) -> str:
    """Compute a deterministic aggregate SHA-256 digest of all acceptance test files."""
    acc_root = Path(acceptance_dir).resolve() if acceptance_dir is not None else DEFAULT_ACCEPTANCE_DIR.resolve()
    files_to_hash: List[Path] = []
    if acc_root.is_dir():
        for p in acc_root.rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts and not p.name.endswith(".pyc"):
                files_to_hash.append(p.resolve())
    for extra in extra_test_files or []:
        ep = Path(extra).resolve()
        if ep.is_file() and ep not in files_to_hash:
            files_to_hash.append(ep)

    files_to_hash.sort(key=lambda p: p.as_posix())
    hasher = hashlib.sha256()
    for file_path in files_to_hash:
        try:
            rel_label = file_path.relative_to(acc_root).as_posix()
        except ValueError:
            rel_label = file_path.name
        file_digest = hashlib.sha256(file_path.read_bytes()).hexdigest()
        hasher.update(f"{rel_label}:{file_digest}\n".encode("utf-8"))
    return hasher.hexdigest()


def load_acceptance_spec(spec_or_path: Union[str, Path, Dict[str, Any], List[Dict[str, Any]]]) -> Dict[str, Any]:
    """Normalize an acceptance spec from a file path, dict, or list of case dicts."""
    if isinstance(spec_or_path, (str, Path)):
        path = Path(spec_or_path)
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return {"cases": data, "_source_path": str(path.resolve())}
        if isinstance(data, dict):
            if "cases" not in data and isinstance(data.get("acceptance_test_spec"), dict):
                data = data["acceptance_test_spec"]
            return {**data, "_source_path": str(path.resolve())}
        raise ValueError(f"Unsupported acceptance spec JSON root in {path}")
    if isinstance(spec_or_path, list):
        return {"cases": list(spec_or_path)}
    if isinstance(spec_or_path, dict):
        if "cases" not in spec_or_path and isinstance(spec_or_path.get("acceptance_test_spec"), dict):
            return dict(spec_or_path["acceptance_test_spec"])
        return dict(spec_or_path)
    raise TypeError(f"Unsupported acceptance_spec type: {type(spec_or_path).__name__}")


def resolve_acceptance_spec_for_idea(
    game_idea: str,
    acceptance_dir: Optional[Union[str, Path]] = None,
) -> Optional[Path]:
    """Match an owned acceptance spec in `tests/acceptance/` by domain keywords if present."""
    acc_root = Path(acceptance_dir).resolve() if acceptance_dir is not None else DEFAULT_ACCEPTANCE_DIR.resolve()
    if not acc_root.is_dir():
        return None
    idea_lower = (game_idea or "").lower()
    for spec_file in sorted(acc_root.glob("*.json")):
        try:
            data = json.loads(spec_file.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        keywords = [str(k).lower() for k in (data.get("match_keywords") or [])]
        if keywords and any(kw in idea_lower for kw in keywords):
            return spec_file
    return None


def _normalize_artifact_paths(
    artifact_paths: Union[str, Path, Sequence[Union[str, Path]], Mapping[str, Union[str, Path]]]
) -> Dict[str, Path]:
    """Map artifact kinds (`html5_canvas`, `python_module`) to concrete file paths."""
    resolved: Dict[str, Path] = {}
    if isinstance(artifact_paths, (str, Path)):
        paths = [Path(artifact_paths)]
    elif isinstance(artifact_paths, Mapping):
        for key, val in artifact_paths.items():
            if val is None:
                continue
            p = Path(val)
            if key in ("html5_canvas", "html", "playable_html"):
                resolved["html5_canvas"] = p
            elif key in ("python_module", "python", "py"):
                resolved["python_module"] = p
            elif p.suffix.lower() in (".html", ".htm"):
                resolved["html5_canvas"] = p
            elif p.suffix.lower() == ".py":
                resolved["python_module"] = p
        return resolved
    else:
        paths = [Path(p) for p in artifact_paths]

    for p in paths:
        if p.suffix.lower() in (".html", ".htm"):
            resolved["html5_canvas"] = p
        elif p.suffix.lower() == ".py":
            resolved["python_module"] = p
    return resolved


def _run_html5_canvas_cases(
    html_path: Optional[Path],
    cases: List[Dict[str, Any]],
    timeout_seconds: float = 15.0,
) -> Dict[str, Any]:
    if html_path is None or not html_path.is_file():
        return {
            "passed": [],
            "failed": [
                {
                    "id": str(c.get("id") or c.get("case_id") or "html5_case"),
                    "scenario": str(c.get("scenario") or "Execute HTML5 canvas acceptance test"),
                    "expected": "Existing playable HTML5 <canvas> artifact",
                    "actual": f"Missing artifact: {html_path}",
                    "evidence": {"artifact_kind": "html5_canvas", "path": str(html_path)},
                }
                for c in cases
            ],
        }

    node_bin = shutil.which("node")
    if not node_bin:
        raise RuntimeError("Node.js binary ('node') is required for html5_canvas execution layer.")
    if not JS_HARNESS_PATH.is_file():
        raise FileNotFoundError(f"Missing JS VM harness at {JS_HARNESS_PATH}")

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
        payload_path = Path(tmp.name)
        json.dump({"html_path": str(html_path.resolve()), "cases": cases}, tmp, ensure_ascii=False)

    try:
        proc = subprocess.run(
            [node_bin, str(JS_HARNESS_PATH), str(payload_path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout_seconds,
            check=False,
        )
    finally:
        payload_path.unlink(missing_ok=True)

    if proc.returncode != 0:
        return {
            "passed": [],
            "failed": [
                {
                    "id": "execution_layer.js_harness_error",
                    "scenario": "Run Node VM harness on HTML5 canvas artifact",
                    "expected": "returncode == 0",
                    "actual": f"returncode == {proc.returncode}",
                    "evidence": {
                        "stderr": (proc.stderr or "").strip()[:1000],
                        "stdout": (proc.stdout or "").strip()[:1000],
                    },
                }
            ],
        }

    return json.loads(proc.stdout)


def _run_python_module_cases(
    py_path: Optional[Path],
    cases: List[Dict[str, Any]],
    timeout_seconds: float = 20.0,
) -> Dict[str, Any]:
    if py_path is None or not py_path.is_file():
        return {
            "passed": [],
            "failed": [
                {
                    "id": str(c.get("id") or c.get("case_id") or "python_case"),
                    "scenario": str(c.get("scenario") or "Execute Python module acceptance test"),
                    "expected": "Existing Python module artifact (.py)",
                    "actual": f"Missing artifact: {py_path}",
                    "evidence": {"artifact_kind": "python_module", "path": str(py_path)},
                }
                for c in cases
            ],
        }

    pytest_cases = [c for c in cases if c.get("pytest_file")]
    declarative_cases = [c for c in cases if not c.get("pytest_file")]
    passed: List[str] = []
    failed: List[Dict[str, Any]] = []

    for p_case in pytest_cases:
        cid = str(p_case.get("id") or p_case.get("case_id") or "pytest_case")
        pytest_file = Path(str(p_case["pytest_file"]))
        if not pytest_file.is_absolute():
            pytest_file = (REPO_ROOT / pytest_file).resolve()
        env_vars = {
            **dict(__import__("os").environ),
            "TARGET_PYTHON_ARTIFACT": str(py_path.resolve()),
        }
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", str(pytest_file), "-q", "--no-cov"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env_vars,
            timeout=timeout_seconds,
            check=False,
        )
        if proc.returncode == 0:
            passed.append(cid)
        else:
            failed.append(
                {
                    "id": cid,
                    "scenario": str(p_case.get("scenario") or f"pytest {pytest_file.name}"),
                    "expected": "pytest exit code 0",
                    "actual": f"pytest exit code {proc.returncode}",
                    "evidence": {
                        "stdout": (proc.stdout or "").strip()[-1500:],
                        "stderr": (proc.stderr or "").strip()[-1000:],
                    },
                }
            )

    if declarative_cases:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
            payload_path = Path(tmp.name)
            json.dump(
                {"module_path": str(py_path.resolve()), "cases": declarative_cases},
                tmp,
                ensure_ascii=False,
            )
        try:
            proc = subprocess.run(
                [sys.executable, "-X", "utf8", "-c", _PYTHON_SUBPROCESS_RUNNER, str(payload_path)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=timeout_seconds,
                check=False,
            )
        finally:
            payload_path.unlink(missing_ok=True)

        if proc.returncode != 0 or not proc.stdout.strip():
            failed.append(
                {
                    "id": "execution_layer.python_runner_error",
                    "scenario": "Execute Python subprocess acceptance runner",
                    "expected": "Exit code 0 and a non-empty JSON test report",
                    "actual": f"returncode == {proc.returncode}",
                    "evidence": {
                        "stderr": (proc.stderr or "").strip()[:1000],
                        "stdout": (proc.stdout or "").strip()[:1000],
                    },
                }
            )
        else:
            sub_res = json.loads(proc.stdout)
            passed.extend(sub_res.get("passed") or [])
            failed.extend(sub_res.get("failed") or [])

    return {"passed": passed, "failed": failed}


def run_acceptance_tests(
    artifact_paths: Union[str, Path, Sequence[Union[str, Path]], Mapping[str, Union[str, Path]]],
    acceptance_spec: Union[str, Path, Dict[str, Any], List[Dict[str, Any]]],
    *,
    acceptance_dir: Optional[Union[str, Path]] = None,
    baseline_tests_hash: Optional[str] = None,
    timeout_seconds: float = 20.0,
) -> Dict[str, Any]:
    """Deterministically execute acceptance tests against generated HTML5/Python artifacts.

    Returns a `TestReport` dictionary:
      {
        "verdict_source": "test_runner",
        "passed": [...],
        "failed": [{id, scenario, expected, actual, evidence}],
        "tests_hash": "<sha256>",
      }
    Hard-fails with `"test_tampering"` if `baseline_tests_hash` differs from the
    current SHA-256 of `tests/acceptance/` (and any source spec file).
    """
    spec_dict = load_acceptance_spec(acceptance_spec)
    extra_files = [spec_dict["_source_path"]] if spec_dict.get("_source_path") else None
    current_hash = compute_tests_hash(acceptance_dir=acceptance_dir, extra_test_files=extra_files)

    if baseline_tests_hash is not None and current_hash != baseline_tests_hash:
        return {
            "verdict_source": "test_runner",
            "status": "test_tampering",
            "passed": [],
            "failed": [
                {
                    "id": "execution_layer.integrity.test_tampering",
                    "scenario": "Verify acceptance test suite SHA-256 integrity after repair cycle",
                    "expected": baseline_tests_hash,
                    "actual": current_hash,
                    "evidence": {
                        "reason": "test_tampering",
                        "baseline_tests_hash": baseline_tests_hash,
                        "current_tests_hash": current_hash,
                    },
                }
            ],
            "tests_hash": current_hash,
        }

    cases = list(spec_dict.get("cases") or [])
    if not cases:
        return {
            "verdict_source": "test_runner",
            "status": "failed",
            "passed": [],
            "failed": [
                {
                    "id": "execution_layer.spec.empty_cases",
                    "scenario": "Validate acceptance_spec contains executable cases",
                    "expected": ">= 1 executable test case",
                    "actual": "0 cases in acceptance_spec",
                    "evidence": {"spec_keys": sorted(spec_dict.keys())},
                }
            ],
            "tests_hash": current_hash,
        }

    resolved_artifacts = _normalize_artifact_paths(artifact_paths)
    html_cases = [c for c in cases if c.get("target_artifact_kind") == "html5_canvas"]
    py_cases = [c for c in cases if c.get("target_artifact_kind") == "python_module"]
    unknown_cases = [
        c for c in cases if c.get("target_artifact_kind") not in ("html5_canvas", "python_module")
    ]

    passed: List[str] = []
    failed: List[Dict[str, Any]] = []

    for u_case in unknown_cases:
        failed.append(
            {
                "id": str(u_case.get("id") or u_case.get("case_id") or "unknown_kind_case"),
                "scenario": str(u_case.get("scenario") or "Validate target_artifact_kind"),
                "expected": "target_artifact_kind in {'html5_canvas', 'python_module'}",
                "actual": repr(u_case.get("target_artifact_kind")),
                "evidence": {"case": u_case},
            }
        )

    if html_cases:
        try:
            html_res = _run_html5_canvas_cases(
                resolved_artifacts.get("html5_canvas"), html_cases, timeout_seconds=timeout_seconds,
            )
        except (subprocess.TimeoutExpired, ValueError, RuntimeError, OSError) as exc:
            failed.append({
                "id": "execution_layer.html_runner_error",
                "scenario": "Execute HTML5 acceptance suite",
                "expected": f"JSON report within {timeout_seconds}s",
                "actual": f"Timeout after {timeout_seconds}s" if isinstance(exc, subprocess.TimeoutExpired) else str(exc),
                "evidence": {},
            })
        else:
            passed.extend(html_res.get("passed") or [])
            failed.extend(html_res.get("failed") or [])

    if py_cases:
        try:
            py_res = _run_python_module_cases(
                resolved_artifacts.get("python_module"),
                py_cases,
                timeout_seconds=timeout_seconds,
            )
        except (subprocess.TimeoutExpired, ValueError) as exc:
            failed.append({
                "id": "execution_layer.python_runner_error",
                "scenario": "Execute Python acceptance suite",
                "expected": f"JSON report within {timeout_seconds}s",
                "actual": f"Timeout after {timeout_seconds}s" if isinstance(exc, subprocess.TimeoutExpired) else str(exc),
                "evidence": {},
            })
        else:
            passed.extend(py_res.get("passed") or [])
            failed.extend(py_res.get("failed") or [])

    if not failed and len(passed) != len(cases):
        failed.append({
            "id": "execution_layer.incomplete_suite", "scenario": "Verify every case ran",
            "expected": len(cases), "actual": len(passed), "evidence": {},
        })
    return {
        "verdict_source": "test_runner",
        "status": "failed" if failed else "passed",
        "passed": passed,
        "failed": failed,
        "tests_hash": current_hash,
    }


def build_repair_prompt(
    test_report: Dict[str, Any],
    acceptance_spec: Optional[Union[str, Path, Dict[str, Any], List[Dict[str, Any]]]] = None,
    template_path: Optional[Union[str, Path]] = None,
) -> str:
    """Render the deterministic repair prompt embedding the raw JSON `failed` evidence payload."""
    tpl_file = Path(template_path) if template_path is not None else REPAIR_PROMPT_TEMPLATE_PATH
    template_text = tpl_file.read_text(encoding="utf-8")

    evidence_contract = {
        "verdict_source": test_report.get("verdict_source", "test_runner"),
        "tests_hash": test_report.get("tests_hash", ""),
        "passed": test_report.get("passed", []),
        "failed": test_report.get("failed", []),
    }
    spec_json = ""
    if acceptance_spec is not None:
        normalized_spec = load_acceptance_spec(acceptance_spec)
        clean_spec = {k: v for k, v in normalized_spec.items() if k != "_source_path"}
        spec_json = json.dumps(clean_spec, ensure_ascii=False, indent=2)

    rendered = template_text.replace(
        "{{FAILED_TESTS_JSON}}",
        json.dumps(evidence_contract, ensure_ascii=False, indent=2),
    )
    rendered = rendered.replace("{{ACCEPTANCE_SPEC_JSON}}", spec_json or "{}")
    return rendered
