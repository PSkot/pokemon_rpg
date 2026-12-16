"""Victory Road's Undertow Grotto (`Room.puzzle` "undertow", the Surf
room): a flooded cave, crossed by Surf. Its water runs back towards the
way in (`CURRENT`: swimming on, the player is slowed; resting on the water,
carried back), and surges roll in from deeper in: one every `GAP` seconds,
and one with each psychic pulse. A surge is a crest of white water racing
left over the water (faster than running): jump it, or wait it out on an
island or a rock. One that catches the player on the water sweeps them
back (`SWEEP` seconds, as far as the next bit of land) and takes
`HIT_SHARE` of each party member's max HP (leaving at least 1 HP).
"""

from __future__ import annotations

import math
import random

import pygame

from .. import settings
from ..dev import DEV
from ..world.level import TILE, Level
from ..world.player import HITBOX_H, HITBOX_HALF_W

CURRENT = 35          # px/s the water carries a swimmer back (left)
GAP = (4.5, 6.5)      # seconds between surges ...
FIRST = 3.0           # ... the first this long after arriving
PULSE_QUIET = 1.5     # a pulse brings a surge unless one came this recently
START = 330           # px ahead of the player a surge starts (just off the screen)
SPEED = 190           # px/s a surge rolls left (running is 150)
HEIGHT = 26           # px the crest stands over the water (a full jump clears ~60)
SWEEP = 0.7           # seconds a caught swimmer is swept back ...
SWEEP_SPEED = 220     # ... this fast
HIT_SHARE = 0.05      # of each party member's max HP a surge takes (leaving at least 1)
TOAST_TIME = 2.4
FOAM = (236, 248, 255)
CREST = (170, 214, 240)
BODY = (50, 120, 150)      # (the water's own colour, at its back) ...
BODY_FRONT = (110, 180, 210)  # ... lighter at the front
LIP = 0.5             # of HEIGHT: the curl at its front, which a jump has to clear
LENGTH = 110          # px from its front to where its back meets the water


class Surge:
    def __init__(self, x: float):
        self.x = x          # its front (the crest's left edge)
        self.hit = False    # (it catches the player once)


