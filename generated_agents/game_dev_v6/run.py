"""Run one generated team on JSON input. Use python -m generated_agents.<project>.run."""

import argparse
import json
from pathlib import Path
import sys

if __package__:
    from .agent_team import run_pipeline
else:
    from agent_team import run_pipeline


def main():
    parser = argparse.ArgumentParser()
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--payload", type=json.loads, help="JSON object for the team")
    inputs.add_argument("--idea", help="Game idea")
    parser.add_argument("--html-out", type=Path, help="Write verified HTML to a new file")
    parser.add_argument("--live", action="store_true", help="Use the configured model")
    parser.add_argument("--acceptance-spec", type=Path, help="Trusted HTML5 acceptance suite")
    args = parser.parse_args()
    payload = {"game_idea": args.idea} if args.idea is not None else args.payload
    if not isinstance(payload, dict):
        parser.error("Pass a JSON object")
    if args.live:
        from Agent_Builder.product_verification import make_json_responder
        payload["llm_responder"] = make_json_responder()
    if True or args.acceptance_spec:
        from Agent_Builder.product_verification import attach_game_tests
        try:
            attach_game_tests(payload, args.acceptance_spec)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
    result = run_pipeline(payload)
    if args.html_out and result["execution_report"]["status"] == "passed":
        if not result.get("playable_html"):
            parser.error("The team returned no playable_html")
        with args.html_out.open("xb") as stream:
            stream.write(result["playable_html"].encode("utf-8"))
        result = {**result, "playable_html": str(args.html_out)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["execution_report"]["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
