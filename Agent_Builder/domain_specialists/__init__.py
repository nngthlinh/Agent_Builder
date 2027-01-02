"""Guidance for capability discovery. The actual roles come from the task."""

from pathlib import Path


def specialist_instructions():
    root = Path(__file__).parent
    return "\n".join(
        f"{path.stem} — {path.read_text(encoding='utf-8').strip()}"
        for path in sorted(root.glob("*.md"))
    )
