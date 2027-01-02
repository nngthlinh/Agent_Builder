"""Only explicit, named boolean checks count as evidence."""


def _assessment(role, output):
    """Allow flat checks and explicit envelopes without silently dropping sibling checks."""
    if isinstance(output.get("checks"), dict) or "evidence" in output:
        evidence = output.get("evidence", {})
        if set(output) - {"checks", "evidence"} or not isinstance(evidence, dict):
            raise ValueError(f"{role} must provide only checks and optional evidence")
        return output.get("checks"), evidence
    return output, {}


def _record_checks(role, checks, state):
    if not isinstance(checks, dict) or not checks:
        raise ValueError(f"{role} must return named boolean checks")
    for name, result in checks.items():
        if not isinstance(name, str) or not name.strip() or type(result) is not bool:
            raise ValueError(f"Invalid {role} check: {name!r} = {result!r}")
        check_id = f"{role}.{name}"
        if result:
            state.passed.append(check_id)
        else:
            state.failed.append({"id": check_id, "expected": True, "actual": False})
