"""Victory Road's Thornwood Hollow (`Room.puzzle` "thorns", the Cut room):
walls of thorny vines from the floor to the ceiling bar the way (solid
columns carved into the map). Up beside one cuts it down with Cut (HM01,
with the Cascade Badge); but the thorns are the replicas' own, fed by
Mewtwo's power, and grow back after `REGROW` seconds. While they creep back
(`CREEP`) they sting whoever is in them (`STING_SHARE` of each party
member's max HP, never knocking one out) and push them out to the nearer
side; then the wall is whole again. Cut, then go.
"""

from __future__ import annotations

import math
import random

import pygame

from ..dev import DEV
from ..world.level import EMPTY, PLATFORM, SOLID, TILE, Level
from ..world.player import HITBOX_H, HITBOX_HALF_W

WALLS = 4             # along the room, between its first spot and the boss
WIDTH = 2             # tiles
KEEP_CLEAR = 4        # tiles from a stair or a wild group's spot
REGROW = 8.0          # seconds a cut wall stays down ...
CREEP = 1.0           # ... then this long creeping back (it stings)
STING_SHARE = 0.04    # of each party member's max HP a sting takes (leaving at least 1)
STING_PUSH = 6        # px past the wall's edge the player is pushed out to
REACH = 10            # px from the wall's side Up still cuts it
TOAST_TIME = 2.4
CUT_ITEM = "HM01 Cut"
STEM = (44, 84, 42)
STEM_DARK = (26, 52, 28)
LEAF = (78, 132, 60)
THORN = (196, 184, 128)
BUD = (190, 120, 240)
BUD_DARK = (120, 64, 176)
BUDS = 10  # glowing buds per wall, in the dark


def hitbox(player) -> pygame.Rect:
    return pygame.Rect(round(player.x - HITBOX_HALF_W), round(player.feet_y - HITBOX_H), 2 * HITBOX_HALF_W, HITBOX_H)


class Wall:
    def __init__(self, col: int, top: int, bottom: int):
        self.col, self.top, self.bottom = col, top, bottom  # its columns from `col`; rows top..bottom-1
        self.state = "grown"   # "grown", "cut" or "creeping"
        self.timer = 0.0       # seconds left of "cut" or "creeping"
        self.cells: list[tuple[int, int, str]] = []  # what was there before it was carved in
        self.stung = False     # (one sting per creep)

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(self.col * TILE, self.top * TILE, WIDTH * TILE, (self.bottom - self.top) * TILE)

    @property
    def x(self) -> float:
        return (self.col + WIDTH / 2) * TILE


