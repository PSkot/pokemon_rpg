"""Digging at a glinting rock (world/fossils.py): a rock face of cells,
each 1-3 layers of rock deep, over what's buried there (a fossil, or a gem
and some materials). Each hit chips the rock and cracks the wall; when the
wall gives way, the dig is over, and only what's been laid bare is kept.

- **Pick:** one cell, one layer. A small crack.
- **Hammer:** a cell two layers, and the cells beside it one. A big crack.

Keys: arrows move, Space/Enter hits, Tab swaps the tool, Esc stops. Touch
or mouse: tap a cell to hit it, tap a tool to pick it.

`Dig` is the rules (no drawing: tools/check.py plays it), `DigScene` the
screen; `on_done(found)` gets the names of what was dug out, in full.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

import pygame

from .. import settings
from ..engine import ui
from ..engine.scene import Scene, Transition
from ..world import tileset
from ..world.level import TILE

COLS, ROWS = 13, 7
CELL = 22                      # px (logical)
WALL = 100                     # the wall's strength
COST = {"pick": 2, "hammer": 5}
W, H = settings.LOGICAL_SIZE
GRID = pygame.Rect((W - COLS * CELL) // 2, 72, COLS * CELL, ROWS * CELL)
TOOLS = {"pick": pygame.Rect(GRID.x - 70, GRID.y + 10, 56, 40),
         "hammer": pygame.Rect(GRID.x - 70, GRID.y + 60, 56, 40)}
ROCK = [(158, 150, 140), (120, 112, 104), (86, 79, 74)]  # grey stone, by layers left: 1, 2, 3
BED = (112, 78, 50)           # the soil under the rock, laid bare


@dataclass
class Buried:
    name: str                 # what it is: a fossil's name, a gem, or "<n> <material>"
    cells: list[tuple[int, int]]
    art: str = ""             # a fossil's icon (props/<art>.png); "" = drawn in code (a gem's colour)
    color: tuple = (255, 255, 255)

    def bare(self, depth) -> bool:
        return all(depth[r][c] == 0 for c, r in self.cells)


# Shapes, as cells from the top left.
SHAPES = {
    "fossil": [(0, 1), (1, 0), (1, 1), (1, 2), (2, 0), (2, 1), (2, 2), (3, 1)],  # a rough oval, 4 wide
    "gem": [(0, 0), (1, 0), (0, 1), (1, 1)],
    "material": [(0, 0), (1, 0)],
}
GEM_COLORS = {"Quartz": (236, 236, 244), "Jade": (90, 200, 130), "Sapphire": (80, 120, 240),
              "Ruby": (230, 60, 70), "Diamond": (200, 240, 255)}


class Dig:
    def __init__(self, things: list[tuple[str, str]], rng: random.Random):
        """`things`: (name, kind) to bury: kind "fossil", "gem" or "material"."""
        self.rng = rng
        self.depth = [[rng.choice((1, 2, 2, 3)) for _ in range(COLS)] for _ in range(ROWS)]
        self.wall = WALL
        self.buried: list[Buried] = []
        taken: set[tuple[int, int]] = set()
        for name, kind in things:
            shape = SHAPES[kind]
            w, h = max(c for c, _ in shape) + 1, max(r for _, r in shape) + 1
            for _ in range(200):
                x, y = rng.randrange(COLS - w + 1), rng.randrange(ROWS - h + 1)
                cells = [(x + c, y + r) for c, r in shape]
                if not taken & set(cells):
                    break
            taken |= set(cells)
            color = GEM_COLORS.get(name, (180, 220, 240))
            art = {"Helix Fossil": "helix_fossil", "Dome Fossil": "dome_fossil", "Old Amber": "old_amber"}.get(name, "")
            self.buried.append(Buried(name, cells, art, color))
        self.over = False

    def hit(self, col: int, row: int, tool: str) -> None:
        if self.over:
            return
        hits = [(col, row, 1 if tool == "pick" else 2)]
        if tool == "hammer":
            hits += [(col + dc, row + dr, 1) for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        for c, r, n in hits:
            if 0 <= c < COLS and 0 <= r < ROWS:
                self.depth[r][c] = max(0, self.depth[r][c] - n)
        self.wall = max(0, self.wall - COST[tool])
        if self.wall == 0 or all(b.bare(self.depth) for b in self.buried):
            self.over = True

    @property
    def found(self) -> list[Buried]:
        return [b for b in self.buried if b.bare(self.depth)]

    def under(self, col: int, row: int) -> Buried | None:
        return next((b for b in self.buried if (col, row) in b.cells), None)


class DigSite:
    """A glinting rock on a cave map (props/dig_site.png): Up there digs."""

    REACH = 16

    def __init__(self, x: float, ground: float):
        self.x, self.ground = x, ground

    @classmethod
    def place(cls, level, balls: list) -> "DigSite":
        """At a Poké Ball's spot on the ground (that ball is gone: taken, so
        the room's saved state still lines up), else mid-map."""
        stairs = [col * TILE + TILE / 2 for col in getattr(level, "stairs", [])]
        stairs += [sp.x for sp in level.spawns] + ([level.boss.x] if level.boss else [])  # (and the Pokémon)
        ball = next((b for b in balls if not b.taken and abs(b.feet_y - level.ground_y(b.x)) < 2
                     and all(abs(b.x - x) > 5 * TILE for x in stairs)), None)
        if ball:
            ball.taken = True
            return cls(ball.x, ball.feet_y)
        # (else on the ground nearest a third of the way along, clear of the stairs and room ends)
        spots = [(c + 0.5) * TILE for c in range(8, level.cols - 8)]
        x = min((x for x in spots if all(abs(x - sx) > 5 * TILE for sx in stairs)),
                key=lambda x: abs(x - level.width / 3), default=level.width / 2)
        return cls(x, level.ground_y(x))

    def at(self, x: float) -> bool:
        return abs(x - self.x) < self.REACH

    def draw(self, layer: pygame.Surface, t: float) -> None:
        box = tileset.draw_prop(layer, "dig_site", round(self.x), round(self.ground))
        for k in range(3):  # glints
            phase = (t * 1.3 + k * 0.37) % 1.0
            if phase < 0.25:
                gx = box.x + 6 + (k * 11) % max(1, box.w - 10)
                gy = box.y + 6 + (k * 7) % max(1, box.h - 12)
                size = 1 + round(2 * math.sin(phase / 0.25 * math.pi))
                pygame.draw.line(layer, (255, 255, 220), (gx - size, gy), (gx + size, gy))
                pygame.draw.line(layer, (255, 255, 220), (gx, gy - size), (gx, gy + size))


