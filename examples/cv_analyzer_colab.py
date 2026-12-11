"""Colab-ready runner for a larger sample: CV Analyzer Agent Team.

Usage in Google Colab:
    !pip install -q litellm
    # Set GEMINI_API_KEY (or OPENAI_API_KEY) in Colab Secrets or os.environ
    %run examples/cv_analyzer_colab.py
"""

from __future__ import annotations

from Agent_Builder import (
    DEFAULT_TIMEOUT_SECONDS,
    MAX_ITERATIONS_CEILING,
    build_expert_team,
    load_colab_secret,
    make_litellm_responder,
)


def main() -> None:
    # Load key from Colab Secrets or environment (adjust for your provider)
    load_colab_secret("GEMINI_API_KEY")

    responder = make_litellm_responder(
        model="gemini/gemini-2.5-flash",
        temperature=0.2,
    )
    registry = build_expert_team(generate_response=responder)
    coordinator = registry.get_agent("team_coordinator")
    assert coordinator is not None

    idea_prompt = """
    Design and scaffold a multi-step CV Analyzer Agent system:
    1. Parse a candidate's CV (PDF/Markdown/text) into structured sections
       (skills, experience, projects, education).
    2. Compare the structured CV against a target Job Description (JD)
       with evidence citations from the CV (no hallucinated skills).
    3. Score skill match, identify concrete gaps, and propose actionable
       CV bullet rewrites tailored to the JD.
    4. Output a structured JSON evaluation + Markdown feedback report.

    Follow the 2 HITL gates:
    - Gate 1 (`post_research_agents`): confirm target agents after research_major.
    - Gate 2 (`pre_coding_loops`): confirm AI agent loops before coding_agent writes `.py` files to `generated_agents/cv_analyzer/`.
    """

    shared_state = {"artifacts": {}, "hitl_approvals": {}}
    memory = coordinator.run(
        user_input=idea_prompt.strip(),
        action_context_props={
            "agent_registry": registry,
            "shared_state": shared_state,
            "workspace_root": ".",
            "generated_output_dir": "generated_agents",
        },
        max_iterations=MAX_ITERATIONS_CEILING,      # 50
        timeout_seconds=DEFAULT_TIMEOUT_SECONDS,   # 600s
    )

    print("\n=== RUN COMPLETE ===")
    print("Shared artifacts:", sorted(shared_state.get("artifacts", {}).keys()))
    print("HITL approvals:", shared_state.get("hitl_approvals"))
    print("Last memory item:", memory.get_memories(limit=1))


if __name__ == "__main__":
    main()
