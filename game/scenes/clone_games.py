"""The challenges that answer a replica's special (mechanics/clones.py),
played over the battle field (`BattleScene.challenge`): each has
`update`, `draw` (the logical canvas), `draw_overlay` (the window),
`handle_key`, `tap`, and `done` / `success` once it's over.

Blackout (Flash): the field goes dark but for the answerer's light; four
lights in a diamond flash a sequence, which the player repeats with the
arrow keys (or by tapping the lights) before each press's time runs out.

Avalanche (Strength): boulders fall down four lanes; the player smashes
each with its lane's arrow key (or a tap on the lane, or on its big
button under the board, for both thumbs) as it crosses the line. Too many misses (let through, or pressed with nothing there) fail.

Skyfall (Fly) is in clone_sky.py, Tidal Wave (Surf) in clone_surf.py,
Thorn Cage (Cut) in clone_thorns.py. `make` builds the one a special calls for.
"""

import math
import random

import pygame

from .. import settings
from ..engine import ui
from ..mechanics import clones

DIRECTIONS = ("up", "right", "down", "left")
KEYS = {pygame.K_UP: "up", pygame.K_RIGHT: "right", pygame.K_DOWN: "down", pygame.K_LEFT: "left"}
PAD_CENTER = (320, 128)
PAD_SPREAD = 34      # px from the pad's centre to each light's
LIGHT = 26           # a light's size
DARK = (6, 4, 18)
DARK_ALPHA = 236
LIT = (255, 236, 140)
WRONG = (240, 80, 80)
OFF = (46, 42, 72)
DARKEN_TIME = 0.8    # the field going dark
READY_TIME = 0.5     # "Your turn!" before the first press counts
PRESS_FLASH = 0.22   # a pressed light stays lit this long
RESULT_TIME = 1.2
LIGHT_RADIUS = 46    # the answerer's light in the dark


def _sequence(n: int) -> list[str]:
    """`n` directions, never three of one in a row."""
    seq: list[str] = []
    while len(seq) < n:
        d = random.choice(DIRECTIONS)
        if len(seq) >= 2 and seq[-1] == seq[-2] == d:
            continue
        seq.append(d)
    return seq


def _light_rect(d: str) -> pygame.Rect:
    dx, dy = {"up": (0, -1), "right": (1, 0), "down": (0, 1), "left": (-1, 0)}[d]
    r = pygame.Rect(0, 0, LIGHT, LIGHT)
    r.center = (PAD_CENTER[0] + dx * PAD_SPREAD, PAD_CENTER[1] + dy * PAD_SPREAD)
    return r


def _arrow(surface: pygame.Surface, d: str, center: tuple[int, int], color, scale: float = 1.0) -> None:
    x, y = center
    s, a, b = 6 * scale, 3 * scale, 5 * scale
    points = {"up": [(x - s, y + a), (x + s, y + a), (x, y - b)],
              "down": [(x - s, y - a), (x + s, y - a), (x, y + b)],
              "left": [(x + a, y - s), (x + a, y + s), (x - b, y)],
              "right": [(x - a, y - s), (x - a, y + s), (x + b, y)]}[d]
    pygame.draw.polygon(surface, color, points)


