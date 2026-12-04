"""A map: a grid of tiles, randomly generated from a theme, plus what's on it.

The grid holds solid ground ("#"), one-way platforms ("=", you can jump up
through them and land on top), water ("~": its top is a floor to Surf on,
see world/hms.py) and empty space ("."). Positions are in
logical pixels; a tile is TILE px square. Maps scroll sideways and are one
screen high (the last row is partly below the screen).
"""

import math
import random
from dataclasses import dataclass, field

from .themes import Theme

TILE = 16
ROWS = 23

EMPTY, SOLID, PLATFORM, WATER = ".", "#", "=", "~"

# Generation.
WIDTH = (90, 120)          # map width in tiles
GROUND = (3, 8)            # ground height in tiles
FLAT_ENDS = 8              # flat tiles at the start and the end
ARENA = 20                 # flat tiles at the end of an instance's last map (the boss)
BOSS_SIZE = (4, 5)         # Pokémon in the boss group
PLATFORM_RISE = 3          # tiles above the highest ground under it (a full jump reaches ~3)
CLEARANCE = 10             # rows kept free between a cave's ceiling and the ground
STAIR_FLAT = 2             # tiles of flat ground each side of a stair ...
BOULDER_FLAT = 7           # ... and of one under a Strength boulder (room to push it off)
STAIR_ROOM = 4             # tiles kept clear of Pokémon, chests and platforms each side of a stair
CHEST_CHANCE = 0.4         # each chest spot gets a chest this often (chests are rare)
BALLS = (0, 2)             # Poké Balls lying around a map (one item each)
# Water maps (`Theme.sea`): open water at SEA_LEVEL tiles deep, broken by
# islands and rocks 1 to 3 tiles above it (a full jump from the water
# reaches 3), with land at both ends (the doorways).
SEA_LEVEL = 5
SHORE = 7                  # land tiles at each end ...
SHORE_HEIGHT = SEA_LEVEL + 1
OPEN_WATER = (7, 18)       # tiles of water between islands
ISLAND = (3, 9)            # an island's width ...
ISLAND_RISE = (1, 3)       # ... and how far it stands above the water
ROCK_CHANCE = 0.35         # an island is a lone rock (1-2 tiles wide) this often


@dataclass
class Spawn:
    """Wild Pokémon waiting on the map: the first one is shown, and touching
    it starts a battle against all of `encounter` [(species, level)]."""
    x: float
    feet_y: float
    encounter: list[tuple[str, int]]
    land: bool = False  # on dry ground (a water map's island: `Theme.shore_pool`)


