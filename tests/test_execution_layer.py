"""Tests for the deterministic Execution Layer, scope boundaries, and W1-W3 wiring."""

from __future__ import annotations

import json
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace
from typing import Any, Dict, List
import unittest
from unittest.mock import patch

from Agent_Builder.core import ActionContext, ActionRegistry, PythonEnvironment
from Agent_Builder.execution_layer import (
    build_repair_prompt,
    compute_tests_hash,
    run_acceptance_tests,
)
from Agent_Builder.experts import _extract_hitl_items, build_expert_team, run_linear_pipeline
from Agent_Builder.tools import create_evaluation_case, publish_shared_artifact
from examples.game_dev_studio import run_game_dev_studio

REPO_ROOT = Path(__file__).resolve().parents[1]
ACCEPTANCE_DIR = REPO_ROOT / "tests" / "acceptance"
SNAKE_SPEC_PATH = ACCEPTANCE_DIR / "snake_greybox_acceptance.json"
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures"
BUGGY_SNAKE_HTML = FIXTURES_DIR / "buggy_snake_greybox.html"
FIXED_SNAKE_HTML = FIXTURES_DIR / "fixed_snake_greybox.html"
PLATFORMER_TEMPLATE_HTML = FIXTURES_DIR / "platformer_template_greybox.html"


class TestExecutionLayerSnakeFixtures(unittest.TestCase):
    """Criterion 1 & 2 + Review Conditions #1, #2, #3 (committed fixtures & genre conformance)."""

    def test_buggy_snake_fixture_fails_self_collision_at_head_9_10(self) -> None:
        self.assertTrue(BUGGY_SNAKE_HTML.is_file(), "Committed buggy snake fixture must exist")
        report = run_acceptance_tests(
            artifact_paths=BUGGY_SNAKE_HTML,
            acceptance_spec=SNAKE_SPEC_PATH,
            acceptance_dir=ACCEPTANCE_DIR,
        )

        self.assertEqual(report["verdict_source"], "test_runner")
        self.assertEqual(report["status"], "failed")
        self.assertEqual(len(report["tests_hash"]), 64)
        self.assertIn("snake.start.active_on_space", report["passed"])
        self.assertIn("snake.conformance.discrete_grid_geometry", report["passed"])

        failed_by_id = {entry["id"]: entry for entry in report["failed"]}
        self.assertIn("snake.move.not_self_collide", failed_by_id)
        collide_case = failed_by_id["snake.move.not_self_collide"]
        self.assertEqual(
            collide_case["expected"],
            {"state": "ACTIVE", "head_collides_with_body": False},
        )
        self.assertEqual(collide_case["actual"]["state"], "GAME_OVER")
        self.assertEqual(collide_case["actual"]["head"], [9, 10])
        self.assertIn([9, 10], collide_case["actual"]["body"])
        self.assertTrue(collide_case["actual"]["head_collides_with_body"])

    def test_platformer_template_fails_snake_genre_conformance(self) -> None:
        """Bug #2 guard: generic platformer HTML must fail snake genre conformance assertions."""
        self.assertTrue(PLATFORMER_TEMPLATE_HTML.is_file())
        report = run_acceptance_tests(
            artifact_paths=PLATFORMER_TEMPLATE_HTML,
            acceptance_spec=SNAKE_SPEC_PATH,
            acceptance_dir=ACCEPTANCE_DIR,
        )

        self.assertEqual(report["status"], "failed")
        failed_by_id = {entry["id"]: entry for entry in report["failed"]}
        self.assertIn("snake.conformance.discrete_grid_geometry", failed_by_id)
        self.assertIn("snake.conformance.tick_driven_not_frame_dt", failed_by_id)

        geom_actual = failed_by_id["snake.conformance.discrete_grid_geometry"]["actual"]
        self.assertFalse(geom_actual["has_snake_segments"])
        self.assertTrue(geom_actual["has_platformer_platforms"])

    def test_repair_prompt_contract_and_fixed_snake_passes_full_suite(self) -> None:
        """Criterion 2 & Condition #3: repair prompt preserves raw JSON evidence; known-good fixture passes 100%."""
        buggy_report = run_acceptance_tests(
            artifact_paths=BUGGY_SNAKE_HTML,
            acceptance_spec=SNAKE_SPEC_PATH,
            acceptance_dir=ACCEPTANCE_DIR,
        )
        prompt = build_repair_prompt(buggy_report, SNAKE_SPEC_PATH)

        # Verify raw JSON failure payload is embedded without prose loss
        json_blocks = re.findall(r"```json\s*([\s\S]*?)\s*```", prompt)
        self.assertGreaterEqual(len(json_blocks), 2)
        embedded_evidence = json.loads(json_blocks[0])
        self.assertEqual(embedded_evidence["verdict_source"], "test_runner")
        embedded_failed_ids = {f["id"] for f in embedded_evidence["failed"]}
        self.assertIn("snake.move.not_self_collide", embedded_failed_ids)

        # Verify mandatory repair instructions
        self.assertIn("direction", prompt.lower())
        self.assertIn("body", prompt.lower())
        self.assertIn("never edit, weaken, or skip tests", prompt.lower())
        self.assertIn("test_tampering", prompt)
        self.assertIn("entire", prompt.lower())

        # Known-good repaired fixture must pass the full suite with unchanged tests_hash
        fixed_report = run_acceptance_tests(
            artifact_paths=FIXED_SNAKE_HTML,
            acceptance_spec=SNAKE_SPEC_PATH,
            acceptance_dir=ACCEPTANCE_DIR,
            baseline_tests_hash=buggy_report["tests_hash"],
        )
        self.assertEqual(fixed_report["status"], "passed")
        self.assertEqual(fixed_report["failed"], [])
        self.assertEqual(
            fixed_report["passed"],
            [
                "snake.conformance.discrete_grid_geometry",
                "snake.conformance.tick_driven_not_frame_dt",
                "snake.start.active_on_space",
                "snake.move.not_self_collide",
                "snake.food.score_increases",
            ],
        )


