"""Victory Road's Rockfall Gallery (`Room.puzzle` "rockfall", the Strength
room): a crumbling cavern. Every few seconds a rock breaks off the ceiling
near the player: its shadow grows on the ground and pebbles trickle down
first (`WARN_TIME`), then it drops. One that lands on the player hits the
whole party (`HIT_SHARE` of each one's max HP, never knocking one out) and
shakes the screen. Mewtwo's psychic pulses (scenes/victory_fx.py) shake a
couple more loose each time. Keep moving and watch the shadows.

Between rocks, sand streams from cracks in the ceiling and dust hangs in
the air (only for the look).
"""

from __future__ import annotations

import math
import random

import pygame

from .. import settings
from ..dev import DEV
from ..world.level import SOLID, TILE, Level

GAP = (2.4, 3.8)        # seconds from one rock to the next (at random)
FIRST = 2.5             # ... and before the first one (arriving)
PULSE_ROCKS = 2         # rocks a psychic pulse shakes loose
AIM = 44                # px either side of the player a rock is aimed (at random) ...
LEAD = 0.6              # ... after where it'll be this long from now, at its pace
WARN_TIME = 1.0         # the shadow and the pebbles, before it drops
FALL_SPEED = 30.0       # px/s it starts falling at, ...
GRAVITY = 1400.0        # ... speeding up (px/s²)
RADIUS = 12             # px: the rock's size (and what it hits)
HIT_SHARE = 0.06        # of each party member's max HP a hit takes (leaving at least 1)
SHAKE_TIME = 0.35       # s the screen shakes after a hit (half as long for a near miss)
SHAKE = 3               # px, at most
RUBBLE_TIME = 2.5       # s the shards lie there, fading
TOAST_TIME = 2.4
STREAM_EVERY = (14, 26)  # tiles from one sand stream to the next
ROCK = (132, 104, 78)
ROCK_DARK = (82, 62, 46)
ROCK_LIGHT = (176, 146, 112)
SAND = (196, 164, 116)
SPRAY = (190, 226, 240)  # a rock dropping into water (the Drowned Quarry) splashes instead


class Rock:
    def __init__(self, x: float, top: float, ground: float):
        self.x, self.top, self.ground = x, top, ground
        self.t = 0.0          # seconds since it was shaken loose
        self.y = top          # its bottom, falling
        self.vy = 0.0
        self.landed = False
        self.rubble = 0.0     # seconds its shards still lie there
        self.spin = random.uniform(0, math.tau)

    @property
    def falling(self) -> bool:
        return self.t >= WARN_TIME and not self.landed


