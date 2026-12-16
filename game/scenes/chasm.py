"""Victory Road's Windswept Chasm (`Room.puzzle` "chasm", the Fly room):
a broken ridge open to the sky, its ground split by gaps far too wide to
jump (`GAPS`, carved out of the map before its tiles are drawn). With a
Flying Pokémon in the party (the room's ladder needs one), holding Jump
while falling glides: the bird carries the player down slowly
(`GLIDE_FALL`), far enough to cross. Gusts blow back towards the way in
(`GUST`, while off the ground), warned of a second before; one comes every
`GUST_GAP` seconds and with each psychic pulse. Falling into the chasm,
the bird catches the player and brings them back to the last ground
stood on, the party shaken (`FALL_SHARE` of each member's max HP, leaving
at least 1).
"""

from __future__ import annotations

import math
import random

import pygame

from .. import settings
from ..dev import DEV
from ..world.level import EMPTY, PLATFORM, ROWS, SOLID, TILE, Level
from ..world.player import GRAVITY

GAPS = 4               # along the room, between its first spot and the boss
GAP_TILES = (8, 11)    # a gap's width (a running jump crosses ~5; a running glide ~13, walking ~5)
KEEP_CLEAR = 3         # tiles from a stair or a Poké Ball; packs in the way move this far from its edge
RISE, DROP = 0, 2      # rows the ground past a gap may be higher, or lower, than before it
RUN_UP = 3             # flat columns either side of a gap (levelled)
GLIDE_FALL = 45        # px/s: the most a glider falls
GUST_GAP = (5.0, 7.0)  # seconds between gusts ...
FIRST = 4.0            # ... the first this long after arriving
PULSE_QUIET = 2.0      # a pulse brings a gust unless one came this recently
WARN = 1.0             # seconds of warning (the wind rising) ...
BLOW = 1.6             # ... then this long blowing
GUST = 110             # px/s a gust pushes the player back (left) while off the ground
FALL_SHARE = 0.05      # of each party member's max HP a fall takes (leaving at least 1)
TOAST_TIME = 2.4
CLOUD = (232, 240, 250)
HAZE = (190, 214, 238)
STREAK = (240, 248, 255)


LIP_GLOW = (200, 180, 255)  # a gap's lips and motes, glowing in the dark
MOTES = 8


class Gap:
    def __init__(self, col: int, width: int):
        self.col, self.width = col, width

    @property
    def left(self) -> float:
        return self.col * TILE

    @property
    def right(self) -> float:
        return (self.col + self.width) * TILE