class UndertowGrotto:
    def __init__(self, level: Level, rng: random.Random, span: tuple[float, float] | None = None):
        """`span`: the stretch surges roll through (the Crystal Heart's
        basin), else the whole room."""
        self.level, self.rng = level, rng
        self.span = span or (0.0, float(level.width))
        self.surges: list[Surge] = []
        self.wait = FIRST
        self.since = 99.0           # seconds since the last surge started
        self.sweep = 0.0            # seconds left of the player being swept back
        self.toast, self.toast_t = "", 0.0
        self.sprays: list[list[float]] = []  # [x, y, vx, vy, life]
        # The current's streaks on the water: (x, depth under the surface, length, speed factor).
        self.streaks = [(rng.uniform(0, level.width), rng.uniform(4, 40), rng.uniform(6, 16), rng.uniform(0.7, 1.4))
                        for _ in range(level.cols)]

    def _start(self, player) -> None:
        self.surges.append(Surge(player.x + START))
        self.since = 0.0

    def update(self, dt: float, player, party, pulsed: bool = False) -> None:
        self.toast_t = max(0.0, self.toast_t - dt)
        self.since += dt
        here = self.span[0] <= player.x <= self.span[1]
        self.wait -= dt if here else 0.0
        if self.wait <= 0:
            self._start(player)
            self.wait = self.rng.uniform(*GAP)
        elif pulsed and here and self.since > PULSE_QUIET:  # (Mewtwo's pulse stirs the water)
            self._start(player)
            self.wait = max(self.wait, GAP[0] - 1)
        level = self.level
        if player.surfing and not self.sweep:  # (the current)
            self._push(player, -CURRENT * dt)
        for surge in self.surges:
            before = surge.x
            surge.x -= SPEED * dt
            if not surge.hit and surge.x <= player.x < before + 8 and level.water_at(player.x):
                surge.hit = True
                if player.feet_y > level.ground_y(player.x) - HEIGHT * LIP:  # (not jumped clear of its lip)
                    self._caught(party)
            if level.water_at(surge.x) and self.rng.random() < 0.5:
                y = level.ground_y(surge.x) - HEIGHT * 0.8
                self.sprays.append([surge.x + self.rng.uniform(0, 10), y, self.rng.uniform(-60, 20),
                                    self.rng.uniform(-90, -30), self.rng.uniform(0.3, 0.6)])
        self.surges = [s for s in self.surges if s.x > player.x - 400]
        if self.sweep:
            self.sweep = max(0.0, self.sweep - dt)
            if not self._push(player, -SWEEP_SPEED * dt) or not level.water_at(player.x):
                self.sweep = 0.0  # (washed up against land)
        for spray in self.sprays:
            spray[0] += spray[2] * dt
            spray[1] += spray[3] * dt
            spray[3] += 300 * dt
            spray[4] -= dt
        self.sprays = [s for s in self.sprays if s[4] > 0]

    def _push(self, player, dx: float) -> bool:
        """Move the player by `dx` unless land is in the way; whether it moved."""
        x = player.x + dx
        if x - HITBOX_HALF_W < 0 or self.level.hits_solid(x - HITBOX_HALF_W, player.feet_y - HITBOX_H,
                                                           x + HITBOX_HALF_W, player.feet_y - 0.5):
            return False
        player.x = x
        return True

    def _caught(self, party) -> None:
        self.sweep = SWEEP
        if DEV.god_mode:
            self._say("A surge sweeps you back!")
            return
        for m in party:
            if m.alive:
                m.hp = max(1, m.hp - max(1, round(m.max_hp * HIT_SHARE)))
        self._say("A surge sweeps you back! Your team is battered by the water!")

    def _say(self, text: str) -> None:
        self.toast, self.toast_t = text, TOAST_TIME

    # --------------------------------------------------------------- draw

    def draw_back(self, layer: pygame.Surface, t: float, camera: int) -> None:
        """The current: pale streaks drifting left under the surface."""
        level = self.level
        w = settings.LOGICAL_SIZE[0]
        for x0, depth, length, k in self.streaks:
            x = (x0 - t * CURRENT * 1.6 * k) % level.width
            if not camera - 20 < x < camera + w + 20 or not level.water_at(x):
                continue
            y = level.ground_y(x) + depth
            layer.fill(CREST, (round(x), round(y), round(length), 1))

    def draw_glow(self, surface: pygame.Surface, camera: float) -> None:
        """In the dark (the Crystal Heart): the surges glow faintly, white
        water brightest, so one shows coming beyond Flash's light."""
        level = self.level
        for surge in self.surges:
            for i in range(0, LENGTH, 2):
                x = surge.x + i
                if not level.water_at(x):
                    continue
                f = i / LENGTH
                h = HEIGHT * (1 - f) ** 1.4 * (0.6 + 0.4 * i / 10 if i < 10 else 1)
                top = level.ground_y(x) - h
                surface.fill(CREST + (round(90 * (1 - f)),), (round(x - camera), round(top), 2, round(h) + 4))
                if f < 0.45:
                    surface.fill(FOAM + (round(230 * (1 - f / 0.45)),), (round(x - camera), round(top) - 1, 2, 3))

    def draw_front(self, layer: pygame.Surface, t: float) -> None:
        """The surges, over everyone: a curling crest over the water's columns
        behind their front, white foam along its top, spray."""
        level = self.level
        for surge in self.surges:
            for i in range(0, LENGTH, 2):  # (its back slopes away to the right)
                x = surge.x + i
                if not level.water_at(x):
                    continue
                f = i / LENGTH
                h = HEIGHT * (1 - f) ** 1.4 + math.sin(t * 9 + x * 0.2) * 1.5
                if i < 10:  # (the curl at the front, leaning over)
                    h *= 0.6 + 0.4 * i / 10
                top = level.ground_y(x) - h
                body = tuple(round(a + (b - a) * f) for a, b in zip(BODY_FRONT, BODY))
                layer.fill(body, (round(x), round(top), 2, round(h) + 8))
                layer.fill(CREST, (round(x), round(top) + 2, 2, 2))
                if f < 0.45:  # (white water along its top)
                    layer.fill(FOAM, (round(x), round(top) - 1, 2, 3 if f < 0.2 else 2))
                    if (i // 2 + int(t * 12)) % 5 == 0:
                        layer.fill(FOAM, (round(x), round(top) + 5, 2, 2))
            front = surge.x
            if level.water_at(front + 4):  # the curl's lip, spitting forward
                y = level.ground_y(front + 4) - HEIGHT * 0.6
                pygame.draw.circle(layer, FOAM, (round(front + 2), round(y)), 4)
                pygame.draw.circle(layer, CREST, (round(front + 4), round(y) + 3), 3)
        for x, y, _, _, life in self.sprays:
            layer.fill(FOAM, (round(x), round(y), 2, 2))
