"""Skyfall, the challenge that answers a replica's special of that name
with Fly (mechanics/clones.py), played over the battle field like the
others in clone_games.py.

The replica bursts up into the sky and the answerer chases it across a
row of floating rocks, a little platformer of its own: Left/Right move
(held: the keyboard or the touch D-pad), Space / Up / A jumps and, once in
the air, flaps once more (a tap on the game jumps too). Each rock crumbles
a moment after the answerer first lands on it. Falling off is a miss (it's
put back on the next rock); reaching the replica's perch at the end wins.
"""

import math
import random

import pygame

from ..engine import touch, ui
from ..mechanics import clones
from . import clone_fx

JUMP_KEYS = (pygame.K_SPACE, pygame.K_UP, pygame.K_z)
SKY_TOP, SKY_BOTTOM = (92, 150, 228), (206, 230, 250)
ROCK_TOP, ROCK_SIDE, ROCK_DARK = (150, 140, 124), (112, 102, 90), (70, 62, 54)
GRASS = (110, 180, 90)
LIT = (255, 236, 140)
WRONG = (240, 80, 80)
ROCK_H = 10          # a rock's top slab (its jagged underside hangs below)
FOOT = 7             # px either side of the answerer's centre that can stand on a rock
READY_TIME = 1.3     # before the first move (the start rock holds until then)
AGAIN_TIME = 0.7     # back on a rock after a fall, before it counts down
RESULT_TIME = 1.3
COYOTE = 0.08        # s after walking off a rock that a jump still counts as from it
BUFFER = 0.12        # s before landing that a jump press still counts
CAMERA_LEAD = 220    # px from the screen's left edge to the answerer


