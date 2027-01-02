"""Only explicit, named boolean checks count as evidence."""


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
