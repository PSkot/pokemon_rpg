"""Tidal Wave, the challenge that answers a replica's special of that name
with Surf (mechanics/clones.py), played over the battle field like the
others in clone_games.py.

The replica raises a wave and the answerer rides it towards the replica,
the sea scrolling past. Reefs jut up from the water: jump over them (Up,
Space, the big Jump button, or a tap above the water). The replica's
water blasts fly at head height: dive under them (Down, the big Dive
button, or a tap on the water). Hitting either is a miss; too many fail.
The other move cuts one short (a plunge out of a jump, a leap out of a
dive), so the obstacles can come in quick bursts.
Past the last one, the answerer catches the replica.
"""

import math
import random

import pygame

from .. import settings
from ..engine import ui
from ..mechanics import clones
from . import clone_fx

SEA_Y = 190           # the water's surface
RIDER_X = 110         # where the answerer rides (well left: the sea ahead in view)
CLONE_X = (612, 584)  # the replica's x at the start and at the last obstacle
BODY_HALF = 10        # px either side of the answerer's centre that obstacles hit
REEF_W, REEF_H = 24, 22
BLAST_R = 8
BLAST_Y = SEA_Y - 22
SKY = ((26, 40, 70), (96, 130, 150))       # (top, bottom)
SEA = ((40, 110, 160), (12, 40, 80))       # (surface, deep)
FOAM = (226, 240, 248)
REEF, REEF_DARK = (128, 118, 106), (70, 64, 60)
BLAST, BLAST_CORE = (110, 190, 250), (230, 248, 255)
LIT = (255, 236, 140)
WRONG = (240, 80, 80)
JUMP_COLOR, DIVE_COLOR = (250, 170, 70), (90, 150, 250)
READY_TIME = 1.6      # the wave rising, before the first obstacle can arrive
LEAD_TIME = 1.0       # ... and after that, till it does
HIT_FLASH = 0.5
CATCH_TIME = 0.7
RESULT_TIME = 1.3
JUMP_KEYS = (pygame.K_UP, pygame.K_SPACE, pygame.K_z, pygame.K_w, pygame.K_RETURN)
DIVE_KEYS = (pygame.K_DOWN, pygame.K_s)
BUTTONS_Y = 268       # (the field ends at 264)
BUTTONS = {"jump": pygame.Rect(12, BUTTONS_Y, 300, 84), "dive": pygame.Rect(328, BUTTONS_Y, 300, 84)}


