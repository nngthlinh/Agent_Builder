"""Builder-only regression fixtures. No existing generated projects are read or written."""

import json
import unittest

from Agent_Builder.capability_discovery import INFRASTRUCTURE, file_scaffold
from Agent_Builder.shared_infrastructure.execution_engine import ExecutionEngine
from Agent_Builder.shared_infrastructure.quality_criteria import quality_plan
from Agent_Builder.team_generator import render_team


def _document(style=""):
    return f'<canvas style="{style}"></canvas><script>void 0</script>'


def _team(coding, architecture=None, review=None):
    def design(ctx):
        # A specialist may edit its own snapshot without disabling a quality gate.
        ctx["quality_criteria"].clear()
        return {"idea": ctx["game_idea"]}

    def integrate(ctx):
        h = ctx["handoffs"]
        return {**h["coding"], **{key: h[key] for key in ("design", "architecture", "art")}}

    return ExecutionEngine([
        ("design", design), ("architecture", architecture or (lambda ctx: {"grid": True})),
        ("art", lambda ctx: {"edge": "outline"}), ("coding", coding),
        ("integration", integrate), ("verification", review or (lambda ctx: {"structure": True})),
        ("domain_qa", review or (lambda ctx: {"valid": True})),
    ], game_profile=True)


class TestQualityCriteria(unittest.TestCase):
    def test_reviewers_share_canvas_and_score_observations(self):
        style = "background-color:#101820;border:3px solid #00ff00"
        payload = {"game_idea": "Pong", "acceptance_test_spec": {"checks": ["score_increments"]},
                   "structural_checks": {"score_increments": {"passed": True}}}

        def review(ctx):
            observations = ctx["structural_checks"]
            return {"checks": {k: v["passed"] for k, v in observations.items()},
                    "evidence": {k: v["detail"] for k, v in observations.items()}}

        for js in ("scoreA++; scoreB++;", "++score2", "points_left += 10", "leftScore = leftScore + 1"):
            with self.subTest(js=js):
                html = _document(style).replace("void 0", js)
                result = _team(lambda ctx: {"playable_html": html}, review=review).run(payload)
                self.assertEqual(result["execution_report"]["status"], "passed")
                for role in ("verification", "domain_qa"):
                    self.assertTrue(result[role]["checks"]["score_increments"])
                    self.assertIn("13.04:1", result[role]["evidence"]["canvas_edge_style"])
                    self.assertIn("Structural only", result[role]["evidence"]["score_increments"])
                    self.assertNotIn("manual", result[role]["checks"])

        for js in ("scoreA--; scoreB -= 1;", "scoreA = scorea + 1", "score += 0", "let score = 0",
                   "// scoreA++", "/* scoreB++ */", "hud.textContent = 'score++'", "ticks++"):
            with self.subTest(js=js):
                html = (_document(style).replace("void 0", js) + "<p>scoreA++</p>"
                        "<script type='text/plain'>points++</script><script src='x'>scoreB++</script>")
                result = _team(lambda ctx: {"playable_html": html}, review=review).run(payload, max_cycles=1)
                self.assertEqual([f["id"] for f in result["execution_report"]["failed"]],
                                 ["verification.score_increments", "domain_qa.score_increments"])
                self.assertNotIn("playable_html", result)

        result = _team(lambda ctx: {"playable_html": _document(style)}, review=review).run({"game_idea": "Pong"})
        self.assertNotIn("score_increments", result["verification"]["checks"])

    def test_normalize_nested_architecture_before_offline_and_live_coding(self):
        state = {"pressed_keys": set(), "keys": {"W", "A"}, "touches": [(3, 1)],
                 "bindings": frozenset({1, "A"})}
        modules = {"input_module": {"state": state}}
        calls = []

        def coding(ctx):
            payload = json.dumps(ctx["handoffs"], allow_nan=False)
            if callable(ctx["llm_responder"]):
                return ctx["llm_responder"]("Generate HTML", payload)
            return {"playable_html": _document()}

        def respond(system, user):
            calls.append(json.loads(user))
            return {"playable_html": _document()}

        team = _team(coding, lambda ctx: {"module_boundaries": modules})
        offline = team.run({"game_idea": "Puzzle"})
        live = team.run({"game_idea": "Puzzle", "llm_responder": respond})
        self.assertEqual(offline["execution_report"]["status"], "passed")
        self.assertEqual(live, offline)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["architecture"], live["architecture"])
        normalized = live["architecture"]["module_boundaries"]["input_module"]["state"]
        self.assertEqual(normalized, {"pressed_keys": [], "keys": ["A", "W"],
                                      "touches": [[3, 1]], "bindings": ["A", 1]})
        self.assertEqual(json.loads(json.dumps(live, allow_nan=False)), live)
        self.assertIsInstance(state["pressed_keys"], set)

    def test_invalid_handoff_names_origin_before_coding(self):
        cycle = []
        cycle.append(cycle)
        for bad in (object(), float("nan"), float("inf"), cycle, {1: "not a string key"}, lambda: None):
            with self.subTest(kind=type(bad).__name__):
                team = _team(lambda ctx: self.fail("unexpected coding call"),
                             lambda ctx: {"input_module": {"state": [bad]}})
                result = team.run({"game_idea": "Puzzle"})
                failure = result["execution_report"]["failed"][0]
                self.assertEqual(failure["id"], "architecture")
                self.assertIn("architecture.input_module.state[0]", failure["actual"])
                self.assertNotIn("coding", result["execution_report"]["cycle_history"][0]["steps"])

    def test_select_rules_by_whole_terms_genre_and_exclusions(self):
        def ids(idea, genre=""):
            return [r["id"] for r in quality_plan(idea, {"genre": genre})["quality_criteria"]]

        self.assertIn("UX-SPATIAL-001", ids("RẮN SĂN MỒI"))
        self.assertIn("UX-SPATIAL-001", ids("arcade", "grid_snake"))
        self.assertNotIn("UX-SPATIAL-001", ids("wrap-around Snake", "grid_snake"))
        self.assertNotIn("UX-SPATIAL-001", ids("rắn săn mồi xuyên tường"))
        self.assertIn("UX-FEEDBACK-001", ids("wraparound snake"))
        self.assertNotIn("UX-FEEDBACK-001", ids("Pong"))
        self.assertEqual(ids("Snakeskin puzzle"), ["GAME-HTML-001"])

    def test_invisible_edges_block_delivery_even_if_reviewers_would_pass(self):
        for style in ["", "background:#111;border:3px solid #121212",
                      "background-color:#000;outline:1px solid #fff"]:
            with self.subTest(style=style):
                team = _team(lambda ctx: {"playable_html": _document(style)})
                result = team.run({"game_idea": "Grid Snake", "quality_criteria": []}, max_cycles=1)
                self.assertTrue(result["generation_failed"])
                report = result["execution_report"]
                self.assertEqual(report["failed"][0]["id"], "coding.UX-SPATIAL-001")
                self.assertNotIn("playable_html", result)
                self.assertNotIn("integration", report["cycle_history"][0]["steps"])

    def test_live_guidance_repair_and_manual_review_are_separate(self):
        calls = []

        def respond(system, user):
            calls.append(system)
            style = "background-color:#111;outline:3px solid #fff" if len(calls) == 2 else ""
            return {"playable_html": _document(style)}

        def coding(ctx):
            self.assertTrue(ctx["domain_knowledge"])
            self.assertTrue(ctx["quality_criteria"])
            if "repair_cycle" in ctx:
                self.assertEqual(ctx["failed_tests"][0]["id"], "coding.UX-SPATIAL-001")
                self.assertEqual(ctx["previous_candidate"]["playable_html"], _document())
            return ctx["llm_responder"]("Generate HTML", ctx["game_idea"])

        result = _team(coding).run({"game_idea": "Grid Snake", "llm_responder": respond})
        report = result["execution_report"]
        self.assertEqual(report["status"], "passed")
        self.assertEqual(len(calls), 2)
        self.assertTrue(all("UX-SPATIAL-001" in system for system in calls))
        statuses = {r["id"]: r["status"] for r in report["quality"]["results"]}
        self.assertEqual(statuses["UX-SPATIAL-001"], "passed")
        self.assertIn("coding.UX-SPATIAL-001", report["passed"])
        self.assertNotIn("coding.UX-SPATIAL-002", report["passed"])
        self.assertEqual(statuses["UX-SPATIAL-002"], "pending_review")
        self.assertEqual(statuses["UX-FEEDBACK-001"], "pending_review")
        self.assertEqual(report["cycle_history"][0]["failed"][0]["id"], "coding.UX-SPATIAL-001")

    def test_each_game_selects_its_own_rules(self):
        team = _team(lambda ctx: {"playable_html": _document()})
        self.assertTrue(team.run({"game_idea": "Snake"})["generation_failed"])
        result = team.run({"game_idea": "Puzzle"})
        self.assertEqual(result["execution_report"]["status"], "passed")
        self.assertEqual(len(result["execution_report"]["quality"]["results"]), 1)

    def test_generated_package_contains_catalog_and_both_modules(self):
        plan = {"profile": "game_dev", "specialists": {"design": "design"},
                "execution_order": ["design"], "capabilities": {}, "infrastructure": list(INFRASTRUCTURE)}
        files = render_team("def design(ctx):\n    return dict(ok=True)",
                            {"team_plan": plan, "requirements": []}, {}, [])
        scaffold = file_scaffold(plan)
        self.assertIn("knowledge_base/game_dev.json", scaffold["metadata"])
        for path in scaffold["metadata"] + scaffold["infrastructure"]:
            self.assertIn(path, files)
        for name in ("domain_knowledge", "quality_criteria"):
            self.assertIn("shared_infrastructure/" + name + ".py", files)
        data = json.loads(files["knowledge_base/game_dev.json"])
        self.assertIn("bounded_play_area", {p["id"] for p in data["principles"]})
