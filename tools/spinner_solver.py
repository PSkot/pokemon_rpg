"""Check a spinner floor (`world/spinners.py`) with the game's own physics:
from every spot the player can come to rest in, try a set of moves
(walking or running to a column, jumping from a standstill or a run-up,
short hops and full jumps), each played out frame by frame with
`Player.update` and `SpinnerFloor.update` until the player rests again.

`solve` says whether the far side is reachable from the start, and lists
the trap spots: reachable, but with no way on to the far side from them.

    .venv/bin/python tools/spinner_solver.py            # every layout
    .venv/bin/python tools/spinner_solver.py viridian   # one
"""

from __future__ import annotations

import copy
import os
import sys
from collections import deque
from dataclasses import dataclass

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game.scenes.spinners import SpinnerFloor  # noqa: E402
from game.world.level import TILE, Level  # noqa: E402
from game.world.player import Controls, Player  # noqa: E402
from game.world.spinners import START_COL, Layout  # noqa: E402

DT = 1 / 60
SETTLE = 8.0      # seconds a move may take to come to rest
REACH = 8         # columns a walk goes at most (longer walks chain)
RUN_UPS = (0, 1, 2, 3)  # tiles of run-up before a jump
HOLDS = (0.05, 1.0)     # seconds jump is held (a short hop, a full jump)


@dataclass
class Spot:
    player: Player
    floor: SpinnerFloor

    @property
    def key(self) -> tuple[int, int]:
        return round(self.player.x / 4), round(self.player.feet_y)


def _resting(s: Spot) -> bool:
    return s.player.state not in ("air", "squat") and not s.floor.slide and not s.floor.launching


def _step(s: Spot, c: Controls, level: Level) -> None:
    s.player.update(DT, s.floor.steer(c), level)
    s.floor.update(s.player)


def _settle(s: Spot, level: Level) -> bool:
    t = 0.0
    while t < SETTLE:
        _step(s, Controls(), level)
        t += DT
        if _resting(s) and s.player.state != "land":
            return True
    return False


def _clone(s: Spot) -> Spot:
    p, f = copy.copy(s.player), copy.copy(s.floor)
    return Spot(p, f)


def _walk_to(s: Spot, x: float, run: bool, level: Level) -> bool:
    """Walk (or run) towards `x`, stopping there (or wherever it's taken)."""
    d = 1 if x > s.player.x else -1
    t = 0.0
    while t < SETTLE:
        if (s.player.x - x) * d >= 0 or not _resting(s):
            break
        before = s.player.x
        _step(s, Controls(left=d < 0, right=d > 0, run=run), level)
        t += DT
        if abs(s.player.x - before) < 0.01 and _resting(s):
            break  # against a wall
    return _settle(s, level)


def _jump(s: Spot, d: int, run_up: int, run: bool, hold: float, level: Level) -> bool:
    c = Controls(left=d < 0, right=d > 0, run=run)
    goal = s.player.x + d * run_up * TILE
    t = 0.0
    while (goal - s.player.x) * d > 0 and t < 2:
        _step(s, c, level)
        t += DT
        if not _resting(s) or s.player.state == "air":
            return _settle(s, level)  # (taken off by a pad on the way)
    _step(s, Controls(left=d < 0, right=d > 0, run=run, jump=True, jump_held=True), level)
    held = 0.0
    t = 0.0
    while t < SETTLE:
        held += DT
        t += DT
        _step(s, Controls(left=d < 0, right=d > 0, run=run, jump_held=held < hold), level)
        if s.player.state not in ("air", "squat"):
            break
    return _settle(s, level)


def moves(s: Spot, level: Level):
    """Every spot one move from `s`."""
    col = int(s.player.x // TILE)
    for target in range(col - REACH, col + REACH + 1):
        if target == col:
            continue
        for run in (False, True):
            n = _clone(s)
            if _walk_to(n, target * TILE + TILE / 2, run, level):
                yield n
    for d in (-1, 1):
        for run_up in RUN_UPS:
            for run in (False, True):
                for hold in HOLDS:
                    n = _clone(s)
                    if _jump(n, d, run_up, run, hold, level):
                        yield n


def solve(level: Level, layout: Layout, species=None) -> tuple[bool, list[tuple[int, int]]]:
    """(Whether the far side is reachable from the near one, and the trap
    spots: (column, row) reachable, with no way to the far side.)"""
    first = (START_COL - 1) * TILE + TILE / 2
    goal_x = (START_COL + layout.cols + 1) * TILE
    p = Player(first, level.ground_y(first)) if species is None else Player(first, level.ground_y(first), species)
    start = Spot(p, SpinnerFloor(level, layout))
    _settle(start, level)
    lo, hi = (START_COL - 3) * TILE, (START_COL + layout.cols + 3) * TILE
    seen = {start.key: start}
    edges: dict[tuple, set] = {}
    parent: dict[tuple, tuple | None] = {start.key: None}
    queue = deque([start])
    while queue:
        s = queue.popleft()
        out = edges.setdefault(s.key, set())
        if s.player.x >= goal_x:
            continue  # (through)
        for n in moves(s, level):
            if not lo <= n.player.x <= hi:
                continue
            out.add(n.key)
            if n.key not in seen:
                seen[n.key] = n
                parent[n.key] = s.key
                queue.append(n)
    goals = {k for k, s in seen.items() if s.player.x >= goal_x}
    # Spots the far side can be reached from: backwards from it.
    back: dict[tuple, set] = {}
    for a, outs in edges.items():
        for b in outs:
            back.setdefault(b, set()).add(a)
    good, queue = set(goals), deque(goals)
    while queue:
        for a in back.get(queue.popleft(), ()):
            if a not in good:
                good.add(a)
                queue.append(a)
    traps = sorted({(int(seen[k].player.x // TILE) - START_COL, round(seen[k].player.feet_y))
                    for k in seen if k not in good})
    global last_route
    last_route = []
    k = min(goals, key=lambda g: _depth(parent, g), default=None)
    while k is not None:
        last_route.append((int(seen[k].player.x // TILE) - START_COL, "up" if seen[k].floor.cell and
                           seen[k].floor.cell[0] else "floor"))
        k = parent[k]
    last_route.reverse()
    return bool(goals), traps


last_route: list = []  # the shortest way through, by `solve`'s last call: (column in the layout, "up"/"floor")


def _depth(parent: dict, k) -> int:
    n = 0
    while parent[k] is not None:
        k, n = parent[k], n + 1
    return n


def level_for(key: str) -> tuple[Level, Layout]:
    """The generated room a layout is carved into (as the game makes it)."""
    from game.world.instance import ROUTES, Instance
    for route in ROUTES.values():
        if route.puzzle == f"spinners:{key}":
            return Instance(route, route.towns[0]).level(), _layout(key)
        for i, room in enumerate(route.rooms):
            if room.puzzle == f"spinners:{key}":
                return Instance(route, route.towns[0], index=i).level(), _layout(key)
    raise KeyError(key)


def _layout(key: str) -> Layout:
    from game.world.spinners import LAYOUTS
    return LAYOUTS[key]


def main() -> int:
    import pygame
    pygame.init()
    pygame.display.set_mode((1, 1))
    from game.world.spinners import LAYOUTS
    bad = 0
    for key in sys.argv[1:] or LAYOUTS:
        level, layout = level_for(key)
        through, traps = solve(level, layout)
        print(f"{key}: {'through' if through else 'NO WAY THROUGH'}, "
              f"{len(traps)} trap spot(s){': ' + str(traps) if traps else ''}")
        bad += (not through) or bool(traps)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
