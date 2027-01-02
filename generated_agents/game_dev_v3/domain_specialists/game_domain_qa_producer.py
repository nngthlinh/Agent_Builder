from __future__ import annotations

def game_domain_qa_producer(ctx):
    """
    Domain QA producer for integrated HTML5 Canvas game output.

    Compares integrated artifacts against user intent (game_idea) and optional
    acceptance_test_spec. Returns a mapping of check names to booleans with
    supporting evidence. All imports and helpers are inside this function.
    """
    import re

    def _safe_str(value):
        if isinstance(value, str):
            return value
        if isinstance(value, bytes):
            try:
                return value.decode('utf-8')
            except Exception:
                return ''
        if value is None:
            return ''
        return str(value)

    def _is_dict(value):
        return isinstance(value, dict)

    def _is_list(value):
        return isinstance(value, list)

    def _extract_text_from_artifact(artifact):
        """Recursively collect plain text from dict/list/str artifacts."""
        parts = []
        if isinstance(artifact, str):
            parts.append(artifact)
        elif isinstance(artifact, dict):
            for v in artifact.values():
                parts.extend(_extract_text_from_artifact(v))
        elif isinstance(artifact, list):
            for item in artifact:
                parts.extend(_extract_text_from_artifact(item))
        return ' '.join(parts)

    def _normalize_check_name(name):
        return re.sub(r'[^a-z0-9_]+', '_', name.strip().lower()).strip('_') or 'check'

    checks = {}
    evidence = {}

    # --- Validate required input ---
    game_idea = ctx.get('game_idea')
    if not isinstance(game_idea, str) or not game_idea.strip():
        checks['generation_failed'] = True
        evidence['generation_failed'] = 'Missing or empty game_idea in ctx.'
        return {'checks': checks, 'evidence': evidence}

    # --- Read handoffs ---
    handoffs = ctx.get('handoffs')
    if not _is_dict(handoffs):
        checks['generation_failed'] = True
        evidence['generation_failed'] = 'Missing handoffs mapping in ctx.'
        return {'checks': checks, 'evidence': evidence}

    integration = handoffs.get('integration')
    if not _is_dict(integration):
        checks['generation_failed'] = True
        evidence['generation_failed'] = 'Missing integration result in handoffs.'
        return {'checks': checks, 'evidence': evidence}

    # --- Collect integrated product text ---
    product_text = _extract_text_from_artifact(integration)
    product_text_lower = product_text.lower()
    idea_lower = game_idea.strip().lower()

    # --- Acceptance test spec ---
    acceptance_test_spec = ctx.get('acceptance_test_spec')
    spec_checks = []
    if _is_dict(acceptance_test_spec):
        raw_checks = acceptance_test_spec.get('checks')
        if _is_list(raw_checks):
            for item in raw_checks:
                if isinstance(item, str) and item.strip():
                    spec_checks.append(item.strip())

    # --- Domain-invariant checks (always applicable) ---

    # 1. Non-empty integrated output
    has_output = bool(product_text.strip())
    checks['integrated_output_nonempty'] = has_output
    evidence['integrated_output_nonempty'] = (
        f'Integrated artifact text length: {len(product_text)} chars.'
    )

    # 2. HTML5 Canvas presence (project brief: self-contained HTML5 Canvas games)
    has_canvas = bool(re.search(r'<canvas\b', product_text_lower)) or 'canvas' in product_text_lower
    checks['html5_canvas_present'] = has_canvas
    evidence['html5_canvas_present'] = (
        'Canvas element or canvas reference detected in integrated output.'
        if has_canvas else 'No canvas element or reference found.'
    )

    # 3. Inline JavaScript presence
    has_js = bool(re.search(r'<script\b', product_text_lower)) or 'javascript' in product_text_lower or 'function' in product_text_lower
    checks['inline_javascript_present'] = has_js
    evidence['inline_javascript_present'] = (
        'Script block or JavaScript code detected.'
        if has_js else 'No JavaScript detected.'
    )

    # 4. Self-contained (no external asset dependencies obvious)
    external_refs = re.findall(r'(?:src|href)\s*=\s*["\']([^"\']+)', product_text, flags=re.IGNORECASE)
    external_refs = [r for r in external_refs if not r.startswith(('#', '/', 'data:'))]
    checks['self_contained'] = len(external_refs) == 0
    evidence['self_contained'] = (
        f'No external asset references found.' if len(external_refs) == 0
        else f'External references detected: {external_refs[:5]}'
    )

    # --- Idea-relevance checks (keyword/domain invariant, not proof of gameplay) ---
    idea_tokens = set(re.findall(r'[a-z]+', idea_lower))
    # Filter common stopwords
    stopwords = {'a', 'an', 'the', 'with', 'and', 'or', 'of', 'in', 'on', 'at', 'to', 'for', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may', 'might', 'can', 'simple', 'clone', 'game', 'games'}
    idea_keywords = idea_tokens - stopwords

    matched_keywords = []
    for kw in idea_keywords:
        if kw in product_text_lower:
            matched_keywords.append(kw)

    checks['idea_keywords_referenced'] = len(matched_keywords) > 0 if idea_keywords else True
    evidence['idea_keywords_referenced'] = (
        f'Matched idea keywords in output: {matched_keywords[:10]}'
        if matched_keywords else 'No distinctive idea keywords found in output (or none extracted).'
    )

    # --- Acceptance test spec checks ---
    for spec_check in spec_checks:
        check_name = _normalize_check_name(spec_check)
        # Heuristic: look for the check concept in product text (not proof, just signal)
        tokens = set(re.findall(r'[a-z]+', spec_check.lower())) - stopwords
        found = any(tok in product_text_lower for tok in tokens) if tokens else (spec_check.lower() in product_text_lower)
        checks[check_name] = bool(found)
        evidence[check_name] = (
            f'Acceptance check "{spec_check}" signaled in integrated output.'
            if found else f'Acceptance check "{spec_check}" not signaled in integrated output.'
        )

    # --- Adversarial scenario: keyword match is not proof of gameplay ---
    # Even if all checks pass, we cannot verify actual gameplay execution externally.
    # Mark this as a domain invariant limitation.
    checks['gameplay_execution_verified_externally'] = False
    evidence['gameplay_execution_verified_externally'] = (
        'Independent gameplay execution is external; keyword/structural checks do not prove runtime behavior.'
    )

    # Ensure nonempty mapping
    if not checks:
        checks['generation_failed'] = True
        evidence['generation_failed'] = 'No checks could be evaluated.'

    return {'checks': checks, 'evidence': evidence}
