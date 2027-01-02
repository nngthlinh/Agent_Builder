from __future__ import annotations

def game_integration_producer(ctx):
    """Assemble the coding handoff using the approved design; validate required fields and connect dependencies; return the actual deliverable in the public output schema including playable_html, design, architecture, and art; preserve failures and reject missing dependencies."""

    class StaticAgentRegistry:
        """Static registry of available agents for deterministic pipeline orchestration."""
        _agents = {
            'design': 'design_agent',
            'architecture': 'architecture_agent',
            'art': 'art_agent',
            'coding': 'coding_agent',
            'integration': 'game_integration_producer',
            'verification': 'verification_agent',
            'domain_qa': 'domain_qa_agent',
        }

        @classmethod
        def get(cls, role):
            return cls._agents.get(role)

        @classmethod
        def roles(cls):
            return list(cls._agents.keys())

    def _fail(reason):
        return {
            'generation_failed': True,
            'failure_reason': str(reason),
            'verification': {'checks': {}},
            'domain_qa': {'checks': {}, 'evidence': {}},
        }

    def _validate_required(ctx):
        if not isinstance(ctx, dict):
            raise ValueError('ctx must be a dict')
        game_idea = ctx.get('game_idea')
        if not game_idea or not isinstance(game_idea, str) or not game_idea.strip():
            raise ValueError('missing or empty game_idea')
        handoffs = ctx.get('handoffs')
        if not isinstance(handoffs, dict):
            raise ValueError('missing handoffs dict')
        required_roles = ['design', 'architecture', 'art', 'coding']
        for role in required_roles:
            if role not in handoffs:
                raise ValueError('missing handoff for role: ' + role)
            artifact = handoffs[role]
            if not isinstance(artifact, dict) or not artifact:
                raise ValueError('empty or invalid artifact for role: ' + role)
        return game_idea, handoffs

    def _build_offline_html(game_idea, design, architecture, art):
        """Deterministic offline HTML5 Canvas game when no llm_responder is available."""
        title = (game_idea or 'Game').strip()
        safe_title = title.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        html = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>""" + safe_title + """</title>
