"""The Pokémon Mansion's statues and gates (`Room.puzzle` "statues"; the
layouts and rules are world/mansion.py's).

A gate is a column of SOLID tiles, carved in after the room's tiles are
drawn, so it's drawn here: iron bars with a red or blue lamp over them,
raised into the ceiling while open. A statue (`props/mansion_statue.png`)
is a switch: Up there swaps every gate in the house; its eyes glow the
colour of the gates that are open. A journal (`props/mansion_journal.png`)
is a page of the scientists' diary.
"""

from __future__ import annotations

import math

import pygame

from ..world import tileset
from ..world.level import EMPTY, SOLID, TILE, Level, stair_col
from ..world.mansion import BLUE, RED, Layout, is_open

REACH = 14  # px: standing within this of a statue or journal is standing at it
LAMP = {RED: (236, 70, 60), BLUE: (70, 130, 240)}
BAR, BAR_DARK, BAR_LIGHT = (70, 66, 72), (40, 36, 42), (130, 124, 132)
TOAST_TIME = 2.8


class StatueHouse:
    def __init__(self, level: Level, layout: Layout, blue: bool):
        self.level, self.layout = level, layout
        cols = level.cols
        self.gates = [(stair_col(at, cols), color) for at, color in layout.gates]
        self.statues = [stair_col(at, cols) * TILE + TILE / 2 for at in layout.statues]
        self.journals = [(stair_col(at, cols) * TILE + TILE / 2, page) for at, page in layout.journals]
        # Each gate's column as the room was laid out (what an open gate leaves).
        self._was = {col: [row[col] for row in level.grid] for col, _ in self.gates}
        self.toast, self.toast_t = "", 0.0
        self.blue = blue
        self._apply()

    def _apply(self) -> None:
        for col, color in self.gates:
            for row, cell in enumerate(self._was[col]):
                self.level.grid[row][col] = cell if is_open(color, self.blue) else SOLID

    def flip(self) -> list[str]:
        """Throw the switch: every gate swaps. What happens, in lines."""
        self.blue = not self.blue
        self._apply()
        now, shut = (BLUE, RED) if self.blue else (RED, BLUE)
        self.toast, self.toast_t = f"Clank! The {now} gates open... the {shut} ones slam shut.", TOAST_TIME
        return ["A secret switch is hidden in the statue's base! You press it.",
                f"Somewhere in the Mansion, iron gates grind and clank. The {now} gates are open now, and the "
                f"{shut} ones shut."]

    def update(self, dt: float) -> None:
        self.toast_t = max(0.0, self.toast_t - dt)

    def statue_at(self, x: float) -> float | None:
        return next((sx for sx in self.statues if abs(x - sx) < REACH), None)

    def journal_at(self, x: float) -> tuple[float, tuple[str, ...]] | None:
        return next(((jx, page) for jx, page in self.journals if abs(x - jx) < REACH), None)

    def gate_x(self, col: int) -> float:
        return col * TILE

    def draw(self, layer: pygame.Surface, t: float) -> None:
        lit = BLUE if self.blue else RED
        for x in self.statues:
            ground = round(self.level.ground_y(x))
            box = tileset.draw_prop(layer, "mansion_statue", round(x), ground)
            glow = 0.6 + 0.4 * math.sin(t * 3 + x)
            color = tuple(round(c * glow + 255 * (1 - glow) * 0.3) for c in LAMP[lit])
            eye_y = box.top + box.h // 5
            for dx in (-2, 2):  # its eyes, the colour of the open gates
                pygame.draw.rect(layer, color, (round(x) + dx - 1, eye_y, 2, 2))
        for x, _ in self.journals:
            tileset.draw_prop(layer, "mansion_journal", round(x), round(self.level.ground_y(x)))
        for col, color in self.gates:
            self._draw_gate(layer, col, color, t)

    def _draw_gate(self, layer: pygame.Surface, col: int, color: str, t: float) -> None:
        """Iron posts each side, bars between (down to the floor while shut,
        raised into the ceiling while open), and a lamp of the gate's colour
        on each post at eye level: lit while open, dim while shut."""
        was = self._was[col]
        top = next(row for row in range(len(was)) if was[row] == EMPTY) * TILE  # under the ceiling
        floor = next(row for row in range(len(was) - 1, -1, -1) if was[row] == EMPTY) * TILE + TILE
        x = col * TILE
        open_ = is_open(color, self.blue)
        lamp = LAMP[color]
        for px in (x - 4, x + TILE):  # the posts
            pygame.draw.rect(layer, BAR_DARK, (px, top, 4, floor - top))
            pygame.draw.rect(layer, BAR_LIGHT, (px + 1, top, 1, floor - top))
        low = top + 18 if open_ else floor  # the bars' lower end
        for bx in range(x + 2, x + TILE - 1, 4):
            pygame.draw.rect(layer, BAR, (bx, top, 2, low - top - 3))
            pygame.draw.rect(layer, BAR_LIGHT, (bx, top, 1, low - top - 3))
            pygame.draw.polygon(layer, BAR_DARK, [(bx - 1, low - 4), (bx + 2, low - 4), (bx + 1, low)])
        for y in range(top + 8, low - 8, 40):  # cross bars, painted the gate's colour
            pygame.draw.rect(layer, BAR_DARK, (x, y, TILE, 4))
            pygame.draw.rect(layer, tuple(c // 2 + 30 for c in lamp), (x, y + 1, TILE, 2))
        glow = 1.0 if open_ else 0.3
        pulse = 0.85 + 0.15 * math.sin(t * 3 + col) if open_ else 1.0
        y = floor - 46
        for px in (x - 2, x + TILE + 2):  # the lamps
            if open_:
                halo = pygame.Surface((28, 28), pygame.SRCALPHA)
                pygame.draw.circle(halo, (*lamp, round(70 * pulse)), (14, 14), 13)
                layer.blit(halo, (px - 14, y - 14))
            pygame.draw.circle(layer, BAR_DARK, (px, y), 5)
            pygame.draw.circle(layer, tuple(round(c * glow * pulse) for c in lamp), (px, y), 4)
            if open_:
                pygame.draw.rect(layer, (255, 255, 255), (px - 2, y - 2, 2, 2))
