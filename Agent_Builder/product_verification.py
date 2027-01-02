"""Adapters for the generated team's product run. Builder never needs a live model for TDD."""

from copy import deepcopy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from .execution_layer import (
    compute_tests_hash, load_acceptance_spec, resolve_acceptance_spec_for_idea, run_acceptance_tests,
)


def make_json_responder():
    import litellm

    if not os.environ.get("NVIDIA_NIM_API_KEY") and os.environ.get("NVIDIA_API_KEY"):
        os.environ["NVIDIA_NIM_API_KEY"] = os.environ["NVIDIA_API_KEY"]

    def respond(system, user):
        response = litellm.completion(
            model="nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b", temperature=0.2, timeout=180,
            messages=[{"role": "system", "content": system + "\nReturn only one JSON object."},
                      {"role": "user", "content": user}],
        )
        parsed = json.loads(response.choices[0].message.content)
        if not isinstance(parsed, dict):
            raise ValueError("Expected a JSON object from the responder")
        return parsed

    return respond


def attach_game_tests(payload, spec_path=None):
    """Pin a trusted suite before producers run, then verify every integrated HTML candidate."""
    path = spec_path or resolve_acceptance_spec_for_idea(payload.get("game_idea", ""))
    if path is None:
        raise ValueError("No matching gameplay suite. Supply a trusted --acceptance-spec file.")
    spec = load_acceptance_spec(path)
    cases = spec.get("cases") or []
    if not cases or any(c.get("target_artifact_kind") != "html5_canvas" or not c.get("assertions")
                        or not (c.get("id") or c.get("case_id")) for c in cases):
        raise ValueError("Expected named HTML5 gameplay tests with executable assertions.")
    if not any((c.get("id") or c.get("case_id")) != "greybox.html5.canvas_boots_cleanly" for c in cases):
        raise ValueError("A canvas boot smoke test alone cannot authorize delivery.")
    baseline = compute_tests_hash(extra_test_files=[path])

    def check(product):
        html = product.get("playable_html")
        if not isinstance(html, str) or "<canvas" not in html.lower():
            return {"playable_html": False}
        with TemporaryDirectory() as work:
            target = Path(work) / "game.html"
            target.write_bytes(html.encode("utf-8"))
            report = run_acceptance_tests(target, spec, baseline_tests_hash=baseline)
        if report["status"] != "passed" or report["failed"]:
            raise ValueError(json.dumps(report["failed"], ensure_ascii=False))
        return {case_id: True for case_id in report["passed"]}

    payload["acceptance_test_spec"] = deepcopy(spec)
    payload["artifact_test_runner"] = check
