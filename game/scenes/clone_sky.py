"""Skyfall, the challenge that answers a replica's special of that name
with Fly (mechanics/clones.py), played over the battle field like the
others in clone_games.py.

The replica flies up out of the cave and the answerer bounces up after
it, from rock to rock in a column of sky: it bounces by itself, and each
rock drops away once bounced on, while the view scrolls up with it. The
player only steers, Left/Right (held: the keyboard, the touch D-pad or the
touch stick); off one side of the column, it comes back on the other.
Falling off the bottom of the view is a miss (a rock appears under it to
bounce on); reaching the replica's perch at the top answers the special.
"""

import math
import random

import pygame

from ..engine import touch, ui
from ..mechanics import clones
from . import clone_fx

COL_W = 260                     # the column of sky played in ...
COL_X = (640 - COL_W) // 2      # ... centred on the field
SKY_LOW, SKY_HIGH = ((92, 150, 228), (206, 230, 250)), ((30, 50, 120), (110, 150, 220))  # (top, bottom) colours
SIDE = (14, 18, 40, 228)        # outside the column
ROCK_TOP, ROCK_SIDE, ROCK_DARK = (150, 140, 124), (112, 102, 90), (70, 62, 54)
GRASS = (110, 180, 90)
LIT = (255, 236, 140)
WRONG = (240, 80, 80)
ROCK_H = 8
FLOOR_Y = 236         # the start: a ledge across the column's bottom
FOOT = 6              # px past a rock's ends that still bounces
VIEW_LEAD = 150       # px from the view's top to the answerer, at most (the view only scrolls up)
READY_TIME = 1.3
AGAIN_TIME = 0.6      # held over the rescue rock after a fall
RESULT_TIME = 1.3


