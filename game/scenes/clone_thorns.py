"""Thorn Cage, the challenge that answers a replica's special of that name
with Cut (mechanics/clones.py), played over the battle field like the
others in clone_games.py.

Thorny vines creep in from the four sides towards the answerer in the
middle, several at once (one per side at a time). The player cuts each
before it reaches the answerer: its side's arrow key, or a tap on that
side of the screen. Thick vines take two cuts. An arrow with no vine on
its side is a whiff (no cutting for a moment); a vine that reaches the
answerer is a miss, and one miss too many fails ("Caged!").
"""

import math
import random

import pygame

from ..engine import ui
from ..mechanics import clones
from .clone_games import _arrow

CENTER = (320, 140)   # the answerer's middle
FEET_Y = 166
SIDES = ("left", "up", "right", "down")
STEP = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
KEYS = {pygame.K_LEFT: "left", pygame.K_RIGHT: "right", pygame.K_UP: "up", pygame.K_DOWN: "down",
        pygame.K_a: "left", pygame.K_d: "right", pygame.K_w: "up", pygame.K_s: "down"}
REACH = {"left": 30, "right": 30, "up": 34, "down": 30}   # px from the centre where a vine has reached it
SHADE = (8, 18, 10, 246)
BRAMBLE = ((16, 34, 18), (20, 42, 20), (12, 26, 14))
VINE, VINE_DARK, VINE_LIGHT = (60, 120, 50), (30, 66, 28), (110, 170, 80)
THORN = (200, 190, 150)
CAGE = (90, 60, 40)
LIT = (255, 236, 140)
WRONG = (240, 80, 80)
SLASH = (240, 250, 255)
READY_TIME = 1.6
LUNGE_TIME = 0.16
SLASH_TIME = 0.18
FALL_TIME = 0.45
RESULT_TIME = 1.3


def _edge(side: str, size: tuple[int, int]) -> tuple[float, float]:
    """Where a vine from `side` starts: the field's edge."""
    w, h = size
    return {"left": (0, CENTER[1]), "right": (w, CENTER[1]), "up": (CENTER[0], 0), "down": (CENTER[0], h)}[side]


def _target(side: str) -> tuple[float, float]:
    dx, dy = STEP[side]
    return CENTER[0] + dx * REACH[side], CENTER[1] + dy * REACH[side]


class Vine:
    def __init__(self, side: str, start: float, thick: bool):
        self.side = side
        self.start = start            # s (from the start) it starts growing
        self.cuts = clones.THICK_CUTS if thick else 1   # cuts still needed
        self.thick = thick
        self.grown = 0.0              # 0 … 1: how far to the answerer
        self.state = ""               # "" (waiting/growing), "cut" or "caught"
        self.timer = 0.0              # s since cut (falling away)
        self.phase = random.uniform(0, 6)
        self.base = 0.0               # a cut piece: where along the vine it starts (0: the edge)


