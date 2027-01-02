from __future__ import annotations

def game_domain_qa_producer(ctx):
    """
    Domain QA producer for self-contained HTML5 Canvas games with inline JavaScript.

    Compares the integrated output with user intent and domain invariants,
    runs an adversarial scenario that can fail even after technical verification
    passes, and returns a nonempty mapping of check names to booleans backed by
    evidence.

    Args:
        ctx: dict with keys:
            - 'game_idea' (required): description of the intended game.
            - 'acceptance_test_spec' (optional): acceptance criteria/spec.
            - 'handoffs' (required): dict mapping earlier ROLE keys to result dicts.
              Expected keys: ['design', 'architecture', 'art', 'coding', 'integration', 'verification'].

    Returns:
        dict: {'checks': {name: bool, ...}, 'evidence': {name: detail, ...}}
              If required input is missing: {'generation_failed': True, 'failure_reason': str}
    """
    import json

    # --- Required input validation ---
    if not isinstance(ctx, dict):
        return {
            'generation_failed': True,
            'failure_reason': 'ctx must be a dict'
        }

    game_idea = ctx.get('game_idea')
    if not game_idea or not isinstance(game_idea, str) or not game_idea.strip():
        return {
            'generation_failed': True,
            'failure_reason': "Missing required input: ctx['game_idea']"
        }

    acceptance_test_spec = ctx.get('acceptance_test_spec')

    handoffs = ctx.get('handoffs')
    if not isinstance(handoffs, dict):
        return {
            'generation_failed': True,
            'failure_reason': "Missing required input: ctx['handoffs'] must be a dict"
        }

    required_roles = ['design', 'architecture', 'art', 'coding', 'integration', 'verification']
    missing_roles = [r for r in required_roles if r not in handoffs]
    if missing_roles:
        return {
            'generation_failed': True,
            'failure_reason': f"Missing handoff roles: {missing_roles}"
        }

    integration = handoffs.get('integration')
    if not isinstance(integration, dict):
        return {
            'generation_failed': True,
            'failure_reason': "handoffs['integration'] must be a dict"
        }

    # --- Extract integrated product artifact ---
    product_candidates = []
    for key in ('integrated_output', 'output', 'result', 'html', 'game', 'artifact', 'value'):
        if key in integration:
            product_candidates.append((key, integration[key]))

    def _find_html_like(obj, path=""):
        found = []
        if isinstance(obj, str):
            if '<canvas' in obj or '<script' in obj or 'Canvas' in obj or 'requestAnimationFrame' in obj:
                found.append((path, obj))
        elif isinstance(obj, dict):
            for k, v in obj.items():
                found.extend(_find_html_like(v, f"{path}.{k}" if path else k))
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                found.extend(_find_html_like(v, f"{path}[{i}]"))
        return found

    html_like = []
    if not product_candidates:
        html_like = _find_html_like(integration)
    else:
        for key, val in product_candidates:
            if isinstance(val, str):
                html_like.append((key, val))
            else:
                html_like.extend(_find_html_like(val, key))

    if not html_like:
        return {
            'generation_failed': True,
            'failure_reason': "No integrated HTML5 Canvas product found in handoffs['integration']"
        }

    product_source = max(html_like, key=lambda item: len(item[1]))[1]
    product_source_str = str(product_source)

    checks = {}
    evidence = {}

    def _contains(text, token):
        return token.lower() in text.lower()

    # --- Check 1: Product contains canvas element ---
    has_canvas = _contains(product_source_str, '<canvas')
    checks['has_canvas_element'] = has_canvas
    evidence['has_canvas_element'] = (
        f"Integrated source {'contains' if has_canvas else 'does not contain'} a <canvas> element."
    )

    # --- Check 2: Product contains inline JavaScript ---
    has_script = _contains(product_source_str, '<script')
    checks['has_inline_javascript'] = has_script
    evidence['has_inline_javascript'] = (
        f"Integrated source {'contains' if has_script else 'does not contain'} a <script> block."
    )

    # --- Check 3: Product references canvas acquisition APIs ---
    canvas_refs = any(tok in product_source_str for tok in ('getElementById', 'querySelector', 'getContext'))
    checks['references_canvas_api'] = canvas_refs
    evidence['references_canvas_api'] = (
        f"Integrated source {'does' if canvas_refs else 'does not'} reference canvas acquisition APIs."
    )

    # --- Check 4: Product contains a game loop construct ---
    has_loop = any(tok in product_source_str for tok in ('requestAnimationFrame', 'setInterval', 'setTimeout'))
    checks['has_game_loop'] = has_loop
    evidence['has_game_loop'] = (
        f"Integrated source {'contains' if has_loop else 'does not contain'} a game loop construct."
    )

    # --- Check 5: Alignment with game_idea (keyword heuristic, not proof of gameplay) ---
    stopwords = {
        'a','an','the','and','or','but','if','then','else','when','where','while','of','at','by','for','with',
        'about','against','between','into','through','during','before','after','above','below','to','from','up',
        'down','in','out','on','off','over','under','again','further','once','here','there','is','are','was','were',
        'be','been','being','have','has','had','do','does','did','will','would','could','should','may','might','can',
        'this','that','these','those','i','you','he','she','it','we','they','me','him','her','us','them','my','your',
        'his','its','our','their','game','play','player','games'
    }
    idea_words = [w.strip('.,!?:;"\'()[]{}').lower() for w in game_idea.split()]
    idea_keywords = [w for w in idea_words if w and w not in stopwords and len(w) > 2]

    product_words = [w.strip('.,!?:;"\'()[]{}').lower() for w in product_source_str.split()]
    product_word_set = set(product_words)

    matched_keywords = [kw for kw in idea_keywords if kw in product_word_set]
    intent_aligned = bool(idea_keywords) and bool(matched_keywords)
    checks['intent_keyword_alignment'] = intent_aligned
    evidence['intent_keyword_alignment'] = (
        f"Idea keywords: {idea_keywords[:10]}{'...' if len(idea_keywords)>10 else ''}. "
        f"Matched in product: {matched_keywords[:10]}{'...' if len(matched_keywords)>10 else ''}. "
        f"Note: keyword match is not proof of gameplay."
    )

    # --- Check 6: Acceptance test spec coverage (if provided) ---
    if acceptance_test_spec and isinstance(acceptance_test_spec, str) and acceptance_test_spec.strip():
        spec_words = [w.strip('.,!?:;"\'()[]{}').lower() for w in acceptance_test_spec.split()]
        spec_keywords = [w for w in spec_words if w and w not in stopwords and len(w) > 2]
        spec_matched = [kw for kw in spec_keywords if kw in product_word_set]
        spec_coverage = bool(spec_keywords) and bool(spec_matched)
        checks['acceptance_spec_coverage'] = spec_coverage
        evidence['acceptance_spec_coverage'] = (
            f"Spec keywords: {spec_keywords[:10]}{'...' if len(spec_keywords)>10 else ''}. "
            f"Matched in product: {spec_matched[:10]}{'...' if len(spec_matched)>10 else ''}. "
            f"Note: keyword match is not proof of acceptance."
        )
    else:
        checks['acceptance_spec_coverage'] = True
        evidence['acceptance_spec_coverage'] = "No acceptance_test_spec provided; check vacuously satisfied."

    # --- Check 7: Adversarial scenario — loop declared but never invoked ---
    loop_invoked = False
    loop_token_found = None
    for tok in ('requestAnimationFrame', 'setInterval', 'setTimeout'):
        if tok in product_source_str:
            loop_token_found = tok
            idx = product_source_str.find(tok)
            window = product_source_str[idx:idx + len(tok) + 5]
            if '(' in window:
                loop_invoked = True
            break

    adversarial_loop_fails = (not loop_invoked) if loop_token_found else True
    checks['adversarial_game_loop_invocation'] = not adversarial_loop_fails
    evidence['adversarial_game_loop_invocation'] = (
        f"Loop token found: {loop_token_found}. Invocation pattern detected: {loop_invoked}. "
        f"Adversarial scenario: static presence of loop construct does not guarantee the loop runs; "
        f"{'FAIL' if adversarial_loop_fails else 'PASS'} — loop may be declared but never invoked."
    )

    # --- Check 8: Adversarial scenario — canvas present but no rendering context usage ---
    has_context_call = any(tok in product_source_str for tok in ('.getContext(', 'getContext('))
    checks['adversarial_canvas_context_usage'] = has_context_call
    evidence['adversarial_canvas_context_usage'] = (
        f"Canvas context call {'detected' if has_context_call else 'not detected'}. "
        f"Adversarial scenario: a <canvas> tag without getContext() cannot render gameplay."
    )

    # --- Ensure nonempty mapping ---
    if not checks:
        checks['no_checks_performed'] = False
        evidence['no_checks_performed'] = "No checks were applicable; this should not happen given required inputs."

    return {
        'checks': checks,
        'evidence': evidence
    }
