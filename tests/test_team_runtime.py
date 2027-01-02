"""Builder contracts and isolated runtime behavior without existing generated agents."""

import tempfile
import unittest
from pathlib import Path

from Agent_Builder.core import ActionContext, load_resume_checkpoint
from Agent_Builder.specialist_writer import _function_source, _repair_roles, make_specialist_writer
from Agent_Builder.execution_layer import run_acceptance_tests
from Agent_Builder.experts import _failed_team_checks, _repeated_team_checks
from Agent_Builder.capability_discovery import specialist_map
from Agent_Builder.shared_infrastructure.execution_engine import ExecutionEngine
from Agent_Builder.product_verification import attach_game_tests
from Agent_Builder.team_generator import module_contract_cases
from Agent_Builder.tools import publish_shared_artifact


class TestTeamRuntime(unittest.TestCase):
    def test_isolated_handoffs_feedback_and_fresh_runs(self):
        def design(ctx):
            ctx["values"].append(2)
            return {"values": ctx["values"]}

        def coding(ctx):
            if "repair_cycle" in ctx:
                self.assertEqual(ctx["failed_tests"][0]["id"], "domain_qa.sum")
                self.assertEqual(ctx["previous_candidate"], {"total": 0})
                return {"total": sum(ctx["handoffs"]["design"]["values"])}
            return {"total": 0}

        def verify(ctx):
            ctx["handoffs"]["integration"]["total"] = 99
            return {"integer": True}

        def qa(ctx):
            return {"sum": ctx["handoffs"]["integration"]["total"] == 3}

        registry = ExecutionEngine([
            ("design", design), ("coding", coding),
            ("integration", lambda ctx: ctx["handoffs"]["coding"]),
            ("verification", verify), ("domain_qa", qa),
        ])
        payload = {"values": [1]}
        result = registry.run(payload)
        self.assertEqual(result["total"], 3)
        self.assertEqual(result["verification"]["checks"], {"integer": True})
        self.assertEqual(result["domain_qa"]["checks"], {"sum": True})
        self.assertIn("domain_qa.sum", result["domain_qa"]["evidence"]["passed"])
        self.assertEqual(result["execution_report"]["cycles_executed"], 2)
        self.assertEqual(payload, {"values": [1]})
        self.assertEqual(registry.run(payload), result)

    def test_art_gets_upstream_aliases_and_nested_qa_keeps_evidence(self):
        def art(ctx):
            return {"color": ctx["design"]["color"], "size": ctx["architecture"]["size"]}

        engine = ExecutionEngine([
            ("design", lambda ctx: {"color": "amber"}),
            ("architecture", lambda ctx: {"size": 8}),
            ("art", art),
            ("integration", lambda ctx: ctx["handoffs"]["art"]),
            ("verification", lambda ctx: {"ready": ctx["integration"]["size"] == 8}),
            ("domain_qa", lambda ctx: {
                "checks": {"palette": ctx["integration"]["color"] == "amber"},
                "evidence": {"actual": ctx["integration"]["color"]},
            }),
        ])
        result = engine.run({"design": {"color": "untrusted"}})
        self.assertEqual(result["execution_report"]["status"], "passed")
        self.assertTrue(result["domain_qa"]["checks"]["palette"])
        self.assertEqual(result["domain_qa"]["evidence"]["actual"], "amber")

    def test_tdd_attributes_cascading_failures_to_the_referenced_product(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = Path(tmp) / "agent_team.py"
            module.write_text(
                "def run_pipeline(role):\n"
                "    return {'failure_reason': role, 'execution_report': {'status': 'failed', "
                "'failed': [{'id': role, 'actual': 'missing input'}]}}\n",
                encoding="utf-8",
            )
            report = run_acceptance_tests(module, {"cases": [{
                "id": "delivery", "target_artifact_kind": "python_module",
                "given": ["exec:r = run_pipeline('art')", "exec:negative = run_pipeline('design')"],
                "assertions": ["'playable_html' in r"],
            }, {
                "id": "forwarding", "target_artifact_kind": "python_module",
                "given": ["exec:calls = []", "exec:r = run_pipeline('art')"],
                "assertions": ["len(calls) >= 1"],
            }]})
        evidence = report["failed"][0]["evidence"]["pipeline_failures"]
        self.assertEqual(list(evidence), ["r"])
        self.assertEqual(report["failed"][1]["evidence"]["pipeline_failures"], evidence)
        self.assertEqual(_repair_roles(report, ["design", "art", "coding"]), {"art"})

    def test_identical_game_failures_are_not_repeatable_deliveries(self):
        plan = {"profile": "game_dev", "execution_order": ["art", "integration", "verification", "domain_qa"]}
        cases = module_contract_cases({"team_plan": plan}, {"game_idea": "sample"})
        repeat = next(c for c in cases if c["id"] == "tdd.contract.repeatability")
        with tempfile.TemporaryDirectory() as tmp:
            module = Path(tmp) / "agent_team.py"
            module.write_text(
                "def run_pipeline(p):\n"
                "    return {'generation_failed': True, 'execution_report': {'status': 'failed', "
                "'failed': [{'id': 'art', 'actual': 'bad input'}]}}\n",
                encoding="utf-8",
            )
            report = run_acceptance_tests(module, {"cases": [repeat]})
        self.assertEqual(report["failed"][0]["id"], repeat["id"])
        self.assertEqual(_repair_roles(report, ["design", "art", "coding"]), {"art"})

    def test_game_drafts_reject_mapping_access_on_text_and_unstable_metadata(self):
        for body, reason in [
            ("game_idea = ctx.get('game_idea')\n    return game_idea.get('title')", "game_idea"),
            ("return ctx['game_idea'].get('genre')", "game_idea"),
            ("idea = (ctx.get('game_idea') or '').strip()\n    return idea['title']", "game_idea"),
            ("import uuid\n    return {'id': uuid.uuid4()}", "repeatability"),
            ("from datetime import datetime as dt\n    return {'now': dt.utcnow()}", "repeatability"),
        ]:
            with self.subTest(body=body), self.assertRaisesRegex(ValueError, reason):
                _function_source({"content": "def art(ctx):\n    " + body}, "art")
        valid = ("def art(ctx):\n    idea = ctx['game_idea'].strip()\n"
                 "    return {'title': ctx['handoffs']['design'].get('title', idea)}")
        self.assertEqual(_function_source({"content": valid}, "art"), valid)

    def test_repair_retries_only_rejected_draft_and_preserves_healthy_roles(self):
        roles = ["design", "architecture", "art", "coding", "integration", "verification", "domain_qa"]
        names = {role: "do_" + role for role in roles}
        plan = {"execution_order": roles, "specialists": names, "capabilities": names}
        evidence = {"pipeline_failures": {"r": {"failures": [{"id": "art", "actual": "bad type"}]}}}
        state = {"builder_project": "demo", "artifacts": {
            "game_architecture_spec": {"team_plan": plan},
            "acceptance_test_spec": {"example_payload": {"game_idea": "sample idea"}},
            "tdd_test_report": {"status": "failed", "failed": [{"id": "forward", "evidence": evidence}]},
        }}
        requests = []

        def respond(prompt):
            requests.append(prompt["user_input"])
            if len(requests) == 1:
                return {"content": "def do_art(ctx):\n    return ctx['game_idea'].get('title')"}
            return {"content": "def do_art(ctx):\n    return {'title': ctx['game_idea']}"}

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            folder = root / "domain_specialists"
            folder.mkdir()
            for name in names.values():
                read = "ctx['handoffs']['integration']['playable_html']" if name in (
                    "do_verification", "do_domain_qa"
                ) else "None"
                (folder / (name + ".py")).write_text(
                    f"def {name}(ctx):\n    return {{'old': True, 'data': {read}}}", encoding="utf-8")
            writer = make_specialist_writer(respond, state, root / "run_artifacts.json")
            result = writer({"user_input": "repair", "remaining_timeout_seconds": 600, "memory": []})
        self.assertEqual(len(requests), 2)
        self.assertIn("sample idea", requests[0])
        self.assertIn("Previous response rejected", requests[1])
        source = result["tool_calls"][0]["args"]["content"]
        self.assertEqual(source.count("'old': True"), len(roles) - 1)
        self.assertIn("return {'title': ctx['game_idea']}", source)

    def test_runtime_reports_location_of_specialist_exception(self):
        def do_art(ctx):
            return ctx["game_idea"].get("title")

        engine = ExecutionEngine([
            ("art", do_art), ("integration", dict), ("verification", dict), ("domain_qa", dict),
        ])
        result = engine.run({"game_idea": "private text"})
        self.assertRegex(result["failure_reason"], r"art: AttributeError: .*test_team_runtime\.py:\d+")
        self.assertNotIn("private text", result["failure_reason"])

    def test_reviewers_use_playable_html_and_reject_constant_verdicts(self):
        for body in [
            "return {'ok': bool(ctx['handoffs']['integration'].get('html'))}",
            "return {'ok': bool(str(ctx['handoffs']['integration']))}",
            "return {'ok': bool(ctx.get('playable_html'))}",
            "html = ctx['handoffs']['integration']['playable_html']\n    checks = {}\n"
            "    checks['movement'] = bool(html) if html else None\n    return checks",
            "return {'ok': bool(ctx['handoffs']['coding']['playable_html'])}",
            "html = ctx['handoffs']['integration']['playable_html']\n    checks = {}\n"
            "    checks['external'] = False\n    return checks",
        ]:
            with self.subTest(body=body), self.assertRaises(ValueError):
                _function_source({"content": "def review(ctx):\n    " + body}, "review", "domain_qa")
        valid = ("def review(ctx):\n    h = ctx['handoffs']\n    product = h.get('integration') or {}\n"
                 "    html = product['playable_html']\n"
                 "    return {'canvas': '<canvas' in html.lower()}")
        self.assertEqual(_function_source({"content": valid}, "review", "verification"), valid)

    def test_reviewers_use_engine_evidence_for_shared_checks(self):
        for key in ("canvas_edge_style", "score_increments"):
            source = ("def review(ctx):\n    html = ctx['handoffs']['integration']['playable_html']\n"
                      f"    return {{'{key}': 'score++' in html}}")
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "structural_checks"):
                _function_source({"content": source}, "review", "verification")
            valid = source.replace("'score++' in html", f"ctx['structural_checks']['{key}']['passed']")
            self.assertEqual(_function_source({"content": valid}, "review", "domain_qa"), valid)

    def test_game_handoff_attributes_missing_or_changed_html_before_review(self):
        html = "<CANVAS></CANVAS><script>void 0</script>"
        for candidate, assembled, failed_role in [
            ("<!-- <canvas> --><script>void 0</script>", html, "coding"),
            ("<canvas></canvas><script src='x.js'></script>", html, "coding"),
            (html, " ".join(html), "integration"),
            (html, html, None),
        ]:
            seen = []

            def review(ctx):
                seen.append(ctx["handoffs"]["integration"]["playable_html"])
                return {"valid": seen[-1] == html}

            def integrate(ctx):
                return {"playable_html": assembled, **{
                    key: ctx["handoffs"][key] for key in ("design", "architecture", "art")
                }}

            steps = [(key, lambda ctx: {"description": "canvas"}) for key in ("design", "architecture", "art")]
            engine = ExecutionEngine(steps + [
                ("coding", lambda ctx: {"playable_html": candidate}),
                ("integration", integrate), ("verification", review), ("domain_qa", review),
            ], game_profile=True)
            result = engine.run({"game_idea": "sample"}, max_cycles=1)
            with self.subTest(candidate=candidate, failed_role=failed_role):
                if failed_role:
                    failure = result["execution_report"]["failed"][0]
                    self.assertEqual(failure["id"].partition(".")[0], failed_role)
                    self.assertEqual(seen, [])
                else:
                    self.assertEqual(result["execution_report"]["status"], "passed")
                    self.assertEqual(seen, [html, html])

    def test_repeated_rejection_preserves_the_checker_and_targets_coding(self):
        roles = ["coding", "integration", "verification", "domain_qa"]
        failures = [{"id": "domain_qa.control", "actual": "False", "detail": "Missing handler"}]
        report = {"failed": [{"evidence": {"pipeline_failures": {"r": {"failures": failures}}}}]}
        self.assertEqual(_repair_roles(report, roles), {"domain_qa"})
        report["repeated_checks"] = sorted(_failed_team_checks(report))
        self.assertEqual(_repair_roles(report, roles), {"coding"})

    def test_resume_rechecks_reviewers_before_redirecting_to_coding(self):
        roles = ["coding", "integration", "verification", "domain_qa"]
        failures = [{"id": name, "actual": "False"} for name in
                    ("verification.ball_bounces", "domain_qa.canvas_edge_style")]
        report = {"status": "failed", "inputs_hash": "same", "tests_hash": "suite",
                  "failed": [{"evidence": {"pipeline_failures": {"r": {"failures": failures}}}}]}
        previous = {**report, "repeated_checks": [f["id"] for f in failures]}
        report["repeated_checks"] = _repeated_team_checks(previous, report)
        self.assertEqual(_repair_roles(report, roles), {"verification", "domain_qa"})
        changed = {**report, "inputs_hash": "changed"}
        self.assertEqual(_repeated_team_checks(report, changed),
                         ["domain_qa.canvas_edge_style", "verification.ball_bounces"])
        self.assertEqual(_repeated_team_checks(report, {**changed, "tests_hash": "different"}), [])

    def test_failure_evidence_survives_the_engine(self):
        step = lambda ctx: {"item": 1}
        engine = ExecutionEngine([
            ("design", step), ("integration", step), ("verification", lambda ctx: {"ok": True}),
            ("domain_qa", lambda ctx: {"checks": {"control": False}, "evidence": {"control": "Missing handler"}}),
        ])
        result = engine.run({})
        self.assertEqual(result["execution_report"]["failed"][0]["detail"], "Missing handler")

    def test_invalid_evidence_cannot_deliver(self):
        step = lambda ctx: {"item": 1}
        for invalid in ({}, {"checks": {"generation_failed": True}, "evidence": {"failure_reason": "no HTML"}},
                        {"ok": "true"}, {"score": 1}, {"ok": False}, {"checks": {"ok": False}, "evidence": {}},
                        {"checks": {"ok": True}, "other": False}, {"checks": {}, "evidence": {}}, None):
            with self.subTest(invalid=invalid):
                registry = ExecutionEngine([
                    ("analysis", step), ("integration", step),
                    ("verification", lambda ctx: invalid), ("domain_qa", lambda ctx: {"ok": True}),
                ])
                result = registry.run({})
                self.assertTrue(result["generation_failed"])
                self.assertTrue(result["failure_reason"])
                self.assertNotIn("item", result)
                self.assertEqual(result["execution_report"]["cycles_executed"], 2)

    def test_interrupted_writer_resumes_only_missing_functions(self):
        names = {role: "do_" + role for role in ("design", "coding", "integration", "verification", "domain_qa")}
        plan = {"execution_order": list(names), "specialists": names, "capabilities": names}
        state = {"builder_project": "demo", "artifacts": {
            "game_architecture_spec": {"team_plan": plan, "agents": [
                {"agent_name": name} for name in names.values()
            ]},
            "acceptance_test_spec": {"cases": []},
        }}
        calls = []

        def respond(prompt):
            name = prompt["user_input"].split("named ")[1].split("(")[0]
            calls.append(name)
            if len(calls) == 2:
                raise TimeoutError("interrupted")
            if name in ("do_verification", "do_domain_qa"):
                return {"content": f"def {name}(ctx):\n    return {{'ok': bool(ctx['handoffs']['integration']['playable_html'])}}"}
            return {"content": f"def {name}(ctx):\n    return dict(ok=True)"}

        prompt = {"user_input": "build", "remaining_timeout_seconds": 600, "memory": []}
        with tempfile.TemporaryDirectory() as tmp:
            checkpoint = Path(tmp) / "run_artifacts.json"
            with self.assertRaises(TimeoutError):
                make_specialist_writer(respond, state, checkpoint)(prompt)
            restored, _ = load_resume_checkpoint(checkpoint, "build", force_fresh=False)
            restored["builder_project"] = "demo"
            self.assertEqual(list(restored["coding_progress"]["functions"]), ["design"])
            decision = make_specialist_writer(respond, restored, checkpoint)(prompt)
            self.assertEqual(calls, ["do_design", "do_coding", *list(names.values())[1:]])
            self.assertEqual([call["tool"] for call in decision["tool_calls"]],
                             ["write_generated_py_file", "publish_shared_artifact"])
            self.assertIn("def do_design(ctx)", decision["tool_calls"][0]["args"]["content"])

    def test_producers_follow_the_domain(self):
        for roles in (["extract", "compare"], ["design", "architecture", "art", "coding", "audio"]):
            producers = roles + ["integration", "verification", "domain_qa"]
            personas = [{"name": "do_" + role, "role": role, "capability": role} for role in producers]
            self.assertEqual(list(specialist_map(personas)), producers)
            with self.assertRaises(ValueError):
                specialist_map(personas, ["absent_role"])

    def test_game_runner_requires_behavioral_evidence(self):
        with self.assertRaisesRegex(ValueError, "No matching gameplay suite"):
            attach_game_tests({"game_idea": "unknown mechanic"})
        payload = {"game_idea": "grid-snake"}
        attach_game_tests(payload)
        runner = payload["artifact_test_runner"]
        payload["acceptance_test_spec"]["cases"].clear()
        fixtures = Path(__file__).parent / "fixtures"
        with self.assertRaisesRegex(ValueError, "snake.move.not_self_collide"):
            runner({"playable_html": (fixtures / "buggy_snake_greybox.html").read_text(encoding="utf-8")})
        checks = runner({"playable_html": (fixtures / "fixed_snake_greybox.html").read_text(encoding="utf-8")})
        self.assertTrue(checks["snake.move.not_self_collide"])

    def test_discovery_and_coverage_are_enforced(self):
        state = {"artifacts": {}}
        ctx = ActionContext({})
        publish_shared_artifact(ctx, "baseline_evidence", {"requirement_analysis": ["play"]}, state)
        with self.assertRaisesRegex(ValueError, "Missing roles"):
            publish_shared_artifact(ctx, "domain_personas", {"recommended_personas": [
                {"role": "coding", "name": "build", "capability": "build game"}
            ]}, state)
        state["artifacts"]["game_architecture_spec"] = {
            "team_plan": {"specialists": {}}, "requirements": ["REQ-A", "REQ-B"],
        }
        with self.assertRaisesRegex(ValueError, "REQ-B"):
            publish_shared_artifact(ctx, "acceptance_test_spec", {"example_payload": {}, "cases": [
                {"id": "a", "requirement_id": "REQ-A", "assertions": ["bool(run_pipeline({}))"]}
            ]}, state)
