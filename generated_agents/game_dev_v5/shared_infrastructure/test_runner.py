"""Only explicit, named boolean checks count as evidence."""

from html.parser import HTMLParser

from .quality_criteria import evaluate_criteria


class _GameTags(HTMLParser):
    """Check HTML structure only. Gameplay is tested by the independent runner."""

    def __init__(self):
        super().__init__()
        self.canvas = False
        self.canvas_style = ""
        self.inline_script = False
        self.in_inline_script = False

    def handle_starttag(self, tag, attrs):
        if tag == "canvas" and not self.canvas:
            self.canvas = True
            self.canvas_style = dict(attrs).get("style") or ""
        if tag == "script":
            attributes = dict(attrs)
            kind = (attributes.get("type") or "").strip().lower()
            self.in_inline_script = ("src" not in attributes and
                                     kind in {"", "text/javascript", "application/javascript"})

    def handle_data(self, data):
        if self.in_inline_script and data.strip():
            self.inline_script = True

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_inline_script = False


def _validate_game_handoff(role, output, handoffs, criteria):
    html = output.get("playable_html")
    if not isinstance(html, str) or not html.strip():
        raise ValueError("Missing non-empty playable_html string")
    if role == "integration":
        if html != handoffs["coding"]["playable_html"]:
            raise ValueError("Integration changed coding.playable_html")
        for key in ("design", "architecture", "art"):
            if output.get(key) != handoffs[key]:
                raise ValueError(f"Integration must preserve the {key} handoff")
        return
    tags = _GameTags()
    tags.feed(html)
    tags.close()
    return evaluate_criteria(criteria, tags)


def _assessment(role, output):
    """Allow flat checks and explicit envelopes without silently dropping sibling checks."""
    if isinstance(output.get("checks"), dict) or "evidence" in output:
        evidence = output.get("evidence", {})
        if set(output) - {"checks", "evidence"} or not isinstance(evidence, dict):
            raise ValueError(f"{role} must provide only checks and optional evidence")
        return output.get("checks"), evidence
    return output, {}


def _record_checks(role, checks, state, evidence=None):
    if not isinstance(checks, dict) or not checks:
        raise ValueError(f"{role} must return named boolean checks")
    if "generation_failed" in checks:
        reason = (evidence or {}).get("failure_reason") or (evidence or {}).get("generation_failed")
        raise ValueError(str(reason or "generation_failed is a status, not a check")[:300])
    for name, result in checks.items():
        if not isinstance(name, str) or not name.strip() or type(result) is not bool:
            raise ValueError(f"Invalid {role} check: {name!r} = {result!r}")
        check_id = f"{role}.{name}"
        if result:
            state.passed.append(check_id)
        else:
            failure = {"id": check_id, "expected": True, "actual": False}
            if evidence and name in evidence:
                failure["detail"] = str(evidence[name])[:300]
            state.failed.append(failure)
