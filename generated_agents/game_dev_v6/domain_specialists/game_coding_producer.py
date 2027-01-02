from __future__ import annotations

def game_coding_producer(ctx):
    import json

    def _is_dict(obj):
        return isinstance(obj, dict)

    def _is_str(obj):
        return isinstance(obj, str)

    def _is_list(obj):
        return isinstance(obj, list)

    def _is_callable(obj):
        return callable(obj)

    def _build_offline_html(game_idea, design, architecture, art, domain_knowledge, quality_criteria, acceptance_test_spec):
        canvas_style = 'background-color:#101820;border:3px solid #00ff00'
        width = 640
        height = 480
        paddle_width = 10
        paddle_height = 80
        ball_size = 10
        paddle_speed = 7
        ball_speed_x = 4
        ball_speed_y = 4
        score_a = 0
        score_b = 0

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{game_idea}</title>
<style>
body {{ margin: 0; background: #0a0f1a; color: #e2e8f0; font-family: system-ui, -apple-system, sans-serif; display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100vh; }}
canvas {{ {canvas_style} display: block; }}
#hud {{ margin-bottom: 12px; font-size: 1.5rem; }}
#instructions {{ margin-top: 12px; font-size: 0.9rem; color: #94a3b8; }}
</style>
</head>
<body>
<div id="hud">Player A: 0  Player B: 0</div>
<canvas id="playfield" width="{width}" height="{height}" style="{canvas_style}"></canvas>
<div id="instructions">W/S move left paddle, Up/Down move right paddle</div>
<script>
const canvas = document.getElementById('playfield');
const ctx = canvas.getContext('2d');
const hud = document.getElementById('hud');

const paddleWidth = {paddle_width};
const paddleHeight = {paddle_height};
const ballSize = {ball_size};
const paddleSpeed = {paddle_speed};

let paddleAY = (canvas.height - paddleHeight) / 2;
let paddleBY = (canvas.height - paddleHeight) / 2;
let ballX = canvas.width / 2;
let ballY = canvas.height / 2;
let ballDX = {ball_speed_x};
let ballDY = {ball_speed_y};
let scoreA = 0;
let scoreB = 0;

const keys = {{}};

window.addEventListener('keydown', e => {{ keys[e.key] = true; }});
window.addEventListener('keyup', e => {{ keys[e.key] = false; }});

function update() {{
  if (keys['w'] || keys['W']) paddleAY = Math.max(0, paddleAY - paddleSpeed);
  if (keys['s'] || keys['S']) paddleAY = Math.min(canvas.height - paddleHeight, paddleAY + paddleSpeed);
  if (keys['ArrowUp']) paddleBY = Math.max(0, paddleBY - paddleSpeed);
  if (keys['ArrowDown']) paddleBY = Math.min(canvas.height - paddleHeight, paddleBY + paddleSpeed);

  ballX += ballDX;
  ballY += ballDY;

  if (ballY <= 0 || ballY >= canvas.height - ballSize) ballDY *= -1;

  if (ballX <= paddleWidth && ballY + ballSize >= paddleAY && ballY <= paddleAY + paddleHeight) {{
    ballDX = Math.abs(ballDX);
  }}
  if (ballX >= canvas.width - paddleWidth - ballSize && ballY + ballSize >= paddleBY && ballY <= paddleBY + paddleHeight) {{
    ballDX = -Math.abs(ballDX);
  }}

  if (ballX < 0) {{
    scoreB++;
    resetBall();
  }}
  if (ballX > canvas.width) {{
    scoreA++;
    resetBall();
  }}

  hud.textContent = `Player A: ${{scoreA}}  Player B: ${{scoreB}}`;
}}

function resetBall() {{
  ballX = canvas.width / 2;
  ballY = canvas.height / 2;
  ballDX = {ball_speed_x} * (Math.random() > 0.5 ? 1 : -1);
  ballDY = {ball_speed_y} * (Math.random() > 0.5 ? 1 : -1);
}}

function draw() {{
  ctx.fillStyle = '#101820';
  ctx.fillRect(0, 0, canvas.width, canvas.height);

  ctx.fillStyle = '#e2e8f0';
  ctx.fillRect(0, paddleAY, paddleWidth, paddleHeight);
  ctx.fillRect(canvas.width - paddleWidth, paddleBY, paddleWidth, paddleHeight);
  ctx.fillRect(ballX, ballY, ballSize, ballSize);
}}

function loop() {{
  update();
  draw();
  requestAnimationFrame(loop);
}}

loop();
</script>
</body>
</html>"""
        return html

    def _build_model_request(game_idea, design, architecture, art, domain_knowledge, quality_criteria, acceptance_test_spec, previous_candidate, failed_tests, repair_instructions):
        request = {
            "game_idea": game_idea,
            "design": design,
            "architecture": architecture,
            "art": art,
            "domain_knowledge": domain_knowledge,
            "quality_criteria": quality_criteria,
            "acceptance_test_spec": acceptance_test_spec,
            "previous_candidate": previous_candidate,
            "failed_tests": failed_tests,
            "repair_instructions": repair_instructions
        }
        return request

    def _validate_live_html(html):
        if not _is_str(html) or not html.strip():
            return False, "playable_html must be a non-empty string"
        if "<canvas" not in html:
            return False, "HTML must contain a canvas element"
        if "<script" not in html:
            return False, "HTML must contain a script element"
        return True, None

    try:
        game_idea = ctx.get('game_idea')
        if not _is_str(game_idea) or not game_idea.strip():
            return {'generation_failed': True, 'failure_reason': 'game_idea is missing or empty'}

        handoffs = ctx.get('handoffs')
        if not _is_dict(handoffs):
            return {'generation_failed': True, 'failure_reason': 'handoffs is missing or not a dict'}

        design = handoffs.get('design')
        architecture = handoffs.get('architecture')
        art = handoffs.get('art')

        if not _is_dict(design):
            design = {}
        if not _is_dict(architecture):
            architecture = {}
        if not _is_dict(art):
            art = {}

        domain_knowledge = ctx.get('domain_knowledge')
        if not _is_list(domain_knowledge):
            domain_knowledge = []

        quality_criteria = ctx.get('quality_criteria')
        if not _is_list(quality_criteria):
            quality_criteria = []

        acceptance_test_spec = ctx.get('acceptance_test_spec')
        if acceptance_test_spec is not None and not _is_dict(acceptance_test_spec):
            acceptance_test_spec = {}

        previous_candidate = ctx.get('previous_candidate')
        failed_tests = ctx.get('failed_tests')
        repair_instructions = ctx.get('repair_instructions')

        llm_responder = ctx.get('llm_responder')

        if _is_callable(llm_responder):
            request = _build_model_request(game_idea, design, architecture, art, domain_knowledge, quality_criteria, acceptance_test_spec, previous_candidate, failed_tests, repair_instructions)
            system = "You are a game coding producer. Return a JSON object with a single key playable_html containing a complete self-contained HTML5 Canvas game with inline JavaScript. The HTML must include a canvas element and a nonempty inline script. Do not include markdown fences."
            user = json.dumps(request)
            try:
                response = llm_responder(system, user)
            except Exception as e:
                return {'generation_failed': True, 'failure_reason': f'llm_responder call failed: {e}'}

            if not _is_dict(response):
                return {'generation_failed': True, 'failure_reason': 'llm_responder did not return a dict'}

            playable_html = response.get('playable_html')
            if not _is_str(playable_html) or not playable_html.strip():
                return {'generation_failed': True, 'failure_reason': 'llm_responder response missing playable_html string'}

            valid, reason = _validate_live_html(playable_html)
            if not valid:
                return {'generation_failed': True, 'failure_reason': reason}

            return {'playable_html': playable_html}
        else:
            html = _build_offline_html(game_idea, design, architecture, art, domain_knowledge, quality_criteria, acceptance_test_spec)
            return {'playable_html': html}

    except Exception as e:
        return {'generation_failed': True, 'failure_reason': f'unexpected error: {e}'}
