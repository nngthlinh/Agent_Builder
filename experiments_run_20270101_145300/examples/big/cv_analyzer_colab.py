"""Colab-ready runner for a larger sample: CV Analyzer Agent Team.

Usage in Google Colab:
    !pip install -q litellm
    # Set NVIDIA_NIM_API_KEY (or NVIDIA_API_KEY), ANTHROPIC_API_KEY, and optional OPENROUTER_API_KEY in Colab Secrets
    %run examples/cv_analyzer_colab.py
"""

from __future__ import annotations

from Agent_Builder import (
    DEFAULT_CLAUDE_API_BASE,
    DEFAULT_HYBRID_AGENT_MODELS,
    DEFAULT_NVIDIA_AGENT_MODELS,
    DEFAULT_TIMEOUT_SECONDS,
    MAX_ITERATIONS_CEILING,
    build_agent_responders,
    build_expert_team,
    load_colab_secret,
    load_resume_checkpoint,
    make_fcc_litellm_responder,
)


def main() -> None:
    # Supports NVIDIA_NIM_API_KEY (or NVIDIA_API_KEY) + ANTHROPIC_API_KEY + OPENROUTER_API_KEY fallback.
    # - Set fcc_base_url="http://127.0.0.1:8082/v1" if your FCC server is running on port 8082.
    # - Set fcc_base_url=None to call NVIDIA NIM / api.nghimmo.com / OpenRouter directly via LiteLLM.
    if not load_colab_secret("NVIDIA_NIM_API_KEY"):
        nvidia_key = load_colab_secret("NVIDIA_API_KEY")
        if nvidia_key:
            import os
            os.environ["NVIDIA_NIM_API_KEY"] = nvidia_key

    has_anthropic = bool(load_colab_secret("ANTHROPIC_API_KEY"))
    model_map = DEFAULT_HYBRID_AGENT_MODELS if has_anthropic else DEFAULT_NVIDIA_AGENT_MODELS

    fallbacks = [("openrouter", "openrouter/openrouter/free")]
    default_responder = make_fcc_litellm_responder(
        provider="nvidia",
        model="nvidia_nim/z-ai/glm-5.3-flash",
        fcc_base_url=None,
        fallback_providers=fallbacks,
        temperature=0.2,
    )
    agent_responders = build_agent_responders(
        model_map=model_map,
        provider="nvidia",
        fcc_base_url=None,
        claude_api_base=DEFAULT_CLAUDE_API_BASE,
        fallback_providers=fallbacks,
        temperature=0.2,
    )
    registry = build_expert_team(
        generate_response=default_responder,
        agent_responders=agent_responders,
    )
    coordinator = registry.get_agent("team_coordinator")
    assert coordinator is not None

    idea_prompt = """
    I want an AI system that evaluates a candidate's CV against a target Job Description (JD)
    and produces honest, evidence-backed feedback and concrete improvements to help the candidate
    get shortlisted.

    Autonomously analyze this problem, discover what domain expert personas and safeguards are
    needed (do not just turn my request into literal steps), and scaffold the multi-agent system
    into `generated_agents/cv_analyzer/`.
    """

    import json
    from pathlib import Path

    out_dir = Path("generated_agents") / "cv_analyzer"
    artifacts_path = out_dir / "run_artifacts.json"
    shared_state, effective_prompt = load_resume_checkpoint(artifacts_path, idea_prompt)
    memory = None
    try:
        memory = coordinator.run(
            user_input=effective_prompt,
            action_context_props={
                "agent_registry": registry,
                "shared_state": shared_state,
                "workspace_root": ".",
                "generated_output_dir": "generated_agents",
            },
            max_iterations=MAX_ITERATIONS_CEILING,      # 50
            timeout_seconds=DEFAULT_TIMEOUT_SECONDS,   # 1800s
        )
    finally:
        out_dir.mkdir(parents=True, exist_ok=True)
        last_mem = memory.get_memories(limit=3) if memory is not None else []
        artifacts_path.write_text(
            json.dumps(
                {
                    "artifacts": shared_state.get("artifacts", {}),
                    "hitl_approvals": shared_state.get("hitl_approvals", {}),
                    "last_memory": last_mem,
                },
                ensure_ascii=False,
                indent=2,
                default=str,
            ) + "\n",
            encoding="utf-8",
        )
        py_files = sorted(str(p) for p in Path("generated_agents").rglob("*.py"))
        print("\n=== RUN COMPLETE ===")
        print("Saved artifacts JSON:", artifacts_path.resolve())
        print("Generated .py files :", py_files)
        print("Shared artifacts    :", sorted(shared_state.get("artifacts", {}).keys()))
        print("HITL approvals      :", shared_state.get("hitl_approvals"))
        print("Last memory item    :", last_mem[-1:] if last_mem else [])


if __name__ == "__main__":
    main()
