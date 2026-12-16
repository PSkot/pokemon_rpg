"""Victory Road's last room, the Crystal Heart (`Room.puzzle` with ">": one
stretch of the room per puzzle, in order). The room is pitch dark (Flash)
all through; between the way in and the boss's arena it is cut into equal
stretches (`spans`), and each of the road's hazards holds one of them:
thorn walls to Cut, then the crumbling ceiling (Strength), then a flooded
basin (`flood`, Surf) with surges, then the chasm's gaps to glide (Fly).
Each puzzle's class takes its stretch (`span`) and only acts there.

Crystals grow along the floor (`Crystals`): in the dark they glow, so the
cave's shape shows beyond Flash's light, and they pulse brighter with each
of Mewtwo's psychic pulses.
"""

from __future__ import annotations

import math
import random

import pygame

from .. import settings
from ..world import tileset
from ..world.level import EMPTY, PLATFORM, ROWS, SOLID, TILE, WATER, Level

START, END_GAP = 14, 10   # tiles: the first stretch starts this far in; the last ends this far before the boss
EDGE = 3                  # flat columns at each side of the basin
OPEN = (6, 10)            # tiles of open water between ...
ISLAND = (2, 5)           # ... islands this wide ...
RISE = (1, 2)             # ... standing this many tiles over the water
CRYSTALS_EVERY = (7, 13)  # tiles between crystal clusters
CRYSTAL_ART = "crystal_cluster"  # (a strip of square clusters, picked at random)
GLOW = (150, 200, 255)    # a crystal's light
PULSE_TIME = 1.2          # s a psychic pulse brightens them


def spans(level: Level, n: int) -> list[tuple[float, float]]:
    """`n` equal stretches (px) between the way in and the boss's arena."""
    boss_x = level.boss.x if level.boss else level.width - 8 * TILE
    first, last = START * TILE, boss_x - END_GAP * TILE
    step = (last - first) / n
    return [(first + i * step, first + (i + 1) * step) for i in range(n)]


def within(span: tuple[float, float] | None, x: float) -> bool:
    return span is None or span[0] <= x <= span[1]


def flood(level: Level, span: tuple[float, float], rng: random.Random, avoid: list[float]) -> None:
    """Sink a stretch of the room into a basin of water a tile below the
    ground before it, with islands and rocks standing out of it; the
    ground either side levelled. Wild groups there move onto its surface
    (or an island). `avoid`: x's (stairs) to leave alone."""
    c0, c1 = round(span[0] / TILE) + EDGE, round(span[1] / TILE) - EDGE
    if any(c0 - EDGE <= x / TILE <= c1 + EDGE for x in avoid) or c1 - c0 < 12:
        return
    shore = level.surface[c0 - EDGE - 1]
    for col in list(range(c0 - EDGE, c0)) + list(range(c1, c1 + EDGE)):
        _set(level, col, shore, SOLID)
    sea = shore + 1  # (the water's surface row: a tile down)
    col, open_water = c0, True
    while col < c1:
        n = rng.randint(*OPEN) if open_water else rng.randint(*ISLAND)
        n = min(n, c1 - col) if open_water or c1 - col - n >= 4 else c1 - col
        for c in range(col, col + n):
            if open_water:
                _set(level, c, sea, WATER)
            else:
                _set(level, c, sea - rng.randint(*RISE) if c == col else level.surface[col], SOLID)
        col += n
        open_water = not open_water
    col = c1 + EDGE  # (the ground on past it eased to steps of 2 at most)
    while col < level.cols and abs(level.surface[col] - level.surface[col - 1]) > 2:
        prev = level.surface[col - 1]
        _set(level, col, max(prev - 2, min(prev + 2, level.surface[col])), SOLID)
        col += 1
    for row, a, b in list(level.platforms):  # (no ledges left hanging low over it)
        if a <= c1 and c0 <= b and row > sea - 4:
            for c in range(a, b + 1):
                if level.grid[row][c] == PLATFORM:
                    level.grid[row][c] = EMPTY
            level.platforms.remove((row, a, b))
    for spawn in level.spawns:
        if c0 - EDGE <= spawn.x / TILE <= c1 + EDGE:
            spawn.feet_y = level.ground_y(spawn.x)


def _set(level: Level, col: int, row: int, fill: str) -> None:
    """Column `col`'s ground (or water) from `row` down; open air above it
    (down to the ceiling)."""
    top = min(row, level.surface[col])
    for r in range(top, ROWS):
        level.grid[r][col] = fill if r >= row else EMPTY
    level.surface[col] = row


class Crystals:
    """Glowing crystal clusters along the floor (props/crystal_cluster.png:
    a strip of square sprites, one picked for each)."""

    def __init__(self, level: Level, avoid: list[float]):
        self.level = level
        rng = random.Random(level.seed * 31 + 7)
        self.spots: list[tuple[float, float, bool, float, int]] = []  # (x, ground y, flipped, phase, which)
        col = rng.randint(4, 9)
        while col < level.cols - 4:
            x = col * TILE + rng.uniform(2, TILE - 2)
            if level.surface[col] < ROWS and level.grid[level.surface[col]][col] == SOLID and all(abs(x - a) > 3 * TILE for a in avoid):
                self.spots.append((x, level.ground_y(x), rng.random() < 0.5, rng.uniform(0, math.tau),
                                   rng.randrange(1000)))
            col += rng.randint(*CRYSTALS_EVERY)
        self.pulse = 0.0
        self._art: list[pygame.Surface] = []

    def art(self, which: int, flip: bool) -> pygame.Surface:
        if not self._art:
            strip = tileset.prop(CRYSTAL_ART)
            size = strip.get_height()
            self._art = [strip.subsurface((i * size, 0, size, size)) for i in range(strip.get_width() // size)]
        art = self._art[which % len(self._art)]
        return pygame.transform.flip(art, True, False) if flip else art

    def update(self, dt: float, pulsed: bool) -> None:
        self.pulse = PULSE_TIME if pulsed else max(0.0, self.pulse - dt)

    def _visible(self, camera: float):
        w = settings.LOGICAL_SIZE[0]
        return [s for s in self.spots if camera - 40 < s[0] < camera + w + 40]

    def draw(self, layer: pygame.Surface, camera: float) -> None:
        for x, ground, flip, _, which in self._visible(camera):
            art = self.art(which, flip)
            layer.blit(art, (round(x - art.get_width() / 2), round(ground - art.get_height() + 2)))

    def draw_glow(self, surface: pygame.Surface, camera: float, t: float) -> None:
        """In the dark: each cluster glows, a soft halo round it; brighter
        while a psychic pulse rolls through."""
        boost = self.pulse / PULSE_TIME
        for x, ground, flip, phase, which in self._visible(camera):
            k = 0.55 + 0.25 * math.sin(t * 1.7 + phase) + 0.45 * boost
            sx = x - camera
            art = self.art(which, flip).copy()
            art.fill((255, 255, 255, round(min(255, 200 * k))), special_flags=pygame.BLEND_RGBA_MULT)
            for r, a in ((30, 26), (20, 40), (11, 60)):
                halo = pygame.Surface((2 * r, r), pygame.SRCALPHA)
                pygame.draw.ellipse(halo, GLOW + (round(min(255, a * k)),), halo.get_rect())
                surface.blit(halo, (round(sx - r), round(ground - r * 0.9)))
            surface.blit(art, (round(sx - art.get_width() / 2), round(ground - art.get_height() + 2)))
