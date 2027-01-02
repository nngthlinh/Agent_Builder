"""Discover domain work in dependency order, followed by one delivery gate."""

import keyword
import re

GATE_ROLES = ("integration", "verification", "domain_qa")
BASE_INFRASTRUCTURE = ("state_management", "data_handoff", "execution_engine", "test_runner", "repair_loop")
INFRASTRUCTURE = (*BASE_INFRASTRUCTURE, "domain_knowledge", "quality_criteria")


def specialist_map(personas, required_roles=()):
    specialists = {}
    reserved = {"coding_agent", "run_pipeline", "main", "StaticAgentRegistry", "__init__"}
    for persona in personas:
        if not isinstance(persona, dict):
            raise ValueError("Each specialist must have a role, name and capability.")
        role = persona.get("role")
        name = persona.get("name")
        capability = persona.get("capability")
        if (not isinstance(role, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", role)
                or role in specialists or role in INFRASTRUCTURE
                or not isinstance(capability, str) or not capability.strip()):
            raise ValueError(f"Provide a distinct snake_case domain role and capability: {role!r}")
        if (not isinstance(name, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name)
                or keyword.iskeyword(name) or name in reserved
                or name.lower() in {item.lower() for item in specialists.values()}
                or re.fullmatch(r"(?i:con|prn|aux|nul|com[0-9]|lpt[0-9])", name)):
            raise ValueError(f"Use a distinct Python function name for {role}, got {name!r}.")
        specialists[role] = name
    missing = (set(required_roles) | set(GATE_ROLES)) - specialists.keys()
    if missing:
        raise ValueError(f"Missing roles: {sorted(missing)}")
    if len(specialists) == len(GATE_ROLES):
        raise ValueError("Discover at least one domain producer before integration.")
    # Keep the discovered dependency order for producers, always gate the final product last.
    producers = [role for role in specialists if role not in GATE_ROLES]
    # A profile may require a relative order without constraining additional specialists.
    if [role for role in producers if role in required_roles] != list(required_roles):
        raise ValueError(f"Keep the required producer order: {list(required_roles)}")
    return {role: specialists[role] for role in (*producers, *GATE_ROLES)}


def file_scaffold(plan):
    metadata = ["team_config.json", "capabilities.json", "requirements.json"]
    if plan.get("profile") == "game_dev":
        metadata.append("knowledge_base/game_dev.json")
    return {
        "entrypoint": "agent_team.py", "runner": "run.py",
        "specialists": [f"domain_specialists/{name}.py" for name in plan["specialists"].values()],
        "infrastructure": [f"shared_infrastructure/{name}.py" for name in plan["infrastructure"]],
        "metadata": metadata,
        "tests": ["tests/acceptance", "tests/integration", "tests/regression"],
    }


def build_team_plan(discovery, agents, required_roles=()):
    personas = discovery.get("recommended_personas") or discovery.get("personas") or []
    specialists = specialist_map(personas, required_roles)
    names = [entry.get("agent_name") or entry.get("name") for entry in agents]
    if len(names) != len(specialists) or set(names) != set(specialists.values()):
        raise ValueError(f"Architecture must preserve discovered specialists: {specialists}")
    return {
        "version": 2,
        "specialists": specialists,
        "execution_order": list(specialists),
        "capabilities": {p["role"]: p["capability"] for p in personas},
        "infrastructure": list(INFRASTRUCTURE),
    }
