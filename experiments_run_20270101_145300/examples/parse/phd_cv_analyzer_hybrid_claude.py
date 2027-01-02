"""Hybrid Linear runner (NVIDIA Free + Claude Sonnet) for PhD CV Analyzer Agent Team.

Runs side-by-side with `examples/parse/phd_cv_analyzer_nvidia.py` in its own output
directory (`generated_agents/phd_cv_analyzer_hybrid_claude/`) for clean A/B comparison:
- NVIDIA Free (`nemotron-3.5-super-vl-120b-a12b`): research, domain discovery, language design, QA, QC
- Claude Sonnet (`anthropic/nghi/claude-sonnet-5.5`): `ai_engineer` & `coding_agent`
- Python deterministic orchestrator: `run_linear_pipeline` + Python `qc_gatekeeper`

Usage in Google Colab:
    !pip install -q litellm "cachetools<7,>=4.2.1"
    # Set NVIDIA_NIM_API_KEY (or NVIDIA_API_KEY) and ANTHROPIC_API_KEY in Colab Secrets
    %run examples/parse/phd_cv_analyzer_hybrid_claude.py
"""

from __future__ import annotations

import os
from pathlib import Path

from Agent_Builder import (
    DEFAULT_CLAUDE_API_BASE,
    build_agent_responders,
    build_expert_team,
    load_colab_secret,
    load_resume_checkpoint,
    make_fcc_litellm_responder,
    run_linear_pipeline,
    save_run_checkpoint,
)

PRIMARY_NVIDIA_MODEL = "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b"
CLAUDE_SONNET_MODEL = "anthropic/nghi/claude-sonnet-5.5"

HYBRID_CLAUDE_MODELS = {
    # NVIDIA Free — lightweight & proven fast stages
    "research_major": PRIMARY_NVIDIA_MODEL,
    "domain_architect": PRIMARY_NVIDIA_MODEL,
    "ai_language_engineer": PRIMARY_NVIDIA_MODEL,
    "qa_agent": PRIMARY_NVIDIA_MODEL,
    "qc_spec_reviewer": PRIMARY_NVIDIA_MODEL,
    "qc_gatekeeper": PRIMARY_NVIDIA_MODEL,
    "team_coordinator": PRIMARY_NVIDIA_MODEL,
    # Claude Sonnet — heavy spec synthesis & Python code generation
    "ai_engineer": CLAUDE_SONNET_MODEL,
    "coding_agent": CLAUDE_SONNET_MODEL,
}

NVIDIA_ONLY_MODELS = {name: PRIMARY_NVIDIA_MODEL for name in HYBRID_CLAUDE_MODELS}

_NVIDIA_FALLBACKS = [
    ("nvidia", "nvidia_nim/z-ai/glm-5.3-flash"),
    ("openrouter", "openrouter/openrouter/free"),
]
HYBRID_FALLBACKS = {
    name: list(_NVIDIA_FALLBACKS)
    for name, model in HYBRID_CLAUDE_MODELS.items()
    if model.startswith("nvidia_nim/")
}
# Escalate any failing NVIDIA stage to Claude Sonnet when ANTHROPIC_API_KEY is available
HYBRID_ESCALATIONS = {
    name: CLAUDE_SONNET_MODEL
    for name, model in HYBRID_CLAUDE_MODELS.items()
    if model.startswith("nvidia_nim/")
}


def main() -> None:
    if not load_colab_secret("NVIDIA_NIM_API_KEY"):
        nvidia_key = load_colab_secret("NVIDIA_API_KEY")
        if nvidia_key:
            os.environ["NVIDIA_NIM_API_KEY"] = nvidia_key

    has_anthropic = bool(load_colab_secret("ANTHROPIC_API_KEY"))
    if not has_anthropic:
        print(
            "[hybrid] ANTHROPIC_API_KEY not found; falling back to 100% NVIDIA Free.",
            flush=True,
        )

    model_map = HYBRID_CLAUDE_MODELS if has_anthropic else NVIDIA_ONLY_MODELS
    default_responder = make_fcc_litellm_responder(
        provider="nvidia",
        model=PRIMARY_NVIDIA_MODEL,
        fcc_base_url=None,
        fallback_providers=_NVIDIA_FALLBACKS,
        temperature=0.2,
        timeout=180.0,
        fallback_timeout=120.0,
    )
    agent_responders = build_agent_responders(
        model_map=model_map,
        provider="nvidia",
        fcc_base_url=None,
        claude_api_base=DEFAULT_CLAUDE_API_BASE,
        fallback_providers=_NVIDIA_FALLBACKS,
        agent_fallbacks=HYBRID_FALLBACKS,
        agent_escalations=HYBRID_ESCALATIONS if has_anthropic else None,
        temperature=0.2,
        timeout=180.0,
        fallback_timeout=120.0,
        gatekeeper_escalation_model=None,
    )
    registry = build_expert_team(
        generate_response=default_responder,
        agent_responders=agent_responders,
    )

    idea_prompt = """
    I want an AI system that evaluates a PhD applicant's academic CV and research profile
    against a target PhD position / research lab call, and produces honest, evidence-backed
    feedback on research alignment, publications, methodology fit, and concrete improvements
    to help the applicant get shortlisted for an interview (without fabricating results or
    exaggerating academic contributions).

    Autonomously analyze this problem, discover what domain expert personas and safeguards are
    needed (do not just turn my request into literal steps), and scaffold the multi-agent system
    into `generated_agents/phd_cv_analyzer_hybrid_claude/`.
    """

    out_dir = Path("generated_agents") / "phd_cv_analyzer_hybrid_claude"
    artifacts_path = out_dir / "run_artifacts.json"
    shared_state, _ = load_resume_checkpoint(artifacts_path, idea_prompt)
    outcome: dict = {}
    try:
        outcome = run_linear_pipeline(
            registry=registry,
            idea_prompt=idea_prompt,
            shared_state=shared_state,
            workspace_root=".",
            generated_output_dir="generated_agents",
            artifacts_path=artifacts_path,
        )
    finally:
        save_run_checkpoint(artifacts_path, shared_state, None)
        py_files = sorted(str(p) for p in out_dir.rglob("*.py"))
        print("\n=== RUN COMPLETE (PhD CV ANALYZER - HYBRID CLAUDE LINEAR PIPELINE) ===")
        print("Anthropic enabled   :", has_anthropic)
        print("Completed           :", outcome.get("completed"))
        print("Stopped at          :", outcome.get("stopped_at"))
        print("Reason              :", outcome.get("reason"))
        print("Saved artifacts JSON:", artifacts_path.resolve())
        print("Generated .py files :", py_files)
        print("Shared artifacts    :", sorted(shared_state.get("artifacts", {}).keys()))
        print("HITL approvals      :", shared_state.get("hitl_approvals"))


if __name__ == "__main__":
    main()
