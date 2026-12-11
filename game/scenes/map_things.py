"""What stands on a side-scrolling map (split from overworld.py): wild
Pokémon groups (`WildPokemon`), chests, Poké Balls, doorways and ladders,
the quest marks over things, and the darkness of a cave without Flash; and
the constants the maps share.
"""

import math
from functools import cache
import random

import pygame

from .. import settings
from ..engine import hats, ui
from ..mechanics.items import Range
from ..mechanics.loot import LootTable
from ..mechanics.pokemon import SPECIES, animations
from ..world import tileset
from ..world.instance import Trainer
from ..world.level import EMPTY, PLATFORM, TILE, Level, Spawn
from ..world.player import FOOT_SINK, SKATE_LIFT
from ..world.water import SURF_SINK
from ..world import quests
from ..world.themes import Palette
from . import clone_fx


HELP = ("Left/Right: walk   Shift: run   Space: jump (hold = higher)   Up: open / go through"
        "   Tab: party   I: bag   Q: quests   M: map   Esc: menu")
SKATE_HELP = HELP.replace("Left/Right: walk   Shift: run", "Left/Right: push / brake   Shift: push harder")
CONFIRM_KEYS = (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_UP)
BACK_KEYS = (pygame.K_x, pygame.K_BACKSPACE)  # also close a panel (B on touch screens)

WOOD = (150, 96, 48)
OUTLINE = (48, 28, 16)
TRACKED = 3  # active quests shown under the location
EXTRA_FOE_CHANCE = 0.5  # with two fighting: a wild group's chance of one more Pokémon
LADDER_SEGMENT = pygame.Rect(8, 16, 16, 16)  # a repeating stretch of the ladder prop
# A wild group stands as a loose cluster, not a line: each member a share
# of their widths behind the one before (so they overlap), every other one
# in a back row (a little higher, `Theme.back_row_lift`, dimmed, drawn behind), with a few px of
# jitter per group (from the map's seed).
GROUP_OVERLAP = 0.55   # × the two members' half-widths added: the step from one to the next
BACK_ROW_SHADE = 0.8   # its colours × this
GROUP_JITTER = 3       # px, either way
MIN_SQUEEZE = 0.6      # a group squeezes to as little as this of its spacing to stay on level ground
# A wild group also catches the player this high above its feet (an invisible
# column over it), up to the first tile overhead: so it can't be jumped over
# from the ground, only passed on a platform over it (or jumped from one).
GROUP_REACH = 6 * TILE
FOLK_REACH = 22  # px from someone in a dungeon room within which Up talks to them (as in towns)
EVOLVE_COLOR = (255, 130, 200)  # evolution quests (their marks and tracked steps)
# Marks over what quests need: (symbol, colour).
QUEST_MARK = ("!", ui.YELLOW)    # a quest to take, or the next step's place
EVOLVE_MARK = ("!", EVOLVE_COLOR)  # ... an evolution quest's
HAND_IN_MARK = ("?", ui.YELLOW)  # quests to hand in



def quest_mark(quest: quests.Quest) -> tuple[str, tuple[int, int, int]]:
    return EVOLVE_MARK if quest.evolves else QUEST_MARK


def door_label(window: pygame.Surface, text: str, x: float, top: float) -> None:
    """Where a doorway or stair leads, over it (`x` on screen, `top` its
    top), kept on screen at the map's ends."""
    half = ui.font(26).size(text)[0] / settings.SCALE / 2
    x = max(half + 4, min(settings.LOGICAL_SIZE[0] - half - 4, x))
    ui.text(window, text, (x, top - 30), ui.WHITE, size=26, align="center")  # (above the Up arrow)


def draw_prompt(surface: pygame.Surface, x: float, top: float, t: float) -> None:
    """A bobbing arrow: press Up here."""
    x, top = round(x), round(top + math.sin(t * 6) * 2)
    for color, d in ((ui.SHADOW, 1), (ui.WHITE, 0)):
        pygame.draw.polygon(surface, color, [(x - 5 + d, top + 6 + d), (x + 5 + d, top + 6 + d), (x + d, top + d)])


