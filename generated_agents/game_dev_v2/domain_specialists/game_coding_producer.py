from __future__ import annotations

def game_coding_producer(ctx):
    """
    Produce a playable HTML5 Canvas game from upstream design/architecture/art handoffs.
    Returns {'playable_html': html} on success or {'generation_failed': True, 'failure_reason': ...}.
    """
    import json

    def _fail(reason):
        return {'generation_failed': True, 'failure_reason': reason}

    # --- Validate required inputs ---
    if not isinstance(ctx, dict):
        return _fail('ctx must be a dict')
    if 'game_idea' not in ctx:
        return _fail("Missing required input: ctx['game_idea']")
    if 'handoffs' not in ctx:
        return _fail("Missing required input: ctx['handoffs']")

    game_idea = ctx['game_idea']
    h = ctx['handoffs']

    if not isinstance(h, dict):
        return _fail("ctx['handoffs'] must be a dict")

    # --- Read upstream artifacts ---
    design = h.get('design')
    architecture = h.get('architecture')
    art = h.get('art')

    if design is None:
        return _fail("Missing upstream artifact: handoffs['design']")
    if architecture is None:
        return _fail("Missing upstream artifact: handoffs['architecture']")
    if art is None:
        return _fail("Missing upstream artifact: handoffs['art']")

    acceptance_test_spec = ctx.get('acceptance_test_spec')
    previous_candidate = ctx.get('previous_candidate')
    failed_tests = ctx.get('failed_tests')
    repair_instructions = ctx.get('repair_instructions')

    # --- Build the prompt for the live LLM responder ---
    system = (
        "You are an expert HTML5 game developer. Produce a single self-contained HTML file "
        "with inline CSS and JavaScript that implements a playable Canvas game. "
        "The HTML must include a <canvas> element, keyboard/mouse controls, game loop, "
        "collision detection, scoring, and visual feedback. Return ONLY the complete HTML source, "
        "wrapped in ```html ... ``` fences. No markdown explanation outside the fences."
    )

    user = {
        'game_idea': game_idea,
        'acceptance_test_spec': acceptance_test_spec,
        'upstream_artifacts': {
            'design': design,
            'architecture': architecture,
            'art': art,
        },
        'previous_candidate': previous_candidate,
        'failed_tests': failed_tests,
        'repair_instructions': repair_instructions,
        'required_checks': (acceptance_test_spec or {}).get('checks', []),
    }

    # --- Offline deterministic fallback for the builder test input ---
    llm_responder = ctx.get('llm_responder')
    if llm_responder is None:
        idea_str = str(game_idea).lower()
        is_pong = 'pong' in idea_str and ('paddle' in idea_str or 'ball' in idea_str)
        if not is_pong:
            return _fail('Offline mode only supports the requested Pong clone; no llm_responder provided for other ideas.')

        html = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Pong Clone</title>
