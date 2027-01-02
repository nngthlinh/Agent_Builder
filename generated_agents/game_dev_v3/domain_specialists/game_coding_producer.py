from __future__ import annotations

def game_coding_producer(ctx):
    import json

    def _is_dict(obj):
        return isinstance(obj, dict)

    def _is_str(obj):
        return isinstance(obj, str)

    def _is_callable(obj):
        return callable(obj)

    def _build_offline_html(game_idea, design, architecture, art, acceptance_test_spec):
        # Deterministic offline Pong clone based on design handoff
        canvas_width = 800
        canvas_height = 400
        paddle_width = 10
        paddle_height = 80
        ball_size = 10
        paddle_speed = 7
        ball_speed_x = 4
        ball_speed_y = 3

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{game_idea}</title>
<style>
body {{ margin: 0; background: #111; color: #fff; font-family: Arial, sans-serif; display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100vh; overflow: hidden; }}
canvas {{ border: 2px solid #444; background: #000; }}
#score {{ font-size: 24px; margin-bottom: 10px; }}
#instructions {{ font-size: 14px; color: #aaa; margin-top: 10px; }}
</style>
</head>
<body>
<div id="score">Player: 0  CPU: 0</div>
<canvas id="gameCanvas" width="{canvas_width}" height="{canvas_height}"></canvas>
<div id="instructions">Use W/S or Up/Down to move paddle</div>
<script>
const canvas = document.getElementById('gameCanvas');
const ctx = canvas.getContext('2d');
const scoreEl = document.getElementById('score');

let playerScore = 0;
let cpuScore = 0;

const player = {{ x: 20, y: canvas.height/2 - paddle_height/2, w: paddle_width, h: paddle_height, dy: 0 }};
const cpu = {{ x: canvas.width - 30, y: canvas.height/2 - paddle_height/2, w: paddle_width, h: paddle_height }};
const ball = {{ x: canvas.width/2, y: canvas.height/2, size: ball_size, vx: ball_speed_x, vy: ball_speed_y }};

const keys = {{}};
window.addEventListener('keydown', e => keys[e.key] = true);
window.addEventListener('keyup', e => keys[e.key] = false);

function resetBall() {{
    ball.x = canvas.width/2;
    ball.y = canvas.height/2;
    ball.vx = ball_speed_x * (Math.random() > 0.5 ? 1 : -1);
    ball.vy = ball_speed_y * (Math.random() > 0.5 ? 1 : -1);
}}

function update() {{
    // Player movement
    if (keys['w'] || keys['W'] || keys['ArrowUp']) player.y -= paddle_speed;
    if (keys['s'] || keys['S'] || keys['ArrowDown']) player.y += paddle_speed;
    player.y = Math.max(0, Math.min(canvas.height - player.h, player.y));

    // CPU movement (simple AI)
    const cpuCenter = cpu.y + cpu.h/2;
    if (cpuCenter < ball.y - 10) cpu.y += paddle_speed * 0.8;
    else if (cpuCenter > ball.y + 10) cpu.y -= paddle_speed * 0.8;
    cpu.y = Math.max(0, Math.min(canvas.height - cpu.h, cpu.y));

    // Ball movement
    ball.x += ball.vx;
    ball.y += ball.vy;

    // Wall collision
    if (ball.y <= 0 || ball.y + ball.size >= canvas.height) ball.vy *= -1;

    // Paddle collision
    if (ball.x <= player.x + player.w && ball.x >= player.x &&
        ball.y + ball.size >= player.y && ball.y <= player.y + player.h) {{
        ball.vx *= -1;
        ball.x = player.x + player.w;
    }}
    if (ball.x + ball.size >= cpu.x && ball.x + ball.size <= cpu.x + cpu.w &&
        ball.y + ball.size >= cpu.y && ball.y <= cpu.y + cpu.h) {{
        ball.vx *= -1;
        ball.x = cpu.x - ball.size;
    }}

    // Score
    if (ball.x < 0) {{
        cpuScore++;
        resetBall();
    }} else if (ball.x + ball.size > canvas.width) {{
        playerScore++;
        resetBall();
    }}
    scoreEl.textContent = `Player: ${{playerScore}}  CPU: ${{cpuScore}}`;
}}

function draw() {{
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    // Net
    ctx.strokeStyle = '#333';
    ctx.setLineDash([10, 20]);
    ctx.beginPath();
    ctx.moveTo(canvas.width/2, 0);
    ctx.lineTo(canvas.width/2, canvas.height);
    ctx.stroke();
    ctx.setLineDash([]);

    // Paddles
    ctx.fillStyle = '#fff';
    ctx.fillRect(player.x, player.y, player.w, player.h);
    ctx.fillRect(cpu.x, cpu.y, cpu.w, cpu.h);

    // Ball
    ctx.fillRect(ball.x, ball.y, ball.size, ball.size);
}}

function loop() {{
    update();
    draw();
    requestAnimationFrame(loop);
}}

resetBall();
loop();
</script>
</body>
</html>"""
        return html

    def _call_llm(system, user):
        responder = ctx.get('llm_responder')
        if not _is_callable(responder):
            return None
        try:
            result = responder(system, user)
            if not _is_dict(result):
                return None
            return result
        except Exception:
            return None

    # Validate required input
    if not _is_str(ctx.get('game_idea')) or not ctx.get('game_idea'):
        return {'generation_failed': True, 'failure_reason': 'Missing or invalid game_idea'}

    h = ctx.get('handoffs')
    if not _is_dict(h):
        return {'generation_failed': True, 'failure_reason': 'Missing handoffs dict'}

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
    if not _is_dict(acceptance_test_spec):
        acceptance_test_spec = {}

    previous_candidate = ctx.get('previous_candidate')
    failed_tests = ctx.get('failed_tests')
    repair_instructions = ctx.get('repair_instructions')

    # Build input data for LLM
    input_data = {
        'game_idea': ctx['game_idea'],
        'design': design,
        'architecture': architecture,
        'art': art,
        'acceptance_test_spec': acceptance_test_spec,
        'previous_candidate': previous_candidate,
        'failed_tests': failed_tests,
        'repair_instructions': repair_instructions
    }

    system_prompt = "You are a game coding producer. Produce self-contained HTML5 Canvas games with inline JavaScript. Return a JSON object with key 'playable_html' only."
    user_prompt = json.dumps(input_data, sort_keys=True)

    html = None

    if _is_callable(ctx.get('llm_responder')):
        result = _call_llm(system_prompt, user_prompt)
        if result and _is_dict(result) and _is_str(result.get('playable_html')) and result['playable_html']:
            html = result['playable_html']
        else:
            # Invalid live reply, reject and do not fallback to offline example
            return {'generation_failed': True, 'failure_reason': 'Invalid LLM response'}
    else:
        # Offline mode: deterministic gameplay
        html = _build_offline_html(ctx['game_idea'], design, architecture, art, acceptance_test_spec)

    return {'playable_html': html}
