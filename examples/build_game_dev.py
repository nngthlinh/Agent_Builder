"""Generate one Game Dev team. Run from the repository root with python -m examples.build_game_dev."""

import argparse
import json
import os
from pathlib import Path
import re
import sys

from Agent_Builder import (
    build_expert_team, load_colab_secret, load_resume_checkpoint,
    make_fcc_litellm_responder, run_linear_pipeline, save_run_checkpoint,
)

from Agent_Builder.specialist_writer import make_specialist_writer

MODEL = "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b"
GAME_ROLES = ("design", "architecture", "art", "coding")


def main():
    parser = argparse.ArgumentParser(description="Build one team for the complete game workflow.")
    parser.add_argument("--project", default="game_dev", help="New folder name under generated_agents")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--resume", action="store_true", help="Resume this project's unified checkpoint")
    mode.add_argument("--reuse-plan", metavar="SOURCE_PROJECT",
                      help="Start a new project from a trusted local Game Dev design and acceptance suite")
    parser.add_argument("--brief", default="Produce self-contained HTML5 Canvas games with inline JavaScript.")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z][a-z0-9_]*", args.project):
        parser.error("Use a lowercase project name with letters, digits or underscores.")
    root = Path.cwd()
    folder = root / "generated_agents" / args.project
    if folder.resolve() != folder:
        parser.error("The output must be a regular project folder.")
    checkpoint = folder / "run_artifacts.json"
    if not args.resume and folder.exists():
        parser.error("This project already exists. Choose a new --project or explicitly --resume.")
    if args.resume and not checkpoint.is_file():
        parser.error("No checkpoint for this project.")
    if not load_colab_secret("NVIDIA_NIM_API_KEY"):
        key = load_colab_secret("NVIDIA_API_KEY")
        if not key:
            parser.error("Set NVIDIA_NIM_API_KEY or NVIDIA_API_KEY.")
        os.environ["NVIDIA_NIM_API_KEY"] = key
    brief = f"""
Build one reusable team for the complete game development workflow in generated_agents/{args.project}/.
Project brief: {args.brief}
Accept game_idea, optional acceptance_test_spec and llm_responder. Discover all domain specialists
needed in dependency order. Include roles design (rules and game loop), architecture (state, events,
interfaces), art (visual direction and asset constraints), coding (playable gameplay), plus any
additional capabilities justified by the brief. Place architecture and art upstream of coding.
Integration assembles the actual game. Its public result includes playable_html (complete HTML5
document with canvas and inline classic JS), design, architecture and art. Verification checks the
integrated artifact, domain_qa checks mechanic-specific behavior. Use supplied failed_tests,
previous_candidate and repair_instructions when revising. The runtime supplies a trusted artifact
test runner when launched through run.py. Forward the acceptance spec to code generation.
Offline example_payload must exercise the entire team deterministically without any network.
Verify the single integrated product. Do not generate separate teams for stages.
""".strip()
    metadata = {"profile": "game_dev", "project": args.project, "brief": args.brief, "version": 2}
    state, _ = load_resume_checkpoint(checkpoint, brief, force_fresh=not args.resume)
    if args.reuse_plan:
        if not re.fullmatch(r"[a-z][a-z0-9_]*", args.reuse_plan):
            parser.error("Use a source project name only.")
        source = root / "generated_agents" / args.reuse_plan / "run_artifacts.json"
        if not source.is_file() or source.resolve() != source:
            parser.error("Missing or linked source checkpoint.")
        original = json.loads(source.read_text(encoding="utf-8"))["artifacts"]
        if original.get("build_request") != {**metadata, "project": args.reuse_plan}:
            parser.error("Source project must use the same brief and Game Dev profile.")
        keys = ("baseline_evidence", "domain_personas", "language_design",
                "game_architecture_spec", "acceptance_test_spec")
        if not all(isinstance(original.get(key), dict) and original[key] for key in keys):
            parser.error("Source project has no complete design and acceptance suite.")
        from Agent_Builder.capability_discovery import BASE_INFRASTRUCTURE, build_team_plan, file_scaffold
        arch = original["game_architecture_spec"]
        expected = build_team_plan(original["domain_personas"], arch["agents"], GAME_ROLES)
        expected["profile"] = "game_dev"
        legacy = {**expected, "infrastructure": list(BASE_INFRASTRUCTURE)}
        if arch.get("team_plan") not in (expected, legacy):
            parser.error("Source plan is incompatible with the current Builder.")
        # Upgrade only the in-memory copy. Never write into the source project.
        arch["team_plan"] = expected
        arch["file_scaffold_plan"] = file_scaffold(expected)
        # Keep the new project's gates, execution state and output paths independent.
        state["artifacts"].update({key: original[key] for key in keys})
        print("Reusing design and acceptance tests from", source)
    if not args.resume:
        folder.mkdir(parents=True, exist_ok=False)
    if args.resume and state["artifacts"].get("build_request") != metadata:
        parser.error("Different brief or legacy checkpoint. Use the original brief or a new project.")
    state["artifacts"]["build_request"] = metadata
    state.update(builder_project=args.project, builder_profile="game_dev", required_roles=GAME_ROLES)
    responder = make_fcc_litellm_responder(
        provider="nvidia", model=MODEL, fcc_base_url=None, temperature=0.2,
        timeout=180.0, fallback_timeout=120.0,
        fallback_providers=[("nvidia", "nvidia_nim/z-ai/glm-5.3-flash")],
    )
    coding_responder = make_fcc_litellm_responder(
        provider="nvidia", model=MODEL, fcc_base_url=None, temperature=0.2,
        timeout=90.0, fallback_timeout=45.0, max_tokens=4096,
        fallback_providers=[("nvidia", "nvidia_nim/z-ai/glm-5.3-flash")],
    )
    writer = make_specialist_writer(coding_responder, state, checkpoint)
    try:
        outcome = run_linear_pipeline(
            registry=build_expert_team(generate_response=responder, agent_responders={"coding_agent": writer}),
            idea_prompt=brief, shared_state=state, workspace_root=str(root),
            generated_output_dir="generated_agents", artifacts_path=checkpoint,
        )
    finally:
        save_run_checkpoint(checkpoint, state, None)
    if not outcome["completed"]:
        print("Build stopped", outcome.get("stopped_at"), outcome.get("reason"), outcome.get("error") or "")
        return 1
    print("Team ready", folder)
    return 0


if __name__ == "__main__":
    sys.exit(main())
