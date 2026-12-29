"""Stage-2 greybox prototype: move, jump, collide, camera. Stdlib only."""

import math

PARAMETERS = {
    "player_radius": 0.4, "player_height": 1.6, "move_accel": 24.0,
    "max_speed": 6.5, "ground_friction": 8.0, "jump_impulse": 9.8,
    "gravity": 28.0, "ground_snap": 0.05, "camera_lag": 0.15,
    "fixed_dt": 1.0 / 60.0, "substeps": 4,
}


class Vec2:
    __slots__ = ("x", "y")

    def __init__(self, x=0.0, y=0.0):
        self.x = float(x); self.y = float(y)

    def __add__(self, o):
        return Vec2(self.x + o.x, self.y + o.y)

    def __sub__(self, o):
        return Vec2(self.x - o.x, self.y - o.y)

    def __mul__(self, s):
        return Vec2(self.x * s, self.y * s)

    def length(self):
        return math.hypot(self.x, self.y)

    def normalized(self):
        n = self.length()
        return Vec2(0.0, 0.0) if n == 0.0 else Vec2(self.x / n, self.y / n)


class GreyboxPrototype:
    def __init__(self, parameters=None):
        self.params = dict(PARAMETERS)
        if parameters:
            self.params.update(parameters)
        self.position = Vec2(); self.velocity = Vec2(); self.camera = Vec2()
        self.grounded = False
        self.walls = [(-10, -10, 10, -10), (10, -10, 10, 10),
                      (10, 10, -10, 10), (-10, 10, -10, -10)]

    def apply_input(self, move_x, jump_pressed, dt):
        p = self.params
        target = Vec2(move_x * p["max_speed"], self.velocity.y)
        self.velocity = self.velocity + (target - self.velocity) * p["move_accel"] * dt
        if not self.grounded:
            self.velocity = self.velocity + Vec2(0.0, -p["gravity"]) * dt
        if jump_pressed and self.grounded:
            self.velocity = Vec2(self.velocity.x, p["jump_impulse"])
            self.grounded = False
        self.integrate(dt)

    def integrate(self, dt):
        steps = max(1, int(self.params["substeps"]))
        step_dt = dt / steps
        for _ in range(steps):
            self.position = self.position + self.velocity * step_dt
            self.resolve_collisions()

    def resolve_collisions(self):
        r = self.params["player_radius"]; self.grounded = False
        for (x1, y1, x2, y2) in self.walls:
            cx = min(max(self.position.x, min(x1, x2)), max(x1, x2))
            cy = min(max(self.position.y, min(y1, y2)), max(y1, y2))
            diff = Vec2(self.position.x - cx, self.position.y - cy)
            d = diff.length()
            if 0.0 < d < r:
                n = diff.normalized()
                self.position = Vec2(cx, cy) + n * r
                if abs(n.y) > 0.7:
                    self.velocity.y = min(self.velocity.y, 0.0); self.grounded = True
                else:
                    self.velocity.x = 0.0

    def update_camera(self, dt):
        lag = self.params["camera_lag"]
        self.camera = Vec2(self.camera.x + (self.position.x - self.camera.x) * lag,
                           self.camera.y + (self.position.y - self.camera.y) * lag)

    def step(self, move_x, jump_pressed, dt):
        self.apply_input(move_x, jump_pressed, dt)
        self.update_camera(dt)
        return {"position": (self.position.x, self.position.y),
                "velocity": (self.velocity.x, self.velocity.y),
                "camera": (self.camera.x, self.camera.y), "grounded": self.grounded}


def main():
    game = GreyboxPrototype()
    print(game.step(1.0, False, PARAMETERS["fixed_dt"]))


if __name__ == "__main__":
    main()