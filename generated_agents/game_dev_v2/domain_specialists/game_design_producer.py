from __future__ import annotations

def game_design_producer(ctx):
    import json
    import uuid
    import datetime

    def _validate_required(ctx, keys):
        missing = [k for k in keys if k not in ctx or ctx[k] is None]
        if missing:
            return False, f"Missing required input(s): {', '.join(missing)}"
        return True, None

    def _iso_now():
        return datetime.datetime.utcnow().isoformat() + "Z"

    def _generate_id():
        return str(uuid.uuid4())

    def _build_design(game_idea, acceptance_test_spec, handoffs):
        design = {
            "design_id": _generate_id(),
            "created_at": _iso_now(),
            "game_idea": game_idea,
            "acceptance_test_spec": acceptance_test_spec,
            "upstream_handoffs": handoffs,
            "domain_rules": {
                "canvas_type": "HTML5 Canvas",
                "script_placement": "inline JavaScript",
                "self_contained": True,
                "no_external_assets": True,
                "responsive": True,
                "input_methods": ["keyboard", "mouse", "touch"]
            },
            "constraints": {
                "single_file": True,
                "no_build_step": True,
                "no_server_required": True,
                "modern_browsers_only": True
            },
            "acceptance_criteria": [],
            "stages": [],
            "metadata": {
                "role": "game_design_producer",
                "version": "1.0"
            }
        }

        if acceptance_test_spec:
            if isinstance(acceptance_test_spec, dict):
                for key, value in acceptance_test_spec.items():
                    design["acceptance_criteria"].append({
                        "criterion_id": _generate_id(),
                        "name": key,
                        "specification": value,
                        "status": "pending"
                    })
            elif isinstance(acceptance_test_spec, list):
                for item in acceptance_test_spec:
                    if isinstance(item, dict):
                        design["acceptance_criteria"].append({
                            "criterion_id": item.get("criterion_id", _generate_id()),
                            "name": item.get("name", "unnamed_criterion"),
                            "specification": item.get("specification", item),
                            "status": item.get("status", "pending")
                        })

        if handoffs:
            for role_key, result_dict in handoffs.items():
                if isinstance(result_dict, dict):
                    stage = {
                        "stage_id": _generate_id(),
                        "source_role": role_key,
                        "artifact": result_dict,
                        "integrated_at": _iso_now()
                    }
                    design["stages"].append(stage)

        return design

    try:
        ok, reason = _validate_required(ctx, ["game_idea"])
        if not ok:
            return {"generation_failed": True, "failure_reason": reason}

        game_idea = ctx["game_idea"]
        acceptance_test_spec = ctx.get("acceptance_test_spec")
        h = ctx.get("handoffs", {})

        if not isinstance(h, dict):
            return {"generation_failed": True, "failure_reason": "ctx['handoffs'] must be a dict"}

        design = _build_design(game_idea, acceptance_test_spec, h)

        if not design or not isinstance(design, dict):
            return {"generation_failed": True, "failure_reason": "Design artifact generation produced empty or invalid result"}

        return design

    except Exception as e:
        return {"generation_failed": True, "failure_reason": f"Unexpected error: {str(e)}"}