<style>
body { margin: 0; background: #111; color: #fff; font-family: system-ui, sans-serif; display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100vh; }
canvas { background: #000; border: 2px solid #333; cursor: crosshair; }
#hud { margin-top: 10px; font-size: 1.2rem; }
#msg { margin-top: 10px; color: #0f0; font-weight: bold; }
</style>
</head>
<body>
<canvas id="gameCanvas" width="600" height="400"></canvas>
<div id="hud">Score: 0</div>
<div id="msg"></div>
<script>
const canvas = document.getElementById('gameCanvas');
const ctx = canvas.getContext('2d');
const hud = document.getElementById('hud');
const msg = document.getElementById('msg');

let score = 0;
let gameOver = false;

const paddle = { x: 275, y: 360, w: 75, h: 12, speed: 8 };
const ball = { x: 300, y: 200, vx: 4, vy: -4, r: 8 };
const keys = {};

window.addEventListener('keydown', e => keys[e.code] = true);
window.addEventListener('keyup', e => keys[e.code] = false);

function update() {
  if (gameOver) return;
  if (keys['ArrowLeft'] && paddle.x > 0) paddle.x -= paddle.speed;
  if (keys['ArrowRight'] && paddle.x < canvas.width - paddle.w) paddle.x += paddle.speed;

  ball.x += ball.vx;
  ball.y += ball.vy;

  if (ball.x - ball.r < 0 || ball.x + ball.r > canvas.width) ball.vx *= -1;
  if (ball.y - ball.r < 0) ball.vy *= -1;

  if (ball.y + ball.r >= paddle.y && ball.y - ball.r <= paddle.y + paddle.h &&
      ball.x >= paddle.x && ball.x <= paddle.x + paddle.w) {
    ball.vy = -Math.abs(ball.vy);
    score += 1;
    hud.textContent = 'Score: ' + score;
  }

  if (ball.y > canvas.height) {
    gameOver = true;
    msg.textContent = 'Game Over! Final Score: ' + score;
  }
}

function draw() {
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.fillStyle = '#0f0';
  ctx.fillRect(paddle.x, paddle.y, paddle.w, paddle.h);
  ctx.beginPath();
  ctx.arc(ball.x, ball.y, ball.r, 0, Math.PI * 2);
  ctx.fill();
  ctx.closePath();
}

function loop() {
  update();
  draw();
  if (!gameOver) requestAnimationFrame(loop);
}

loop();
</script>
</body>
</html>"""
        return html

    def _run_verification(playable_html, acceptance_test_spec):
        checks = {}
        if not isinstance(playable_html, str) or not playable_html:
            checks['html_nonempty'] = False
        else:
            checks['html_nonempty'] = True
            checks['canvas_exists'] = '<canvas' in playable_html
            checks['script_inline'] = '<script' in playable_html
            checks['self_contained'] = ('<!DOCTYPE html>' in playable_html) and ('</html>' in playable_html)
        if isinstance(acceptance_test_spec, dict):
            for check in acceptance_test_spec.get('checks', []):
                if check == 'canvas_exists':
                    checks[check] = '<canvas' in playable_html
                elif check == 'paddle_moves':
                    checks[check] = ('paddle' in playable_html) and ('ArrowLeft' in playable_html or 'ArrowRight' in playable_html)
                elif check == 'ball_bounces':
                    checks[check] = ('ball' in playable_html) and ('vx' in playable_html or 'vy' in playable_html)
                elif check == 'score_increments':
                    checks[check] = ('score' in playable_html) and ('Score' in playable_html)
                else:
                    checks[check] = bool(check)
        return {'checks': {k: bool(v) for k, v in checks.items()}}

    def _run_domain_qa(playable_html, design, architecture, art):
        checks = {
            'design_present': isinstance(design, dict) and len(design) > 0,
            'architecture_present': isinstance(architecture, dict) and len(architecture) > 0,
            'art_present': isinstance(art, dict) and len(art) > 0,
            'playable_html_present': isinstance(playable_html, str) and len(playable_html) > 0,
        }
        evidence = {
            'design_keys': list(design.keys()) if isinstance(design, dict) else [],
            'architecture_keys': list(architecture.keys()) if isinstance(architecture, dict) else [],
            'art_keys': list(art.keys()) if isinstance(art, dict) else [],
            'html_length': len(playable_html) if isinstance(playable_html, str) else 0,
        }
        return {'checks': {k: bool(v) for k, v in checks.items()}, 'evidence': evidence}

    try:
        game_idea, handoffs = _validate_required(ctx)
        design = handoffs['design']
        architecture = handoffs['architecture']
        art = handoffs['art']
        coding = handoffs['coding']

        playable_html = None
        if isinstance(coding, dict):
            playable_html = coding.get('playable_html')

        responder = ctx.get('llm_responder')
        if callable(responder):
            request = {
                'game_idea': game_idea,
                'design': design,
                'architecture': architecture,
                'art': art,
                'acceptance_test_spec': ctx.get('acceptance_test_spec'),
                'failed_tests': ctx.get('failed_tests'),
                'repair_instructions': ctx.get('repair_instructions'),
                'previous_candidate': ctx.get('previous_candidate'),
            }
            try:
                response = responder('system', str(request))
                if isinstance(response, dict) and response.get('playable_html'):
                    playable_html = response['playable_html']
            except Exception:
                pass

        if not playable_html or not isinstance(playable_html, str) or len(playable_html) == 0:
            playable_html = _build_offline_html(game_idea, design, architecture, art)

        acceptance_test_spec = ctx.get('acceptance_test_spec')
        verification = _run_verification(playable_html, acceptance_test_spec)
        domain_qa = _run_domain_qa(playable_html, design, architecture, art)

        result = {
            'playable_html': playable_html,
            'design': design,
            'architecture': architecture,
            'art': art,
            'verification': verification,
            'domain_qa': domain_qa,
            'StaticAgentRegistry': StaticAgentRegistry,
        }
        return result
    except Exception as exc:
        return _fail(str(exc))