class DigScene(Scene):
    pausable = False

    def __init__(self, return_to: Scene, things: list[tuple[str, str]], on_done, seed: int | None = None):
        self.return_to, self.on_done = return_to, on_done
        self.dig = Dig(things, random.Random(seed))
        self.tool = "pick"
        self.cursor = [COLS // 2, ROWS // 2]
        self.t = 0.0
        self.shake = 0.0
        self.done_t = 0.0
        self.dust: list[list[float]] = []  # [x, y, vx, vy, age]

    # ------------------------------------------------------------ input

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if self.dig.over:
            if event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_x, pygame.K_ESCAPE):
                self._finish()
            return
        moves = {pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0), pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1)}
        if event.key in moves:
            dc, dr = moves[event.key]
            self.cursor = [max(0, min(COLS - 1, self.cursor[0] + dc)), max(0, min(ROWS - 1, self.cursor[1] + dr))]
        elif event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_z):
            self._hit(*self.cursor)
        elif event.key in (pygame.K_TAB, pygame.K_q):
            self.tool = "hammer" if self.tool == "pick" else "pick"
        elif event.key in (pygame.K_ESCAPE, pygame.K_x):
            self.dig.over = True

    def tap(self, pos: tuple[float, float], drag: bool) -> None:
        if drag:
            return
        if self.dig.over:
            self._finish()
            return
        for name, rect in TOOLS.items():
            if rect.collidepoint(pos):
                self.tool = name
                return
        if GRID.collidepoint(pos):
            col, row = (int(pos[0]) - GRID.x) // CELL, (int(pos[1]) - GRID.y) // CELL
            self.cursor = [col, row]
            self._hit(col, row)

    def _hit(self, col: int, row: int) -> None:
        self.dig.hit(col, row, self.tool)
        self.shake = 0.15 if self.tool == "pick" else 0.3
        x, y = GRID.x + col * CELL + CELL / 2, GRID.y + row * CELL + CELL / 2
        rng = self.dig.rng
        for _ in range(5 if self.tool == "pick" else 12):
            self.dust.append([x, y, rng.uniform(-40, 40), rng.uniform(-70, -10), 0.0])

    def _finish(self) -> None:
        if self.next_scene is None:
            self.on_done([b.name for b in self.dig.found])
            self.next_scene = Transition(self, self.return_to, flashes=0)

    def update(self, dt: float) -> None:
        self.t += dt
        self.shake = max(0.0, self.shake - dt)
        if self.dig.over:
            self.done_t += dt
        for d in self.dust:
            d[0] += d[2] * dt
            d[1] += d[3] * dt
            d[3] += 160 * dt
            d[4] += dt
        self.dust = [d for d in self.dust if d[4] < 0.6]

    # ------------------------------------------------------------- drawing

    _wall: pygame.Surface | None = None

    def draw(self, canvas: pygame.Surface) -> None:
        if DigScene._wall is None:  # (a cave's far wall behind the rock face, dimmed)
            DigScene._wall = pygame.Surface((W, H))
            tileset._painting(DigScene._wall, "walls/mt_moon.png", 150)
        canvas.blit(DigScene._wall, (0, 0))
        dx = round(math.sin(self.t * 60) * 2) if self.shake else 0
        grid = GRID.move(dx, 0)
        pygame.draw.rect(canvas, (24, 18, 14), grid.inflate(10, 10))
        depth = self.dig.depth
        for r in range(ROWS):  # what's under the rock first, then the rock over it
            for c in range(COLS):
                cell = pygame.Rect(grid.x + c * CELL, grid.y + r * CELL, CELL, CELL)
                pygame.draw.rect(canvas, BED, cell)
                for k in range(3):  # grains of soil
                    canvas.fill((92, 62, 40), (cell.x + (5 + 7 * k + 3 * c) % (CELL - 3),
                                               cell.y + (4 + 5 * k + 7 * r) % (CELL - 3), 2, 1))
        for b in self.dig.buried:
            self._draw_buried(canvas, b, grid)
        for r in range(ROWS):
            for c in range(COLS):
                d = depth[r][c]
                if d:
                    rect = pygame.Rect(grid.x + c * CELL, grid.y + r * CELL, CELL, CELL)
                    pygame.draw.rect(canvas, ROCK[d - 1], rect)
                    pygame.draw.line(canvas, tuple(min(255, v + 24) for v in ROCK[d - 1]), rect.topleft,
                                     (rect.right - 1, rect.top))
                    pygame.draw.line(canvas, tuple(max(0, v - 30) for v in ROCK[d - 1]), (rect.left, rect.bottom - 1),
                                     (rect.right - 1, rect.bottom - 1))
                    for k in range(d):  # pebbles: how deep it is at a glance
                        px = rect.x + 5 + (k * 7 + c * 3 + r * 5) % (CELL - 8)
                        py = rect.y + 5 + (k * 5 + c * 7 + r * 3) % (CELL - 8)
                        canvas.fill(tuple(max(0, v - 22) for v in ROCK[d - 1]), (px, py, 3, 2))
        if not self.dig.over:
            c, r = self.cursor
            blink = 200 + round(55 * math.sin(self.t * 8))
            pygame.draw.rect(canvas, (255, 240, 120, blink), (grid.x + c * CELL, grid.y + r * CELL, CELL, CELL), 2)
            if self.tool == "hammer":
                for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    if 0 <= c + dc < COLS and 0 <= r + dr < ROWS:
                        pygame.draw.rect(canvas, (200, 180, 90), (grid.x + (c + dc) * CELL + 3,
                                                                  grid.y + (r + dr) * CELL + 3, CELL - 6, CELL - 6), 1)
        for d in self.dust:
            canvas.fill((180, 160, 130), (round(d[0]), round(d[1]), 2, 2))
        # The wall: its strength, cracking.
        bar = pygame.Rect(GRID.x, 46, GRID.w, 10)
        pygame.draw.rect(canvas, (20, 14, 12), bar.inflate(4, 4))
        share = self.dig.wall / WALL
        color = (120, 200, 110) if share > 0.5 else (230, 190, 80) if share > 0.25 else (230, 80, 60)
        pygame.draw.rect(canvas, color, (bar.x, bar.y, round(bar.w * share), bar.h))
        for name, rect in TOOLS.items():  # the tools
            on = name == self.tool
            pygame.draw.rect(canvas, (90, 76, 60) if on else (50, 40, 34), rect, border_radius=4)
            pygame.draw.rect(canvas, ui.YELLOW if on else (110, 96, 80), rect, 2, border_radius=4)
            self._draw_tool(canvas, name, rect.center)

    def _draw_buried(self, canvas, b: Buried, grid: pygame.Rect) -> None:
        xs, ys = [c for c, _ in b.cells], [r for _, r in b.cells]
        box = pygame.Rect(grid.x + min(xs) * CELL, grid.y + min(ys) * CELL,
                          (max(xs) - min(xs) + 1) * CELL, (max(ys) - min(ys) + 1) * CELL)
        if b.art:
            image = tileset.prop(b.art)
            image = image.subsurface(image.get_bounding_rect())
            scale = min(box.w / image.get_width(), box.h / image.get_height())
            image = pygame.transform.scale_by(image, scale)
            canvas.blit(image, image.get_rect(center=box.center))
        else:
            cx, cy = box.center
            if " " in b.name:  # materials: a cluster of crystals
                for k, dx in enumerate((-10, 0, 10)):
                    pts = [(cx + dx, cy - 8 + k % 2 * 3), (cx + dx + 5, cy), (cx + dx, cy + 8), (cx + dx - 5, cy)]
                    pygame.draw.polygon(canvas, b.color, pts)
                    pygame.draw.polygon(canvas, (255, 255, 255), pts, 1)
            else:  # a gem: a cut stone
                r = min(box.w, box.h) // 2 - 4
                pts = [(cx, cy - r), (cx + r, cy - r // 3), (cx + r // 2, cy + r), (cx - r // 2, cy + r),
                       (cx - r, cy - r // 3)]
                pygame.draw.polygon(canvas, b.color, pts)
                pygame.draw.polygon(canvas, (255, 255, 255), pts, 1)
                pygame.draw.line(canvas, (255, 255, 255), (cx - r // 2, cy - r // 2), (cx, cy - r // 3))

    @staticmethod
    def _draw_tool(canvas, name: str, center) -> None:
        cx, cy = center
        pygame.draw.line(canvas, (150, 104, 60), (cx - 12, cy + 12), (cx + 8, cy - 8), 4)  # the handle
        if name == "pick":
            pygame.draw.arc(canvas, (200, 200, 210), (cx - 4, cy - 18, 28, 20), math.radians(100), math.radians(250), 4)
        else:
            pygame.draw.rect(canvas, (170, 170, 180), (cx + 2, cy - 18, 16, 12), border_radius=2)

    def draw_overlay(self, window: pygame.Surface) -> None:
        ui.text(window, "Dig!", (8, 4), ui.YELLOW, size=26)
        ui.text(window, "The wall", (GRID.x, 30), ui.WHITE, size=18)
        for name, rect in TOOLS.items():
            ui.text(window, name.capitalize(), (rect.centerx, rect.bottom + 2), ui.WHITE, size=16, align="center")
        if self.dig.over:
            found = self.dig.found
            if self.dig.wall == 0:
                head = "The wall gave way!" if len(found) < len(self.dig.buried) else "Just in time!"
            else:
                head = "All dug out!"
            got = ", ".join(b.name for b in found) or "nothing"
            ui.text(window, head, (W / 2, GRID.bottom + 14), ui.YELLOW, size=28, align="center")
            ui.text(window, f"You dug out: {got}", (W / 2, GRID.bottom + 44), ui.WHITE, size=22, align="center")
            ui.text(window, "Enter: done", (W / 2, GRID.bottom + 70), ui.WHITE, size=18, align="center")
        else:
            ui.text(window, "Arrows: aim   Space: hit   Tab: tool   Esc: stop   (or tap)", (W / 2, GRID.bottom + 16),
                    ui.WHITE, size=18, align="center")
