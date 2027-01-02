"""Prompt contracts used when Builder discovers and implements a target team."""

from pathlib import Path

TEAM_ROLES = ("design", "coding", "integration", "verification", "domain_qa")


def specialist_instructions():
    root = Path(__file__).parent
    return "\n".join(
        f"{role} — {(root / (role + '.md')).read_text(encoding='utf-8').strip()}"
        for role in TEAM_ROLES
    )
