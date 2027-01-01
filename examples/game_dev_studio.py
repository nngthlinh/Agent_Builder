"""End-to-end 5-Stage Game Development Studio orchestrator with live LiteLLM / NVIDIA NIM execution.

Chains the 5 generated Game Dev multi-agent teams into one cohesive production pipeline:
  Stage 1: game_dev_design_nvidia       (Ideation, Core Loop, MVP Scope, Balance)
  Stage 2: game_dev_prototype_nvidia    (Greybox Kinematics, FSM, Playable HTML5/Python Prototype)
  Stage 3: game_dev_architecture_nvidia (Modular Systems Boundaries & Save/Load Schemas)
  Stage 4: game_dev_art_pipeline_nvidia (Art Direction, Shaders, Lighting, Asset Budgets)
  Stage 5: game_dev_qa_polish_nvidia    (Adversarial QA, Bug Reports, Sensory Juice Polish)
"""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import time
from types import ModuleType
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from Agent_Builder.execution_layer import (
    DEFAULT_ACCEPTANCE_DIR,
    build_repair_prompt,
    compute_tests_hash,
    load_acceptance_spec,
    resolve_acceptance_spec_for_idea,
    run_acceptance_tests,
)
from Agent_Builder.llm import load_colab_secret

REPO_ROOT = Path(__file__).resolve().parents[1]
GENERATED_DIR = REPO_ROOT / "generated_agents"

PRIMARY_NVIDIA_MODEL = "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b"
DEFAULT_FALLBACK_MODELS: Tuple[str, ...] = (
    "nvidia_nim/z-ai/glm-5.3-flash",
    "openrouter/openrouter/free",
)

GAME_DEV_STAGES: Tuple[Tuple[str, str], ...] = (
    ("stage1_design", "game_dev_design_nvidia"),
    ("stage2_prototype", "game_dev_prototype_nvidia"),
    ("stage3_architecture", "game_dev_architecture_nvidia"),
    ("stage4_art_pipeline", "game_dev_art_pipeline_nvidia"),
    ("stage5_qa_polish", "game_dev_qa_polish_nvidia"),
)


def extract_json_dict(raw_text: str) -> Dict[str, Any]:
    """Robustly parse a JSON dictionary from raw LLM text or markdown code fences."""
    text = (raw_text or "").strip()
    if not text:
        return {}
    for block in re.findall(r"```(?:json)?\s*([\s\S]*?)\s*```", text, flags=re.IGNORECASE):
        try:
            parsed = json.loads(block.strip())
            if isinstance(parsed, dict):
                return parsed
        except ValueError:
            continue
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except ValueError:
        pass
    decoder = json.JSONDecoder()
    for idx, ch in enumerate(text):
        if ch != "{":
            continue
        try:
            obj, _ = decoder.raw_decode(text, idx)
            if isinstance(obj, dict):
                return obj
        except ValueError:
            continue
    return {}


def make_live_json_responder(
    model: str = PRIMARY_NVIDIA_MODEL,
    fallback_models: Tuple[str, ...] = DEFAULT_FALLBACK_MODELS,
    temperature: float = 0.2,
    timeout: float = 120.0,
    verbose: bool = True,
) -> Callable[[str, str], Dict[str, Any]]:
    """Build a real LiteLLM JSON responder using NVIDIA NIM / OpenRouter API keys."""
    if not load_colab_secret("NVIDIA_NIM_API_KEY"):
        nvidia_key = load_colab_secret("NVIDIA_API_KEY")
        if nvidia_key:
            os.environ["NVIDIA_NIM_API_KEY"] = nvidia_key
    load_colab_secret("OPENROUTER_API_KEY")

    candidates: List[str] = [model]
    for fb in fallback_models:
        if fb.startswith("openrouter/") and not os.environ.get("OPENROUTER_API_KEY"):
            continue
        if fb not in candidates:
            candidates.append(fb)

    def _responder(system_prompt: str, user_prompt: str) -> Dict[str, Any]:
        import litellm

        last_err: Optional[Exception] = None
        for active_model in candidates:
            t0 = time.monotonic()
            try:
                resp = litellm.completion(
                    model=active_model,
                    temperature=temperature,
                    timeout=timeout,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                f"{system_prompt}\n"
                                "IMPORTANT: Reply with ONLY a single valid JSON object (no markdown commentary)."
                            ),
                        },
                        {"role": "user", "content": user_prompt},
                    ],
                )
                content = resp.choices[0].message.content or ""
                parsed = extract_json_dict(content)
                elapsed = round(time.monotonic() - t0, 1)
                if parsed:
                    if verbose:
                        print(f"    [LLM {active_model}] ok ({elapsed}s, keys={list(parsed.keys())[:5]})", flush=True)
                    return parsed
                if verbose:
                    print(f"    [LLM {active_model}] non-JSON output ({elapsed}s), trying next...", flush=True)
            except Exception as exc:
                last_err = exc
                elapsed = round(time.monotonic() - t0, 1)
                if verbose:
                    print(f"    [LLM {active_model}] error after {elapsed}s: {type(exc).__name__}: {exc}", flush=True)
        if last_err is not None and verbose:
            print(f"    [LLM] all providers exhausted; falling back to deterministic schema.", flush=True)
        return {}

    return _responder


