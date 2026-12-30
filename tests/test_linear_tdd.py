"""Exercise the linear gate with real disk writes and subprocesses, without live models."""

import json
from contextlib import redirect_stdout
from io import StringIO
import tempfile
import unittest
from pathlib import Path

from Agent_Builder.core import ActionContext
from Agent_Builder.execution_layer import run_acceptance_tests
from Agent_Builder.experts import _execute_tdd_verification, build_expert_team, run_linear_pipeline
from Agent_Builder.tools import publish_shared_artifact, write_generated_py_file


SOURCE = """class StaticAgentRegistry:
    def __init__(self):
        self.agents = ('designer',)

def run_pipeline(payload):
    print('running')
    respond = payload.get('llm_responder')
    if callable(respond):
        respond('designer', 'design')
    return {'score': 2}
"""


class TestLinearTDD(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.target = self.root / "generated_agents/demo/agent_team.py"
        self.target.parent.mkdir(parents=True)
        self.checkpoint = self.target.with_name("run_artifacts.json")
        self.files = {"files": ["demo/agent_team.py"]}
        self.spec = {"cases": [
            {"id": "shape", "requirement_id": "REQ-1", "target_artifact_kind": "python_module",
             "assertions": ["'score' in run_pipeline({})"]},
            {"id": "score", "requirement_id": "REQ-1", "target_artifact_kind": "python_module",
             "given": ["exec: r = run_pipeline({})"], "assertions": ["r['score'] == 2"]},
        ]}
        self.artifacts = {
            "baseline_evidence": {"ok": True},
            "domain_personas": {"recommended_personas": [{"name": "designer"}]},
            "language_design": {"schemas": {}},
            "game_architecture_spec": {
                "agents": [{"agent_name": "designer"}], "requirements": [{"id": "REQ-1"}],
                "dynamic_agent_creation": False, "environment_boundary": "generated_agents/demo",
            },
            "acceptance_test_spec": self.spec,
        }
        self.state = {"artifacts": self.artifacts}
        self.sources = []
        self.calls = []
        self.tasks = []
        self.audits = [{"passed": True}]

    def respond(self, ctx):
        name = ctx["agent"]
        if not any(m["type"] == "tool_result" for m in ctx["memory"]):
            self.calls.append(name)
            self.tasks.append(ctx["user_input"])
            if name == "coding_agent":
                return {"tool": "write_generated_py_file", "args": {
                    "relative_path": self.files["files"][0], "content": self.sources.pop(0),
                }}
        key, value = "generated_files", self.files
        if name == "qc_spec_reviewer":
            key, value = "qc_spec_audit", self.audits.pop(0)
        if name == "qa_agent":
            key, value = "acceptance_test_spec", self.spec
        return {"tool": "publish_shared_artifact", "args": {"artifact_key": key, "payload": value}}

    def pipeline(self):
        return run_linear_pipeline(
            build_expert_team(generate_response=self.respond), "demo", self.state,
            workspace_root=str(self.root), artifacts_path=self.checkpoint,
            hitl_callback=lambda *args: {"approved": True}, max_stage_retries=0,
        )

    def verify(self, source):
        self.target.write_text(source, encoding="utf-8")
        self.artifacts["generated_files"] = self.files
        return _execute_tdd_verification(self.state, str(self.root), "generated_agents")

    def test_same_size_repair_reruns_every_case_before_qc(self):
        self.sources = [SOURCE.replace(": 2", ": 1"), SOURCE]
        result = self.pipeline()
        self.assertTrue(result["completed"], result)
        self.assertEqual(self.calls, ["coding_agent", "coding_agent", "qc_spec_reviewer"])
        reports = [s["result"] for s in result["stage_results"] if s["kind"] == "tdd_audit"]
        self.assertEqual([r["status"] for r in reports], ["failed", "passed"])
        self.assertEqual(reports[0]["failed"][0]["id"], "score")
        self.assertIn("r['score'] == 2", self.tasks[1])
        self.assertIn('"actual": false', self.tasks[1])
        self.assertEqual(reports[1]["passed"][:2], ["shape", "score"])
        self.assertIn("tdd.contract.llm_responder_forwarded", reports[1]["passed"])
        saved = json.loads(self.checkpoint.read_text(encoding="utf-8"))
        self.assertEqual(saved["artifacts"]["tdd_test_report"], reports[1])

    def test_exhausted_budget_stops_before_both_qc_stages(self):
        self.sources = [SOURCE.replace(": 2", ": 0")] * 3
        result = self.pipeline()
        self.assertFalse(result["completed"])
        self.assertEqual(result["stopped_at"], "tdd_acceptance_gate")
        self.assertEqual(self.calls, ["coding_agent"] * 3)
        self.assertEqual(result["tdd_test_report"]["failed"][0]["id"], "score")
        self.assertNotIn("qc_gatekeeper_audit", self.artifacts)

    def test_resume_missing_file_cannot_reuse_old_pass(self):
        self.artifacts.update(generated_files=self.files, tdd_test_report={"status": "passed"},
                              qc_spec_audit={"passed": True})
        self.sources = [SOURCE]
        result = self.pipeline()
        self.assertTrue(result["completed"])
        self.assertEqual(self.calls, ["coding_agent", "qc_spec_reviewer"])
        self.assertIn("tdd.artifact.missing_agent_team_py", self.tasks[0])

    def test_invalid_qa_case_returns_to_qa_without_editing_code(self):
        self.artifacts.update(generated_files=self.files, acceptance_test_spec={"cases": [
            {**self.spec["cases"][0], "assertions": ["unknown_var == 2"]},
        ]})
        self.target.write_text(SOURCE, encoding="utf-8")
        self.assertTrue(self.pipeline()["completed"])
        self.assertEqual(self.calls, ["qa_agent", "qc_spec_reviewer"])

    def test_qc_rework_runs_tdd_again(self):
        self.sources = [SOURCE, SOURCE]
        self.audits.insert(0, {"passed": False, "responsible_agent": "coding_agent", "gaps": ["fix"]})
        result = self.pipeline()
        self.assertTrue(result["completed"])
        self.assertEqual(self.calls, ["coding_agent", "qc_spec_reviewer"] * 2)
        self.assertEqual(sum(s["kind"] == "tdd_audit" for s in result["stage_results"]), 2)

    def test_no_assertions_cannot_pass_on_probes_alone(self):
        del self.spec["cases"][0]["assertions"]
        self.assertEqual(self.verify(SOURCE)["failed"][0]["id"], "tdd.spec.invalid")

    def test_coding_cannot_replace_acceptance_spec(self):
        ctx = ActionContext({"auto_terminate_on_artifact": "generated_files"})
        with self.assertRaises(PermissionError):
            publish_shared_artifact(ctx, "acceptance_test_spec", {"cases": []}, self.state)

    def test_failed_write_cannot_publish_an_old_file(self):
        ctx = ActionContext({"auto_terminate_on_artifact": "generated_files", "shared_state": self.state})
        path = self.files["files"][0]
        self.assertTrue(write_generated_py_file(ctx, path, SOURCE, _workspace_root=str(self.root))["written"])
        invalid = write_generated_py_file(ctx, path, "broken(", _workspace_root=str(self.root))
        self.assertFalse(invalid["written"])
        with self.assertRaisesRegex(ValueError, "write agent_team.py"):
            publish_shared_artifact(ctx, "generated_files", self.files, self.state)
        self.assertNotIn("generated_files", self.artifacts)

    def test_coding_log_distinguishes_parse_rejection_and_success(self):
        decisions = iter([
            {"tool": "write_generated_py_file", "tool_parse_error": "Truncated JSON"},
            {"tool": "write_generated_py_file", "args": {"relative_path": "demo/agent_team.py", "content": "bad("}},
            {"tool": "write_generated_py_file", "args": {"relative_path": "demo/agent_team.py", "content": SOURCE}},
            {"tool": "terminate", "args": {"summary": "done"}},
        ])
        agent = build_expert_team(generate_response=lambda ctx: next(decisions)).get_agent("coding_agent")
        output = StringIO()
        with redirect_stdout(output):
            agent.run("demo", action_context_props={"shared_state": self.state, "workspace_root": str(self.root)})
        log = output.getvalue()
        self.assertIn("argument error: Truncated JSON", log)
        self.assertIn("written=False", log)
        self.assertIn("SyntaxError", log)
        self.assertIn("written=True", log)
        self.assertIn("bytes=", log)
        self.assertNotIn("def run_pipeline", log)

    def test_valid_single_file_scaffold_with_output_prefix(self):
        arch = self.artifacts["game_architecture_spec"]
        arch["file_scaffold_plan"] = {"files": ["generated_agents/demo/agent_team.py"]}
        publish_shared_artifact(ActionContext({}), "game_architecture_spec", arch, self.state)
        arch["file_scaffold_plan"] = {"files": ["generated_agents/demo/agents/agent_team.py"]}
        with self.assertRaises(ValueError):
            publish_shared_artifact(ActionContext({}), "game_architecture_spec", arch, self.state)

    def test_name_error_in_implementation_is_repaired_by_coding(self):
        self.sources = [SOURCE.replace(": 2", ": missing_score"), SOURCE]
        self.assertTrue(self.pipeline()["completed"])
        self.assertEqual(self.calls, ["coding_agent", "coding_agent", "qc_spec_reviewer"])

    def test_static_and_runtime_contracts(self):
        for source, expected in [
            ("ledger = {}\n" + SOURCE, "mutable module-level"),
            ("class StaticAgentRegistry: pass\n\ndef run_pipeline" + SOURCE.split("def run_pipeline")[1], "stub"),
            (SOURCE.replace("    def __init__", "    cache = []\n    def __init__"), "mutable class-level"),
            ("# designer\n" + SOURCE.replace("designer", "wrong_designer"), "missing persona"),
            (SOURCE.replace("respond('designer', 'design')", "pass"), "tdd.contract.llm_responder_forwarded"),
        ]:
            with self.subTest(expected=expected):
                report = self.verify(source)
                self.assertEqual(report["status"], "failed")
                self.assertIn(expected, str(report["failed"]))

    def test_subprocess_timeout_is_structured(self):
        self.target.write_text("while True: pass", encoding="utf-8")
        report = run_acceptance_tests(self.target, self.spec, timeout_seconds=0.3)
        self.assertEqual(report["status"], "failed")
        self.assertIn("Timeout", report["failed"][0]["actual"])
