"""The challenges that answer a replica's special (mechanics/clones.py),
played over the battle field (`BattleScene.challenge`): each has
`update`, `draw` (the logical canvas), `draw_overlay` (the window),
`handle_key`, `tap`, and `done` / `success` once it's over.

Blackout (Flash): the field goes dark but for the answerer's light; four
lights in a diamond flash a sequence, which the player repeats with the
arrow keys (or by tapping the lights) before each press's time runs out.
"""

import math
import random

import pygame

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


def _arrow(surface: pygame.Surface, d: str, center: tuple[int, int], color) -> None:
    x, y = center
    s = 6
    points = {"up": [(x - s, y + 3), (x + s, y + 3), (x, y - 5)],
              "down": [(x - s, y - 3), (x + s, y - 3), (x, y + 5)],
              "left": [(x + 3, y - s), (x + 3, y + s), (x - 5, y)],
              "right": [(x - 3, y - s), (x - 3, y + s), (x + 5, y)]}[d]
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