def _load_stage_module(folder_name: str) -> ModuleType:
    file_path = GENERATED_DIR / folder_name / "agent_team.py"
    if not file_path.is_file():
        raise FileNotFoundError(f"Missing generated stage module: {file_path}")
    mod_name = f"studio_{folder_name}"
    spec = importlib.util.spec_from_file_location(mod_name, file_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load spec for {file_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    return module


DEFAULT_CANVAS_SMOKE_SPEC: Dict[str, Any] = {
    "spec_id": "generic_html5_canvas_smoke_v1",
    "cases": [
        {
            "id": "greybox.html5.canvas_boots_cleanly",
            "requirement_id": "REQ-GREYBOX-BOOT-01",
            "target_artifact_kind": "html5_canvas",
            "failure_class": "implementation_mismatch",
            "given": ["Load playable_greybox.html in headless VM"],
            "when": [{"action": "raf", "frames": 2, "dt_ms": 16.67}],
            "then": ["Canvas 2D context initializes and executes animation frames without error"],
            "assertions": [
                {
                    "description": "Canvas element exists and script boots cleanly",
                    "expr": "typeof document !== 'undefined' && document.querySelector('canvas') !== null",
                    "expected": True,
                }
            ],
        }
    ],
}


def _export_stage2_artifacts(
    out_root: Path,
    s2: Dict[str, Any],
) -> Tuple[Dict[str, Path], Optional[str]]:
    """Write Stage 2 artifacts to disk without any fallback template substitution.

    Accept the current team's flat prototype_code and older coding_agent results.
    A failed or missing canvas build must never be replaced with a template.
    """
    coding_out = (s2.get("pipeline_results") or {}).get("coding_agent") or s2
    explicit_fail = s2.get("generation_failed") or coding_out.get("generation_failed")
    html_code = str(coding_out.get("playable_html") or coding_out.get("prototype_code") or "").strip()
    py_proto = str(coding_out.get("runnable_core_mechanic_code") or "").strip()

    artifact_paths: Dict[str, Path] = {}
    html_path = out_root / "playable_greybox.html"
    py_path = out_root / "greybox_simulation.py"

    if py_proto:
        py_path.write_text(py_proto, encoding="utf-8")
        artifact_paths["python_module"] = py_path

    if explicit_fail:
        html_path.unlink(missing_ok=True)
        return artifact_paths, str(explicit_fail)

    if "<canvas" not in html_code.lower():
        html_path.unlink(missing_ok=True)
        return (
            artifact_paths,
            "Stage 2 did not emit <canvas> HTML in prototype_code or playable_html.",
        )

    html_path.write_text(html_code, encoding="utf-8")
    artifact_paths["html5_canvas"] = html_path
    return artifact_paths, None


def _select_stage2_acceptance_spec(
    game_idea: str,
    s1: Dict[str, Any],
    s2: Dict[str, Any],
    explicit_spec: Optional[Union[str, Path, Dict[str, Any], List[Dict[str, Any]]]],
    acceptance_dir: Path,
) -> Union[Path, Dict[str, Any]]:
    if explicit_spec is not None:
        if isinstance(explicit_spec, (str, Path)):
            return Path(explicit_spec)
        return load_acceptance_spec(explicit_spec)
    for stage_payload in (s2, s1):
        candidate = (stage_payload.get("artifacts") or {}).get("acceptance_test_spec")
        if isinstance(candidate, dict) and candidate.get("cases"):
            return candidate
    matched_path = resolve_acceptance_spec_for_idea(game_idea, acceptance_dir=acceptance_dir)
    if matched_path is not None:
        return matched_path
    return DEFAULT_CANVAS_SMOKE_SPEC


def run_game_dev_studio(
    game_idea: str,
    *,
    output_dir: Optional[str | Path] = None,
    llm_responder: Optional[Callable[[str, str], Dict[str, Any]]] = None,
    use_live_llm: bool = True,
    model: str = PRIMARY_NVIDIA_MODEL,
    acceptance_spec: Optional[Union[str, Path, Dict[str, Any], List[Dict[str, Any]]]] = None,
    acceptance_dir: Optional[Union[str, Path]] = None,
    max_execution_cycles: int = 2,
) -> Dict[str, Any]:
    """Run all 5 Game Dev agent teams end-to-end with deterministic Stage-2 Execution Layer verification."""
    active_responder = llm_responder
    if active_responder is None and use_live_llm:
        active_responder = make_live_json_responder(model=model)

    slug = re.sub(r"[^a-z0-9]+", "_", game_idea.lower()).strip("_")[:40] or "indie_game"
    out_root = Path(output_dir) if output_dir is not None else (REPO_ROOT / "outputs" / "game_dev" / slug)
    out_root.mkdir(parents=True, exist_ok=True)
    acc_dir = Path(acceptance_dir).resolve() if acceptance_dir is not None else DEFAULT_ACCEPTANCE_DIR.resolve()
    total_cycles = max(1, min(int(max_execution_cycles), 2))

    modules = {key: _load_stage_module(folder) for key, folder in GAME_DEV_STAGES}
    stage_outputs: Dict[str, Dict[str, Any]] = {}

    # Stage 1: Game Design & Core Loop
    print(f"\n[1/5] Stage 1 — Ideation & Core Loop Design (game_dev_design_nvidia)...", flush=True)
    s1 = modules["stage1_design"].run_pipeline(
        {"game_idea": game_idea, "mechanic": game_idea, "llm_responder": active_responder}
    )
    stage_outputs["stage1_design"] = s1
    (out_root / "01_design_gdd.json").write_text(json.dumps(s1, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    # Stage 2: Greyboxing & Playable Prototype + Deterministic Execution Layer (max 2 cycles)
    print(f"[2/5] Stage 2 — Greyboxing & Playable Prototype (game_dev_prototype_nvidia)...", flush=True)
    initial_spec = _select_stage2_acceptance_spec(game_idea, s1, {}, acceptance_spec, acc_dir)
    prototype_input = {
        "game_idea": (
            f"{game_idea}\n"
            "Return prototype_code as one complete, self-contained HTML5 document "
            "with a <canvas> and inline JavaScript. Use a classic script so the "
            "acceptance tests can access game state. Omit Markdown fences."
        ),
        "stage1_gdd": s1.get("artifacts", s1),
        "acceptance_test_spec": load_acceptance_spec(initial_spec),
        "llm_responder": active_responder,
    }
    s2 = modules["stage2_prototype"].run_pipeline(prototype_input)

    resolved_spec = _select_stage2_acceptance_spec(game_idea, s1, s2, acceptance_spec, acc_dir)
    extra_hash_files = [resolved_spec] if isinstance(resolved_spec, Path) else None
    baseline_tests_hash = compute_tests_hash(acceptance_dir=acc_dir, extra_test_files=extra_hash_files)

    exec_report: Dict[str, Any] = {}
    cycle_history: List[Dict[str, Any]] = []
    artifact_paths: Dict[str, Path] = {}
    gen_failed_reason: Optional[str] = None

    for cycle_idx in range(1, total_cycles + 1):
        artifact_paths, gen_failed_reason = _export_stage2_artifacts(out_root, s2)
        exec_report = run_acceptance_tests(
            artifact_paths=artifact_paths,
            acceptance_spec=resolved_spec,
            acceptance_dir=acc_dir,
            baseline_tests_hash=baseline_tests_hash if cycle_idx > 1 else None,
        )
        if exec_report.get("status") == "test_tampering":
            (out_root / "02b_acceptance_report.json").write_text(
                json.dumps(exec_report, ensure_ascii=False, indent=2, default=str),
                encoding="utf-8",
            )
            raise RuntimeError(
                f"test_tampering: acceptance test SHA-256 changed from {baseline_tests_hash} "
                f"to {exec_report.get('tests_hash')}"
            )

        if gen_failed_reason is not None:
            exec_report["generation_failed"] = True
            exec_report["generation_failure_reason"] = gen_failed_reason
            exec_report["status"] = "failed"
            if not any(f.get("id") == "stage2.codegen.generation_failed" for f in exec_report["failed"]):
                exec_report["failed"].insert(
                    0,
                    {
                        "id": "stage2.codegen.generation_failed",
                        "scenario": "Stage 2 coding_agent must emit playable genre-conformant artifact without fallback templates",
                        "expected": "Valid playable_html (<canvas>) with generation_failed unset",
                        "actual": gen_failed_reason,
                        "evidence": {"generation_failed": gen_failed_reason},
                    },
                )
        else:
            exec_report["generation_failed"] = False

        cycle_history.append(
            {
                "cycle": cycle_idx,
                "status": exec_report.get("status"),
                "generation_failed": exec_report.get("generation_failed", False),
                "passed": list(exec_report.get("passed", [])),
                "failed": list(exec_report.get("failed", [])),
                "tests_hash": exec_report.get("tests_hash"),
            }
        )

        if not exec_report["failed"]:
            print(
                f"  [Execution Layer] cycle {cycle_idx}/{total_cycles}: PASS ({len(exec_report['passed'])} cases)",
                flush=True,
            )
            break

        print(
            f"  [Execution Layer] cycle {cycle_idx}/{total_cycles}: FAIL ({len(exec_report['failed'])} failing cases)",
            flush=True,
        )
        if cycle_idx < total_cycles:
            repair_prompt = build_repair_prompt(exec_report, resolved_spec)
            s2 = modules["stage2_prototype"].run_pipeline(
                {
                    **prototype_input,
                    "acceptance_test_spec": load_acceptance_spec(resolved_spec),
                    "failed_tests": list(exec_report["failed"]),
                    "test_report": {
                        "verdict_source": exec_report["verdict_source"],
                        "passed": list(exec_report["passed"]),
                        "failed": list(exec_report["failed"]),
                        "tests_hash": exec_report["tests_hash"],
                    },
                    "repair_instructions": repair_prompt,
                    "repair_cycle": cycle_idx,
                }
            )

    exec_report["cycles_executed"] = len(cycle_history)
    exec_report["cycle_history"] = cycle_history
    stage_outputs["stage2_prototype"] = s2
    stage_outputs["stage2_execution_report"] = exec_report
    (out_root / "02_greybox_prototype.json").write_text(json.dumps(s2, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    (out_root / "02b_acceptance_report.json").write_text(
        json.dumps(exec_report, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )

    html_path = out_root / "playable_greybox.html"
    playable_html_path: Optional[str] = str(html_path) if html_path.is_file() else None

    # Stage 3: Systems Architecture & State Management
    print(f"[3/5] Stage 3 — Systems Architecture & Save/Load Schemas (game_dev_architecture_nvidia)...", flush=True)
    prototype_validated = exec_report.get("status") == "passed" and not exec_report.get("generation_failed")
    s3 = modules["stage3_architecture"].run_pipeline(
        {
            "game_idea": game_idea,
            "prototype_validated_fun": prototype_validated,
            "execution_report": exec_report,
            "core_loop": (s1.get("artifacts") or s1).get("core_loop_spec", {}),
            "prototype_fsm": ((s2.get("pipeline_results") or s2).get("systems_architect") or {}),
            "llm_responder": active_responder,
        }
    )
    stage_outputs["stage3_architecture"] = s3
    (out_root / "03_systems_architecture.json").write_text(json.dumps(s3, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    # Stage 4: Art Direction, Shaders & Asset Budgets
    print(f"[4/5] Stage 4 — Art Direction & Asset Pipeline (game_dev_art_pipeline_nvidia)...", flush=True)
    core_loop = (s1.get("artifacts") or s1).get("core_loop_spec", {})
    s4 = modules["stage4_art_pipeline"].run_pipeline(
        {
            "game_idea": game_idea,
            "input_brief": {"core_loop": core_loop},
            "greybox_manifest": {
                "game_idea": game_idea,
                "core_loop": core_loop,
                "prototype_validated": prototype_validated,
            },
            "architecture": s3.get("results", s3),
            "llm_responder": active_responder,
        }
    )
    stage_outputs["stage4_art_pipeline"] = s4
    (out_root / "04_art_pipeline.json").write_text(json.dumps(s4, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    # Stage 5: Adversarial QA & Sensory Juice Polish
    print(f"[5/5] Stage 5 — Playtesting, QA & Juice Polish (game_dev_qa_polish_nvidia)...", flush=True)
    stage5_build_input: Dict[str, Any] = {
        "build_id": slug,
        "verdict_source": exec_report["verdict_source"],
        "status": exec_report["status"],
        "passed": list(exec_report["passed"]),
        "failed": list(exec_report["failed"]),
        "tests_hash": exec_report["tests_hash"],
        "generation_failed": bool(exec_report.get("generation_failed", False)),
        "cycles_executed": exec_report["cycles_executed"],
    }
    art_contract = (s4.get("results") or s4).get("art_direction_contract", {})
    s5 = modules["stage5_qa_polish"].run_pipeline(
        {
            "game_idea": game_idea,
            "build": stage5_build_input,
            "game_build": stage5_build_input,
            "core_loop": core_loop,
            "art_contract": art_contract,
            "llm_responder": active_responder,
        }
    )
    stage_outputs["stage5_qa_polish"] = s5
    (out_root / "05_qa_polish.json").write_text(json.dumps(s5, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    raw_juice = s5.get("juice_prescriptions")
    if not isinstance(raw_juice, list):
        raw_juice = ((s5.get("results") or {}).get("juice_prescription") or {}).get("juice_items", [])
    juice_lines = [
        f"- **{item.get('id') or item.get('prescription_id', '')}**: "
        f"{item.get('detail') or item.get('description', '')} "
        f"({item.get('impact') or item.get('performance_impact', '')})"
        for item in raw_juice[:6]
        if isinstance(item, dict)
    ]

    raw_s4_gate = s4.get("gate_decision", "")
    s4_gate_label = raw_s4_gate.get("gate_verdict", "") if isinstance(raw_s4_gate, dict) else str(raw_s4_gate)
    s5_release_label = s5.get("release") or (
        "go" if (s5.get("handoff_package") and prototype_validated) else "no-go"
    )

    playable_label = f"`{html_path.name}` (open in Chrome/Edge to play)" if playable_html_path else "NOT GENERATED (`generation_failed`)"
    summary_md = "\n".join(
        [
            f"# Game Dev 5-Stage Studio Output: {game_idea}",
            "",
            f"- **Output Directory**: `{out_root}`",
            f"- **Playable Greybox HTML5**: {playable_label}",
            f"- **Execution Layer Verdict**: `{exec_report['status']}` "
            f"(passed={len(exec_report['passed'])}, failed={len(exec_report['failed'])}, cycles={exec_report['cycles_executed']})",
            f"- **Core Feeling**: {core_loop.get('core_feeling', '')}",
            f"- **Core Mechanic**: {core_loop.get('mechanic', '')}",
            f"- **Stage 4 Gate Decision**: {s4_gate_label}",
            f"- **Stage 5 Release Decision**: {s5_release_label}",
            "",
            "## Top Juice & Polish Prescriptions",
            *juice_lines,
            "",
        ]
    )
    (out_root / "STUDIO_SUMMARY.md").write_text(summary_md, encoding="utf-8")

    return {
        "game_idea": game_idea,
        "output_dir": str(out_root),
        "playable_html_path": playable_html_path,
        "execution_report": exec_report,
        "stages": stage_outputs,
    }