class Rock:
    def __init__(self, x: float, y: float, w: float, goal: bool = False):
        self.x, self.y, self.w = x, y, w   # left, top, width
        self.goal = goal                   # the replica's perch: it never crumbles
        self.state = ""                    # "", "crumbling", "falling"
        self.timer = 0.0                   # crumbling: s left; falling: s since
        self.jags = [random.uniform(3, 8) for _ in range(max(3, int(w // 7)))]

    @property
    def solid(self) -> bool:
        return self.state != "falling"

    @property
    def drop(self) -> float:
        """How far it has fallen (px)."""
        return 0.5 * clones.GRAVITY * 0.6 * self.timer ** 2 if self.state == "falling" else 0.0


class Skyfall:
    """Fly's answer to Skyfall: chase the replica across crumbling rocks."""

    def __init__(self, answerer, clone, count: int, crumble: float, gap_bonus: int, field_h: int,
                 width: int = 640):
        self.anims = answerer.anims     # the answerer's map animations ...
        self.clone = clone              # ... and the replica (a Combatant: drawn on its perch)
        self.crumble = crumble          # s a rock holds once landed on
        self.field_h, self.width = field_h, width
        self.rocks = [Rock(20, 170, 70)]
        y = 170
        for _ in range(count):
            x = self.rocks[-1].x + self.rocks[-1].w + random.uniform(clones.ROCK_GAP[0], clones.ROCK_GAP[1] + gap_bonus)
            y = max(95, min(205, y - random.uniform(-45, 35)))
            self.rocks.append(Rock(x, y, random.uniform(28, 46)))
        last = self.rocks[-1]
        y = max(110, min(185, y - random.uniform(-10, 30)))
        self.rocks.append(Rock(last.x + last.w + random.uniform(30, 48), y, 70, goal=True))
        start = self.rocks[0]
        self.x, self.feet = start.x + start.w / 2, float(start.y)   # the answerer: centre, feet
        self.vy = 0.0
        self.on: Rock | None = start
        self.landed = 0               # the furthest rock landed on (index)
        self.flapped = False
        self.facing = 1
        self.coyote = self.buffer = 0.0
        self.down: set[int] = set()   # keys held (besides the touch D-pad)
        self.walk_t = 0.0
        self.camera = 0.0
        self.phase, self.t, self.clock = "ready", 0.0, 0.0
        self.misses = 0
        self.success = False
        self.done = False

    # ----------------------------------------------------------- playing

    @property
    def goal(self) -> Rock:
        return self.rocks[-1]

    def _held(self, key: int) -> bool:
        if key in self.down:
            return True
        try:
            return touch.pressed()[key]
        except pygame.error:  # (no display: headless checks)
            return False

    def _goto(self, phase: str) -> None:
        self.phase, self.t = phase, 0.0

    def jump(self) -> None:
        if self.phase != "play":
            return
        if self.on or self.coyote > 0:
            self.vy, self.on, self.coyote = -clones.JUMP_SPEED, None, 0.0
        elif not self.flapped:
            self.vy, self.flapped = -clones.FLAP_SPEED, True
        else:
            self.buffer = BUFFER

    def handle_key(self, key: int) -> None:
        if key in JUMP_KEYS:
            self.jump()
        elif key in (pygame.K_LEFT, pygame.K_RIGHT):
            self.down.add(key)

    def handle_key_up(self, key: int) -> None:
        self.down.discard(key)

    def tap(self, pos: tuple[float, float]) -> None:
        self.jump()

    def _land(self, rock: Rock) -> None:
        self.on, self.vy, self.flapped = rock, 0.0, False
        self.feet = rock.y
        if rock.goal:
            self.success = True
            self._goto("result")
            return
        if not rock.state:
            rock.state, rock.timer = "crumbling", self.crumble
        self.landed = max(self.landed, self.rocks.index(rock))
        if self.buffer > 0:
            self.buffer = 0.0
            self.jump()

    def _fell(self) -> None:
        self.misses += 1
        if self.misses > clones.MAX_MISSES:
            self.success = False
            self._goto("result")
            return
        i = min(self.landed + 1, len(self.rocks) - 2)  # (the next rock, never the perch)
        rock = self.rocks[i]
        rock.state, rock.timer = "", 0.0
        self.x, self.feet, self.vy = rock.x + rock.w / 2, rock.y, 0.0
        self.on, self.flapped, self.coyote = rock, False, 0.0
        self._goto("again")

    def update(self, dt: float) -> None:
        self.t += dt
        self.clock += dt
        for r in self.rocks:
            if r.state == "falling":
                r.timer += dt
            elif r.state == "crumbling" and self.phase == "play":
                r.timer -= dt
                if r.timer <= 0:
                    r.state, r.timer = "falling", 0.0
                    if self.on is r:
                        self.on = None
        if self.phase == "result":
            self.done = self.t >= RESULT_TIME
            return
        if self.phase == "ready" and self.t >= READY_TIME:
            self._goto("play")
            self.rocks[0].state, self.rocks[0].timer = "crumbling", self.crumble
        elif self.phase == "again" and self.t >= AGAIN_TIME:
            self._goto("play")
            self._land(self.on)
        if self.phase != "play":
            self._follow(dt)
            return
        move = (self._held(pygame.K_RIGHT) - self._held(pygame.K_LEFT))
        if move:
            self.facing = move
            self.walk_t += dt
        self.x = max(6.0, self.x + move * clones.MOVE_SPEED * dt)
        self.buffer = max(0.0, self.buffer - dt)
        if self.on and not (self.on.x - FOOT <= self.x <= self.on.x + self.on.w + FOOT):
            self.on, self.coyote = None, COYOTE  # walked off
        if not self.on:
            self.coyote = max(0.0, self.coyote - dt)
            before = self.feet
            self.vy += clones.GRAVITY * dt
            self.feet += self.vy * dt
            if self.vy >= 0:
                for r in self.rocks:
                    if r.solid and before <= r.y <= self.feet and r.x - FOOT <= self.x <= r.x + r.w + FOOT:
                        self._land(r)
                        break
            if self.phase == "play" and self.goal.x - FOOT <= self.x and self._body().colliderect(self._clone_box()):
                self.success = True  # (caught it, even without landing on the perch)
                self._goto("result")
            if self.feet > self.field_h + 40:
                self._fell()
        self._follow(dt)

    def _follow(self, dt: float) -> None:
        end = self.goal.x + self.goal.w + 20
        goal = max(0.0, min(self.x - CAMERA_LEAD, end - self.width))
        self.camera += (goal - self.camera) * min(1.0, dt * 8)

    # ----------------------------------------------------------- drawing

    def _frame(self) -> tuple:
        """The answerer's animation frame now: (animation, index)."""
        if not self.on and self.phase in ("play", "result"):
            anim = self.anims["jump"]
            return anim, min(1 if self.vy < 0 else 2, len(anim.frames) - 1)
        moving = self.phase == "play" and (self._held(pygame.K_LEFT) or self._held(pygame.K_RIGHT))
        anim = self.anims["walk" if moving else "idle"]
        return anim, anim.index_at(self.walk_t if moving else self.clock)

    def _body(self) -> pygame.Rect:
        anim, i = self._frame()
        return anim.body_rect(i, self.x, self.feet, self.facing < 0)

    def _clone_box(self) -> pygame.Rect:
        idle = self.clone.anims["idle"]
        return idle.body_rect(0, self.goal.x + self.goal.w / 2 + 8, self.goal.y, True)

    @property
    def _fade(self) -> float:
        if self.phase == "ready":
            return min(1.0, self.t / 0.4)
        if self.phase == "result" and self.success:
            return max(0.0, 1 - max(0.0, self.t - 0.6) / (RESULT_TIME - 0.6))
        return 1.0

    def draw(self, canvas: pygame.Surface) -> None:
        w, h = self.width, self.field_h
        layer = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(0, h, 4):  # the sky
            f = y / h
            color = tuple(round(a + (b - a) * f) for a, b in zip(SKY_TOP, SKY_BOTTOM))
            pygame.draw.rect(layer, color, (0, y, w, 4))
        for i in range(6):  # clouds, slowly drifting (parallax)
            cx = (i * 173 - self.camera * 0.3 + self.clock * 6) % (w + 120) - 60
            cy = 40 + (i * 53) % 150
            for dx, r in ((-14, 9), (0, 13), (14, 10)):
                pygame.draw.circle(layer, (244, 248, 252), (round(cx + dx), cy), r)
        cam = round(self.camera)
        for r in self.rocks:
            self._draw_rock(layer, r, cam)
        # The replica on its perch, facing the answerer.
        idle = self.clone.anims["idle"]
        cx = self.goal.x + self.goal.w / 2 + 8 - cam
        i = idle.index_at(self.clock)
        box = idle.place(i, cx, self.goal.y, True)
        clone_fx.draw(layer, idle.frame(i, True), box, self.clock, 1.0, True)
        anim, i = self._frame()
        box = anim.place(i, self.x - cam, self.feet, self.facing < 0)
        if not (self.phase == "again" and int(self.t * 12) % 2):
            layer.blit(anim.frame(i, self.facing < 0), box)
        for i in range(clones.MAX_MISSES + 1):  # misses left
            used = i >= clones.MAX_MISSES + 1 - self.misses
            pygame.draw.circle(layer, (90, 96, 120) if used else LIT, (w - 16 - i * 12, 54), 4)
        bar = pygame.Rect(0, 0, 200, 4)  # how far to the replica
        bar.midtop = (w // 2, 50)
        pygame.draw.rect(layer, (40, 60, 100), bar)
        start, end = self.rocks[0].x, self.goal.x
        done = max(0.0, min(1.0, (self.x - start) / (end - start)))
        pygame.draw.rect(layer, LIT, (bar.x, bar.y, round(bar.w * done), bar.h))
        layer.set_alpha(round(255 * self._fade))
        canvas.blit(layer, (0, 0))

    def _draw_rock(self, layer: pygame.Surface, r: Rock, cam: int) -> None:
        x, y = r.x - cam, r.y + r.drop
        if r.state == "crumbling" and self.phase == "play":
            x += math.sin(self.clock * 70) * (1.5 if r.timer < self.crumble * 0.5 else 0.6)
        if x + r.w < -10 or x > self.width + 10 or y > self.field_h + 20:
            return
        n = len(r.jags)
        under = [(x + r.w * (k + 0.5) / n, y + ROCK_H + jag) for k, jag in enumerate(r.jags)]
        pygame.draw.polygon(layer, ROCK_DARK, [(x, y + ROCK_H - 1), *under, (x + r.w, y + ROCK_H - 1)])
        top = pygame.Rect(round(x), round(y), round(r.w), ROCK_H)
        pygame.draw.rect(layer, ROCK_SIDE, top, border_radius=3)
        pygame.draw.rect(layer, ROCK_TOP, (top.x, top.y, top.w, 4), border_radius=2)
        pygame.draw.rect(layer, GRASS if r.goal else ROCK_TOP, (top.x + 1, top.y, top.w - 2, 2))
        if r.state:  # cracks
            for k in range(1, 3):
                cxk = top.x + top.w * k / 3
                pygame.draw.line(layer, ROCK_DARK, (cxk, top.y + 1), (cxk + 3, top.bottom), 1)

    def draw_overlay(self, window: pygame.Surface) -> None:
        y = 22
        if self.phase == "ready":
            text = "Chase it! Left/Right: move   Space or A: jump, again in the air: flap"
        elif self.phase == "again":
            text = "Back on a rock!"
        elif self.phase == "play":
            text = ""
        else:
            text = "Caught it!" if self.success else "It got away!"
        if text and self._fade > 0.3:
            color = WRONG if self.phase == "result" and not self.success else LIT
            ui.text(window, text, (self.width // 2, y), color, size=24, align="center")