@dataclass
class Level:
    theme: Theme
    seed: int
    grid: list[list[str]]                 # [row][col]
    surface: list[int]                    # per column: the row of the ground's top tile
    spawns: list[Spawn] = field(default_factory=list)
    chests: list[tuple[float, float]] = field(default_factory=list)  # (x, feet y)
    balls: list[tuple[float, float]] = field(default_factory=list)   # Poké Balls lying around: (x, feet y)
    platforms: list[tuple[int, int, int]] = field(default_factory=list)  # (row, first col, last col)
    boss: Spawn | None = None  # the last map of an instance ends with a big group
    stairs: list[int] = field(default_factory=list)  # columns of a dungeon room's stairs and doorways
    folk_cols: list[int] = field(default_factory=list)  # ... and of who stands in it (`Room.folk`)

    @property
    def cols(self) -> int:
        return len(self.grid[0])

    @property
    def width(self) -> int:
        return self.cols * TILE

    @property
    def entry_x(self) -> float:
        """The doorway the player comes in by."""
        return 2 * TILE

    @property
    def start_x(self) -> float:
        return 4 * TILE

    @property
    def exit_x(self) -> float:
        """The doorway on to the next map (or out, after the boss)."""
        return (self.cols - 3) * TILE

    @property
    def boss_chest_x(self) -> float:
        return (self.cols - 7) * TILE

    def ground_y(self, x: float) -> float:
        """The top of the ground (or the water) at `x`."""
        return self.surface[min(self.cols - 1, max(0, int(x // TILE)))] * TILE

    def water_at(self, x: float) -> bool:
        """Whether the column at `x` is water (its top is the water's surface)."""
        col = min(self.cols - 1, max(0, int(x // TILE)))
        return self.grid[min(ROWS - 1, self.surface[col])][col] == WATER

    @property
    def has_water(self) -> bool:
        return any(self.grid[min(ROWS - 1, row)][col] == WATER for col, row in enumerate(self.surface))

    # ------------------------------------------------------------- collision

    def tile(self, col: int, row: int) -> str:
        if col < 0 or col >= self.cols or row >= ROWS:
            return SOLID  # walls at the ends, and below the map
        if row < 0:
            return EMPTY
        return self.grid[row][col]

    @staticmethod
    def _cols(left: float, right: float) -> range:
        return range(math.floor(left / TILE), math.floor((right - 0.001) / TILE) + 1)

    def hits_solid(self, left: float, top: float, right: float, bottom: float) -> bool:
        """Whether the box overlaps any solid tile (platforms don't count)."""
        rows = range(math.floor(top / TILE), math.floor((bottom - 0.001) / TILE) + 1)
        return any(self.tile(c, r) == SOLID for c in self._cols(left, right) for r in rows)

    def supported(self, left: float, right: float, feet: float) -> bool:
        """Whether something stands on a tile top at `feet`."""
        row = round(feet / TILE)
        if abs(feet - row * TILE) > 0.01:
            return False
        return any(self.tile(c, row) != EMPTY for c in self._cols(left, right))

    def landing(self, left: float, right: float, old_feet: float, new_feet: float) -> float | None:
        """Falling from `old_feet` to `new_feet`: the first tile top crossed
        (ground or platform), or None."""
        for row in range(math.ceil(old_feet / TILE - 0.001), math.floor(new_feet / TILE) + 1):
            if any(self.tile(c, row) != EMPTY for c in self._cols(left, right)):
                return row * TILE
        return None


def _walk(rng: random.Random, cols: int, low: int, high: int, start: int, flat_start: int,
          flat_end: int) -> list[int]:
    """A height per column: flat ends, and in between flat stretches that
    step up or down by up to 2."""
    heights, h = [start] * flat_start, start
    while len(heights) < cols - flat_end:
        h = max(low, min(high, h + rng.choice((-2, -1, -1, 0, 1, 1, 2))))
        heights += [h] * rng.randint(5, 12)
    heights = heights[:cols - flat_end]
    return heights + [heights[-1]] * flat_end


SKATE_TOP = 16  # the skate road's ground height at a map's start (it steps down from there)


def _downhill(rng: random.Random, cols: int, flat_start: int, flat_end: int) -> list[int]:
    """A height per column for the skate road: from SKATE_TOP, flat runs
    that step down 1 (now and then 2) to the right, down to GROUND's lowest,
    with now and then a step up of 1 (a kicker, to jump)."""
    low = GROUND[0]
    drops = max(1, SKATE_TOP - low)
    run = max(4, (cols - flat_start - flat_end) // drops)  # (spread the drops over the map)
    heights, h = [SKATE_TOP] * flat_start, SKATE_TOP
    while len(heights) < cols - flat_end:
        heights += [h] * rng.randint(max(3, run - 2), run + 2)
        if h > low + 2 and rng.random() < 0.12:
            h += 1  # a kicker
        else:
            h = max(low, h - rng.choice((1, 1, 1, 2)))
    heights = heights[:cols - flat_end]
    return heights + [heights[-1]] * flat_end


def _sea(rng: random.Random, cols: int, flat_end: int) -> tuple[list[int], list[bool]]:
    """A height per column for a water map, and which columns are water:
    a shore at each end (`flat_end` at the right), and in between open
    water broken by islands and rocks."""
    heights, water = [SHORE_HEIGHT] * SHORE, [False] * SHORE
    while len(heights) < cols - flat_end:
        n = rng.randint(*OPEN_WATER)
        heights, water = heights + [SEA_LEVEL] * n, water + [True] * n
        rock = rng.random() < ROCK_CHANCE
        n = rng.randint(1, 2) if rock else rng.randint(*ISLAND)
        h = SEA_LEVEL + (ISLAND_RISE[1] if rock else rng.randint(*ISLAND_RISE))
        heights, water = heights + [h] * n, water + [False] * n
    heights, water = heights[:cols - flat_end], water[:cols - flat_end]
    return heights + [SHORE_HEIGHT] * flat_end, water + [False] * flat_end


def _flatten(heights: list[int], col: int, flat: int = STAIR_FLAT) -> None:
    """Make the ground flat for `flat` tiles each side of `col`, then
    ease the ground on either side so no step is more than 2."""
    lo, hi = max(0, col - flat), min(len(heights) - 1, col + flat)
    for c in range(lo, hi + 1):
        heights[c] = heights[col]
    for c in range(hi + 1, len(heights)):
        heights[c] = max(heights[c - 1] - 2, min(heights[c - 1] + 2, heights[c]))
    for c in range(lo - 1, -1, -1):
        heights[c] = max(heights[c + 1] - 2, min(heights[c + 1] + 2, heights[c]))


def stair_col(at: float, cols: int) -> int:
    """The column of a stair `at` this far along a room (0 = its left
    end's doorway spot, 1 = its right end's)."""
    if at <= 0:
        return 2
    if at >= 1:
        return cols - 3
    return max(FLAT_ENDS, min(cols - FLAT_ENDS - 1, round(at * cols)))


def _pick(rng: random.Random, weighted):
    """One item of `weighted`, a sequence of (item, weight)."""
    return rng.choices([i for i, _ in weighted], weights=[w for _, w in weighted])[0]


def encounter(theme: Theme, rng: random.Random, land: bool = False) -> list[tuple[str, int]]:
    """A random group of wild Pokémon from the theme's pool (an island's own, on land)."""
    size = _pick(rng, theme.group_sizes)
    pool = theme.pool_at(land)
    entries = [_pick(rng, [(e, e.weight) for e in pool]) for _ in range(size)]
    return [(e.species, rng.randint(*e.levels)) for e in entries]


def extra_member(theme: Theme, rng: random.Random, land: bool = False) -> tuple[str, int]:
    """One more wild Pokémon from the theme's pool (a bigger group)."""
    e = _pick(rng, [(e, e.weight) for e in theme.pool_at(land)])
    return e.species, rng.randint(*e.levels)


def boss_encounter(theme: Theme, rng: random.Random) -> list[tuple[str, int]]:
    """A big group from the theme's pool, at the pool's usual levels."""
    entries = [_pick(rng, [(e, e.weight) for e in theme.pool]) for _ in range(rng.randint(*BOSS_SIZE))]
    return [(e.species, rng.randint(*e.levels)) for e in entries]


def generate(theme: Theme, seed: int, final: bool = False, cols: int | None = None,
             stairs: tuple[float, ...] = (), wide: tuple[float, ...] = ()) -> Level:
    """A map. The `final` one of an instance ends in an arena with a boss
    group. A dungeon room has a set width (`cols`) and stairs at the given
    spots (see `stair_col`): flat ground, with nothing in the way (wider
    around the `wide` ones: under a boulder)."""
    rng = random.Random(seed)
    cols = cols or rng.randint(*WIDTH)
    end = ARENA if final else FLAT_ENDS
    if final:
        cols += ARENA - FLAT_ENDS
    water = [False] * cols
    if theme.sea:
        heights, water = _sea(rng, cols, end)
    else:
        heights = ([4] * cols if theme.built  # (a ship's deck: level all through)
                   else _downhill(rng, cols, FLAT_ENDS, end) if theme.skate
                   else _walk(rng, cols, *GROUND, start=4, flat_start=FLAT_ENDS, flat_end=end))
    stair_cols = [stair_col(at, cols) for at in stairs]
    for at, col in zip(stairs, stair_cols):
        _flatten(heights, col, BOULDER_FLAT if at in wide else STAIR_FLAT)

    def clear(col: int) -> bool:  # far enough from every stair
        return all(abs(col - c) > STAIR_ROOM for c in stair_cols)

    surface = [ROWS - h for h in heights]
    grid = [[(WATER if water[col] else SOLID) if row >= surface[col] else EMPTY for col in range(cols)]
            for row in range(ROWS)]

    ceiling = [0] * cols
    if theme.ceiling:
        ceiling = [1] * cols if theme.built else _walk(rng, cols, 1, 3, start=1, flat_start=0, flat_end=0)
        for col in range(cols):
            ceiling[col] = min(ceiling[col], surface[col] - CLEARANCE)
            for row in range(ceiling[col]):
                grid[row][col] = SOLID

    level = Level(theme, seed, grid, surface)
    level.stairs = stair_cols

    # One-way platforms, a full jump above the highest ground beneath them.
    col = FLAT_ENDS + 4
    while col < cols - end - 6:
        length = rng.randint(3, 6)
        span = range(col, col + length)
        row = min(surface[c] for c in span) - PLATFORM_RISE
        if rng.random() < 0.6 and row - max(ceiling[c] for c in span) >= 4 and all(map(clear, span)):
            for c in span:
                grid[row][c] = PLATFORM
            level.platforms.append((row, span.start, span.stop - 1))
        col += length + rng.randint(4, 10)

    # Wild Pokémon, spread out along the ground.
    col = FLAT_ENDS + rng.randint(4, 8)
    while col < cols - end:
        at = col
        if theme.shore_pool and water[col]:  # (an island close by: there, in its grass)
            near = [c for c in range(col - 2, col + 3) if 0 <= c < cols and not water[c] and clear(c)]
            at = min(near, key=lambda c: abs(c - col), default=col)
        land = not water[at]
        group = encounter(theme, rng, land)
        if clear(at):
            level.spawns.append(Spawn(at * TILE + TILE / 2, surface[at] * TILE, group, land))
        col += rng.randint(9, 16)

    # Chests: on platforms when there are some (a reward for the climb).
    for _ in range(rng.randint(1, 2)):
        if level.platforms and rng.random() < 0.8:
            row, first, last = rng.choice(level.platforms)
            spot = ((first + last + 1) / 2 * TILE, row * TILE)
        else:
            c = rng.randint(FLAT_ENDS, cols - end)
            spot = (c * TILE + TILE / 2, surface[c] * TILE) if clear(c) and not water[c] else None
        if spot and spot not in level.chests:
            level.chests.append(spot)

    if final:
        x = (cols - 12) * TILE
        level.boss = Spawn(x, surface[cols - 12] * TILE, boss_encounter(theme, rng))

    # Fewer chests, and Poké Balls (rolled on their own, so the rest of the
    # map comes out as it always has from this seed).
    extra = random.Random(seed * 7919 + 1)
    level.chests = [spot for spot in level.chests if extra.random() < CHEST_CHANCE]
    taken = {round(x // TILE) for x, _ in level.chests} | {round(s.x // TILE) for s in level.spawns}
    wanted = extra.randint(*BALLS)
    for _ in range(40):  # (tries: a spot can be too close to something)
        if len(level.balls) == wanted:
            break
        if level.platforms and extra.random() < 0.5:
            row, first, last = extra.choice(level.platforms)
            c = extra.randint(first, last)
            spot, wet = (c * TILE + TILE / 2, row * TILE), False
        else:
            c = extra.randint(FLAT_ENDS, cols - end - 1)
            spot, wet = (c * TILE + TILE / 2, surface[c] * TILE), water[c]
        if clear(c) and not wet and all(abs(c - t) > 1 for t in taken):
            level.balls.append(spot)
            taken.add(c)
    return level
