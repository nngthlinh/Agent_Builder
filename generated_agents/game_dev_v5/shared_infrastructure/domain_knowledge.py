"""Retrieve trusted game principles locally, before discovery and for each new game."""

import json
from pathlib import Path
import re
import unicodedata


CATALOG = Path(__file__).resolve().parents[1] / "knowledge_base" / "game_dev.json"


def _words(text):
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFC", text).casefold()))


def retrieve_knowledge(idea, spec=None):
    """Match complete terms, using a suite's genre as an additional domain signal."""
    genre = spec.get("genre") if isinstance(spec, dict) else None
    signals = [_words(value) for value in (idea, genre) if isinstance(value, str)]

    def matches(terms):
        return any(f" {_words(term)} " in f" {text} " for term in terms for text in signals)

    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    if catalog.get("version") != 1 or not catalog.get("principles"):
        raise ValueError("Invalid game knowledge catalog")
    return [entry for entry in catalog["principles"]
            if (not entry.get("match_any") or matches(entry["match_any"]))
            and not matches(entry.get("exclude_any", []))]