class TestPythonExecutionAndTampering(unittest.TestCase):
    """W3 Python subprocess execution and SHA-256 test_tampering hard-fail."""

    def test_python_module_subprocess_execution(self) -> None:
        py_spec = {
            "cases": [
                create_evaluation_case(
                    case_id="grid_math.step_forward",
                    requirement_id="REQ-PY-01",
                    target_artifact_kind="python_module",
                    given=["exec:state = init_snake()"],
                    when=["exec:state = step_snake(state)"],
                    then=["Head advances to (11, 10) without colliding with body"],
                    assertions=[
                        {
                            "description": "head not in body after 1 tick",
                            "expr": "state['head'] == (11, 10) and state['head'] not in state['body']",
                            "expected": True,
                            "actual_expr": "state",
                        }
                    ],
                )
            ]
        }

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            buggy_py = tmp_dir / "buggy_mod.py"
            buggy_py.write_text(
                "def init_snake():\n"
                "    return {'head': (8, 10), 'body': [(9, 10), (10, 10)], 'dir': (1, 0)}\n"
                "def step_snake(s):\n"
                "    nx = (s['head'][0] + s['dir'][0], s['head'][1] + s['dir'][1])\n"
                "    return {'head': nx, 'body': [s['head']] + s['body'][:-1], 'dir': s['dir']}\n",
                encoding="utf-8",
            )
            fail_rep = run_acceptance_tests(buggy_py, py_spec, acceptance_dir=ACCEPTANCE_DIR)
            self.assertEqual(fail_rep["status"], "failed")
            self.assertEqual(fail_rep["failed"][0]["id"], "grid_math.step_forward")

            fixed_py = tmp_dir / "fixed_mod.py"
            fixed_py.write_text(
                "def init_snake():\n"
                "    return {'head': (10, 10), 'body': [(9, 10), (8, 10)], 'dir': (1, 0)}\n"
                "def step_snake(s):\n"
                "    nx = (s['head'][0] + s['dir'][0], s['head'][1] + s['dir'][1])\n"
                "    return {'head': nx, 'body': [s['head']] + s['body'][:-1], 'dir': s['dir']}\n",
                encoding="utf-8",
            )
            pass_rep = run_acceptance_tests(fixed_py, py_spec, acceptance_dir=ACCEPTANCE_DIR)
            self.assertEqual(pass_rep["status"], "passed")
            self.assertEqual(pass_rep["passed"], ["grid_math.step_forward"])

    def test_test_tampering_detected_via_sha256(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            acc_dir = Path(tmp) / "tests" / "acceptance"
            acc_dir.mkdir(parents=True)
            spec_file = acc_dir / "spec.json"
            spec_file.write_text(SNAKE_SPEC_PATH.read_text(encoding="utf-8"), encoding="utf-8")

            baseline_hash = compute_tests_hash(acceptance_dir=acc_dir)
            # Simulate illicit modification of acceptance test file during repair
            tampered = json.loads(spec_file.read_text(encoding="utf-8"))
            tampered["cases"] = tampered["cases"][:1]
            spec_file.write_text(json.dumps(tampered), encoding="utf-8")

            report = run_acceptance_tests(
                artifact_paths=FIXED_SNAKE_HTML,
                acceptance_spec=spec_file,
                acceptance_dir=acc_dir,
                baseline_tests_hash=baseline_hash,
            )
            self.assertEqual(report["status"], "test_tampering")
            self.assertEqual(report["failed"][0]["id"], "execution_layer.integrity.test_tampering")
            self.assertEqual(report["failed"][0]["evidence"]["reason"], "test_tampering")


class TestAllowedScopesAndPipelineOrder(unittest.TestCase):
    """Hard constraint: enforce `tests/acceptance/` protection via `allowed_scopes` + W1/W2 pipeline check."""

    def test_coding_agent_scope_cannot_write_to_tests_acceptance(self) -> None:
        team = build_expert_team(generate_response=lambda _: {"content": "noop"})
        coding_agent = team.get_agent("coding_agent")
        assert coding_agent is not None
        self.assertEqual(coding_agent.environment.allowed_scopes, ["write_generated_py"])

        with tempfile.TemporaryDirectory() as tmp:
            # 1) Coding environment attempting to execute acceptance-test writer action is blocked by allowed_scopes
            acc_registry = ActionRegistry(tags=["acceptance_io"])
            write_acc_action = acc_registry.get_action("write_acceptance_test_file")
            assert write_acc_action is not None

            ctx = ActionContext({"workspace_root": tmp, "generated_output_dir": "generated_agents"})
            denied = coding_agent.environment.execute_action(
                coding_agent,
                ctx,
                write_acc_action,
                {"relative_path": "tamper.json", "content": "{}"},
            )
            self.assertFalse(denied["tool_executed"])
            self.assertIn("PermissionError", denied["error"])

            # 2) Coding agent attempting path traversal or misconfigured output_dir into tests/acceptance/ is blocked
            write_py_action = coding_agent.action_registry.get_action("write_generated_py_file")
            assert write_py_action is not None
            traversal_ctx = ActionContext({"workspace_root": tmp, "generated_output_dir": "tests/acceptance"})
            denied_py = coding_agent.environment.execute_action(
                coding_agent,
                traversal_ctx,
                write_py_action,
                {"relative_path": "fake_test.py", "content": "class StaticAgentRegistry: pass\ndef run_pipeline(p): return {}\n"},
            )
            self.assertFalse(denied_py["tool_executed"])
            self.assertIn("tests/acceptance/", denied_py["error"])

            # 3) Execution-layer environment with `write_acceptance_tests` scope succeeds
            exec_env = PythonEnvironment(name="execution_layer_env", allowed_scopes=["write_acceptance_tests"])
            allowed = exec_env.execute_action(
                coding_agent,
                ctx,
                write_acc_action,
                {"relative_path": "valid_spec.json", "content": '{"cases": []}'},
            )
            self.assertTrue(allowed["tool_executed"])
            self.assertTrue((Path(tmp) / "tests" / "acceptance" / "valid_spec.json").is_file())

    def test_linear_pipeline_runs_qa_agent_before_coding_agent(self) -> None:
        call_order: List[str] = []
        coding_saw_acceptance_spec: List[bool] = []
        shared_state: Dict[str, Any] = {"artifacts": {}, "hitl_approvals": {}}

        roles = ("design", "architecture", "art", "coding", "integration", "verification", "domain_qa")
        personas = [{"name": f"p{i}", "role": role, "capability": role} for i, role in enumerate(roles)]
        valid_generated_module = """
def p0(ctx):
    if callable(ctx.get("llm_responder")):
        ctx["llm_responder"]("designer", "plan")
    return {"value": ctx["input"]}

def p1(ctx):
    return {"base": ctx["handoffs"]["design"]["value"]}

def p2(ctx):
    return {"factor": 2}

def p3(ctx):
    return {"value": ctx["handoffs"]["architecture"]["base"] * ctx["handoffs"]["art"]["factor"]}

def p4(ctx):
    return ctx["handoffs"]["coding"]

def p5(ctx):
    return {"integer": isinstance(ctx["handoffs"]["integration"]["value"], int)}

def p6(ctx):
    return {"doubled": ctx["handoffs"]["integration"]["value"] == ctx["input"] * 2}
"""

        with tempfile.TemporaryDirectory() as tmp:
            def fake_responder(prompt_ctx: Dict[str, Any]) -> Dict[str, Any]:
                agent_name = prompt_ctx["agent"]
                memories = prompt_ctx["memory"]
                tool_results = [m for m in memories if m.get("type") == "tool_result"]

                if not tool_results:
                    call_order.append(agent_name)
                    if agent_name == "coding_agent":
                        coding_saw_acceptance_spec.append(
                            "acceptance_test_spec" in shared_state.get("artifacts", {})
                        )
                        return {
                            "tool": "write_generated_py_file",
                            "args": {"relative_path": "demo_team/agent_team.py", "content": valid_generated_module},
                        }
                    key_map = {
                        "research_major": ("baseline_evidence", {"files": ["Agent_Builder/core.py"], "requirement_analysis": ["double input"]}),
                        "domain_architect": ("domain_personas", {"recommended_personas": personas}),
                        "ai_language_engineer": ("language_design", {"schemas": {}}),
                        "ai_engineer": (
                            "game_architecture_spec",
                            {
                                "dynamic_agent_creation": False,
                                "environment_boundary": "generated_agents/demo_team",
                                "requirements": [{"id": "REQ-1"}],
                                "agents": [{"agent_name": p["name"]} for p in personas],
                            },
                        ),
                        "qa_agent": (
                            "acceptance_test_spec",
                            {
                                "example_payload": {"input": 3},
                                "cases": [
                                    create_evaluation_case(
                                        case_id="demo.ok",
                                        requirement_id="REQ-1",
                                        target_artifact_kind="python_module",
                                        assertions=["run_pipeline({'input': 4})['value'] == 8"],
                                    )
                                ]
                            },
                        ),
                        "qc_spec_reviewer": ("qc_spec_audit", {"passed": True}),
                    }
                    art_key, payload = key_map[agent_name]
                    return {
                        "tool": "publish_shared_artifact",
                        "args": {"artifact_key": art_key, "payload": payload},
                    }

                if agent_name == "coding_agent" and len(tool_results) == 1:
                    return {
                        "tool": "publish_shared_artifact",
                        "args": {
                            "artifact_key": "generated_files",
                            "payload": {"files": ["generated_agents/demo_team/agent_team.py"]},
                        },
                    }

                return {"tool": "terminate", "args": {"summary": f"{agent_name} done"}}

            registry = build_expert_team(generate_response=fake_responder)
            res = run_linear_pipeline(
                registry=registry,
                idea_prompt="Grid-based snake prototype",
                shared_state=shared_state,
                workspace_root=tmp,
                hitl_callback=lambda gate, summary, items: {"approved": True, "notes": "auto"},
            )

            self.assertTrue(res["completed"])
            self.assertLess(
                call_order.index("qa_agent"),
                call_order.index("coding_agent"),
                "qa_agent MUST execute before coding_agent so acceptance_test_spec is immutable input",
            )
            self.assertEqual(coding_saw_acceptance_spec, [True])
            artifacts = shared_state["artifacts"]
            self.assertIn("tdd.contract.delivery_gate", artifacts["tdd_test_report"]["passed"])
            self.assertEqual(tuple(artifacts["game_architecture_spec"]["team_plan"]["specialists"]), roles)
            folder = Path(tmp) / "generated_agents/demo_team"
            for name in ("agent_team.py", "run.py", "requirements.json", "team_config.json",
                         "capabilities.json", "tests/acceptance/team.json", "tests/integration/contracts.json",
                         "tests/regression/delivery.json", "shared_infrastructure/execution_engine.py"):
                self.assertTrue((folder / name).is_file(), name)
            self.assertEqual(len(list((folder / "domain_specialists").glob("p*.py"))), len(roles))
            self.assertEqual(len(list(folder.rglob("execution_engine.py"))), 1)

    def test_auto_terminate_stops_qa_agent_immediately_after_publish_without_looping(self) -> None:
        """Regression test for live Nemotron bug: agent calling read_all_shared_artifacts after publish must not loop."""
        qa_turns = 0
        shared_state: Dict[str, Any] = {
            "artifacts": {
                "baseline_evidence": {"ok": True},
                "domain_personas": {"recommended_personas": [{"name": "game_designer", "role": "Core loop"}]},
                "language_design": {"schemas": {}},
                "game_architecture_spec": {
                    "dynamic_agent_creation": False,
                    "environment_boundary": "generated_agents/demo",
                    "agents": [{"agent_name": "game_designer", "goals": ["Design core loop"]}],
                },
                "generated_files": {"files": ["generated_agents/demo/agent_team.py"]},
                "qc_spec_audit": {"passed": True},
            },
            "hitl_approvals": {
                "post_research_agents": {"approved": True},
                "pre_coding_loops": {"approved": True},
            },
        }

        def runaway_qa_responder(prompt_ctx: Dict[str, Any]) -> Dict[str, Any]:
            nonlocal qa_turns
            if prompt_ctx["agent"] == "qc_spec_reviewer":
                return {
                    "tool": "publish_shared_artifact",
                    "args": {"artifact_key": "qc_spec_audit", "payload": {"passed": True}},
                }
            qa_turns += 1
            if qa_turns == 1:
                return {
                    "tool": "publish_shared_artifact",
                    "args": {
                        "artifact_key": "acceptance_test_spec",
                        "payload": json.dumps({"cases": [{
                            "id": "c1", "target_artifact_kind": "python_module",
                            "assertions": ["run_pipeline({})['ok']"],
                        }]}),
                    },
                }
            # Without auto-terminate on expected artifact, this infinite read loop burned 600s
            return {"tool": "read_all_shared_artifacts", "args": {}}

        registry = build_expert_team(generate_response=runaway_qa_responder)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "generated_agents/demo/agent_team.py"
            target.parent.mkdir(parents=True)
            target.write_text(
                "class StaticAgentRegistry: pass\ndef run_pipeline(p): return {'ok': True}\n",
                encoding="utf-8",
            )
            res = run_linear_pipeline(
                registry=registry,
                idea_prompt="Stage 1 Game Design",
                shared_state=shared_state,
                workspace_root=tmp,
                hitl_callback=lambda g, s, i: {"approved": True},
            )
        self.assertTrue(res["completed"])
        self.assertIn("c1", shared_state["artifacts"]["tdd_test_report"]["passed"])
        self.assertEqual(qa_turns, 1, "qa_agent must auto-complete immediately upon publishing acceptance_test_spec")
        self.assertIsInstance(shared_state["artifacts"]["acceptance_test_spec"], dict)

    def test_stringified_json_artifact_parsed_and_hitl_items_extracted(self) -> None:
        """Regression test for HITL Gate 2 showing fallback label when LLM passes JSON string payload."""
        shared_state: Dict[str, Any] = {"artifacts": {}}
        stringified_spec = json.dumps(
            {
                "dynamic_agent_creation": False,
                "agents": [
                    {"agent_name": "game_designer", "goals": ["Author GDD & core loop"]},
                    {"agent_name": "scope_guardian", "goals": ["Enforce MVP scope"]},
                ],
            }
        )
        publish_shared_artifact(
            ActionContext({}),
            artifact_key="game_architecture_spec",
            payload=stringified_spec,  # type: ignore[arg-type]
            _shared_state=shared_state,
        )
        stored = shared_state["artifacts"]["game_architecture_spec"]
        self.assertIsInstance(stored, dict)
        items = _extract_hitl_items(stored, "Approve stage 'pre_coding_loops'")
        self.assertEqual(
            items,
            [
                "game_designer: Author GDD & core loop",
                "scope_guardian: Enforce MVP scope",
            ],
        )


class TestStudioExecutionLayerWiring(unittest.TestCase):
    """W3 + Condition #4: Stage 2 repair cycle, no silent platformer fallback, real Stage 5 `build` input."""

    def test_studio_repairs_buggy_snake_and_passes_real_report_to_stage5(self) -> None:
        buggy_html = BUGGY_SNAKE_HTML.read_text(encoding="utf-8")
        fixed_html = FIXED_SNAKE_HTML.read_text(encoding="utf-8")
        stage2_calls: List[Dict[str, Any]] = []
        stage5_calls: List[Dict[str, Any]] = []

        def s1_run(payload: Dict[str, Any]) -> Dict[str, Any]:
            return {"artifacts": {"core_loop_spec": {"core_feeling": "arcade", "mechanic": "grid snake"}}}

        def s2_run(payload: Dict[str, Any]) -> Dict[str, Any]:
            stage2_calls.append(payload)
            is_repair = bool(payload.get("failed_tests"))
            return {
                "pipeline_results": {
                    "systems_architect": {"fsm_definition": {}},
                    "coding_agent": {"playable_html": fixed_html if is_repair else buggy_html},
                }
            }

        def s3_run(payload: Dict[str, Any]) -> Dict[str, Any]:
            return {"results": {}}

        def s4_run(payload: Dict[str, Any]) -> Dict[str, Any]:
            return {"gate_decision": "approved", "results": {"art_direction_contract": {}}}

        def s5_run(payload: Dict[str, Any]) -> Dict[str, Any]:
            stage5_calls.append(payload)
            return {"release": "go", "results": {"juice_prescription": {"juice_items": []}}}

        fake_modules = {
            "game_dev_design_nvidia": SimpleNamespace(run_pipeline=s1_run),
            "game_dev_prototype_nvidia": SimpleNamespace(run_pipeline=s2_run),
            "game_dev_architecture_nvidia": SimpleNamespace(run_pipeline=s3_run),
            "game_dev_art_pipeline_nvidia": SimpleNamespace(run_pipeline=s4_run),
            "game_dev_qa_polish_nvidia": SimpleNamespace(run_pipeline=s5_run),
        }

        with tempfile.TemporaryDirectory() as tmp, patch(
            "examples.game_dev_studio._load_stage_module",
            side_effect=lambda folder: fake_modules[folder],
        ):
            studio_out = run_game_dev_studio(
                "Arcade Snake Game (grid-snake)",
                output_dir=tmp,
                use_live_llm=False,
                acceptance_spec=SNAKE_SPEC_PATH,
                acceptance_dir=ACCEPTANCE_DIR,
            )

            # Cycle 1 failed, Cycle 2 received raw structured failed_tests & repaired to pass
            self.assertEqual(len(stage2_calls), 2)
            repair_payload = stage2_calls[1]
            self.assertIn("failed_tests", repair_payload)
            failed_ids = {f["id"] for f in repair_payload["failed_tests"]}
            self.assertIn("snake.move.not_self_collide", failed_ids)
            self.assertIn("repair_instructions", repair_payload)

            self.assertEqual(studio_out["execution_report"]["status"], "passed")
            self.assertEqual(studio_out["execution_report"]["cycles_executed"], 2)

            # Stage 5 received real Execution Layer report in `build`, NOT hardcoded wall_clipping_risk
            self.assertEqual(len(stage5_calls), 1)
            s5_build = stage5_calls[0]["build"]
            self.assertEqual(s5_build["verdict_source"], "test_runner")
            self.assertEqual(s5_build["status"], "passed")
            self.assertNotIn("wall_clipping_risk", s5_build)

    def test_studio_marks_generation_failed_without_platformer_fallback_and_continues(self) -> None:
        """Condition #4: omitting playable <canvas> HTML flags generation_failed without writing fake HTML."""
        stage5_calls: List[Dict[str, Any]] = []

        fake_modules = {
            "game_dev_design_nvidia": SimpleNamespace(run_pipeline=lambda p: {"artifacts": {"core_loop_spec": {}}}),
            "game_dev_prototype_nvidia": SimpleNamespace(
                run_pipeline=lambda p: {"pipeline_results": {"coding_agent": {"playable_html": ""}}}
            ),
            "game_dev_architecture_nvidia": SimpleNamespace(run_pipeline=lambda p: {"results": {}}),
            "game_dev_art_pipeline_nvidia": SimpleNamespace(run_pipeline=lambda p: {"results": {}}),
            "game_dev_qa_polish_nvidia": SimpleNamespace(
                run_pipeline=lambda p: (stage5_calls.append(p) or {"release": "no-go", "results": {}})
            ),
        }

        with tempfile.TemporaryDirectory() as tmp, patch(
            "examples.game_dev_studio._load_stage_module",
            side_effect=lambda folder: fake_modules[folder],
        ):
            studio_out = run_game_dev_studio(
                "Arcade Snake Game",
                output_dir=tmp,
                use_live_llm=False,
                acceptance_spec=SNAKE_SPEC_PATH,
                acceptance_dir=ACCEPTANCE_DIR,
            )

            self.assertIsNone(studio_out["playable_html_path"])
            self.assertFalse((Path(tmp) / "playable_greybox.html").exists())
            exec_rep = studio_out["execution_report"]
            self.assertTrue(exec_rep["generation_failed"])
            self.assertEqual(exec_rep["status"], "failed")
            self.assertEqual(exec_rep["cycles_executed"], 2)
            self.assertTrue(any(f["id"] == "stage2.codegen.generation_failed" for f in exec_rep["failed"]))

            # Studio run continued through Stage 5 and passed generation_failed=True in `build`
            self.assertEqual(len(stage5_calls), 1)
            self.assertTrue(stage5_calls[0]["build"]["generation_failed"])


if __name__ == "__main__":
    unittest.main()