class WildPokemon:
    """A group of wild Pokémon on the map, all shown, standing together
    behind the first (a loose cluster: `_placed`). Touching them starts a battle against `encounter`:
    a list of (species, level). A boss group's leader (the first) can be
    drawn `scale` times bigger (on the map and in battle)."""

    def __init__(self, spawn: Spawn, boss: bool = False, scale: int = 1, level: Level | None = None):
        self.spawn = spawn
        self.level = level  # (each member stands on the ground under it)
        self.x, self.ground_y = spawn.x, spawn.feet_y
        self.encounter = spawn.encounter
        self.boss = boss
        self.members = [SPECIES[species] for species, _ in self.encounter]
        self.scales = [scale] + [1] * (len(self.members) - 1)
        self.facing = -1
        self.hat = -1  # a hat its leader wears on the map (hat sheet cell; -1: none)
        # Only trigger once per touch, so returning from a battle (after
        # running away) while still touching them doesn't start another one.
        self.armed = True
        self.came_from = -1  # the side the player met it from (-1: its left)
        self.trainer: Trainer | None = None  # a route trainer's team, or None (wild)
        self.clones: tuple[str, ...] = ()  # which members are replicas (their specials; "": real)
        rng = random.Random(round(spawn.x * 31 + spawn.feet_y))
        self.jitter = [0.0] + [rng.uniform(-GROUP_JITTER, GROUP_JITTER) for _ in self.members[1:]]
        self._layout: list | None = None  # (worked out once: `_lay_out`)

    def _placed(self):
        """(species, idle animation, x, feet y, back row?) per member, in
        drawing order: the back row first, the leader last (in front; a
        boss first, behind its escort)."""
        return [spot[:5] for spot in self._placed_members()]

    def _placed_members(self):
        """`_placed`, with each one's place in `encounter` last."""
        if self._layout is None:
            self._layout = self._lay_out()
        return self._layout

    def is_clone(self, member: int) -> bool:
        return member < len(self.clones) and bool(self.clones[member])

    def draw_glow(self, surface: pygame.Surface, camera: float, t: float) -> None:
        """Its replicas' glowing outlines, on the screen (over a dark map)."""
        flip = self.facing < 0
        for _, anim, x, y, _, member in self._placed_members():
            if self.is_clone(member):
                box = anim.place(0, x, y, flip).move(-round(camera), 0)
                clone_fx.draw_glow(surface, anim.frame(0, flip), box, t + member * 0.7)

    def _lay_out(self) -> list[tuple]:
        """A loose cluster around the leader: the others beside it, by turns
        on either side, every other one in the back row, each a share of
        their widths from the next (`GROUP_OVERLAP`), with a little jitter;
        slid along (and if need be squeezed onto) the level ground under
        the leader, so the group doesn't straddle a step."""
        anims = [animations(sp, scale)["idle"] for sp, scale in zip(self.members, self.scales)]
        self._leader_anim = anims[0]  # (to tell the leader apart when drawing)
        widths = [a.frames[0].get_bounding_rect().w for a in anims]
        order = [0]  # members from left to right: the leader in the middle, the others by turns beside it
        for i in range(1, len(anims)):
            order = order + [i] if i % 2 else [i] + order
        xs = [0.0]
        for a, b in zip(order, order[1:]):
            xs.append(xs[-1] + GROUP_OVERLAP * (widths[a] + widths[b]) / 2 + self.jitter[b])
        lead = order.index(0)
        xs = [x - xs[lead] for x in xs]  # the leader at 0
        left, right = xs[0] - widths[order[0]] / 2, xs[-1] + widths[order[-1]] / 2
        lo, hi = self._flat_run()
        if right - left > hi - lo:  # squeeze it (no closer than MIN_SQUEEZE)
            k = max(MIN_SQUEEZE, (hi - lo) / (right - left))
            xs, left, right = [x * k for x in xs], left * k, right * k
        if right - left <= hi - lo:  # slide it onto the level stretch
            shift = min(max(0.0, lo - left), hi - right)
        else:  # (too wide even so: centred on it)
            shift = (lo + hi) / 2 - (left + right) / 2
        spots = []
        lift = self.level.theme.back_row_lift if self.level else 5
        for pos, i in enumerate(order):
            x = self.x + xs[pos] + shift
            ground = self.level.ground_y(x) if self.level and not self.boss else self.ground_y
            # The leader's neighbours stand behind it; a boss looms behind its escort instead.
            back = abs(pos - lead) % 2 == 1 and not self.boss
            # (sunk into the ground like the player, `FOOT_SINK`: the sheets' feet are drawn at a 3/4 angle)
            feet = ground + (self.members[i].foot_sink + FOOT_SINK) * self.scales[i] - (lift if back else 0)
            if self.level and self.level.water_at(x):  # (swimming)
                feet += SURF_SINK
            spots.append((back, (i == 0) != self.boss, self.members[i], anims[i], x, feet, i))
        spots.sort(key=lambda s: (not s[0], s[1]))
        return [(sp, anim, x, feet, back, i) for back, _, sp, anim, x, feet, i in spots]

    def _flat_run(self) -> tuple[float, float]:
        """The stretch around the leader (px from its x) where the ground is
        level with its own (a map with no level: unbounded)."""
        if not self.level:
            return -math.inf, math.inf
        ends = []
        for d in (-1, 1):
            x = self.x
            while abs(x - self.x) < 10 * TILE and abs(self.level.ground_y(x + d * TILE / 2) - self.ground_y) < 1:
                x += d * TILE / 2
            ends.append(x - self.x)
        return ends[0], ends[1]

    @property
    def body_rect(self) -> pygame.Rect:
        rects = [anim.body_rect(0, x, y, self.facing < 0) for _, anim, x, y, _ in self._placed()]
        return rects[0].unionall(rects[1:])

    def reach_rects(self, level: Level) -> list[pygame.Rect]:
        """Where touching the group starts a battle: its body, and a column
        over each map column it stands in, up to GROUP_REACH above its feet
        or the first tile overhead (a platform, also one a column further,
        or a cave's ceiling)."""
        body = self.body_rect
        rects = [body]
        if self.trainer and self.trainer.blocks:  # (the rival: no getting past, platforms or not)
            return rects + [pygame.Rect(body.left, 0, body.w, body.bottom)]
        feet_row = math.ceil(self.ground_y / TILE - 0.001)
        lowest = self.ground_y - GROUP_REACH
        cols = list(level._cols(body.left, body.right))
        tops, under_platform = {}, []
        for col in cols:
            top = lowest
            for row in range(feet_row - 1, math.floor(lowest / TILE) - 1, -1):
                # A platform also caps the columns next to it, so a group
                # sticking out a little past its end doesn't catch the player
                # jumping up onto it.
                if level.tile(col, row) != EMPTY or PLATFORM in (level.tile(col - 1, row), level.tile(col + 1, row)):
                    top = max(lowest, (row + 1) * TILE)
                    if PLATFORM in (level.tile(col - 1, row), level.tile(col, row), level.tile(col + 1, row)):
                        under_platform.append(top)
                    break
            tops[col] = top
        # A group partly under a platform is capped there all along: from the
        # platform, the player can jump clean over the part sticking out past it.
        cap = max(under_platform, default=None)
        for col in cols:
            top = tops[col] if cap is None else max(tops[col], cap)
            left, right = max(body.left, col * TILE), min(body.right, (col + 1) * TILE)
            if top < body.bottom and left < right:
                rects.append(pygame.Rect(left, math.floor(top), right - left, body.bottom - math.floor(top)))
        return rects

    def touches(self, rect: pygame.Rect, level: Level) -> bool:
        return rect.collidelist(self.reach_rects(level)) >= 0

    def draw(self, surface: pygame.Surface, level: Level, debug: bool = False, t: float = 0.0) -> None:
        flip = self.facing < 0
        spirit = self.trainer is not None and self.trainer.spirit
        skate = level.theme.skate  # (the skate road: everyone on a board)
        for i, (sp, anim, x, y, back, member) in enumerate(self._placed_members()):
            frame = anim.frame(0, flip)
            leader = anim is self._leader_anim
            scale = self.scales[0] if leader else 1
            lift = SKATE_LIFT * scale if skate else 0
            if skate:
                ground = y - (sp.foot_sink + FOOT_SINK) * scale
                tileset.draw_skateboard(surface, round(self.x) // TILE + i, x, ground, flip, scale)
            box = anim.place(0, x, y - lift, flip)
            if self.is_clone(member):  # a replica: violet, glowing (as in battle)
                clone_fx.draw(surface, _shaded(frame) if back else frame, box, t + member * 0.7, 1.0, False)
                continue
            frame = _ghostly(frame) if spirit else _shaded(frame) if back else frame
            surface.blit(frame, box)
            if self.hat >= 0 and leader:
                hats.draw(surface, self.hat, sp.key, anim, 0, box, flip,
                          size=sp.size * self.scales[0])
        if debug:
            color = (255, 0, 0) if self.boss else (255, 255, 0)
            for rect in self.reach_rects(level):
                pygame.draw.rect(surface, color, rect, 1)


_SHADED: dict[int, pygame.Surface] = {}
_GHOSTLY: dict[int, pygame.Surface] = {}
GHOST_TINT = (190, 170, 255, 150)  # a spirit's colours × this (pale violet, see-through)


def _ghostly(frame: pygame.Surface) -> pygame.Surface:
    """`frame` as a pale, see-through spirit (`Trainer.spirit`), cached."""
    key = id(frame)
    if key not in _GHOSTLY:
        ghost = frame.copy()
        ghost.fill(GHOST_TINT, special_flags=pygame.BLEND_RGBA_MULT)
        _GHOSTLY[key] = ghost
    return _GHOSTLY[key]


def _shaded(frame: pygame.Surface) -> pygame.Surface:
    """`frame` a little darker (a back-row member), cached."""
    key = id(frame)
    if key not in _SHADED:
        shade = round(255 * BACK_ROW_SHADE)
        dark = frame.copy()
        dark.fill((shade, shade, shade, 255), special_flags=pygame.BLEND_RGBA_MULT)
        _SHADED[key] = dark
    return _SHADED[key]


class Chest:
    """A chest. Opening it rolls `loot` once, its gear at an item level in
    `levels`; it stays open. A `fancy` one (the boss's reward) is trimmed
    with gold."""

    W, BODY_H, LID_H = 32, 16, 9  # size in logical px

    def __init__(self, x: float, feet_y: float, loot: LootTable, levels: Range, fancy: bool = False):
        self.x, self.feet_y = x, feet_y
        self.loot, self.levels = loot, levels
        self.fancy = fancy
        self.opened = False

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(round(self.x) - self.W // 2, round(self.feet_y) - self.BODY_H - self.LID_H,
                           self.W, self.BODY_H + self.LID_H)

    def draw(self, surface: pygame.Surface) -> None:
        name = ("chest_fancy" if self.fancy else "chest") + ("_open" if self.opened else "")
        tileset.draw_prop(surface, name, round(self.x), round(self.feet_y))


FLASH_RADIUS = 92  # px of Flash's light around the player in a dark cave (`Theme.dark`) ...
FLASH_SOFT = 40    # ... fading out over this much
DARK = (6, 6, 10, 238)


@cache
def _flash_hole(grow: int = 0) -> pygame.Surface:
    """How much darkness Flash takes away around its middle (alpha to
    subtract), its radius `grow` px bigger (its flicker)."""
    radius = FLASH_RADIUS + grow
    r = radius + FLASH_SOFT
    hole = pygame.Surface((2 * r, 2 * r), pygame.SRCALPHA)
    for d in range(r, 0, -2):
        lit = 1.0 if d <= radius else 1 - (d - radius) / FLASH_SOFT
        pygame.draw.circle(hole, (0, 0, 0, round(DARK[3] * lit)), (r, r), d)
    return hole


def _darkness(x: float, y: float, t: float) -> pygame.Surface:
    """The dark over the screen, with Flash's light around (`x`, `y`), flickering a little."""
    dark = pygame.Surface(settings.LOGICAL_SIZE, pygame.SRCALPHA)
    dark.fill(DARK)
    cut_light(dark, x, y, t)
    return dark


def cut_light(surface: pygame.Surface, x: float, y: float, t: float) -> None:
    """Take Flash's light around (`x`, `y`) out of `surface` (only what's in
    the dark is left)."""
    hole = _flash_hole(round(2 * math.sin(t * 7) + 1.2 * math.sin(t * 17)))
    surface.blit(hole, (round(x - hole.get_width() / 2), round(y - hole.get_height() / 2)),
                 special_flags=pygame.BLEND_RGBA_SUB)


class Ball:
    """A Poké Ball lying on the map: Up picks it up (one item, `ball_loot`)."""

    def __init__(self, x: float, feet_y: float):
        self.x, self.feet_y = x, feet_y
        self.taken = False

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(round(self.x) - 10, round(self.feet_y) - 16, 20, 16)

    def draw(self, surface: pygame.Surface) -> None:
        x, ground = round(self.x), round(self.feet_y)
        pygame.draw.ellipse(surface, (0, 0, 0, 70), (x - 6, ground - 2, 12, 4))  # shadow
        tileset.draw_prop(surface, "poke_ball", x, ground)


class Doorway:
    """An archway between maps: a dark opening in a frame of the theme's
    stone, or the theme's `art` (a prop). A `sealed` one is boarded up (the
    boss is still guarding it)."""

    W, H = 34, 50

    def __init__(self, x: float, feet_y: float, palette: Palette, sealed: bool = False, art: str = ""):
        self.x, self.feet_y, self.p = x, feet_y, palette
        self.sealed, self.art = sealed, art

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(round(self.x) - self.W // 2, round(self.feet_y) - self.H, self.W, self.H)

    def draw(self, surface: pygame.Surface) -> None:
        if self.art:
            drawn = tileset.draw_prop(surface, self.art, round(self.x), round(self.feet_y))
            opening = pygame.Rect(drawn.x + drawn.w // 4, drawn.y + drawn.h // 3, drawn.w // 2, drawn.h * 2 // 3)
            self._planks(surface, opening)
            return
        r, p = self.rect, self.p
        arch = [(r.left, r.bottom), (r.left, r.top + 12), (r.left + 5, r.top + 4), (r.centerx, r.top),
                (r.right - 5, r.top + 4), (r.right, r.top + 12), (r.right, r.bottom)]
        pygame.draw.polygon(surface, p.fill_light, arch)
        pygame.draw.polygon(surface, OUTLINE, arch, 1)
        opening = r.inflate(-12, -8).move(0, 4)
        pygame.draw.rect(surface, (14, 14, 24), opening, border_top_left_radius=9, border_top_right_radius=9)
        for y in range(r.top + 14, r.bottom - 2, 8):  # stone courses
            pygame.draw.line(surface, p.fill, (r.left + 1, y), (opening.left - 1, y))
            pygame.draw.line(surface, p.fill, (opening.right, y), (r.right - 1, y))
        pygame.draw.rect(surface, p.top, (r.left - 2, r.top + 1, 6, 3))  # a bit of grass / snow
        pygame.draw.rect(surface, p.top, (r.right - 4, r.top + 3, 6, 3))
        self._planks(surface, opening)

    def _planks(self, surface: pygame.Surface, opening: pygame.Rect) -> None:
        if self.sealed:
            for y in (opening.top + 8, opening.centery + 2, opening.bottom - 8):
                plank = pygame.Rect(opening.left - 3, y - 2, opening.width + 6, 5)
                pygame.draw.rect(surface, WOOD, plank)
                pygame.draw.rect(surface, OUTLINE, plank, 1)


class Ladder:
    """A dungeon room's ladder: "down" sticks out of a hole in the floor,
    "up" climbs to a hole in the ceiling (`ceiling_y`). A `sealed` one is
    boarded up (a boss guards it)."""

    def __init__(self, kind: str, x: float, feet_y: float, ceiling_y: float, sealed: bool = False):
        self.kind, self.x, self.feet_y, self.ceiling_y = kind, x, feet_y, ceiling_y
        self.sealed = sealed

    @property
    def rect(self) -> pygame.Rect:
        if self.kind == "down":
            return pygame.Rect(round(self.x) - 16, round(self.feet_y) - 40, 32, 40)
        return pygame.Rect(round(self.x) - 12, round(self.feet_y) - 50, 24, 50)

    @property
    def prompt_top(self) -> float:
        return self.feet_y - 62 if self.kind == "down" else self.feet_y - 72

    def draw(self, surface: pygame.Surface) -> None:
        x, ground = round(self.x), round(self.feet_y)
        if self.kind == "down":
            hole = pygame.Rect(x - 15, ground - 3, 30, 12)
            pygame.draw.ellipse(surface, (10, 8, 16), hole)
            pygame.draw.ellipse(surface, OUTLINE, hole, 1)
            top, bottom = ground - 14, ground + 5
        else:
            top, bottom = round(self.ceiling_y) - 2, ground
            hole = pygame.Rect(x - 14, top - 8, 28, 12)
            pygame.draw.ellipse(surface, (10, 8, 16), hole)
        # The ladder prop's middle (two rungs, 16 px) repeated from the bottom up.
        art = tileset.prop("ladder")
        segment = art.subsurface(LADDER_SEGMENT)
        w, h = segment.get_size()
        y = bottom
        while y > top:
            part = min(h, y - top)
            surface.blit(segment, (x - w // 2, y - part), (0, h - part, w, part))
            y -= part
        top_row = pygame.Rect(LADDER_SEGMENT.x, LADDER_SEGMENT.y - 1, w, 1)
        surface.blit(art, (x - w // 2, top - 1), top_row)  # the rails' rounded tops
        if self.sealed:  # rocks piled against it
            for dx, dy, r in ((-9, -6, 7), (6, -7, 8), (-1, -15, 7)):
                pygame.draw.circle(surface, (96, 90, 104), (x + dx, ground + dy), r)
                pygame.draw.circle(surface, OUTLINE, (x + dx, ground + dy), r, 1)