class ThornWalls:
    def __init__(self, level: Level, avoid: list[float], span: tuple[float, float] | None = None):
        """`avoid`: x's to keep clear of (stairs, wild groups); `span`: the
        stretch they grow in (the Crystal Heart's), else the whole room."""
        self.level = level
        boss_x = level.boss.x if level.boss else level.width - 8 * TILE
        first, last = span or (14 * TILE, boss_x - 8 * TILE)
        self.walls: list[Wall] = []
        for i in range(WALLS):
            want = round((first + (last - first) * (i + 0.5) / WALLS) / TILE)
            col = min(range(want - 6, want + 7), key=lambda c: (not self._clear(c, avoid), abs(c - want)))
            if not self._clear(col, avoid):
                continue
            ground = min(level.surface[col], level.surface[col + 1])
            top = 0
            while top < ground and (level.grid[top][col] == SOLID or level.grid[top][col + 1] == SOLID):
                top += 1
            wall = Wall(col, top, ground)
            self.walls.append(wall)
            self._carve(wall)
        self.toast, self.toast_t = "", 0.0
        self.flash = 0.0  # (a sting: the screen flashes)
        self.leaves: list[list[float]] = []  # [x, y, vx, vy, life] falling from a cut
        self.rng = random.Random(level.seed)

    def _clear(self, col: int, avoid: list[float]) -> bool:
        if not 2 < col < self.level.cols - 3:
            return False
        return all(abs(col + WIDTH / 2 - x / TILE) > KEEP_CLEAR for x in avoid)

    def _carve(self, wall: Wall) -> None:
        wall.cells = []
        for row in range(wall.top, wall.bottom):
            for col in range(wall.col, wall.col + WIDTH):
                tile = self.level.grid[row][col]
                if tile in (EMPTY, PLATFORM):
                    wall.cells.append((row, col, tile))
                    self.level.grid[row][col] = SOLID

    def _uncarve(self, wall: Wall) -> None:
        for row, col, tile in wall.cells:
            self.level.grid[row][col] = tile
        wall.cells = []

    # ------------------------------------------------------------- update

    def wall_at(self, player) -> Wall | None:
        """The grown wall the player stands right beside (Up cuts it)."""
        left, right = player.x - HITBOX_HALF_W, player.x + HITBOX_HALF_W
        for wall in self.walls:
            r = wall.rect
            if wall.state == "grown" and r.left - REACH <= right and left <= r.right + REACH and \
                    r.top < player.feet_y <= r.bottom + 1:
                return wall
        return None

    def cut(self, wall: Wall, has_cut: bool, party) -> None:
        if not has_cut and not DEV.open_doors:
            self._say("Thorny vines bar the way. Cut could get through them.")
            return
        from ..mechanics.clones import can_use
        cutter = next((m for m in party if m.alive and can_use(m.species, "cut")), party[0])
        self._uncarve(wall)
        wall.state, wall.timer = "cut", REGROW
        for _ in range(26):
            r = wall.rect
            self.leaves.append([self.rng.uniform(r.left, r.right), self.rng.uniform(r.top, r.bottom),
                                self.rng.uniform(-40, 40), self.rng.uniform(-60, 0), self.rng.uniform(0.6, 1.3)])
        self._say(f"{cutter.name} used Cut! The thorns fall away... but they're already stirring.")

    def update(self, dt: float, player, party) -> None:
        self.toast_t = max(0.0, self.toast_t - dt)
        self.flash = max(0.0, self.flash - dt)
        body = hitbox(player)
        for wall in self.walls:
            if wall.state == "grown":
                continue
            wall.timer -= dt
            if wall.state == "cut" and wall.timer <= 0:
                wall.state, wall.timer = "creeping", CREEP
            elif wall.state == "creeping":
                if wall.rect.colliderect(body) and not wall.stung:
                    wall.stung = True
                    self._sting(party)
                if wall.timer <= 0:
                    if wall.rect.colliderect(body):  # (out to the nearer side, first)
                        r = wall.rect
                        player.x = (r.left - HITBOX_HALF_W - STING_PUSH) if player.x < r.centerx else (r.right + HITBOX_HALF_W + STING_PUSH)
                        player.feet_y = self.level.ground_y(player.x)
                    wall.state = "grown"
                    wall.stung = False
                    self._carve(wall)
        for leaf in self.leaves:
            leaf[0] += leaf[2] * dt + math.sin(leaf[4] * 9) * 0.4
            leaf[1] += leaf[3] * dt
            leaf[3] = min(50.0, leaf[3] + 160 * dt)
            leaf[4] -= dt
        self.leaves = [leaf for leaf in self.leaves if leaf[4] > 0]

    def _sting(self, party) -> None:
        self.flash = 0.3
        if DEV.god_mode:
            self._say("The thorns grow back around you, but can't pierce your team!")
            return
        for m in party:
            if m.alive:
                m.hp = max(1, m.hp - max(1, round(m.max_hp * STING_SHARE)))
        self._say("The thorns grow back around you! Your team is stung!")

    def _say(self, text: str) -> None:
        self.toast, self.toast_t = text, TOAST_TIME

    # --------------------------------------------------------------- draw

    def draw(self, layer: pygame.Surface, t: float) -> None:
        for i, wall in enumerate(self.walls):
            r = wall.rect
            if wall.state == "grown":
                _draw_thicket(layer, r, 1.0, t, i)
            elif wall.state == "creeping":
                _draw_thicket(layer, r, 1 - max(0.0, wall.timer) / CREEP, t, i, creeping=True)
            else:  # stumps at the floor and ceiling, twitching as they get ready to grow back
                stir = 1 - wall.timer / REGROW
                _draw_thicket(layer, r, 0.08 + 0.1 * stir, t * (1 + 3 * stir), i)
        for x, y, _, _, life in self.leaves:
            layer.fill(LEAF + (round(255 * min(1.0, life * 2)),), (round(x), round(y), 2, 2))

    def draw_glow(self, surface: pygame.Surface, camera: float, t: float) -> None:
        """The walls' violet buds glowing on the screen (over a dark map: the
        Blackthorn Warren), so a wall shows beyond Flash's light."""
        for i, wall in enumerate(self.walls):
            r = wall.rect.move(-round(camera), 0)
            if r.right < 0 or r.left > surface.get_width():
                continue
            grown = (1.0 if wall.state == "grown" else 1 - max(0.0, wall.timer) / CREEP
                     if wall.state == "creeping" else 0.1)
            rng = random.Random(i * 131)
            for k in range(BUDS):
                end, sign = (r.bottom, -1) if k % 2 else (r.top, 1)
                x = r.left + rng.uniform(0, r.w)
                y = end + sign * rng.uniform(0, r.h / 2) * grown
                pulse = 0.5 + 0.5 * math.sin(t * 2 + k * 1.7 + i)
                pygame.draw.circle(surface, BUD + (round(40 + 50 * pulse),), (round(x), round(y)), 4)
                pygame.draw.circle(surface, BUD + (round(140 + 100 * pulse),), (round(x), round(y)), 1 + round(pulse))