class RockfallCave:
    def __init__(self, level: Level, rng: random.Random, span: tuple[float, float] | None = None):
        """`span`: the stretch the ceiling crumbles over (the Crystal
        Heart's), else the whole room."""
        self.level, self.rng = level, rng
        self.span = span or (0.0, float(level.width))
        self.rocks: list[Rock] = []
        self.wait = FIRST
        self.shake = 0.0
        self.shake_size = 0
        self.toast, self.toast_t = "", 0.0
        self.dust: list[list] = []  # [x, y, vx, vy, life, colour] of a landing's dust (or spray)
        layout = random.Random(level.seed)
        self.streams: list[tuple[float, float]] = []  # (x, phase) of the sand streams
        col = layout.randint(6, 14)
        while col < level.cols - 6:
            if self.span[0] <= col * TILE <= self.span[1]:
                self.streams.append((col * TILE + layout.uniform(2, TILE - 2), layout.uniform(0, 10)))
            col += layout.randint(*STREAM_EVERY)
        self.motes = [(layout.uniform(*self.span), layout.uniform(30, 300), layout.uniform(0, math.tau),
                       layout.uniform(4, 9)) for _ in range(level.cols // 2)]

    def ceiling_y(self, col: int) -> float:
        """The bottom of the rock overhead at `col`."""
        row = 0
        while row < len(self.level.grid) and self.level.grid[row][col] == SOLID:
            row += 1
        return row * TILE

    # ------------------------------------------------------------- update

    def _drop(self, x: float) -> None:
        x = max(6 * TILE, min(self.level.width - 6 * TILE, x))
        col = int(x // TILE)
        self.rocks.append(Rock(x, self.ceiling_y(col), self.level.ground_y(x)))

    def update(self, dt: float, player, party, pace: float = 0.0, pulsed: bool = False) -> None:
        """`pace`: the player's speed (px/s, + = right; rocks are aimed ahead);
        `pulsed`: a psychic pulse just shook the cave."""
        self.toast_t = max(0.0, self.toast_t - dt)
        self.shake = max(0.0, self.shake - dt)
        here = self.span[0] <= player.x <= self.span[1]
        self.wait -= dt if here else 0.0
        if self.wait <= 0:
            self.wait = self.rng.uniform(*GAP)
            self._drop(player.x + pace * LEAD + self.rng.uniform(-AIM, AIM))
        if pulsed and here:  # (the pulse shakes the ceiling: further off, either side)
            for _ in range(PULSE_ROCKS):
                self._drop(player.x + self.rng.choice((-1, 1)) * self.rng.uniform(60, 180))
        body = player.body_rect
        for rock in self.rocks:
            rock.t += dt
            if rock.landed:
                rock.rubble -= dt
                continue
            if rock.t < WARN_TIME:
                continue
            rock.vy = max(rock.vy, FALL_SPEED) + GRAVITY * dt
            rock.y += rock.vy * dt
            hit = pygame.Rect(round(rock.x - RADIUS), round(rock.y - 2 * RADIUS), 2 * RADIUS, 2 * RADIUS)
            if hit.colliderect(body):
                self._hit(party)
                self._land(rock)
            elif rock.y >= rock.ground:
                self._land(rock)
                if abs(rock.x - player.x) < 70 and not self.shake:
                    self.shake, self.shake_size = SHAKE_TIME / 2, 1
        self.rocks = [r for r in self.rocks if not r.landed or r.rubble > 0]
        for d in self.dust:
            d[0] += d[2] * dt
            d[1] += d[3] * dt
            d[3] += (300 if d[5] == SPRAY else 60) * dt
            d[4] -= dt
        self.dust = [d for d in self.dust if d[4] > 0]

    def _land(self, rock: Rock) -> None:
        rock.landed, rock.rubble = True, RUBBLE_TIME
        rock.y = min(rock.y, rock.ground)
        wet = self.level.water_at(rock.x)
        if wet:  # (it sinks: a splash, no shards)
            rock.rubble = 0.01
        for _ in range(20 if wet else 12):
            self.dust.append([rock.x + self.rng.uniform(-6, 6), rock.y - 3, self.rng.uniform(-60, 60),
                              self.rng.uniform(-170, -60) if wet else self.rng.uniform(-90, -20),
                              self.rng.uniform(0.4, 0.9), SPRAY if wet else (190, 164, 124)])

    def _hit(self, party) -> None:
        self.shake, self.shake_size = SHAKE_TIME, SHAKE
        if DEV.god_mode:
            self._say("A falling rock bounces off your team!")
            return
        for m in party:
            if m.alive:
                m.hp = max(1, m.hp - max(1, round(m.max_hp * HIT_SHARE)))
        self._say("A falling rock crashes onto your team!")

    def _say(self, text: str) -> None:
        self.toast, self.toast_t = text, TOAST_TIME

    def offset(self) -> tuple[int, int]:
        """How far the screen is shaken now."""
        if not self.shake:
            return 0, 0
        k = self.shake_size * min(1.0, self.shake / SHAKE_TIME * 2)
        return round(self.rng.uniform(-k, k)), round(self.rng.uniform(-k, k))

    # --------------------------------------------------------------- draw

    def draw_back(self, layer: pygame.Surface, t: float, camera: float) -> None:
        """Behind everyone: the sand streams, the dust in the air, and the
        shadows of rocks about to fall."""
        view = pygame.Rect(round(camera) - 40, 0, settings.LOGICAL_SIZE[0] + 80, settings.LOGICAL_SIZE[1])
        for x, phase in self.streams:
            if not view.left <= x <= view.right:
                continue
            col = int(x // TILE)
            top, ground = self.ceiling_y(col), self.level.ground_y(x)
            for i in range(14):  # grains falling in a thin stream
                y = top + ((t * 140 + i * 23 + phase * 40) % max(1.0, ground - top))
                a = 150 if i % 3 else 220
                layer.fill(SAND + (a,), (round(x + math.sin(y * 0.07 + phase)), round(y), 1, 2))
            pygame.draw.ellipse(layer, SAND + (120,), (round(x) - 5, round(ground) - 2, 10, 3))  # its little heap
        for x, y, phase, size in self.motes:  # dust drifting in the air
            if view.left <= x <= view.right:
                dx = math.sin(t * 0.4 + phase) * size
                dy = (t * 6 + phase * 20) % 40 - 20
                layer.fill((200, 176, 140, 70), (round(x + dx), round(y + dy), 1, 1))
        for rock in self.rocks:
            if rock.landed:
                continue
            k = min(1.0, rock.t / WARN_TIME)
            w = round(10 + 24 * k)  # its shadow, growing
            pygame.draw.ellipse(layer, (20, 12, 6, round(70 + 110 * k)), (round(rock.x - w / 2), round(rock.ground - 3),
                                                                             w, 6))
            if rock.t < WARN_TIME:
                # A column of dust between it and its shadow, and grit streaming down.
                column = pygame.Surface((2 * RADIUS, max(1, round(rock.ground - rock.top))), pygame.SRCALPHA)
                column.fill(SAND + (round(18 + 30 * k),))
                layer.blit(column, (round(rock.x - RADIUS), round(rock.top)))
                for i in range(9):
                    y = rock.top + ((rock.t * 260 + i * 29) % max(1.0, rock.ground - rock.top))
                    layer.fill(SAND, (round(rock.x + ((i * 7) % 15) - 7), round(y), 2, 2))
                    layer.fill(ROCK_DARK, (round(rock.x + ((i * 5) % 11) - 5), round(y + 9), 2, 2))

    def draw_front(self, layer: pygame.Surface) -> None:
        """Over everyone: falling rocks, shards and dust."""
        for rock in self.rocks:
            if rock.t < WARN_TIME:  # hanging from the ceiling, working loose
                jiggle = math.sin(rock.t * 60) * (1 + 2 * rock.t / WARN_TIME)
                _draw_rock(layer, rock.x + jiggle, rock.top + RADIUS - 4 + rock.t * 4, rock.spin)
            elif rock.falling:
                _draw_rock(layer, rock.x, rock.y - RADIUS, rock.spin + rock.t * 5)
            elif rock.landed:
                a = round(255 * min(1.0, rock.rubble / 0.8))
                for i in range(4):  # shards
                    sx = rock.x + (i - 1.5) * 6
                    layer.fill(ROCK_DARK + (a,), (round(sx), round(rock.ground) - 3 - i % 2, 4, 3))
                    layer.fill(ROCK + (a,), (round(sx), round(rock.ground) - 4 - i % 2, 3, 2))
        for x, y, _, _, life, color in self.dust:
            layer.fill(color + (round(200 * min(1.0, life * 2)),), (round(x), round(y), 2, 2))


def _draw_rock(layer: pygame.Surface, x: float, y: float, spin: float) -> None:
    pts = []
    for i in range(7):
        a = spin + i / 7 * math.tau
        r = RADIUS * (0.82 + 0.18 * math.sin(i * 2.3))
        pts.append((x + math.cos(a) * r, y + math.sin(a) * r))
    pygame.draw.polygon(layer, ROCK, pts)
    pygame.draw.circle(layer, ROCK_LIGHT, (round(x - 3), round(y - 3)), 3)
    pygame.draw.polygon(layer, ROCK_DARK, pts, 2)
