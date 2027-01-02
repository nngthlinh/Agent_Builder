"""100% NVIDIA NIM runner for Job Hunting Stage 4: Tracking & Follow-up (The Coordinator).

Usage in Google Colab:
    !pip install -q litellm
    # Set NVIDIA_API_KEY (or NVIDIA_NIM_API_KEY) and optional OPENROUTER_API_KEY in Colab Secrets
    %run examples/parse/job_hunting_tracking_nvidia.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from Agent_Builder import (
    build_agent_responders,
    build_expert_team,
    load_colab_secret,
    load_resume_checkpoint,
    make_fcc_litellm_responder,
    run_linear_pipeline,
    save_run_checkpoint,
)

# Primary model per persona (100% NVIDIA NIM free tier)
PRIMARY_NVIDIA_MODEL = "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b"
NVIDIA_AGENT_MODELS = {
    "research_major": PRIMARY_NVIDIA_MODEL,
    "domain_architect": PRIMARY_NVIDIA_MODEL,
    "ai_language_engineer": PRIMARY_NVIDIA_MODEL,
    "ai_engineer": PRIMARY_NVIDIA_MODEL,
    "coding_agent": PRIMARY_NVIDIA_MODEL,
    "qa_agent": PRIMARY_NVIDIA_MODEL,
    "qc_spec_reviewer": PRIMARY_NVIDIA_MODEL,
    "qc_gatekeeper": PRIMARY_NVIDIA_MODEL,
    "team_coordinator": PRIMARY_NVIDIA_MODEL,
}

# Per-persona fallback chain (secondary NVIDIA free -> optional OpenRouter free)
_STANDARD_FALLBACKS = [
    ("nvidia", "nvidia_nim/z-ai/glm-5.3-flash"),
    ("openrouter", "openrouter/openrouter/free"),
]
NVIDIA_AGENT_FALLBACKS = {name: list(_STANDARD_FALLBACKS) for name in NVIDIA_AGENT_MODELS}


def main() -> None:
    if not load_colab_secret("NVIDIA_NIM_API_KEY"):
        nvidia_key = load_colab_secret("NVIDIA_API_KEY")
        if nvidia_key:
            os.environ["NVIDIA_NIM_API_KEY"] = nvidia_key

    default_responder = make_fcc_litellm_responder(
        provider="nvidia",
        model=PRIMARY_NVIDIA_MODEL,
        fcc_base_url=None,
        fallback_providers=_STANDARD_FALLBACKS,
        temperature=0.2,
        timeout=180.0,
        fallback_timeout=120.0,
    )
    agent_responders = build_agent_responders(
        model_map=NVIDIA_AGENT_MODELS,
        provider="nvidia",
        fcc_base_url=None,
        agent_fallbacks=NVIDIA_AGENT_FALLBACKS,
        temperature=0.2,
        timeout=180.0,
        fallback_timeout=120.0,
        gatekeeper_escalation_model=None,  # Keep 100% NVIDIA free
    )
    registry = build_expert_team(
        generate_response=default_responder,
        agent_responders=agent_responders,
    )

    idea_prompt = """
    I want an AI system focused strictly on Stage 4 of the Job Hunting Workflow:
    Tracking & Follow-up (The Coordinator persona).

    Human behavior model & mindset:
    - Meticulous pipeline state management and timely outreach coordination for active job
      applications.
    - Track where each application was submitted, which exact CV/Cover Letter version was sent,
      current pipeline stage, recruiter contacts, and scheduled follow-up dates.
    - Draft polite, context-aware follow-up emails at the right cadence and prepare concise
      quick-reference talking points / phone-screen cheat sheets tailored to each active role.
    - Stay strictly scoped to application tracking, follow-up scheduling, and phone-screen prep:
      do NOT perform JD filtering, deep gap scoring, or CV rewriting.

    Autonomously analyze this problem, discover what domain expert personas and safeguards are
    needed (do not just turn my request into literal steps), and scaffold the multi-agent system
    into `generated_agents/job_hunting_tracking_nvidia/`.
    """

    out_dir = Path("generated_agents") / "job_hunting_tracking_nvidia"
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
        print("\n=== RUN COMPLETE (JOB HUNTING: TRACKING & FOLLOW-UP - LINEAR PYTHON PIPELINE) ===")
        print("Completed           :", outcome.get("completed"))
        print("Stopped at          :", outcome.get("stopped_at"))
        print("Reason              :", outcome.get("reason"))
        print("Saved artifacts JSON:", artifacts_path.resolve())
        print("Generated .py files :", py_files)
        print("Shared artifacts    :", sorted(shared_state.get("artifacts", {}).keys()))
        print("HITL approvals      :", shared_state.get("hitl_approvals"))


if __name__ == "__main__":
    main()
