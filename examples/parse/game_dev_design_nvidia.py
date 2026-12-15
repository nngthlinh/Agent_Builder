"""100% NVIDIA NIM runner for Game Development Stage 1: Ideation & Core Loop Design (The Game Designer).

Usage in Google Colab:
    !pip install -q litellm
    # Set NVIDIA_API_KEY (or NVIDIA_NIM_API_KEY) and optional OPENROUTER_API_KEY in Colab Secrets
    %run examples/parse/game_dev_design_nvidia.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from Agent_Builder import (
    DEFAULT_TIMEOUT_SECONDS,
    MAX_ITERATIONS_CEILING,
    build_agent_responders,
    build_expert_team,
    load_colab_secret,
    load_resume_checkpoint,
    make_fcc_litellm_responder,
)

# Primary model per persona (100% NVIDIA NIM free tier)
# Avoids nemotron-3-ultra-550b-a55b as primary (repeatedly timed out on large consolidated JSON tool calls).
NVIDIA_AGENT_MODELS = {
    "research_major": "nvidia_nim/z-ai/glm-5.3-flash",
    "domain_architect": "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b",
    "ai_language_engineer": "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b",
    "ai_engineer": "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b",
    "coding_agent": "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b",
    "qa_agent": "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b",
    "qc_spec_reviewer": "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b",
    "qc_gatekeeper": "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b",
    "team_coordinator": "nvidia_nim/z-ai/glm-5.3-flash",
}

# Per-persona fallback chain (NVIDIA free fallback -> optional OpenRouter free)
NVIDIA_AGENT_FALLBACKS = {
    "research_major": [
        ("nvidia", "nvidia_nim/minimaxai/minimax-m3.1-flash"),
        ("nvidia", "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b"),
        ("openrouter", "openrouter/openrouter/free"),
    ],
    "domain_architect": [
        ("nvidia", "nvidia_nim/z-ai/glm-5.3-flash"),
        ("openrouter", "openrouter/openrouter/free"),
    ],
    "ai_language_engineer": [
        ("nvidia", "nvidia_nim/z-ai/glm-5.3-flash"),
        ("openrouter", "openrouter/openrouter/free"),
    ],
    "ai_engineer": [
        ("nvidia", "nvidia_nim/z-ai/glm-5.3-flash"),
        ("openrouter", "openrouter/openrouter/free"),
    ],
    "coding_agent": [
        ("nvidia", "nvidia_nim/minimaxai/minimax-m3.1-flash"),
        ("openrouter", "openrouter/openrouter/free"),
    ],
    "qa_agent": [
        ("nvidia", "nvidia_nim/minimaxai/minimax-m3.1-flash"),
        ("openrouter", "openrouter/openrouter/free"),
    ],
    "qc_spec_reviewer": [
        ("nvidia", "nvidia_nim/z-ai/glm-5.3-flash"),
        ("openrouter", "openrouter/openrouter/free"),
    ],
    "qc_gatekeeper": [
        ("nvidia", "nvidia_nim/minimaxai/minimax-m3.1-flash"),
        ("openrouter", "openrouter/openrouter/free"),
    ],
    "team_coordinator": [
        ("nvidia", "nvidia_nim/minimaxai/minimax-m3.1-flash"),
        ("nvidia", "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b"),
        ("openrouter", "openrouter/openrouter/free"),
    ],
}


def main() -> None:
    if not load_colab_secret("NVIDIA_NIM_API_KEY"):
        nvidia_key = load_colab_secret("NVIDIA_API_KEY")
        if nvidia_key:
            os.environ["NVIDIA_NIM_API_KEY"] = nvidia_key

    default_fallbacks = [
        ("nvidia", "nvidia_nim/minimaxai/minimax-m3.1-flash"),
        ("openrouter", "openrouter/openrouter/free"),
    ]
    default_responder = make_fcc_litellm_responder(
        provider="nvidia",
        model="nvidia_nim/z-ai/glm-5.3-flash",
        fcc_base_url=None,
        fallback_providers=default_fallbacks,
        temperature=0.2,
    )
    agent_responders = build_agent_responders(
        model_map=NVIDIA_AGENT_MODELS,
        provider="nvidia",
        fcc_base_url=None,
        agent_fallbacks=NVIDIA_AGENT_FALLBACKS,
        temperature=0.2,
        gatekeeper_escalation_model=None,  # Keep 100% NVIDIA free
    )
    registry = build_expert_team(
        generate_response=default_responder,
        agent_responders=agent_responders,
    )
    coordinator = registry.get_agent("team_coordinator")
    assert coordinator is not None

    idea_prompt = """
    I want an AI system focused strictly on Stage 1 of the Game Development Workflow:
    Ideation & Core Loop Design (The Game Designer persona).

    Human behavior model & mindset:
    - Start from a core feeling or intriguing mechanic rather than bloated lore/storylines.
    - Focus relentlessly on player experience (UX), game rules, Core Loop design
      (Player Action -> Reward -> Upgrade/Progression -> Repeat), and economy/stat balancing.
    - Enforce strict Anti-Scope Creep guardrails suitable for solo/indie developers: explicitly
      separate MVP core loop from cut/deferred features so the game remains finishable.
    - Produce a concise, actionable Game Design Document (GDD), Core Loop diagram/spec,
      progression & balance tables, and scope boundaries.
    - Stay strictly scoped to game design: do NOT write gameplay prototype code, database/network
      architecture, art/shader assets, or QA bug reports.

    Autonomously analyze this problem, discover what domain expert personas and safeguards are
    needed (do not just turn my request into literal steps), and scaffold the multi-agent system
    into `generated_agents/game_dev_design_nvidia/`.
    """

    out_dir = Path("generated_agents") / "game_dev_design_nvidia"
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
            max_iterations=MAX_ITERATIONS_CEILING,
            timeout_seconds=DEFAULT_TIMEOUT_SECONDS,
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
        py_files = sorted(str(p) for p in out_dir.rglob("*.py"))
        print("\n=== RUN COMPLETE (GAME DEV: IDEATION & CORE LOOP DESIGN - 100% NVIDIA) ===")
        print("Saved artifacts JSON:", artifacts_path.resolve())
        print("Generated .py files :", py_files)
        print("Shared artifacts    :", sorted(shared_state.get("artifacts", {}).keys()))
        print("HITL approvals      :", shared_state.get("hitl_approvals"))
        print("Last memory item    :", last_mem[-1:] if last_mem else [])


if __name__ == "__main__":
    main()
