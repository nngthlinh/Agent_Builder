from __future__ import annotations

def game_coding_producer(ctx):
    import json

    def _is_dict(value):
        return isinstance(value, dict)

    def _is_str(value):
        return isinstance(value, str)

    def _is_callable(value):
        return callable(value)

    def _build_offline_html(game_idea, design, architecture, art, acceptance_test_spec):
        canvas_id = 'gameCanvas'
        title = _is_str(game_idea) and game_idea.strip() or 'Game'
        safe_title = title.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

        checks = []
        if _is_dict(acceptance_test_spec):
            raw_checks = acceptance_test_spec.get('checks')
            if isinstance(raw_checks, list):
                checks = [str(c) for c in raw_checks if isinstance(c, str)]

        check_list_html = ''
        if checks:
            items = ''.join('<li>' + c.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;') + '</li>' for c in checks)
            check_list_html = '<ul>' + items + '</ul>'

        html = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>''' + safe_title + '''</title>
<style>
html, body {
    margin: 0;
    padding: 0;
    width: 100%;
    height: 100%;
    overflow: hidden;
    background: #1a1a2e;
    color: #e0e0e0;
    font-family: system-ui, -apple-system, sans-serif;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
}
#gameCanvas {
    background: #0f0f1a;
    border: 2px solid #4a4a6a;
    border-radius: 8px;
    box-shadow: 0 0 20px rgba(0,0,0,0.5);
    display: block;
}
#ui {
    margin-top: 16px;
    text-align: center;
    max-width: 600px;
}
#status {
    margin-top: 8px;
    font-size: 0.9rem;
    color: #888;
}
</style>
</head>
<body>
<canvas id="''' + canvas_id + '''" width="600" height="400"></canvas>
<div id="ui">
<h1>''' + safe_title + '''</h1>
<div id="status">Initializing...</div>
''' + check_list_html + '''
</div>
<script>
(function() {
    const canvas = document.getElementById(''' + json.dumps(canvas_id) + ''');
    const ctx = canvas.getContext('2d');
    const statusEl = document.getElementById('status');

    const DESIGN = ''' + json.dumps(design if _is_dict(design) else {}) + ''';
    const ARCHITECTURE = ''' + json.dumps(architecture if _is_dict(architecture) else {}) + ''';
    const ART = ''' + json.dumps(art if _is_dict(art) else {}) + ''';
    const GAME_IDEA = ''' + json.dumps(game_idea if _is_str(game_idea) else '') + ''';

    // Deterministic seeded RNG
    const seed = 12345;
    let rngState = seed;
    function random() {
        rngState = (rngState * 1664525 + 1013904223) % 4294967296;
        return rngState / 4294967296;
    }

    // Game state
    const state = {
        width: 600,
        height: 400,
        paddle: { x: 275, y: 360, w: 80, h: 12, speed: 7, dx: 0 },
        ball: { x: 300, y: 200, vx: 4, vy: -4, r: 8 },
        score: 0,
        lives: 3,
        running: true,
        keys: {}
    };

    function resetBall() {
        state.ball.x = state.width / 2;
        state.ball.y = state.height / 2;
        const dir = random() < 0.5 ? -1 : 1;
        state.ball.vx = dir * (3 + random() * 2);
        state.ball.vy = -(3 + random() * 2);
    }

    function update() {
        if (!state.running) return;

        // Paddle movement
        if (state.keys['ArrowLeft'] || state.keys['a']) {
            state.paddle.x -= state.paddle.speed;
        }
        if (state.keys['ArrowRight'] || state.keys['d']) {
            state.paddle.x += state.paddle.speed;
        }

        // Clamp paddle
        if (state.paddle.x < 0) state.paddle.x = 0;
        if (state.paddle.x + state.paddle.w > state.width) state.paddle.x = state.width - state.paddle.w;

        // Ball movement
        state.ball.x += state.ball.vx;
        state.ball.y += state.ball.vy;

        // Wall collisions
        if (state.ball.x - state.ball.r < 0) {
            state.ball.x = state.ball.r;
            state.ball.vx = -state.ball.vx;
        }
        if (state.ball.x + state.ball.r > state.width) {
            state.ball.x = state.width - state.ball.r;
            state.ball.vx = -state.ball.vx;
        }
        if (state.ball.y - state.ball.r < 0) {
            state.ball.y = state.ball.r;
            state.ball.vy = -state.ball.vy;
        }

        // Paddle collision
        if (
            state.ball.y + state.ball.r > state.paddle.y &&
            state.ball.y - state.ball.r < state.paddle.y + state.paddle.h &&
            state.ball.x > state.paddle.x &&
            state.ball.x < state.paddle.x + state.paddle.w
        ) {
            state.ball.y = state.paddle.y - state.ball.r;
            state.ball.vy = -Math.abs(state.ball.vy);
            // Add slight english based on hit position
            const hitPos = (state.ball.x - (state.paddle.x + state.paddle.w / 2)) / (state.paddle.w / 2);
            state.ball.vx += hitPos * 2;
            state.score += 1;
        }

        // Ball missed
        if (state.ball.y - state.ball.r > state.height) {
            state.lives -= 1;
            if (state.lives <= 0) {
                state.running = false;
                statusEl.textContent = 'Game Over! Score: ' + state.score;
            } else {
                resetBall();
            }
        }
    }

    function draw() {
        ctx.clearRect(0, 0, state.width, state.height);

        // Draw paddle
        ctx.fillStyle = '#4cc9f0';
        ctx.fillRect(state.paddle.x, state.paddle.y, state.paddle.w, state.paddle.h);

        // Draw ball
        ctx.beginPath();
        ctx.arc(state.ball.x, state.ball.y, state.ball.r, 0, Math.PI * 2);
        ctx.fillStyle = '#f72585';
        ctx.fill();
        ctx.closePath();

        // Draw score
        ctx.fillStyle = '#e0e0e0';
        ctx.font = '20px system-ui';
        ctx.fillText('Score: ' + state.score, 20, 30);
        ctx.fillText('Lives: ' + state.lives, state.width - 100, 30);
    }

    function loop() {
        update();
        draw();
        if (state.running) {
            requestAnimationFrame(loop);
        }
    }

    window.addEventListener('keydown', function(e) { state.keys[e.key] = true; });
    window.addEventListener('keyup', function(e) { state.keys[e.key] = false; });

    resetBall();
    statusEl.textContent = 'Use arrow keys or A/D to move. Bounce the ball!';
    loop();
})();
</script>
</body>
</html>'''
        return html

    def _call_llm_responder(system, user):
        responder = ctx.get('llm_responder')
        if not _is_callable(responder):
            return None
        try:
            result = responder(system, user)
        except Exception:
            return None
        if not _is_dict(result):
            return None
        html = result.get('playable_html')
        if not _is_str(html) or not html.strip():
            return None
        return html

    # Main logic
    if not _is_dict(ctx):
        return {'generation_failed': True, 'failure_reason': 'ctx must be a dict'}

    game_idea = ctx.get('game_idea')
    if not _is_str(game_idea) or not game_idea.strip():
        return {'generation_failed': True, 'failure_reason': "ctx['game_idea'] must be a non-empty string"}

    h = ctx.get('handoffs')
    if not _is_dict(h):
        return {'generation_failed': True, 'failure_reason': "ctx['handoffs'] must be a dict"}

    design = h.get('design')
    architecture = h.get('architecture')
    art = h.get('art')

    if not _is_dict(design):
        design = {}
    if not _is_dict(architecture):
        architecture = {}
    if not _is_dict(art):
        art = {}

    acceptance_test_spec = ctx.get('acceptance_test_spec')
    if acceptance_test_spec is not None and not _is_dict(acceptance_test_spec):
        acceptance_test_spec = {}

    previous_candidate = ctx.get('previous_candidate')
    failed_tests = ctx.get('failed_tests')
    repair_instructions = ctx.get('repair_instructions')

    responder = ctx.get('llm_responder')
    if _is_callable(responder):
        system = (
            'You are a game coding producer. Produce a self-contained HTML5 Canvas game '
            'with inline JavaScript. Return ONLY a JSON object with a single key "playable_html" '
            'containing a complete HTML document string. The HTML must contain a canvas element '
            'and a nonempty inline classic script implementing deterministic gameplay based on the '
            'provided game idea and upstream artifacts. Do not include markdown fences.'
        )
        input_data = {
            'game_idea': game_idea,
            'design': design,
            'architecture': architecture,
            'art': art,
            'acceptance_test_spec': acceptance_test_spec,
            'previous_candidate': previous_candidate,
            'failed_tests': failed_tests,
            'repair_instructions': repair_instructions,
        }
        user = json.dumps(input_data)
        html = _call_llm_responder(system, user)
        if html is not None:
            return {'playable_html': html}
        # Live responder failed or returned invalid; per instructions do not fall back to offline example.
        return {'generation_failed': True, 'failure_reason': 'llm_responder did not return valid playable_html'}

    # Offline mode: deterministic gameplay
    html = _build_offline_html(game_idea, design, architecture, art, acceptance_test_spec)
    return {'playable_html': html}