def _draw_thicket(layer: pygame.Surface, r: pygame.Rect, grown: float, t: float, seed: int,
                  creeping: bool = False) -> None:
    """A wall of thorny vines in `r`: grown from the floor and the ceiling
    towards the middle, `grown` of the way (1: they meet). A dark tangle
    behind, twisting strands over it, thorns, leaves and violet buds."""
    rng = random.Random(seed * 977)
    half = r.h / 2 * grown
    speed = 3.0 if creeping else 0.8
    for end, sign in ((r.bottom, -1), (r.top, 1)):  # the tangle: a jagged dark mass
        pts = []
        steps = max(2, int(half / 6))
        for j in range(steps + 1):
            d = half * j / steps
            pts.append((r.left - 3 + rng.uniform(0, 4) + math.sin(t * speed + j) * 1.2, end + sign * d))
        for j in range(steps, -1, -1):
            d = half * j / steps
            pts.append((r.right + 3 - rng.uniform(0, 4) + math.sin(t * speed + j + 2) * 1.2, end + sign * d))
        if len(pts) > 2:
            pygame.draw.polygon(layer, (20, 36, 22), pts)
    for k in range(9):  # strands, twisting about each other
        x0 = r.left - 2 + k * (r.w + 4) / 8
        phase = rng.uniform(0, math.tau)
        amp = rng.uniform(3, 6)
        for end, sign in ((r.bottom, -1), (r.top, 1)):
            pts = []
            steps = max(2, int(half / 4))
            for j in range(steps + 1):
                d = half * j / steps
                sway = math.sin(d * 0.08 + phase + t * speed) * amp
                pts.append((x0 + sway, end + sign * d))
            pygame.draw.lines(layer, STEM_DARK, False, [(x + 1, y + 1) for x, y in pts], 3)
            pygame.draw.lines(layer, STEM, False, pts, 2)
            for j, (x, y) in enumerate(pts):
                if j % 2:
                    side = 1 if (j + k) % 4 < 2 else -1
                    pygame.draw.line(layer, THORN, (x + side, y), (x + 4 * side, y - 2 * sign))  # a thorn
                if (j + k) % 5 == 3:
                    layer.fill(LEAF, (round(x) - 3, round(y), 4, 2))
                    layer.fill(STEM, (round(x) - 3, round(y) + 2, 4, 1))
                if (j * 7 + k * 3) % 23 == 0 and 0 < j < len(pts) - 1:  # a bud along it
                    pygame.draw.circle(layer, BUD_DARK, (round(x), round(y)), 2)
                    layer.fill(BUD, (round(x) - 1, round(y) - 1, 2, 2))
            if pts and (k + (sign > 0)) % 3 == 0:  # a violet bud at the tip
                x, y = pts[-1]
                glow = 0.5 + 0.5 * math.sin(t * 2 + k)
                pygame.draw.circle(layer, BUD_DARK, (round(x), round(y)), 4)
                pygame.draw.circle(layer, BUD, (round(x) - 1, round(y) - 1), 2 + round(glow))