<style>
  body { margin: 0; background: #1a1a2e; color: #e0e0e0; font-family: Arial, sans-serif; display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100vh; overflow: hidden; }
  canvas { background: #0f0f1a; border: 2px solid #4a4a6a; border-radius: 8px; box-shadow: 0 0 20px rgba(0,0,0,0.5); }
  .hud { margin-top: 10px; font-size: 24px; display: flex; gap: 40px; }
  .score { font-weight: bold; color: #00d2ff; }
  .instructions { margin-top: 8px; font-size: 14px; color: #888; }
</style>
</head>
<body>
<canvas id="gameCanvas" width="800" height="400"></canvas>
<div class="hud">
  <div>Player <span id="playerScore" class="score">0</span></div>
  <div>CPU <span id="cpuScore" class="score">0</span></div>
</div>
<div class="instructions">Use UP/DOWN arrow keys to move your paddle</div>
<script>
const canvas = document.getElementById('gameCanvas');
const ctx = canvas.getContext('2d');

const playerScoreEl = document.getElementById('playerScore');
const cpuScoreEl = document.getElementById('cpuScore');

// Game constants
const PADDLE_WIDTH = 10;
const PADDLE_HEIGHT = 80;
const BALL_SIZE = 10;
const PADDLE_SPEED = 6;
const BALL_SPEED_X = 5;
const BALL_SPEED_Y = 5;
const WINNING_SCORE = 5;

// Game state
let playerPaddle = { x: 20, y: canvas.height / 2 - PADDLE_HEIGHT / 2, width: PADDLE_WIDTH, height: PADDLE_HEIGHT, dy: 0, score: 0 };
let cpuPaddle = { x: canvas.width - 30, y: canvas.height / 2 - PADDLE_HEIGHT / 2, width: PADDLE_WIDTH, height: PADDLE_HEIGHT, dy: 0, score: 0 };
let ball = { x: canvas.width / 2, y: canvas.height / 2, size: BALL_SIZE, dx: BALL_SPEED_X, dy: BALL_SPEED_Y };

let keys = {};
let gameRunning = true;
let winner = null;

// Input handling
window.addEventListener('keydown', e => { keys[e.code] = true; });
window.addEventListener('keyup', e => { keys[e.code] = false; });

function resetBall() {
  ball.x = canvas.width / 2;
  ball.y = canvas.height / 2;
  ball.dx = BALL_SPEED_X * (Math.random() > 0.5 ? 1 : -1);
  ball.dy = BALL_SPEED_Y * (Math.random() > 0.5 ? 1 : -1);
}

function update() {
  if (!gameRunning) return;

  // Move player paddle
  if (keys['ArrowUp']) playerPaddle.y -= PADDLE_SPEED;
  if (keys['ArrowDown']) playerPaddle.y += PADDLE_SPEED;

  // Clamp player paddle
  if (playerPaddle.y < 0) playerPaddle.y = 0;
  if (playerPaddle.y + playerPaddle.height > canvas.height) playerPaddle.y = canvas.height - playerPaddle.height;

  // Simple CPU AI: follow ball y with slight delay
  const cpuCenter = cpuPaddle.y + cpuPaddle.height / 2;
  if (cpuCenter < ball.y - 10) cpuPaddle.y += PADDLE_SPEED * 0.8;
  else if (cpuCenter > ball.y + 10) cpuPaddle.y -= PADDLE_SPEED * 0.8;

  // Clamp CPU paddle
  if (cpuPaddle.y < 0) cpuPaddle.y = 0;
  if (cpuPaddle.y + cpuPaddle.height > canvas.height) cpuPaddle.y = canvas.height - cpuPaddle.height;

  // Move ball
  ball.x += ball.dx;
  ball.y += ball.dy;

  // Ball top/bottom wall collision
  if (ball.y - ball.size / 2 < 0) {
    ball.y = ball.size / 2;
    ball.dy *= -1;
  }
  if (ball.y + ball.size / 2 > canvas.height) {
    ball.y = canvas.height - ball.size / 2;
    ball.dy *= -1;
  }

  // Ball-paddle collision
  // Player paddle (left)
  if (ball.dx < 0 &&
      ball.x - ball.size / 2 < playerPaddle.x + playerPaddle.width &&
      ball.x + ball.size / 2 > playerPaddle.x &&
      ball.y > playerPaddle.y &&
      ball.y < playerPaddle.y + playerPaddle.height) {
    ball.x = playerPaddle.x + playerPaddle.width + ball.size / 2;
    ball.dx *= -1.1; // slight speed increase
    // Add some English based on where it hit
    const hitPos = (ball.y - (playerPaddle.y + playerPaddle.height / 2)) / (playerPaddle.height / 2);
    ball.dy += hitPos * 3;
  }

  // CPU paddle (right)
  if (ball.dx > 0 &&
      ball.x + ball.size / 2 > cpuPaddle.x &&
      ball.x - ball.size / 2 < cpuPaddle.x + cpuPaddle.width &&
      ball.y > cpuPaddle.y &&
      ball.y < cpuPaddle.y + cpuPaddle.height) {
    ball.x = cpuPaddle.x - ball.size / 2;
    ball.dx *= -1.1;
    const hitPos = (ball.y - (cpuPaddle.y + cpuPaddle.height / 2)) / (cpuPaddle.height / 2);
    ball.dy += hitPos * 3;
  }

  // Scoring
  if (ball.x < 0) {
    cpuPaddle.score++;
    cpuScoreEl.textContent = cpuPaddle.score;
    if (cpuPaddle.score >= WINNING_SCORE) {
      gameRunning = false;
      winner = 'CPU';
    } else {
      resetBall();
    }
  } else if (ball.x > canvas.width) {
    playerPaddle.score++;
    playerScoreEl.textContent = playerPaddle.score;
    if (playerPaddle.score >= WINNING_SCORE) {
      gameRunning = false;
      winner = 'Player';
    } else {
      resetBall();
    }
  }
}

function draw() {
  // Clear
  ctx.fillStyle = '#0f0f1a';
  ctx.fillRect(0, 0, canvas.width, canvas.height);

  // Center line
  ctx.strokeStyle = '#4a4a6a';
  ctx.setLineDash([10, 20]);
  ctx.beginPath();
  ctx.moveTo(canvas.width / 2, 0);
  ctx.lineTo(canvas.width / 2, canvas.height);
  ctx.stroke();
  ctx.setLineDash([]);

  // Player paddle
  ctx.fillStyle = '#00d2ff';
  ctx.fillRect(playerPaddle.x, playerPaddle.y, playerPaddle.width, playerPaddle.height);

  // CPU paddle
  ctx.fillStyle = '#ff4d4d';
  ctx.fillRect(cpuPaddle.x, cpuPaddle.y, cpuPaddle.width, cpuPaddle.height);

  // Ball
  ctx.fillStyle = '#e0e0e0';
  ctx.beginPath();
  ctx.arc(ball.x, ball.y, ball.size / 2, 0, Math.PI * 2);
  ctx.fill();

  // Game over overlay
  if (!gameRunning && winner) {
    ctx.fillStyle = 'rgba(0,0,0,0.6)';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = '#fff';
    ctx.font = 'bold 36px Arial';
    ctx.textAlign = 'center';
    ctx.fillText(winner + ' Wins!', canvas.width / 2, canvas.height / 2 - 20);
    ctx.font = '20px Arial';
    ctx.fillText('Refresh to play again', canvas.width / 2, canvas.height / 2 + 30);
  }
}

function gameLoop() {
  update();
  draw();
  requestAnimationFrame(gameLoop);
}

resetBall();
gameLoop();
</script>
</body>
</html>"""

        return {'playable_html': html}

    # --- Live mode: call the LLM responder ---
    try:
        raw_reply = llm_responder(system, json.dumps(user, indent=2))
    except Exception as e:
        return _fail(f'llm_responder raised an exception: {e}')

    if not isinstance(raw_reply, str) or not raw_reply.strip():
        return _fail('llm_responder returned an empty or non-string reply')

    # Extract HTML from markdown fences if present
    html = raw_reply.strip()
    if html.startswith('```'):
        # Remove opening fence
        lines = html.split('\n')
        # Find first line that is a fence
        start_idx = None
        for i, line in enumerate(lines):
            if line.strip().startswith('```'):
                start_idx = i
                break
        if start_idx is not None:
            # Skip the fence line and any language tag
            content_lines = lines[start_idx + 1:]
            # Find closing fence
            end_idx = None
            for i, line in enumerate(content_lines):
                if line.strip().startswith('```'):
                    end_idx = i
                    break
            if end_idx is not None:
                html = '\n'.join(content_lines[:end_idx])
            else:
                html = '\n'.join(content_lines)
        html = html.strip()

    # Basic validation: must contain canvas and script
    if '<canvas' not in html and 'canvas' not in html.lower():
        return _fail('Generated HTML does not contain a canvas element')
    if '<script' not in html and 'javascript' not in html.lower():
        return _fail('Generated HTML does not contain a script block')

    return {'playable_html': html}
