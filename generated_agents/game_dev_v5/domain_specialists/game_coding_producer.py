from __future__ import annotations

def game_coding_producer(ctx):
    import json

    def _validate_ctx(ctx):
        if not isinstance(ctx, dict):
            return False, "ctx must be a dict"
        if not isinstance(ctx.get('game_idea'), str) or not ctx.get('game_idea'):
            return False, "ctx['game_idea'] must be a non-empty str"
        if not isinstance(ctx.get('handoffs'), dict):
            return False, "ctx['handoffs'] must be a dict"
        return True, None

    def _extract_upstream(h):
        design = h.get('design', {}) if isinstance(h.get('design'), dict) else {}
        architecture = h.get('architecture', {}) if isinstance(h.get('architecture'), dict) else {}
        art = h.get('art', {}) if isinstance(h.get('art'), dict) else {}
        return design, architecture, art

    def _build_user_payload(game_idea, design, architecture, art, domain_knowledge, quality_criteria, acceptance_test_spec, previous_candidate, failed_tests, repair_instructions):
        return {
            'game_idea': game_idea,
            'design': design,
            'architecture': architecture,
            'art': art,
            'domain_knowledge': domain_knowledge,
            'quality_criteria': quality_criteria,
            'acceptance_test_spec': acceptance_test_spec,
            'previous_candidate': previous_candidate,
            'failed_tests': failed_tests,
            'repair_instructions': repair_instructions
        }

    def _call_llm_responder(llm_responder, system, user):
        try:
            result = llm_responder(system, user)
        except Exception as exc:
            return None, f"llm_responder raised: {exc}"
        if not isinstance(result, dict):
            return None, "llm_responder did not return a dict"
        if 'playable_html' not in result:
            return None, "llm_responder result missing playable_html key"
        html = result.get('playable_html')
        if not isinstance(html, str) or not html.strip():
            return None, "llm_responder playable_html must be a non-empty str"
        return html, None

    def _offline_gameplay(game_idea, design, architecture, art):
        canvas_style = 'background-color:#101820;border:3px solid #65e9ff'
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{game_idea}</title>
<style>
  body {{ margin: 0; background: #101820; color: #65e9ff; font-family: monospace; display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100vh; }}
  canvas {{ {canvas_style}; display: block; }}
</style>
</head>
<body>
<canvas id="playfield" width="800" height="400" style="{canvas_style}"></canvas>
<script>
const canvas = document.getElementById('playfield');
const ctx = canvas.getContext('2d');

const paddleWidth = 10, paddleHeight = 80;
const ballSize = 10;
let playerY = (canvas.height - paddleHeight) / 2;
let aiY = (canvas.height - paddleHeight) / 2;
let ballX = canvas.width / 2;
let ballY = canvas.height / 2;
let ballDX = 4;
let ballDY = 4;
let playerScore = 0;
let aiScore = 0;
const paddleSpeed = 6;
const aiSpeed = 4;

let keys = {{}};
window.addEventListener('keydown', e => keys[e.key] = true);
window.addEventListener('keyup', e => keys[e.key] = false);

function drawRect(x, y, w, h, color) {{
  ctx.fillStyle = color;
  ctx.fillRect(x, y, w, h);
}}

function drawBall(x, y) {{
  ctx.fillStyle = '#65e9ff';
  ctx.beginPath();
  ctx.arc(x, y, ballSize / 2, 0, Math.PI * 2);
  ctx.fill();
}}

function drawScore() {{
  ctx.fillStyle = '#65e9ff';
  ctx.font = '30px monospace';
  ctx.fillText(playerScore, canvas.width / 4, 50);
  ctx.fillText(aiScore, canvas.width * 3 / 4, 50);
}}

function update() {{
  if (keys['ArrowUp'] && playerY > 0) playerY -= paddleSpeed;
  if (keys['ArrowDown'] && playerY < canvas.height - paddleHeight) playerY += paddleSpeed;

  if (aiY + paddleHeight / 2 < ballY) aiY += aiSpeed;
  if (aiY + paddleHeight / 2 > ballY) aiY -= aiSpeed;

  ballX += ballDX;
  ballY += ballDY;

  if (ballY - ballSize / 2 < 0 || ballY + ballSize / 2 > canvas.height) {{
    ballDY = -ballDY;
  }}

  if (ballX - ballSize / 2 < paddleWidth && ballY > playerY && ballY < playerY + paddleHeight) {{
    ballDX = -ballDX;
    ballX = paddleWidth + ballSize / 2;
  }}
  if (ballX + ballSize / 2 > canvas.width - paddleWidth && ballY > aiY && ballY < aiY + paddleHeight) {{
    ballDX = -ballDX;
    ballX = canvas.width - paddleWidth - ballSize / 2;
  }}

  if (ballX < 0) {{
    aiScore++;
    resetBall();
  }}
  if (ballX > canvas.width) {{
    playerScore++;
    resetBall();
  }}
}}

function resetBall() {{
  ballX = canvas.width / 2;
  ballY = canvas.height / 2;
  ballDX = -ballDX;
  ballDY = 4 * (Math.random() > 0.5 ? 1 : -1);
}}

function draw() {{
  ctx.fillStyle = '#101820';
  ctx.fillRect(0, 0, canvas.width, canvas.height);

  drawRect(0, playerY, paddleWidth, paddleHeight, '#65e9ff');
  drawRect(canvas.width - paddleWidth, aiY, paddleWidth, paddleHeight, '#65e9ff');
  drawBall(ballX, ballY);
  drawScore();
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

    ok, err = _validate_ctx(ctx)
    if not ok:
        return {'generation_failed': True, 'failure_reason': err}

    game_idea = ctx['game_idea']
    h = ctx['handoffs']
    design, architecture, art = _extract_upstream(h)

    domain_knowledge = ctx.get('domain_knowledge')
    quality_criteria = ctx.get('quality_criteria')
    acceptance_test_spec = ctx.get('acceptance_test_spec')
    previous_candidate = ctx.get('previous_candidate')
    failed_tests = ctx.get('failed_tests')
    repair_instructions = ctx.get('repair_instructions')

    system_prompt = (
        "You are a game coding producer. Your task is to produce a self-contained HTML5 Canvas game "
        "with inline JavaScript. Return a JSON object with a single key 'playable_html' containing the "
        "complete HTML document string. The HTML must contain a canvas element as the playfield and a "
        "nonempty inline classic script. Follow all provided design, architecture, art, domain knowledge, "
        "and quality criteria. Ensure the canvas has inline style with background-color and a solid border "
        "or outline of at least 2px in contrasting hex colors. Do not include any extra keys or text."
    )

    user_payload = _build_user_payload(
        game_idea, design, architecture, art,
        domain_knowledge, quality_criteria, acceptance_test_spec,
        previous_candidate, failed_tests, repair_instructions
    )
    user_prompt = json.dumps(user_payload, ensure_ascii=False)

    llm_responder = ctx.get('llm_responder')
    if callable(llm_responder):
        html, err = _call_llm_responder(llm_responder, system_prompt, user_prompt)
        if err:
            return {'generation_failed': True, 'failure_reason': err}
        return {'playable_html': html}
    else:
        html = _offline_gameplay(game_idea, design, architecture, art)
        return {'playable_html': html}