def _bezier(a, c, b, steps: int = 12) -> list[tuple[float, float]]:
    """Points along the quadratic curve from `a` to `b` pulled towards `c`."""
    return [((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * c[0] + t * t * b[0],
             (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * c[1] + t * t * b[1])
            for t in (k / steps for k in range(steps + 1))]


def _glass(layer: pygame.Surface) -> pygame.Surface:
    """A see-through sheet the size of `layer`, to draw faint things on and
    blit over it (drawing them on it straight would cut holes in it)."""
    return pygame.Surface(layer.get_size(), pygame.SRCALPHA)


class Obstacle:
    def __init__(self, kind: str, arrive: float):
        self.kind = kind          # "reef" (jump it) or "blast" (dive under it)
        self.arrive = arrive      # s (from the start) its centre reaches the answerer
        self.hit = False
        self.jags = [random.uniform(-4, 4) for _ in range(3)]

    @property
    def half(self) -> float:
        return REEF_W / 2 if self.kind == "reef" else BLAST_R


class TidalWave:
    """Surf's answer to Tidal Wave: ride it, jumping reefs and diving under
    water blasts."""

    def __init__(self, answerer, clone, count: int, speed: float, factor: float, field_h: int):
        self.anims = answerer.anims
        self.clone = clone
        self.field_h = field_h
        self.speed = speed
        self.jump_time = clones.JUMP_TIME * factor
        self.dive_time = clones.DIVE_TIME * factor
        self.obstacles: list[Obstacle] = []
        self._lay(count)
        self.time = 0.0                # s since the start (the obstacles' clock)
        self.action, self.action_t = "", 0.0   # "jump" / "dive" and its s so far
        self.from_h = 0.0              # px up when the move began (out of the other one), eased off
        self.flash = {"jump": 0.0, "dive": 0.0}  # the big buttons, lit when pressed
        self.hurt = 0.0                # s left of the hit flash
        self.catch_t = 0.0
        self.phase, self.t = "ready", 0.0
        self.misses = 0
        self.success = False
        self.done = False

    def _lay(self, count: int) -> None:
        """The obstacles, in bursts: a reef and a blast close together (the
        other move cuts the first short), two of a kind a move apart, and a
        breather between bursts."""
        t = READY_TIME + LEAD_TIME
        kind, left = "", random.randint(*clones.WAVE_BURST)
        for _ in range(count):
            new = random.choice(("reef", "blast")) if random.random() < 0.35 else ("blast" if kind == "reef" else "reef")
            if kind:
                same = (self.jump_time if kind == "reef" else self.dive_time) + random.uniform(*clones.WAVE_SPARE)
                gap = same if new == kind else random.uniform(*clones.WAVE_SWITCH)
                if not left:  # a new burst, after a breather
                    left = random.randint(*clones.WAVE_BURST)
                    gap = max(gap, random.uniform(*clones.WAVE_BREATHER))
                t += gap
            kind, left = new, left - 1
            self.obstacles.append(Obstacle(kind, t))

    # ----------------------------------------------------------- playing

    def _goto(self, phase: str) -> None:
        self.phase, self.t = phase, 0.0

    def press(self, action: str) -> None:
        self.flash[action] = 0.2
        if self.phase == "play" and self.action != action:  # (the other move cuts one short)
            self.from_h = self.height
            self.action, self.action_t = action, 0.0

    def handle_key(self, key: int) -> None:
        if key in JUMP_KEYS:
            self.press("jump")
        elif key in DIVE_KEYS:
            self.press("dive")

    def tap(self, pos: tuple[float, float]) -> None:
        """A tap on a big button, or on the field: above the water jumps,
        on it dives."""
        for action, rect in BUTTONS.items():
            if rect.inflate(8, 8).collidepoint(pos):
                self.press(action)
                return
        if pos[1] < self.field_h:
            self.press("jump" if pos[1] < SEA_Y else "dive")

    @property
    def height(self) -> float:
        """px the answerer is above the surface (-: under it)."""
        ease = self.from_h * max(0.0, 1 - self.action_t / clones.SWITCH_BLEND)
        if self.action == "jump":
            f = self.action_t / self.jump_time
            return 4 * clones.JUMP_HEIGHT * f * (1 - f) + ease
        if self.action == "dive":
            return -clones.DIVE_DEPTH * math.sin(math.pi * self.action_t / self.dive_time) + ease
        return 0.0

    def _clear(self, o: Obstacle) -> bool:
        if o.kind == "reef":
            return self.height >= clones.JUMP_CLEAR
        return -self.height >= clones.DIVE_CLEAR

    def x_of(self, o: Obstacle) -> float:
        return RIDER_X + (o.arrive - self.time) * self.speed

    @property
    def passed(self) -> int:
        return sum(1 for o in self.obstacles if self.x_of(o) + o.half < RIDER_X - BODY_HALF)

    @property
    def progress(self) -> float:
        if self.phase in ("catch", "result") and self.success:
            return 1.0
        return self.passed / len(self.obstacles)

    def update(self, dt: float) -> None:
        self.t += dt
        self.time += dt
        self.hurt = max(0.0, self.hurt - dt)
        for k in self.flash:
            self.flash[k] = max(0.0, self.flash[k] - dt)
        if self.action:
            self.action_t += dt
            if self.action_t >= (self.jump_time if self.action == "jump" else self.dive_time):
                self.action, self.from_h = "", 0.0
        if self.phase == "result":
            self.done = self.t >= RESULT_TIME
            return
        if self.phase == "ready":
            if self.t >= READY_TIME:
                self._goto("play")
            return
        if self.phase == "catch":
            self.catch_t = min(1.0, self.t / CATCH_TIME)
            if self.t >= CATCH_TIME:
                self._goto("result")
            return
        for o in self.obstacles:
            if not o.hit and abs(self.x_of(o) - RIDER_X) < o.half + BODY_HALF and not self._clear(o):
                o.hit = True
                self.misses += 1
                self.hurt = HIT_FLASH
                if self.misses > clones.MAX_MISSES:
                    self.success = False
                    self._goto("result")
                    return
        if self.passed == len(self.obstacles):
            self.success = True
            self._goto("catch")

    # ----------------------------------------------------------- drawing

    @property
    def _fade(self) -> float:
        if self.phase == "ready":
            return min(1.0, self.t / 0.4)
        if self.phase == "result" and self.success:
            return max(0.0, 1 - max(0.0, self.t - 0.5) / (RESULT_TIME - 0.5))
        return 1.0

    @property
    def _rise(self) -> float:
        """How far the wave behind has risen, 0 … 1."""
        return min(1.0, (self.t if self.phase == "ready" else READY_TIME) / READY_TIME)

    def _rider_x(self) -> float:
        return RIDER_X + (CLONE_X[1] - 40 - RIDER_X) * self.catch_t ** 2

    def _clone_x(self) -> float:
        return CLONE_X[0] + (CLONE_X[1] - CLONE_X[0]) * self.progress

    def draw(self, canvas: pygame.Surface) -> None:
        w, h = canvas.get_width(), self.field_h
        layer = pygame.Surface((w, h))  # (opaque: see-through bits go on a `_glass` over it)
        clock = self.time
        shift = clock * self.speed
        for y in range(0, SEA_Y, 4):  # a stormy sky
            f = y / SEA_Y
            pygame.draw.rect(layer, tuple(round(a + (b - a) * f) for a, b in zip(*SKY)), (0, y, w, 4))
        glass = _glass(layer)
        for i in range(6):  # rain
            for k in range(8):
                x = (i * 113 + k * 83 - clock * 220) % (w + 40) - 20
                y = (k * 47 + clock * 420 + i * 31) % SEA_Y
                pygame.draw.line(glass, (150, 170, 190, 120), (x, y), (x - 4, y + 9))
        layer.blit(glass, (0, 0))
        pygame.draw.rect(layer, SEA[1], (0, SEA_Y, w, h - SEA_Y))  # (the water is see-through: nothing under it shows)
        self._draw_wave(layer)
        # Behind the water's front: the reefs' feet and the riders.
        for o in self.obstacles:
            if o.kind == "reef":
                self._draw_reef(layer, o)
        self._draw_clone(layer)
        self._draw_rider(layer)
        # The water, see-through over what's under it, its surface rolling past.
        water = pygame.Surface((w, h - SEA_Y + 8), pygame.SRCALPHA)
        for y in range(0, water.get_height(), 3):
            f = min(1.0, y / 60)
            water.fill(tuple(round(a + (b - a) * f) for a, b in zip(*SEA)) + (200 + round(40 * f),), (0, y, w, 3))
        points = [(x, 8 + 3 * math.sin((x + shift) * 0.05) + 2 * math.sin((x + shift * 0.6) * 0.11))
                  for x in range(0, w + 8, 8)]
        top = pygame.Surface(water.get_size(), pygame.SRCALPHA)
        pygame.draw.polygon(top, (255, 255, 255, 255), [(0, 0), *points, (w, 0)])
        water.blit(top, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)
        pygame.draw.lines(water, FOAM + (220,), False, points, 2)
        for i in range(14):  # streaks of foam
            x = (i * 97 - shift * 0.9) % (w + 60) - 30
            y = 16 + (i * 37) % (water.get_height() - 20)
            pygame.draw.line(water, FOAM + (70,), (x, y), (x + 18 + i % 3 * 6, y))
        layer.blit(water, (0, SEA_Y - 8))
        glass = _glass(layer)
        for o in self.obstacles:
            if o.kind == "blast":
                self._draw_blast(glass, o)
        layer.blit(glass, (0, 0))
        # How far to the replica, and the misses left.
        bar = pygame.Rect(220, 66, 200, 5)  # (under the battle's message box)
        pygame.draw.rect(layer, (30, 50, 80), bar)
        pygame.draw.rect(layer, LIT, (bar.x, bar.y, round(bar.w * self.progress), bar.h))
        for i in range(clones.MAX_MISSES + 1):
            used = i >= clones.MAX_MISSES + 1 - self.misses
            pygame.draw.circle(layer, (90, 96, 120) if used else LIT, (bar.right + 14 + i * 12, bar.centery), 4)
        if self.hurt:
            red = pygame.Surface((w, h), pygame.SRCALPHA)
            red.fill((255, 60, 60, round(70 * self.hurt / HIT_FLASH)))
            layer.blit(red, (0, 0))
        layer.set_alpha(round(255 * self._fade))
        canvas.blit(layer, (0, 0))

    def _draw_wave(self, layer: pygame.Surface) -> None:
        """The wall of water behind the answerer: its back rising from the
        left, the lip curling over at the top, the face sweeping down and
        forward to the sea."""
        rise = self._rise
        crest = SEA_Y - 120 * rise
        lip = RIDER_X - 50 + 40 * rise
        sway = math.sin(self.time * 2.2) * 3
        back = [(x, crest + 2 + (lip - 20 - x) * 0.16 + math.sin(x * 0.06 + self.time * 3) * 2 * x / lip)
                for x in range(0, round(lip) - 20, 8)]
        curl = _bezier((lip - 20, crest + 2), (lip + 18, crest - 6 + sway), (lip + 14, crest + 26 + sway))
        face = _bezier((lip + 6, crest + 22 + sway), (lip - 34, SEA_Y - 30), (lip + 60, SEA_Y + 2))
        outline = [(0, SEA_Y + 4), (0, back[0][1] if back else crest), *back, *curl, *face, (lip + 60, SEA_Y + 4)]
        pygame.draw.polygon(layer, (28, 84, 132), outline)
        for k, f in enumerate((0.25, 0.5, 0.75)):  # lighter bands down the face
            band = _bezier((lip + 6 - 40 * f, crest + 30 + 20 * f), (lip - 34 - 10 * f, SEA_Y - 30 + 8 * f),
                           (lip + 60 - 20 * f, SEA_Y + 2))
            pygame.draw.lines(layer, (60 + k * 14, 130 + k * 10, 180), False, band, 2)
        pygame.draw.lines(layer, FOAM, False, [*back[-3:], *curl], 3)
        glass = _glass(layer)
        for i in range(12):  # spray off the lip
            f = ((self.time * 1.4 + i / 12) % 1)
            x = lip + 12 + f * 40 + (i % 3) * 4
            y = crest + 20 + sway - math.sin(f * math.pi) * 18 + f * 30
            pygame.draw.circle(glass, FOAM + (round(200 * (1 - f)),), (round(x), round(y)), 2 - i % 2)
        layer.blit(glass, (0, 0))

    def _draw_rider(self, layer: pygame.Surface) -> None:
        if self.hurt and int(self.hurt * 16) % 2:
            return
        anim = self.anims.get("walk") or self.anims["idle"]
        i = anim.index_at(self.time)
        bob = math.sin(self.time * 5) * 1.5 if not self.action else 0
        feet = SEA_Y + 6 - self.height + bob
        x = self._rider_x()
        layer.blit(anim.frame(i), anim.place(i, x, feet))
        if self.height >= 0 and self.phase != "ready":  # its wake
            glass = _glass(layer)
            for k in range(5):
                wx = x - 12 - k * 7 - (self.time * 50) % 7
                pygame.draw.circle(glass, FOAM + (200 - k * 35,), (round(wx), SEA_Y + 1 - (k % 2)), 3 - k // 2)
            layer.blit(glass, (0, 0))

    def _draw_clone(self, layer: pygame.Surface) -> None:
        idle = self.clone.anims["idle"]
        i = idle.index_at(self.time)
        feet = SEA_Y + 6 + math.sin(self.time * 4 + 1) * 2
        box = idle.place(i, self._clone_x(), feet, True)
        clone_fx.draw(layer, idle.frame(i, True), box, self.time, 1.0, True)

    def _draw_reef(self, layer: pygame.Surface, o: Obstacle) -> None:
        x = self.x_of(o)
        if x < -30 or x > layer.get_width() + 30:
            return
        top = SEA_Y - REEF_H
        points = [(x - o.half - 4, SEA_Y + 12), (x - o.half + 2, top + 8 + o.jags[0]), (x - 3, top + o.jags[1]),
                  (x + 5, top + 4 + o.jags[2]), (x + o.half + 4, SEA_Y + 12)]
        pygame.draw.polygon(layer, REEF_DARK if o.hit else REEF, points)
        pygame.draw.lines(layer, REEF_DARK, False, points, 1)
        pygame.draw.line(layer, (176, 166, 150), points[1], points[2], 2)
        pygame.draw.ellipse(layer, FOAM, (x - o.half - 6, SEA_Y - 3, REEF_W + 12, 6), 2)

    def _draw_blast(self, layer: pygame.Surface, o: Obstacle) -> None:
        x = self.x_of(o)
        if x > self._clone_x() - 14 or x < -20:  # (fired from the replica)
            return
        y = BLAST_Y + math.sin((x + o.arrive * 50) * 0.08) * 2
        for k in range(6):  # its trail
            pygame.draw.circle(layer, BLAST + (150 - k * 24,), (round(x + 6 + k * 6), round(y)), BLAST_R - k)
        pygame.draw.circle(layer, (BLAST if not o.hit else (90, 110, 140)) + (255,), (round(x), round(y)), BLAST_R)
        pygame.draw.circle(layer, BLAST_CORE + (255,), (round(x - 2), round(y - 2)), BLAST_R // 2)

    def draw_overlay(self, window: pygame.Surface) -> None:
        fade = self._fade
        if fade > 0:  # the big buttons, over the menu windows
            panel = pygame.Surface((settings.LOGICAL_SIZE[0], 96), pygame.SRCALPHA)
            panel.fill((8, 8, 24, 255))
            for action, color in (("jump", JUMP_COLOR), ("dive", DIVE_COLOR)):
                r = BUTTONS[action].move(0, -BUTTONS_Y + 2)
                lit = self.flash[action] > 0
                pygame.draw.rect(panel, color if lit else tuple(round(c * 0.35) for c in color), r, border_radius=12)
                pygame.draw.rect(panel, color, r, 2, border_radius=12)
                cx, cy, s = r.centerx - 50, r.centery, 14
                points = ([(cx - s, cy + s / 2), (cx + s, cy + s / 2), (cx, cy - s)] if action == "jump"
                          else [(cx - s, cy - s / 2), (cx + s, cy - s / 2), (cx, cy + s)])
                pygame.draw.polygon(panel, (40, 30, 10) if lit else color, points)
            panel.set_alpha(round(255 * fade))
            ui.blit_scaled(window, panel, (0, BUTTONS_Y - 4))
            for action, label in (("jump", "JUMP"), ("dive", "DIVE")):
                r = BUTTONS[action].move(0, 2)
                lit = self.flash[action] > 0
                ui.text(window, label, (r.centerx + 16, r.centery - 12), (40, 30, 10) if lit else ui.WHITE,
                        size=28, align="center")
        if self.phase == "ready":
            text, color = "Ride the wave! Up: jump the reefs   Down: dive under the blasts", LIT
        elif self.phase == "play":
            text, color = ("Ouch!", WRONG) if self.hurt else ("", LIT)
        elif self.phase == "catch" or self.success:
            text, color = "Caught up with it!", LIT
        else:
            text, color = "Swept away!", WRONG
        if text and fade > 0.3:
            ui.text(window, text, (320, 14), color, size=24, align="center")
        if self.phase == "play":
            ui.text(window, f"{self.passed}/{len(self.obstacles)}", (196, 59), ui.WHITE, size=20, align="right")