class ThornCage:
    """Cut's answer to Thorn Cage: cut the vines before they reach it."""

    def __init__(self, answerer, count: int, grow_time: float, thick_chance: float, field_h: int):
        self.anims = answerer.anims
        self.name = answerer.label
        self.field_h = field_h
        self.grow_time = grow_time
        self.vines: list[Vine] = []
        self.pending = [random.random() < thick_chance for _ in range(count)]  # (each still to come: thick?)
        self.count = count
        self.next_at = READY_TIME     # s the next vine may start
        self.time = 0.0
        self.whiff = 0.0              # s left of a whiff (no cutting)
        self.slashes: list[list] = []  # [side, where (x, y), s left]
        self.lunge = ["", 0.0]         # the side it last cut towards, s left of the lunge
        self.missed_side = ""          # the side of the last whiff
        self.facing = 1
        self.hurt = 0.0               # s left of the red flash when a vine reaches it
        w = 640                       # brambles round the edges of the field
        self.brambles = [(random.uniform(0, w), random.choice((random.uniform(-10, 70), random.uniform(field_h - 70, field_h + 10))),
                          random.uniform(14, 34), random.choice(BRAMBLE)) for _ in range(40)]
        self.brambles += [(random.choice((random.uniform(-10, 90), random.uniform(w - 90, w + 10))), random.uniform(0, field_h),
                           random.uniform(14, 34), random.choice(BRAMBLE)) for _ in range(24)]
        self.phase, self.t = "ready", 0.0
        self.misses = 0
        self.success = False
        self.done = False

    # ----------------------------------------------------------- playing

    @property
    def cut(self) -> int:
        return sum(1 for v in self.vines if v.state == "cut" and not v.base)

    def _growing(self, side: str) -> Vine | None:
        return next((v for v in self.vines if v.side == side and not v.state), None)

    def _tip(self, v: Vine) -> tuple[float, float]:
        ex, ey = _edge(v.side, (640, self.field_h))
        tx, ty = _target(v.side)
        return ex + (tx - ex) * v.grown, ey + (ty - ey) * v.grown

    def _goto(self, phase: str) -> None:
        self.phase, self.t = phase, 0.0

    def press(self, side: str) -> None:
        if self.phase != "play" or self.whiff > 0:
            return
        if side in ("left", "right"):
            self.facing = 1 if side == "right" else -1
        vine = self._growing(side)
        if vine is None or vine.grown < 0.04:  # (nothing there yet)
            self.whiff, self.missed_side = clones.WHIFF_TIME, side
            return
        self.slashes.append([side, self._tip(vine), SLASH_TIME])
        self.lunge = [side, LUNGE_TIME]
        vine.cuts -= 1
        if vine.cuts:  # a thick one: its tip chopped off (falling away), the rest knocked back
            piece = Vine(side, vine.start, False)
            piece.state, piece.grown, piece.phase = "cut", vine.grown, vine.phase
            vine.grown = max(0.0, vine.grown - clones.THICK_KNOCK)
            piece.base = max(0.01, vine.grown)
            self.vines.append(piece)
        else:
            vine.state = "cut"

    def handle_key(self, key: int) -> None:
        if key in KEYS:
            self.press(KEYS[key])

    def tap(self, pos: tuple[float, float]) -> None:
        """A tap cuts the vine on that side of the answerer (anywhere on the
        screen: the side it's most towards)."""
        dx, dy = pos[0] - CENTER[0], (pos[1] - CENTER[1]) * 2.2  # (the field is wide: its sides reach further)
        if abs(dx) >= abs(dy):
            self.press("right" if dx > 0 else "left")
        else:
            self.press("down" if dy > 0 else "up")

    def update(self, dt: float) -> None:
        self.t += dt
        self.time += dt
        self.whiff = max(0.0, self.whiff - dt)
        self.hurt = max(0.0, self.hurt - dt)
        for s in self.slashes:
            s[2] -= dt
        self.slashes = [s for s in self.slashes if s[2] > 0]
        self.lunge[1] = max(0.0, self.lunge[1] - dt)
        for v in self.vines:
            if v.state == "cut":
                v.timer += dt
        if self.phase == "result":
            self.done = self.t >= RESULT_TIME
            return
        if self.phase == "ready":
            if self.t >= READY_TIME:
                self._goto("play")
            return
        # A new vine on a free side, when it's due.
        free = [s for s in SIDES if self._growing(s) is None]
        if self.pending and self.time >= self.next_at and free:
            self.vines.append(Vine(random.choice(free), self.time, self.pending.pop()))
            gap = random.uniform(*clones.VINE_GAP)
            # (the first few come one at a time, to show how it goes)
            self.next_at = self.time + (gap + 0.9 if len(self.vines) <= clones.EASY_VINES else gap)
        for v in self.vines:
            if v.state:
                continue
            v.grown += dt / self.grow_time
            if v.grown >= 1:
                v.grown, v.state = 1.0, "caught"
                self.misses += 1
                self.hurt = 0.4
                if self.misses > clones.MAX_MISSES:
                    self.success = False
                    self._goto("result")
                    return
        if not self.pending and all(v.state for v in self.vines):
            self.success = True
            self._goto("result")

    # ----------------------------------------------------------- drawing

    @property
    def _fade(self) -> float:
        if self.phase == "ready":
            return min(1.0, self.t / 0.4)
        if self.phase == "result" and self.success:
            return max(0.0, 1 - max(0.0, self.t - 0.5) / (RESULT_TIME - 0.5))
        return 1.0

    def _points(self, v: Vine, size) -> list[tuple[float, float]]:
        """The vine from its edge (or a cut piece's base) to its tip, wiggling."""
        ex, ey = _edge(v.side, size)
        tx, ty = _target(v.side)
        tip = v.grown
        n = max(4, round(18 * (tip - v.base) / max(tip, 0.01)))
        dx, dy = STEP[v.side]
        points = []
        for k in range(n + 1):
            f = v.base + k / n * (tip - v.base)
            x, y = ex + (tx - ex) * f, ey + (ty - ey) * f
            wiggle = math.sin(f * 14 + v.phase + self.time * 2) * 5 * (1 - f * 0.6)
            points.append((x - dy * wiggle, y + dx * wiggle))
        return points

    def draw(self, canvas: pygame.Surface) -> None:
        w, h = canvas.get_width(), self.field_h
        fade = self._fade
        layer = pygame.Surface((w, h), pygame.SRCALPHA)
        layer.fill(SHADE)
        for x, y, r, color in self.brambles:  # a thicket closing in
            pygame.draw.circle(layer, color + (255,), (round(x), round(y)), round(r))
            for k in range(3):  # a few thorns poking out
                a = x * 0.37 + y * 0.11 + k * 2.1
                tx, ty = x + math.cos(a) * r, y + math.sin(a) * r
                pygame.draw.line(layer, (70, 66, 50, 255), (tx, ty), (tx + math.cos(a) * 5, ty + math.sin(a) * 5), 2)
        self._draw_cage(layer)
        for v in self.vines:
            if not v.state:
                self._draw_vine(layer, v)
            elif v.state == "cut" and v.timer < FALL_TIME:
                self._draw_fallen(layer, v)
        # The answerer, in the middle.
        anim = self.anims["idle"]
        i = anim.index_at(self.time)
        frame = anim.frame(i, self.facing < 0)
        body = frame.copy()
        if self.whiff:
            body.fill((255, 120, 120, 255), special_flags=pygame.BLEND_RGBA_MULT)
        side, left = self.lunge  # it lunges towards the side it cuts
        reach = math.sin(math.pi * left / LUNGE_TIME) * 10 if left else 0.0
        lx, ly = STEP[side] if side else (0, 0)
        layer.blit(body, anim.place(i, CENTER[0] + lx * reach, FEET_Y + ly * reach, self.facing < 0))
        for side, (cx, cy), left in self.slashes:  # each cut: a white slash across the vine where it was cut
            dx, dy = STEP[side]
            f = 1 - left / SLASH_TIME
            span = 16 + 8 * f
            a = (cx - dy * span - dx * 8, cy - dx * span - dy * 8)
            b = (cx + dy * span + dx * 8, cy + dx * span + dy * 8)
            pygame.draw.line(layer, SLASH + (round(255 * (1 - f)),), a, b, 4)
            pygame.draw.line(layer, (255, 255, 255, round(255 * (1 - f))), a, b, 1)
        # The keys: an arrow on each side, lit while a vine comes from there
        # (red once it's close); each vine's cuts left, on its tip; a
        # whiff's side, crossed out.
        for side in SIDES:
            dx, dy = STEP[side]
            growing = self._growing(side)
            color = (WRONG if growing.grown > 0.7 else LIT) if growing else (70, 90, 70)
            _arrow(layer, side, (CENTER[0] + dx * 62, CENTER[1] + dy * 54), color + (255,), scale=1.2)
        for v in self.vines:
            if not v.state and v.grown > 0:
                self._draw_health(layer, v)
        if self.whiff and self.missed_side:
            dx, dy = STEP[self.missed_side]
            x, y = CENTER[0] + dx * 62, CENTER[1] + dy * 56
            for sx in (-1, 1):
                pygame.draw.line(layer, WRONG + (255,), (x - 6, y - 6 * sx), (x + 6, y + 6 * sx), 3)
        for i in range(clones.MAX_MISSES + 1):  # misses left
            used = i >= clones.MAX_MISSES + 1 - self.misses
            pygame.draw.circle(layer, ((70, 80, 70) if used else LIT) + (255,), (w - 110 + i * 12, 40), 4)
        if self.hurt:
            red = pygame.Surface((w, h), pygame.SRCALPHA)
            red.fill((255, 60, 60, round(150 * self.hurt)))
            layer.blit(red, (0, 0))
        layer.set_alpha(round(255 * fade))
        canvas.blit(layer, (0, 0))

    def _draw_cage(self, layer: pygame.Surface) -> None:
        """A ring round the answerer; each vine that reached it wraps a
        third of the way round (the third closes it: "Caged!")."""
        ring = pygame.Rect(0, 0, 92, 92)
        ring.center = CENTER
        pygame.draw.ellipse(layer, (50, 86, 44, 255), ring, 2)
        r = ring.w / 2
        for k in range(min(self.misses, clones.MAX_MISSES + 1)):
            start = -math.pi / 2 + k * 2 * math.pi / 3
            arc = [(CENTER[0] + math.cos(start + a / 16 * 2 * math.pi / 3) * r,
                    CENTER[1] + math.sin(start + a / 16 * 2 * math.pi / 3) * r) for a in range(17)]
            pygame.draw.lines(layer, VINE_DARK + (255,), False, arc, 8)
            pygame.draw.lines(layer, VINE + (255,), False, arc, 5)
            for a in range(1, 16, 2):  # thorns pointing in
                x, y = arc[a]
                dx, dy = CENTER[0] - x, CENTER[1] - y
                n = math.hypot(dx, dy)
                pygame.draw.line(layer, THORN + (255,), (x, y), (x + dx / n * 8, y + dy / n * 8), 2)

    def _draw_vine(self, layer: pygame.Surface, v: Vine) -> None:
        if v.grown <= 0:
            return
        points = self._points(v, (layer.get_width(), self.field_h))
        width = 8 if v.cuts > 1 else 5
        pygame.draw.lines(layer, VINE_DARK + (255,), False, points, width + 2)
        pygame.draw.lines(layer, (VINE_DARK if v.state == "caught" else VINE) + (255,), False, points, width)
        pygame.draw.lines(layer, VINE_LIGHT + (255,), False, [(x, y - 1) for x, y in points], 1)
        for k in range(1, len(points) - 1, 2):  # thorns, either side in turn
            (x0, y0), (x1, y1) = points[k - 1], points[k + 1]
            lx, ly = x1 - x0, y1 - y0
            n = math.hypot(lx, ly) or 1
            nx, ny = -ly / n, lx / n
            side = 1 if k % 4 == 1 else -1
            x, y = points[k]
            base = width / 2
            pygame.draw.polygon(layer, THORN + (255,), [
                (x + nx * side * base - lx / n * 2, y + ny * side * base - ly / n * 2),
                (x + nx * side * base + lx / n * 2, y + ny * side * base + ly / n * 2),
                (x + nx * side * (base + 5) + lx / n * 3, y + ny * side * (base + 5) + ly / n * 3)])
        tx, ty = points[-1]
        pygame.draw.circle(layer, (170, 60, 90, 255), (round(tx), round(ty)), width // 2 + 2)  # its bud

    def _draw_health(self, layer: pygame.Surface, v: Vine) -> None:
        """Cuts `v` still needs, over its tip: an orb each (like the misses'
        orbs), the ones already cut grey; red once it's close."""
        tx, ty = self._tip(v)
        x, y = (tx, ty - 16) if v.side in ("left", "right") else (tx + 18, ty)  # (beside the tip, off the vine)
        total = clones.THICK_CUTS if v.thick else 1
        color = WRONG if v.grown > 0.7 else LIT
        left = x - (total - 1) * 6
        pygame.draw.rect(layer, (10, 14, 10, 255), (left - 7, y - 6, (total - 1) * 12 + 14, 12), border_radius=6)
        for k in range(total):
            pygame.draw.circle(layer, (color if k < v.cuts else (70, 80, 70)) + (255,), (round(left + k * 12), round(y)), 4)

    def _draw_fallen(self, layer: pygame.Surface, v: Vine) -> None:
        """A cut vine: its pieces dropping and fading."""
        points = self._points(v, (layer.get_width(), self.field_h))
        f = v.timer / FALL_TIME
        alpha = round(255 * (1 - f))
        drop = 60 * f * f
        pieces = [points[i:i + 4] for i in range(0, len(points) - 3, 3)]
        for k, piece in enumerate(pieces):
            spread = (k - len(pieces) / 2) * 3 * f
            moved = [(x + spread, y + drop + k % 2 * 4 * f) for x, y in piece]
            pygame.draw.lines(layer, VINE + (alpha,), False, moved, 4)

    def draw_overlay(self, window: pygame.Surface) -> None:
        hint = "Arrow keys: cut the vine on that side (or tap that side)"
        if self.phase == "ready":
            text, color = f"Vines! Cut each before it reaches {self.name}", LIT
        elif self.phase == "play":
            text, color = ("Nothing there!", WRONG) if self.whiff else (hint, ui.WHITE)
        else:
            text, color = ("Cut free!", LIT) if self.success else ("Caged!", WRONG)
        if text and self._fade > 0.3:
            ui.text(window, text, (320, 14), color, size=24 if text != hint else 20, align="center")
        if self.phase == "ready" and self._fade > 0.3:
            ui.text(window, hint, (320, 40), ui.WHITE, size=20, align="center")
        if self.phase == "play":
            ui.text(window, f"{self.cut}/{self.count}", (640 - 120, 33), ui.WHITE, size=20, align="right")