class Rock:
    def __init__(self, x: float, y: float, w: float, goal: bool = False, floor: bool = False):
        self.x, self.y, self.w = x, y, w   # centre (column px), top (world px), width
        self.goal, self.floor = goal, floor
        self.falling = False
        self.timer = 0.0                   # s since it started falling
        self.jags = [random.uniform(2, 6) for _ in range(max(3, int(w // 7)))]

    @property
    def drop(self) -> float:
        return 0.5 * clones.GRAVITY * 0.7 * self.timer ** 2 if self.falling else 0.0


def _across(a: float, b: float) -> float:
    """From `a` to `b` across the column the short way (it wraps): -/+ px."""
    d = (b - a) % COL_W
    return d - COL_W if d > COL_W / 2 else d


class Skyfall:
    """Fly's answer to Skyfall: bounce up after the replica."""

    def __init__(self, answerer, clone, count: int, rise: tuple[int, int], width: int, field_h: int):
        self.anims = answerer.anims     # the answerer's animations ...
        self.clone = clone              # ... and the replica (a Combatant: drawn on its perch)
        self.field_h = field_h
        self.rocks = [Rock(COL_W / 2, FLOOR_Y, COL_W, floor=True)]
        x, y = COL_W / 2, FLOOR_Y
        for _ in range(count):
            up = random.uniform(*rise)
            y -= up
            reach = clones.reach(up)
            x = max(width / 2, min(COL_W - width / 2, (x + random.uniform(-reach, reach)) % COL_W))
            self.rocks.append(Rock(x, y, width))
        y -= random.uniform(rise[0], rise[1] - 6)
        x = max(50, min(COL_W - 50, x + random.uniform(-60, 60)))
        self.rocks.append(Rock(x, y, 90, goal=True))
        self.x, self.feet, self.vy = COL_W / 2, float(FLOOR_Y), 0.0   # the answerer: centre, feet
        self.facing = 1
        self.down: set[int] = set()   # keys held (besides the touch controls)
        self.top = 0.0                # the view's top (world px): it only goes up
        self.phase, self.t, self.clock = "ready", 0.0, 0.0
        self.misses = 0
        self.success = False
        self.done = False

    @property
    def goal(self) -> Rock:
        return self.rocks[-1]

    # ----------------------------------------------------------- playing

    def _held(self, key: int) -> bool:
        if key in self.down:
            return True
        try:
            return touch.pressed()[key]
        except pygame.error:  # (no display: headless checks)
            return False

    def _goto(self, phase: str) -> None:
        self.phase, self.t = phase, 0.0

    def handle_key(self, key: int) -> None:
        if key in (pygame.K_LEFT, pygame.K_RIGHT):
            self.down.add(key)

    def handle_key_up(self, key: int) -> None:
        self.down.discard(key)

    def tap(self, pos: tuple[float, float]) -> None:
        pass  # (steering only: held keys)

    def _bounce(self, rock: Rock) -> None:
        self.feet, self.vy = rock.y, -clones.BOUNCE_SPEED
        if rock.goal:
            self.success = True
            self._goto("result")
        else:
            rock.falling = True

    def _fell(self) -> None:
        self.misses += 1
        if self.misses > clones.MAX_MISSES:
            self.success = False
            self._goto("result")
            return
        # A rock to bounce on, a little under the next one still there (within
        # a bounce of it), on the answerer's side of it.
        ahead = max((r for r in self.rocks if not r.falling), key=lambda r: r.y)
        y = min(self.top + self.field_h - 34, ahead.y + 45)
        x = max(25, min(COL_W - 25, ahead.x + max(-40.0, min(40.0, _across(ahead.x, self.x)))))
        self.rocks.insert(-1, Rock(x, y, 50))
        self.x, self.feet, self.vy = x, y - 70, 0.0
        self._goto("again")

    def update(self, dt: float) -> None:
        self.t += dt
        self.clock += dt
        for r in self.rocks:
            if r.falling:
                r.timer += dt
        if self.phase == "result":
            self.done = self.t >= RESULT_TIME
            return
        if self.phase == "ready":
            if self.t >= READY_TIME:
                self._goto("play")
                self._bounce(self.rocks[0])
            return
        if self.phase == "again":
            if self.t < AGAIN_TIME:
                return
            self._goto("play")
        move = self._held(pygame.K_RIGHT) - self._held(pygame.K_LEFT)
        if move:
            self.facing = move
        self.x = (self.x + move * clones.MOVE_SPEED * dt) % COL_W
        before = self.feet
        self.vy += clones.GRAVITY * dt
        self.feet += self.vy * dt
        if self.vy > 0:
            for r in self.rocks:
                if not r.falling and before <= r.y <= self.feet and abs(_across(r.x, self.x)) <= r.w / 2 + FOOT:
                    self._bounce(r)
                    break
        if self.phase == "play" and self._body().colliderect(self._clone_box()):
            self.success = True
            self._goto("result")
            return
        self.top = min(self.top, self.feet - VIEW_LEAD)
        if self.phase == "play" and self.feet > self.top + self.field_h + 30:
            self._fell()

    # ----------------------------------------------------------- drawing

    def _frame(self) -> tuple:
        if self.phase == "ready":
            anim = self.anims["idle"]
            return anim, anim.index_at(self.clock)
        anim = self.anims["jump"]
        return anim, min(1 if self.vy < 0 else 2, len(anim.frames) - 1)

    def _body(self, x: float | None = None) -> pygame.Rect:
        """The answerer's body (world px, `x` in the column)."""
        anim, i = self._frame()
        return anim.body_rect(i, self.x if x is None else x, self.feet, self.facing < 0)

    def _clone_box(self) -> pygame.Rect:
        idle = self.clone.anims["idle"]
        return idle.body_rect(0, self.goal.x + 14, self.goal.y, True)

    @property
    def progress(self) -> float:
        """How far up to the replica's perch, 0 … 1."""
        return max(0.0, min(1.0, (FLOOR_Y - self.feet) / (FLOOR_Y - self.goal.y)))

    @property
    def _fade(self) -> float:
        if self.phase == "ready":
            return min(1.0, self.t / 0.4)
        if self.phase == "result" and self.success:
            return max(0.0, 1 - max(0.0, self.t - 0.6) / (RESULT_TIME - 0.6))
        return 1.0

    def draw(self, canvas: pygame.Surface) -> None:
        w, h = canvas.get_width(), self.field_h
        layer = pygame.Surface((w, h), pygame.SRCALPHA)
        # The sky darkens the higher it goes.
        up = self.progress
        top_c, bottom_c = (tuple(round(a + (b - a) * up) for a, b in zip(lo, hi)) for lo, hi in zip(SKY_LOW, SKY_HIGH))
        for y in range(0, h, 4):
            f = y / h
            pygame.draw.rect(layer, tuple(round(a + (b - a) * f) for a, b in zip(top_c, bottom_c)), (0, y, w, 4))
        for i in range(9):  # clouds, drifting past slower than the rocks
            cy = ((i * 97 - self.top * 0.45) % (h + 80)) - 40
            cx = (i * 211 + self.clock * 5) % (w + 120) - 60
            for dx, r in ((-14, 9), (0, 13), (14, 10)):
                pygame.draw.circle(layer, (244, 248, 252), (round(cx + dx), round(cy)), r)
        col = pygame.Rect(COL_X, 0, COL_W, h)
        layer.set_clip(col)
        for r in self.rocks:
            self._draw_rock(layer, r)
        idle = self.clone.anims["idle"]  # the replica on its perch
        i = idle.index_at(self.clock)
        box = idle.place(i, COL_X + self.goal.x + 14, self.goal.y + self.goal.drop - self.top, True)
        clone_fx.draw(layer, idle.frame(i, True), box, self.clock, 1.0, True)
        if not (self.phase == "again" and int(self.t * 12) % 2):
            anim, i = self._frame()
            frame = anim.frame(i, self.facing < 0)
            for wrap in (-COL_W, 0, COL_W):  # (across the column's sides)
                layer.blit(frame, anim.place(i, COL_X + self.x + wrap, self.feet - self.top, self.facing < 0))
        layer.set_clip(None)
        # Outside the column: darker, with its edges.
        for side in (pygame.Rect(0, 0, COL_X, h), pygame.Rect(col.right, 0, w - col.right, h)):
            pygame.draw.rect(layer, SIDE, side)
        for x in (col.left, col.right - 1):
            pygame.draw.line(layer, (200, 220, 250), (x, 0), (x, h))
        # How far up, beside the column, and the misses left.
        bar = pygame.Rect(col.right + 12, 50, 5, h - 80)
        pygame.draw.rect(layer, (40, 60, 100), bar)
        fill = round(bar.h * self.progress)
        pygame.draw.rect(layer, LIT, (bar.x, bar.bottom - fill, bar.w, fill))
        for i in range(clones.MAX_MISSES + 1):
            used = i >= clones.MAX_MISSES + 1 - self.misses
            pygame.draw.circle(layer, (90, 96, 120) if used else LIT, (col.right + 26 + i * 12, 40), 4)
        layer.set_alpha(round(255 * self._fade))
        canvas.blit(layer, (0, 0))

    def _draw_rock(self, layer: pygame.Surface, r: Rock) -> None:
        y = r.y + r.drop - self.top
        if y < -20 or y > self.field_h + 20:
            return
        left = COL_X + r.x - r.w / 2
        n = len(r.jags)
        under = [(left + r.w * (k + 0.5) / n, y + ROCK_H + jag) for k, jag in enumerate(r.jags)]
        pygame.draw.polygon(layer, ROCK_DARK, [(left, y + ROCK_H - 1), *under, (left + r.w, y + ROCK_H - 1)])
        top = pygame.Rect(round(left), round(y), round(r.w), ROCK_H)
        pygame.draw.rect(layer, ROCK_SIDE, top, border_radius=3)
        pygame.draw.rect(layer, ROCK_TOP, (top.x, top.y, top.w, 3), border_radius=2)
        pygame.draw.rect(layer, GRASS if r.goal or r.floor else ROCK_TOP, (top.x + 1, top.y, top.w - 2, 2))
        if r.falling:
            for k in range(1, 3):
                cx = top.x + top.w * k / 3
                pygame.draw.line(layer, ROCK_DARK, (cx, top.y + 1), (cx + 3, top.bottom), 1)

    def draw_overlay(self, window: pygame.Surface) -> None:
        if self.phase == "ready":
            text = "Bounce up after it! Left/Right: steer"
        elif self.phase == "again":
            text = "Caught by a rock!"
        elif self.phase == "play":
            text = ""
        else:
            text = "Caught it!" if self.success else "It got away!"
        if text and self._fade > 0.3:
            color = WRONG if self.phase == "result" and not self.success else LIT
            ui.text(window, text, (320, 22), color, size=24, align="center")