class Blackout:
    """Flash's answer to Blackout: watch the lights, then repeat them."""

    def __init__(self, answerer: str, light_at: tuple[int, int], length: int, press_time: float,
                 field_h: int):
        self.answerer = answerer      # who holds the light (its label)
        self.light_at = light_at      # ... and where (logical px)
        self.sequence = _sequence(length)
        self.press_time = press_time  # seconds for each press
        self.field_h = field_h        # the darkness covers the field, not the menus
        self.phase = "dark"
        self.t = 0.0                  # time in this phase
        self.clock = 0.0
        self.shown = 0                # lights shown so far ("show")
        self.entered = 0              # presses right so far ("input")
        self.pressed: tuple[str, float, tuple] | None = None  # (light, time left, colour)
        self.success = False
        self.reason = ""              # why it failed: "slow" or "wrong"
        self.done = False

    # ----------------------------------------------------------- playing

    def _goto(self, phase: str) -> None:
        self.phase, self.t = phase, 0.0

    def _finish(self, success: bool, reason: str = "") -> None:
        self.success, self.reason = success, reason
        self._goto("result")

    def update(self, dt: float) -> None:
        self.t += dt
        self.clock += dt
        if self.pressed:
            d, left, color = self.pressed
            self.pressed = (d, left - dt, color) if left > dt else None
        if self.phase == "dark" and self.t >= DARKEN_TIME:
            self._goto("show")
        elif self.phase == "show":
            step = clones.SHOW_TIME + clones.SHOW_GAP
            self.shown = min(len(self.sequence), int(self.t / step) + 1)
            if self.t >= step * len(self.sequence):
                self._goto("ready")
        elif self.phase == "ready" and self.t >= READY_TIME:
            self._goto("input")
        elif self.phase == "input" and self.t >= self.press_time:
            self._finish(False, "slow")
        elif self.phase == "result" and self.t >= RESULT_TIME:
            self.done = True

    def press(self, d: str) -> None:
        if self.phase != "input":
            return
        if d == self.sequence[self.entered]:
            self.pressed = (d, PRESS_FLASH, LIT)
            self.entered += 1
            self.t = 0.0  # (the next press's time starts)
            if self.entered == len(self.sequence):
                self._finish(True)
        else:
            self.pressed = (d, RESULT_TIME, WRONG)
            self._finish(False, "wrong")

    def handle_key(self, key: int) -> None:
        if key in KEYS:
            self.press(KEYS[key])

    def tap(self, pos: tuple[float, float]) -> None:
        for d in DIRECTIONS:
            if _light_rect(d).inflate(8, 8).collidepoint(pos):
                self.press(d)

    # ----------------------------------------------------------- drawing

    @property
    def _darkness(self) -> float:
        """How dark the field is, 0 … 1 (the light bursts back on a success)."""
        if self.phase == "dark":
            return min(1.0, self.t / DARKEN_TIME)
        if self.phase == "result" and self.success:
            return max(0.0, 1 - self.t / (RESULT_TIME * 0.6))
        return 1.0

    def _lit(self, d: str):
        """The colour light `d` shows now, or None if it's off."""
        if self.pressed and self.pressed[0] == d:
            return self.pressed[2]
        if self.phase == "show":
            step = clones.SHOW_TIME + clones.SHOW_GAP
            i = int(self.t / step)
            if i < len(self.sequence) and self.sequence[i] == d and self.t - i * step < clones.SHOW_TIME:
                return LIT
        return None

    def draw(self, canvas: pygame.Surface) -> None:
        w = canvas.get_width()
        dark = self._darkness
        shade = pygame.Surface((w, self.field_h), pygame.SRCALPHA)
        alpha = round(DARK_ALPHA * dark)
        shade.fill(DARK + (alpha,))
        # The answerer's light: a soft hole in the dark, flickering a little.
        radius = LIGHT_RADIUS + math.sin(self.clock * 7) * 2
        for i in range(8, 0, -1):
            pygame.draw.circle(shade, DARK + (round(alpha * (i / 8) ** 2 * 0.9),), self.light_at,
                               round(radius * i / 8 + 10))
        canvas.blit(shade, (0, 0))
        if self.phase == "result" and self.success and self.t < 0.5:  # Flash!
            burst = pygame.Surface((w, self.field_h), pygame.SRCALPHA)
            burst.fill((255, 250, 220, round(230 * (1 - self.t / 0.5))))
            canvas.blit(burst, (0, 0))
        if dark < 0.5 and not (self.phase == "result" and not self.success):
            return
        pad_alpha = 255 if self.phase != "result" or not self.success else round(255 * dark)
        layer = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
        for d in DIRECTIONS:
            r = _light_rect(d)
            color = self._lit(d)
            if color:
                for g in range(3, 0, -1):
                    pygame.draw.circle(layer, color + (40,), r.center, LIGHT // 2 + g * 4)
            pygame.draw.rect(layer, (color or OFF) + (255,), r, border_radius=6)
            pygame.draw.rect(layer, (20, 16, 40, 255) if color else (90, 84, 130, 255), r, 1, border_radius=6)
            _arrow(layer, d, r.center, (40, 30, 10) if color else (130, 124, 176))
        # Progress: a dot per light (filled as they're shown, then as they're repeated).
        n = len(self.sequence)
        done = self.shown if self.phase in ("show", "ready") else self.entered
        y = PAD_CENTER[1] + PAD_SPREAD + LIGHT // 2 + 12
        for i in range(n):
            x = PAD_CENTER[0] + (i - (n - 1) / 2) * 10
            filled = i < done
            pygame.draw.circle(layer, (LIT if filled else OFF) + (255,), (round(x), y), 3)
        if self.phase == "input":  # this press's time left
            bar = pygame.Rect(0, 0, 80, 4)
            bar.midtop = (PAD_CENTER[0], y + 8)
            left = max(0.0, 1 - self.t / self.press_time)
            pygame.draw.rect(layer, (30, 26, 50, 255), bar)
            fill = bar.copy()
            fill.w = round(bar.w * left)
            pygame.draw.rect(layer, (LIT if left > 0.35 else WRONG) + (255,), fill)
        layer.set_alpha(pad_alpha)
        canvas.blit(layer, (0, 0))

    def draw_overlay(self, window: pygame.Surface) -> None:
        text = {"dark": "", "show": "Watch the lights!", "ready": "Your turn!",
                "input": "Repeat them: arrow keys or tap"}.get(self.phase)
        if self.phase == "result":
            text = ("Perfect! The light breaks through!" if self.success
                    else "Too slow!" if self.reason == "slow" else "Wrong light!")
        if text and self._darkness > 0.3:
            color = WRONG if self.phase == "result" and not self.success else LIT
            ui.text(window, text, (PAD_CENTER[0], PAD_CENTER[1] - PAD_SPREAD - LIGHT // 2 - 26), color,
                    size=28, align="center")


# ------------------------------------------------------------------ Avalanche

LANES = ("left", "down", "up", "right")  # (left to right, as on a dance pad)
LANE_COLORS = ((90, 150, 250), (100, 210, 120), (250, 170, 70), (240, 100, 170))  # each lane and its button
LANE_W = 40
TRACK_TOP = 50
HIT_Y = 214          # the line the boulders are smashed on
BOULDER_R = 12
DUST = (40, 30, 22)
TRACK = (18, 14, 12)
ROCK = (128, 118, 106)
ROCK_DARK = (78, 70, 62)
ROCK_LIGHT = (176, 166, 150)
RUMBLE_TIME = 1.2    # the ceiling rumbling, before the first boulder can arrive


def _lane_x(i: int) -> int:
    return round(PAD_CENTER[0] + (i - 1.5) * LANE_W)


def _target_rect(i: int) -> pygame.Rect:
    r = pygame.Rect(0, 0, LIGHT, LIGHT)
    r.center = (_lane_x(i), HIT_Y)
    return r


# Big buttons under the board, over the battle's menu windows (for thumbs
# on a touch screen: Left and Down on the left, Up and Right on the right).
BUTTONS_Y = 268      # (the field ends at 264)
BUTTON_SIZE = (140, 84)
BUTTON_X = (12, 160, 340, 488)


def _button_rect(i: int) -> pygame.Rect:
    return pygame.Rect((BUTTON_X[i], BUTTONS_Y), BUTTON_SIZE)


def _dim(color, f: float = 0.4):
    return tuple(round(c * f) for c in color)


class Boulder:
    def __init__(self, lane: int, arrive: float):
        self.lane, self.arrive = lane, arrive  # its lane, and when (challenge time) it reaches the line
        self.state = ""  # "" falling, "smashed" or "missed"
        n = 8
        self.shape = [(math.cos(a) * r, math.sin(a) * r) for a, r in
                      ((i / n * math.tau, BOULDER_R * random.uniform(0.8, 1.05)) for i in range(n))]


class Avalanche:
    """Strength's answer to Avalanche: smash the boulders as they cross the line."""

    def __init__(self, answerer: str, count: int, fall_time: float, window: float, field_h: int):
        self.answerer = answerer
        self.fall_time = fall_time  # seconds from the top of the track to the line
        self.window = window        # ± seconds a press smashes a boulder
        self.field_h = field_h
        self.boulders: list[Boulder] = []
        t, last = RUMBLE_TIME + fall_time * 0.4, -1
        for _ in range(count):
            lane = random.choice([i for i in range(4) if i != last] if random.random() < 0.7 else range(4))
            self.boulders.append(Boulder(lane, t))
            last = lane
            t += random.uniform(*clones.BOULDER_GAP)
        self.time = 0.0             # since the start
        self.phase = "play"
        self.t = 0.0                # time in the result phase
        self.misses = 0
        self.flashes = [0.0] * 4    # per lane: time left lit by a press ...
        self.flash_colors = [LIT] * 4
        self.chips: list[list[float]] = []  # flying bits of rock: x, y, vx, vy, life
        self.shake = 0.0
        self.success = False
        self.done = False

    @property
    def smashed(self) -> int:
        return sum(1 for b in self.boulders if b.state == "smashed")

    def _y(self, b: Boulder) -> float:
        return HIT_Y - (b.arrive - self.time) / self.fall_time * (HIT_Y - TRACK_TOP)

    def _miss(self, lane: int) -> None:
        self.misses += 1
        self.flashes[lane], self.flash_colors[lane] = 0.3, WRONG
        self.shake = 0.25
        if self.misses > clones.MAX_MISSES:
            self._finish(False)

    def _finish(self, success: bool) -> None:
        self.success, self.phase, self.t = success, "result", 0.0

    def update(self, dt: float) -> None:
        self.time += dt
        self.shake = max(0.0, self.shake - dt)
        self.flashes = [max(0.0, f - dt) for f in self.flashes]
        for c in self.chips:
            c[0] += c[2] * dt
            c[1] += c[3] * dt
            c[3] += 400 * dt
            c[4] -= dt
        self.chips = [c for c in self.chips if c[4] > 0]
        if self.phase == "result":
            self.t += dt
            self.done = self.t >= RESULT_TIME
            return
        for b in self.boulders:
            if not b.state and self.time > b.arrive + self.window:
                b.state = "missed"
                self._miss(b.lane)
                if self.phase == "result":
                    return
        if all(b.state for b in self.boulders):
            self._finish(True)

    def press(self, lane: int) -> None:
        if self.phase != "play" or self.time < RUMBLE_TIME:
            return
        near = [b for b in self.boulders if not b.state and b.lane == lane and abs(self.time - b.arrive) <= self.window]
        if not near:
            self._miss(lane)
            return
        b = min(near, key=lambda b: abs(self.time - b.arrive))
        b.state = "smashed"
        self.flashes[lane], self.flash_colors[lane] = PRESS_FLASH, LIT
        for _ in range(9):
            a = random.uniform(math.pi * 1.05, math.pi * 1.95)
            v = random.uniform(60, 150)
            self.chips.append([_lane_x(lane), HIT_Y, math.cos(a) * v, math.sin(a) * v, random.uniform(0.3, 0.6)])

    def handle_key(self, key: int) -> None:
        if key in KEYS:
            self.press(LANES.index(KEYS[key]))

    def tap(self, pos: tuple[float, float]) -> None:
        """A tap on a lane, or on its big button under the board."""
        for i in range(4):
            lane = pygame.Rect(0, TRACK_TOP, LANE_W, HIT_Y + LIGHT - TRACK_TOP)
            lane.centerx = _lane_x(i)
            if lane.collidepoint(pos) or _button_rect(i).inflate(8, 8).collidepoint(pos):
                self.press(i)
                return

    @property
    def _fade(self) -> float:
        """How much the board shows, 0 … 1 (it fades away after a success)."""
        if self.phase == "play":
            return min(1.0, self.time / 0.5)
        return max(0.0, 1 - self.t / RESULT_TIME * 1.4) if self.success else 1.0

    # ----------------------------------------------------------- drawing

    def draw(self, canvas: pygame.Surface) -> None:
        w = canvas.get_width()
        fade = self._fade
        shade = pygame.Surface((w, self.field_h), pygame.SRCALPHA)
        shade.fill(DUST + (round(130 * fade),))
        canvas.blit(shade, (0, 0))
        if fade <= 0:
            return
        dx = round(math.sin(self.time * 80) * 3) if self.shake else 0
        if self.phase == "play" and self.time < RUMBLE_TIME:
            dx = round(math.sin(self.time * 60) * 2)
        layer = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
        track = pygame.Rect(0, TRACK_TOP - 12, LANE_W * 4 + 8, HIT_Y - TRACK_TOP + 12 + LIGHT)
        track.centerx = PAD_CENTER[0] + dx
        pygame.draw.rect(layer, TRACK + (200,), track, border_radius=6)
        for i in range(4):  # each lane faintly in its colour
            lane = pygame.Rect(0, track.y + 4, LANE_W - 2, track.h - 8)
            lane.centerx = _lane_x(i) + dx
            mix = tuple(round(t + (c - t) * 0.16) for t, c in zip(TRACK, LANE_COLORS[i]))
            pygame.draw.rect(layer, mix + (230,), lane, border_radius=4)
        for i, d in enumerate(LANES):
            r = _target_rect(i).move(dx, 0)
            lit = self.flash_colors[i] if self.flashes[i] else None
            if lit:
                for g in range(3, 0, -1):
                    pygame.draw.circle(layer, lit + (40,), r.center, LIGHT // 2 + g * 4)
            pygame.draw.rect(layer, (lit or _dim(LANE_COLORS[i])) + (255,), r, border_radius=6)
            pygame.draw.rect(layer, LANE_COLORS[i] + (255,), r, 1, border_radius=6)
            _arrow(layer, d, r.center, (40, 30, 10) if lit else LANE_COLORS[i])
        for b in self.boulders:
            if b.state == "smashed":
                continue
            y = self._y(b)
            if y < TRACK_TOP - BOULDER_R or y > self.field_h:
                continue
            x = _lane_x(b.lane) + dx
            points = [(x + px, y + py) for px, py in b.shape]
            pygame.draw.polygon(layer, (ROCK_DARK if b.state else ROCK) + (255,), points)
            pygame.draw.polygon(layer, ROCK_DARK + (255,), [(x + px * 0.9, y + py * 0.9 + 2) for px, py in b.shape
                                                            if py > 0] + [(x - BOULDER_R * 0.8, y + 2)])
            pygame.draw.polygon(layer, (40, 34, 30, 255), points, 1)
            pygame.draw.circle(layer, ROCK_LIGHT + (255,), (round(x - 3), round(y - 4)), 3)
        for x, y, _, _, life in self.chips:
            pygame.draw.rect(layer, ROCK_LIGHT + (round(255 * min(1, life * 3)),), (round(x) - 1, round(y) - 1, 3, 3))
        # Misses left: a pip each (grey once used).
        for i in range(clones.MAX_MISSES + 1):
            used = i >= clones.MAX_MISSES + 1 - self.misses
            pygame.draw.circle(layer, ((70, 60, 56) if used else LIT) + (255,),
                               (track.right + 10, track.y + 8 + i * 12), 4)
        layer.set_alpha(round(255 * fade))
        canvas.blit(layer, (0, 0))

    def draw_overlay(self, window: pygame.Surface) -> None:
        if self._fade > 0:  # the big buttons, over the menu windows (drawn here, on top of their text)
            panel = pygame.Surface((settings.LOGICAL_SIZE[0], 96), pygame.SRCALPHA)
            panel.fill((8, 8, 24, 255))
            for i, d in enumerate(LANES):
                r = _button_rect(i).move(0, -BUTTONS_Y + 2)
                lit = self.flash_colors[i] if self.flashes[i] else None
                pygame.draw.rect(panel, lit or _dim(LANE_COLORS[i], 0.35), r, border_radius=12)
                pygame.draw.rect(panel, LANE_COLORS[i], r, 2, border_radius=12)
                _arrow(panel, d, r.center, (40, 30, 10) if lit else LANE_COLORS[i], scale=3)
            panel.set_alpha(round(255 * self._fade))
            ui.blit_scaled(window, panel, (0, BUTTONS_Y - 4))
        y = TRACK_TOP - 12 - 22
        if self.phase == "play":
            text = "Smash them on the line: arrow keys or the buttons" if self.time >= RUMBLE_TIME else "The ceiling rumbles!"
            ui.text(window, text, (PAD_CENTER[0], y), LIT, size=24, align="center")
            ui.text(window, f"{self.smashed}/{len(self.boulders)}", (PAD_CENTER[0] + LANE_W * 2 + 22, HIT_Y - 6),
                    ui.WHITE, size=22)
        elif self.t < RESULT_TIME * 0.7:
            text = ("Every boulder smashed!" if self.success and not self.misses
                    else "Held them back!" if self.success else "Crushed!")
            ui.text(window, text, (PAD_CENTER[0], y), LIT if self.success else WRONG, size=28, align="center")


def make(special: str, answerer, clone, field_h: int):
    """The challenge that answers `special` (a key of clones.SPECIALS):
    `answerer` and `clone` are the two Combatants."""
    factor = clones.speed_factor(answerer.speed, clone.speed)
    level = clone.monster.level
    if special == "skyfall":
        from .clone_sky import Skyfall
        return Skyfall(answerer, clone, clones.rock_count(level), clones.rock_rise(level), clones.rock_width(factor),
                       field_h)
    if special == "thorns":
        from .clone_thorns import ThornCage
        return ThornCage(answerer, clones.vine_count(level), clones.grow_time(level, factor),
                         clones.thick_chance(level), field_h)
    if special == "tidalwave":
        from .clone_surf import TidalWave
        return TidalWave(answerer, clone, clones.wave_count(level), clones.wave_speed(level), factor, field_h)
    if special == "avalanche":
        return Avalanche(answerer.label, clones.boulder_count(level), clones.fall_time(level),
                         clones.HIT_WINDOW * factor, field_h)
    body = answerer.body_rect
    return Blackout(answerer.label, (round(answerer.draw_x), body.centery), clones.sequence_length(level),
                    clones.input_time(factor), field_h)
