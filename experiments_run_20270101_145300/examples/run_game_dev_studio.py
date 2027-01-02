"""Run the complete 5-Stage Game Development Studio with real NVIDIA NIM / LiteLLM inference.

Usage (Google Colab or Local CLI):
    # Set NVIDIA_NIM_API_KEY (or NVIDIA_API_KEY) in environment or Colab Secrets
    %run examples/run_game_dev_studio.py "2D grappling-hook courier platformer with momentum physics"

    # Or from Windows PowerShell:
    py -3.12 examples/run_game_dev_studio.py "2D grappling-hook courier platformer with momentum physics"
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from examples.game_dev_studio import PRIMARY_NVIDIA_MODEL, run_game_dev_studio


def main(argv: list[str] | None = None) -> dict:
    parser = argparse.ArgumentParser(description="Run the five Game Dev Studio stages.")
    parser.add_argument("--offline", action="store_true", help="Run without LLM calls.")
    parser.add_argument("--output-dir", type=Path, help="Choose a separate folder for this build.")
    parser.add_argument("idea", nargs="*")
    args = parser.parse_args(argv)
    offline = args.offline
    idea = " ".join(args.idea).strip() or (
        "2D roguelike grappling-hook platformer with momentum-based swinging and time-slow dash"
    )
    print(f"=== GAME DEV 5-STAGE STUDIO ===")
    print(f"Game Idea : {idea}")
    print(f"LLM Mode  : {'OFFLINE (deterministic)' if offline else f'LIVE ({PRIMARY_NVIDIA_MODEL})'}")

    outcome = run_game_dev_studio(
        idea,
        output_dir=args.output_dir,
        use_live_llm=not offline,
    )
    report = outcome["execution_report"]
    print(f"\n=== STUDIO TESTS: {report['status'].upper()} ===")
    if report.get("generation_failed"):
        print("Generation failed:", report["generation_failure_reason"])
    print("Output Folder   :", outcome["output_dir"])
    print("Playable Greybox:", outcome["playable_html_path"])
    return outcome


if __name__ == "__main__":
    main()
