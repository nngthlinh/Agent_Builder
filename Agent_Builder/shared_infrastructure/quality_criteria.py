"""Translate selected principles into attributable requirements and verification methods."""

import re

from .domain_knowledge import retrieve_knowledge


def derive_quality_criteria(knowledge):
    criteria = []
    seen = set()
    for entry in knowledge:
        for rule in entry["criteria"]:
            method = rule["verification"]
            if (rule["id"] in seen or not rule["roles"] or not rule["requirement"]
                    or method not in {"html_structure", "canvas_edge_style", "manual"}
                    or rule["severity"] != ("review" if method == "manual" else "required")):
                raise ValueError(f"Invalid quality criterion {rule['id']}")
            seen.add(rule["id"])
            criteria.append({**rule, "source": entry["id"]})
    if not any(r["id"] == "GAME-HTML-001" and r["verification"] == "html_structure" for r in criteria):
        raise ValueError("Missing mandatory Canvas delivery criterion GAME-HTML-001")
    return criteria


def quality_plan(idea, spec=None):
    entries = retrieve_knowledge(idea, spec)
    return {
        "domain_knowledge": [{key: entry[key] for key in ("id", "principle", "avoid")} for entry in entries],
        "quality_criteria": derive_quality_criteria(entries),
    }


def _luminance(color):
    if len(color) == 4:
        color = "#" + "".join(ch * 2 for ch in color[1:])
    channels = [int(color[pos:pos + 2], 16) / 255 for pos in (1, 3, 5)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels]
    return sum(weight * v for weight, v in zip((0.2126, 0.7152, 0.0722), linear))


def _edge_evidence(style):
    """Check the declared inline style only. Rendering is a separate manual criterion."""
    css = {}
    for declaration in style.lower().split(";"):
        name, _, value = declaration.partition(":")
        css[name.strip()] = value.strip()
    color = r"#[0-9a-f]{3}(?:[0-9a-f]{3})?"
    background = css.get("background-color") or css.get("background", "")
    if not re.fullmatch(color, background):
        return False, "Missing inline canvas background-color in hex"
    for prop in ("border", "outline"):
        match = re.fullmatch(rf"(\d+(?:\.\d+)?)px\s+solid\s+({color})", css.get(prop, ""))
        if match and float(match[1]) >= 2:
            dark, light = sorted((_luminance(background), _luminance(match[2])))
            contrast = (light + 0.05) / (dark + 0.05)
            if contrast >= 3:
                return True, f"Inline {prop} {match[1]}px, declared contrast {contrast:.2f}:1"
    return False, "No qualifying solid canvas edge against the declared background"


def evaluate_criteria(criteria, tags):
    results = []
    for rule in criteria:
        method = rule["verification"]
        if method == "manual":
            status, detail = "pending_review", rule["requirement"]
        else:
            if method == "html_structure":
                ok = tags.canvas and tags.inline_script
                detail = f"canvas={tags.canvas}, inline_script={tags.inline_script}"
            elif method == "canvas_edge_style":
                ok, detail = _edge_evidence(tags.canvas_style)
            else:
                raise ValueError(f"Unknown verification method {method}")
            status = "passed" if ok else "failed"
        results.append({"id": rule["id"], "source": rule["source"], "method": method,
                        "status": status, "detail": detail})
    return results