class WindChasm:
    def __init__(self, level: Level, avoid: list[float], rng: random.Random,
                 span: tuple[float, float] | None = None):
        """`avoid`: x's to keep clear of (stairs, Poké Balls, chests). Made
        before the map's Pokémon are placed: its wild groups in the way
        move to the nearer edge (`_move_spawns`). `span`: the stretch it
        splits (the Crystal Heart's; gusts only blow there), else the whole
        room."""
        self.level, self.rng = level, rng
        boss_x = level.boss.x if level.boss else level.width - 8 * TILE
        first, last = 14, round(boss_x / TILE) - 12
        self.span = span or (0.0, float(level.width))
        if span:
            first, last = round(span[0] / TILE) + 2, round(span[1] / TILE) - 2
        self.gaps: list[Gap] = []
        for i in range(GAPS):
            width = rng.randint(*GAP_TILES)
            want = round(first + (last - first) * (i + 0.5) / GAPS - width / 2)
            fits = [c for c in range(want - 8, want + 9) if self._fits(c, width, avoid)]
            if fits:
                gap = Gap(min(fits, key=lambda c: abs(c - want)), width)
                self.gaps.append(gap)
                self._carve(gap)
        self._move_spawns()
        self.safe_x = level.start_x
        self.wait, self.since = FIRST, 99.0
        self.warn = self.blow = 0.0   # seconds left of the wind rising, then of the gust
        self.gliding = False
        self.toast, self.toast_t = "", 0.0
        self.streaks = [[rng.uniform(0, settings.LOGICAL_SIZE[0]), rng.uniform(40, 330), rng.uniform(10, 30),
                         rng.uniform(0.7, 1.4)] for _ in range(40)]
        self.clouds = [(rng.uniform(0, level.width), rng.uniform(0, 26), rng.uniform(14, 30), rng.uniform(4, 10))
                       for _ in range(level.cols // 2)]
        if level.theme.ceiling:  # (under a cave's roof, no clouds down there)
            self.clouds = []

    def _fits(self, col: int, width: int, avoid: list[float]) -> bool:
        level = self.level
        if col < 8 or col + width > level.cols - 9:
            return False
        if any(g.col - 6 < col + width and col < g.col + g.width + 6 for g in self.gaps):
            return False
        return all(not col - KEEP_CLEAR <= x / TILE <= col + width + KEEP_CLEAR for x in avoid)

    def _carve(self, gap: Gap) -> None:
        level = self.level
        # Level the ground: RUN_UP flat columns to take off from, as many to
        # land on (no higher, at most DROP rows lower).
        take_off = level.surface[gap.col - 1]
        land = min(max(level.surface[gap.col + gap.width], take_off + RISE), take_off + DROP)
        for col in range(gap.col - RUN_UP, gap.col):
            self._set_ground(col, take_off)
        for col in range(gap.col + gap.width, gap.col + gap.width + RUN_UP):
            self._set_ground(col, land)
        for col in range(gap.col, gap.col + gap.width):
            for row in range(ROWS):
                if level.grid[row][col] != EMPTY and row >= level.surface[col] - 1:
                    level.grid[row][col] = EMPTY
            level.surface[col] = ROWS
        for row, a, b in list(level.platforms):  # (no stepping stones over it)
            if a <= gap.col + gap.width and gap.col - 1 <= b:
                for col in range(a, b + 1):
                    if level.grid[row][col] == PLATFORM:
                        level.grid[row][col] = EMPTY
                level.platforms.remove((row, a, b))

    def _set_ground(self, col: int, row: int) -> None:
        level = self.level
        for r in range(min(row, level.surface[col]), ROWS):
            level.grid[r][col] = SOLID if r >= row else EMPTY
        level.surface[col] = row

    def _move_spawns(self) -> None:
        """Wild groups in a gap's way to its nearer edge; one that lands next
        to another group is left out (there are plenty)."""
        level = self.level
        kept = []
        for spawn in level.spawns:
            for g in self.gaps:
                if g.left - KEEP_CLEAR * TILE < spawn.x < g.right + KEEP_CLEAR * TILE:
                    left, right = g.left - KEEP_CLEAR * TILE + TILE / 2, g.right + KEEP_CLEAR * TILE - TILE / 2
                    spawn.x = left if spawn.x - left < right - spawn.x else right
                    spawn.feet_y = level.ground_y(spawn.x)
            if all(abs(spawn.x - other.x) > 4 * TILE for other in kept):
                kept.append(spawn)
        level.spawns[:] = kept

    def in_gap(self, x: float) -> bool:
        return any(g.left <= x < g.right for g in self.gaps)

    # ------------------------------------------------------------- update

    def update(self, dt: float, player, party, holding: bool, flier, pulsed: bool = False) -> bool:
        """A frame; whether the player fell (then back to `safe_x`)."""
        self.toast_t = max(0.0, self.toast_t - dt)
        self.since += dt
        here = self.span[0] - 4 * TILE <= player.x <= self.span[1] + 4 * TILE
        self.wait -= dt if here else 0.0
        if here and not self.warn and not self.blow and (self.wait <= 0 or (pulsed and self.since > PULSE_QUIET)):
            self.warn, self.since = WARN, 0.0
            self.wait = self.rng.uniform(*GUST_GAP)
        if self.warn:
            self.warn = max(0.0, self.warn - dt)
            if not self.warn:
                self.blow = BLOW
        elif self.blow:
            self.blow = max(0.0, self.blow - dt)
            if not player.on_ground:
                self._push(player, -GUST * dt)
        self.gliding = bool(flier) and holding and not player.on_ground and player.vy > GLIDE_FALL / 2
        if self.gliding:  # (next frame's gravity added, it falls GLIDE_FALL)
            player.vy = min(player.vy, GLIDE_FALL - GRAVITY * dt)
        if player.on_ground and not self.in_gap(player.x) and player.feet_y < ROWS * TILE - 1:
            self.safe_x = player.x
        speed = (2.6 if self.blow else 1.0) * (1 + 0.3 * (self.warn > 0))
        w = settings.LOGICAL_SIZE[0]
        for s in self.streaks:
            s[0] = (s[0] - 260 * s[3] * speed * dt) % (w + 60)
        if player.feet_y >= ROWS * TILE - 2:  # (down the chasm)
            self._fell(party, flier)
            return True
        return False

    def _push(self, player, dx: float) -> None:
        from ..world.player import HITBOX_H, HITBOX_HALF_W
        x = player.x + dx
        if x - HITBOX_HALF_W > 0 and not self.level.hits_solid(x - HITBOX_HALF_W, player.feet_y - HITBOX_H,
                                                                x + HITBOX_HALF_W, player.feet_y - 0.5):
            player.x = x

    def _fell(self, party, flier) -> None:
        who = flier.name if flier else "You"
        if DEV.god_mode:
            self._say(f"{who} swoops down and carries you back up!" if flier else "You climb back up.")
            return
        for m in party:
            if m.alive:
                m.hp = max(1, m.hp - max(1, round(m.max_hp * FALL_SHARE)))
        self._say(f"{who} swoops down and carries you back up! Your team is shaken." if flier
                  else "You fall... and climb back up, battered.")

    def _say(self, text: str) -> None:
        self.toast, self.toast_t = text, TOAST_TIME

    # --------------------------------------------------------------- draw

    def draw_back(self, layer: pygame.Surface, t: float, camera: int) -> None:
        """Down the gaps: haze, and clouds drifting far below."""
        h = layer.get_height()
        w = settings.LOGICAL_SIZE[0]
        for g in self.gaps:
            if g.right < camera or g.left > camera + w:
                continue
            top = min(self.level.surface[g.col - 1], self.level.surface[g.col + g.width]) * TILE + 8
            haze = pygame.Surface((round(g.right - g.left), h - top), pygame.SRCALPHA)
            for y in range(haze.get_height()):
                haze.fill((*HAZE, min(200, round(y * 2.2))), (0, y, haze.get_width(), 1))
            layer.blit(haze, (g.left, top))
        for x0, dy, r, speed in self.clouds:
            x = (x0 - t * speed) % self.level.width
            if self.in_gap(x) and camera - 40 < x < camera + w + 40:
                y = h - 30 + dy
                for k in (-1, 0, 1):
                    pygame.draw.circle(layer, CLOUD, (round(x + k * r * 0.8), round(y - (k == 0) * r * 0.3)),
                                       round(r * (0.7 if k else 1)))

    def draw_glow(self, surface: pygame.Surface, camera: float, t: float) -> None:
        """In the dark (the Starless Rift): the gaps' lips glow faintly and
        motes ride the updraft, so a gap shows beyond Flash's light."""
        w = surface.get_width()
        for g in self.gaps:
            if g.right < camera - 20 or g.left > camera + w + 20:
                continue
            for col, side in ((g.col - 1, 1), (g.col + g.width, -1)):  # the lips, and a glow down the drop
                x = (col + (side > 0)) * TILE - round(camera)
                y = self.level.surface[col] * TILE
                pulse = 0.5 + 0.5 * math.sin(t * 2.5 + col)
                for k in range(12):
                    a = round((110 + 80 * pulse) * (1 - k / 12))
                    surface.fill(LIP_GLOW + (a,), (x - (side < 0) * 5, y + k * 6, 5, 6))
                surface.fill(LIP_GLOW + (round(170 + 85 * pulse),), (x - 14 if side > 0 else x, y - 2, 14, 3))
            for k in range(MOTES):  # motes rising out of the gap
                x = g.left + (k * 37.7) % (g.right - g.left) - camera
                rise = (t * (30 + k % 3 * 12) + k * 53) % 200
                y = surface.get_height() - rise
                surface.fill(LIP_GLOW + (round(140 * min(1.0, rise / 60) * (1 - rise / 200)),), (round(x), round(y), 2, 2))

    def draw_front(self, layer: pygame.Surface, player, t: float, camera: int) -> None:
        """The wind: streaks blowing left (a few as it rises, many in a
        gust), and the air rushing past a glider."""
        if self.warn or self.blow:
            n = len(self.streaks) if self.blow else round(len(self.streaks) * 0.3)
            for x, y, length, k in self.streaks[:n]:
                a = 200 if self.blow else 110
                line = pygame.Surface((round(length * (1.6 if self.blow else 1)), 1), pygame.SRCALPHA)
                line.fill((*STREAK, a))
                layer.blit(line, (camera + round(x) - 30, round(y)))
        if self.gliding:
            for k in range(3):
                y = player.feet_y - 30 + k * 9 + math.sin(t * 20 + k) * 2
                layer.fill(STREAK, (round(player.x - player.facing * (18 + k * 3)) - 6, round(y), 8, 1))
