"""Validate the specialist branch before Builder assembles a team."""

import keyword

from .domain_specialists import TEAM_ROLES


def specialist_map(personas):
    specialists = {}
    reserved = {"coding_agent", "run_pipeline", "main", "StaticAgentRegistry",
                "_RunState", "_snapshot", "_make_context", "_record_checks", "_repair_feedback"}
    for persona in personas:
        if not isinstance(persona, dict):
            raise ValueError("Each specialist must have a role, name and capability.")
        role = persona.get("role")
        name = persona.get("name")
        capability = persona.get("capability")
        if (role not in TEAM_ROLES or role in specialists
                or not isinstance(capability, str) or not capability.strip()):
            raise ValueError(f"Provide a capability and exactly one specialist for each role in {TEAM_ROLES}.")
        if (not isinstance(name, str) or not name.isidentifier() or keyword.iskeyword(name)
                or name in specialists.values() or name in reserved):
            raise ValueError(f"Use a distinct Python function name for {role}, got {name!r}.")
        specialists[role] = name
    if len(specialists) != len(TEAM_ROLES):
        raise ValueError(f"Missing roles: {sorted(set(TEAM_ROLES) - specialists.keys())}")
    return {role: specialists[role] for role in TEAM_ROLES}


def build_team_plan(discovery, agents):
    specialists = specialist_map(discovery.get("recommended_personas") or discovery.get("personas") or [])
    names = [entry.get("agent_name") or entry.get("name") for entry in agents]
    if len(names) != len(specialists) or set(names) != set(specialists.values()):
        raise ValueError(f"Architecture must preserve discovered specialists: {specialists}")
    return {
        "specialists": specialists,
        "infrastructure": ["state_management", "data_handoff", "execution_engine", "test_runner", "repair_loop"],
    }
