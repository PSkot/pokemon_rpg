"""Turn-based battle screen: enemies on the left, the player's party on the right.

Each round has two phases. First every party member picks an action
through the menus; then everyone's actions (the enemies' too) are carried
out one at a time, fastest first, with animations.
"""

import math
import random
from collections import Counter
from dataclasses import dataclass, replace
from functools import cache

import pygame

from .. import settings
from . import battle_fx, clone_fx
from .clone_battle import CloneBattle
from .reactive import TELEGRAPH, ReactiveBattle
from ..dev import DEV
from ..engine import hats, ui
from ..engine.animation import Animation
from ..engine.scene import Scene, Transition
from ..mechanics.combat import MAX_STAGE, STAGE_STATS, Hit, damage, hit_chance, stage_factor
from ..mechanics.items import MEDICINE, Bag, Medicine
from ..mechanics.loot import LootTable, Reward, merge, wild_loot, worn_drops
from ..mechanics.moves import Move, describe, spread_status_share
from ..mechanics.pokemon import MAX_LEVEL, SPECIES, Monster, animations
from ..mechanics.sky import FATIGUE, SKY_MOVES, WINDS, Wind, roll_wind
from ..mechanics.status import FULLY_PARALYZED, PARALYSIS_SPEED, ROUND_DAMAGE, STATUSES, THAW_CHANCE
from ..mechanics.type_chart import COLORS, effectiveness
from ..mechanics.type_chart import name as type_name
from ..world.themes import MEADOW_BACKDROP, Backdrop

HORIZON_Y = 118
PANEL_Y = 264  # top of the menu windows

ENEMY_WINDOW = pygame.Rect(6, PANEL_Y, 200, 90)
ENEMY_HP_X = 62  # the right edge of an enemy's HP in its row, from the window's right edge (clear of a status badge)
COMMAND_WINDOW = pygame.Rect(210, PANEL_Y, 104, 90)
PARTY_WINDOW = pygame.Rect(318, PANEL_Y, 316, 90)
SKILL_WINDOW = pygame.Rect(6, PANEL_Y, 308, 90)  # opens over the enemy + command windows
ROW_H = 19   # menu line height
LIST_ROWS = 4  # rows that fit in the skill/item list
PAD = 9      # space above the first line in a window
MESSAGE_WINDOW = pygame.Rect(6, 6, 628, PAD * 2 + ROW_H)
INFO_WINDOW = MESSAGE_WINDOW.move(0, 16)  # item and skill descriptions, below the key hints
INFO_SIZE, INFO_LINE_H = 24, 14  # a skill's description: font size and line height (it can take a few lines)

COMMANDS = ["Fight", "Skills", "Item", "Run"]
SKY_COMMANDS = ["Fight", "Skills", "Item", "Sky"]  # a sky battle (no running): Fly and Perch
TARGET_TEXT = {"enemy": "Enemy", "ally": "Ally", "self": "Self"}
SPREAD_TEXT = {"enemy": "All", "ally": "Party"}
STAT_NAMES = {"attack": "attack", "defense": "defense", "speed": "speed", "accuracy": "accuracy"}
STAT_ABBREV = {"attack": "ATK", "defense": "DEF", "speed": "SPD", "accuracy": "ACC"}
SEED_COLOR = (150, 220, 90)
CONFUSED_COLOR = (230, 150, 230)
WOUND_COLOR = (230, 90, 90)
TRIGGER_COLOR = (255, 200, 120)
TARGETED_COLOR = (255, 236, 150)  # names under the Pokémon earlier party members aim at  # a move set off by another (Move.triggers)
CONFUSION_ROUNDS = (2, 5)   # turns a confusion lasts (counted on its own turns)
CONFUSION_SELF_HIT = 0.5    # chance a confused Pokémon hurts itself instead of acting
SELF_HIT = Move("its confusion", 40, "self")  # typeless, as in Gen 1
BIND_ROUNDS = (2, 5)
BLEED_ROUNDS = 3  # rounds a wound hurts (buffs that wound, Move.bleed)
REST_ROUNDS = 2
EFFECT_ROUNDS = 3  # rounds Exposing and Spiked last
HEAL_COLOR = (120, 230, 120)
# Running away (wild battles): the chance, in %, by the runner's level minus
# the highest enemy level: RUN_EVEN at an even match, RUN_PER_LEVEL more
# or less per level, between RUN_MIN and RUN_MAX (never sure).
RUN_EVEN = 50
RUN_PER_LEVEL = 5
RUN_MIN = 10
RUN_MAX = 90
XP_COLOR = (88, 168, 248)
ENEMY_BAR = (30, 5)  # an enemy's HP bar under its feet (w, h)
ENEMY_BAR_GAP = 5    # feet to the bar's top
QUEST_COLOR = (120, 200, 255)  # quest progress in the rewards

CONFIRM_KEYS = (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z)
CANCEL_KEYS = (pygame.K_x, pygame.K_BACKSPACE)

STEP_FORWARD = 14    # px the party member choosing a command steps out of line
ATTACK_STEP = 28     # px a combatant steps forward to act

# Pacing of a round, in seconds.
ROUND_START_PAUSE = 0.4  # after the last command is chosen
WIND_UP_TIME = 0.4       # stepping forward, with the move's name shown
IMPACT_HOLD = 0.35       # extra time on the last frame after the hit lands
STEP_BACK_TIME = 0.4     # stepping back into line
STATUS_MESSAGE_TIME = 1.0  # "is fast asleep", "is hurt by poison", ...
LOWER_CHANCE = 50  # % each enemy's stat falls to Intimidate, Sand Veil or a Dread Mask at a battle's start
QUICK_MESSAGE_TIME = 0.7   # "is quick to act!"
REGEN_MESSAGE_TIME = 0.8   # "restored 2 HP."
ACTION_PAUSE = 0.6       # quiet gap (no message) before the next action
VICTORY_PAUSE = 1.0      # "You won!", before the XP is handed out
TRAINER_XP = 0.45        # XP × this from a trainer's Pokémon (3× wild's)
WILD_XP = 0.15           # ... and from wild ones (quests are the main source of XP)
# Catch-up: a wild battle's XP is worth more to a low-level member: ×CATCH_UP
# up to CATCH_UP_FULL, fading evenly to ×1 at CATCH_UP_END (the first routes,
# where a Pidgey is worth 2 XP and the starter needs 91 for a level).
CATCH_UP = 3.0
CATCH_UP_FULL, CATCH_UP_END = 10, 20


def catch_up(level: int) -> float:
    """The wild-XP factor for a member at `level` (see CATCH_UP)."""
    if level <= CATCH_UP_FULL:
        return CATCH_UP
    if level >= CATCH_UP_END:
        return 1.0
    return CATCH_UP - (CATCH_UP - 1) * (level - CATCH_UP_FULL) / (CATCH_UP_END - CATCH_UP_FULL)
XP_FILL_TIME = 1.2       # seconds for an XP bar to fill completely
XP_MESSAGE_TIME = 0.8    # after a party member's XP bar has filled
LEVEL_UP_TIME = 1.2      # "grew to Lv6!"
EVOLVE_INTRO_TIME = 1.5  # "What? Bulbasaur is evolving!"
EVOLVE_TIME = 4.0        # flashing between the old and the new form
EVOLVE_MESSAGE_TIME = 2.0  # "evolved into Ivysaur!" / "stopped evolving!"
HIT_TIME = 0.35      # seconds a hit combatant shakes and flickers
HEAL_TIME = 0.8      # seconds healing sparkles rise around a combatant
FADE_TIME = 0.5      # seconds a fainting combatant takes to fade
HP_DRAIN_TIME = 0.6  # seconds for an HP bar to drain completely
BERRY_REGEN_ROUNDS = 3  # a Lingering berry heals for this many rounds
POPUP_TIME = 0.9     # seconds a damage number stays up
FAINTED_OPACITY = 0.35  # fainted party members stay visible, dimmed
# A sky battle's fliers: px above their place in line ...
HOVER_LIFT = 12   # ... in the air (bobbing by HOVER_BOB)
HOVER_BOB = 3
UP_HIGH_LIFT = 92  # ... up high (Fly's first round)
LIFT_RATE = 5      # how fast they get there (share of the way a second, roughly)
WIND_MESSAGE_TIME = 1.6  # the round's wind, when it changes
FATIGUE_COLOR = (200, 200, 255)
WIND_WINDOW = pygame.Rect(452, 48, 182, 40)  # top right: this round's wind and the next
WIND_COLORS = {"Calm": (190, 190, 200), "Tailwind": (130, 220, 130), "Headwind": (240, 130, 110),
               "Updraft": (130, 200, 250)}

# Feet positions for the player's side, by party size: a diagonal column, as
# in the classic Final Fantasy games. Enemies use the mirror image.
PARTY_SLOTS = {
    1: [(492, 205)],
    2: [(472, 180), (512, 236)],
    3: [(452, 160), (492, 200), (532, 240)],
    # Bigger groups (bosses) stand in two staggered lines.
    4: [(450, 170), (490, 232), (540, 160), (580, 222)],
    5: [(440, 160), (470, 205), (500, 250), (555, 180), (590, 232)],
    6: [(430, 158), (462, 204), (494, 250), (540, 172), (572, 218), (604, 260)],
}


def row_height(n: int) -> int:
    """The party and enemy windows' rows squeeze together for big groups."""
    return ROW_H if n <= 4 else 15 if n == 5 else 12


class Combatant:
    """A Pokémon taking part in a battle: where it stands, what it is
    animating, and its battle-only state (stat stages, shield, charging,
    Leech Seed, ...)."""

    def __init__(self, monster: Monster, label: str, pos: tuple[int, int], enemy: bool):
        self.monster = monster
        self.label = f"Replica {label}" if monster.clone else label
        self.x, self.feet_y = pos
        self.enemy = enemy
        self.anims = animations(monster.species, monster.scale)
        self.anim = self.anims["idle"]
        self.anim_time = 0.0
        self.step = 0.0        # how far it has stepped forward, towards the other side
        self.step_goal = 0.0
        self.hit_time = 0.0    # > 0 while shaking from a hit
        self.heal_time = 0.0   # > 0 while healing sparkles show
        self.opacity = 1.0 if monster.alive else FAINTED_OPACITY
        self.shown_hp = float(monster.hp)  # drains towards the real HP
        self.stages = dict.fromkeys(STAGE_STATS, 0)  # -6 … +6 (Growth, Growl, ...)
        self.shield = 0        # rounds of Leaf Shield left
        self.charging: Action | None = None  # a charged move that fires next round
        self.recharging = False  # after Hyper Beam: rests next round
        self.seeded_by: Combatant | None = None  # Leech Seed: who gets the drained HP ...
        self.seed = 0.0                           # ... and what share of max HP each round
        self.toxic = 0         # badly poisoned: poison damage is toxic/16 of max HP, growing
        self.confused = 0      # turns of confusion left
        self.flinched = False  # loses its turn this round (hit by a flinching move first)
        self.focused = False   # Focus Energy: crit chance ×4
        self.bound = 0         # rounds left bound by Wrap/Clamp ...
        self.bind_share = 0.0  # ... losing this share of max HP each round
        self.bleed = 0         # rounds left wounded ...
        self.bleed_share = 0.0  # ... losing this share of max HP each round
        # Status moves' buffs: rounds left Exposed (taking more damage) / Spiked ...
        self.exposed, self.expose_share = 0, 0.0
        self.spikes, self.spikes_share = 0, 0.0
        self.empowered = 0.0     # its next damaging move deals this much more
        # ... and what came with its status or confusion (Siphoning: (who, share)).
        self.siphon: tuple | None = None
        self.nightmare = 0.0
        self.shock = 0.0
        self.madness = 0
        self.contagion: tuple | None = None  # (% chance a round, who, the move) it spreads
        self.seed_spread = False
        self.berry_used = False  # its berry can be eaten once per battle (Seedy: maybe more)
        # Talents' battle state (talents.py):
        self.sturdy_used = self.second_wind_used = self.world_tree_used = False  # once a battle
        self.taunt = 0     # rounds left drawing the enemies' attacks (Taunting Growl)
        self.streak, self.streak_type = 0, ""  # moves of one type used in a row (Ripening, Momentum, ...)
        self.acted = False  # it has moved this round (Ambush)
        self.hit_by: set = set()  # who hit it this round (Gang Up)
        self.used: set[str] = set()  # moves used this battle (Sunlit: Growth)
        self.berry_regen = 0     # rounds left of a Lingering berry's healing ...
        self.berry_regen_hp = 0  # ... HP a round
        self.last_target: Combatant | None = None  # who it aimed at last (the target menu starts there)
        self.last_command = 0  # what it chose last (its menus open there): the command ...
        self.last_skill = 0    # ... and the skill
        self.evolving: Animation | None = None  # the new form's idle pose, while evolving
        self.evolve_time = 0.0
        self.shown_xp = self.xp_goal = self.xp_fraction  # the XP bar fills towards its goal
        # A sky battle (sky.py): a flier is a Flying-type party member. It
        # hovers (drawn `lift` px up), perches, and feels the wind.
        self.flier = False
        self.perched = False
        self.wind = WINDS["Calm"]
        self.lift = 0.0
        self.bob = random.random() * math.tau
        # A replica (clone_battle.py): rounds until it charges its special,
        # whether it's charged (it fires on its next turn), turns left Broken.
        self.special_wait, self.special_ready, self.broken = 1, False, 0
        self.clock = 0.0

    @property
    def alive(self) -> bool:
        return self.monster.alive

    @property
    def guarded(self) -> bool:
        """Magic Guard: no damage from status, seeds, binds, wounds or nightmares."""
        return self.monster.has_effects and bool(self.monster.talent("magic_guard"))

    @property
    def status(self) -> str:
        return self.monster.status

    @property
    def can_choose(self) -> bool:
        """Alive and not busy charging a move or recharging. (Asleep or
        frozen Pokémon choose too, but only items work: `dozing`.)"""
        return self.alive and self.charging is None and not self.recharging

    @property
    def dozing(self) -> bool:
        """Asleep or frozen: it can use an item, but not a move."""
        return self.status in ("sleep", "freeze")

    @property
    def speed(self) -> float:
        speed = self.monster.speed * stage_factor(self.stages["speed"]) * self.wind.speed
        return speed * PARALYSIS_SPEED if self.status == "paralysis" else speed

    @property
    def up_high(self) -> bool:
        """Fly's first round: out of reach of attacks."""
        return self.charging is not None and self.charging.choice.airborne

    @property
    def types(self) -> tuple[str, ...]:
        """Its types in battle: a perched flier isn't Flying (Ground moves hit it)."""
        types = self.monster.species.types
        if not self.perched:
            return types
        return tuple(t for t in types if t != "flying") or ("normal",)

    @property
    def xp_fraction(self) -> float:
        """How far it is from its level to the next."""
        done, needed = self.monster.xp_progress
        return done / needed if needed else 0.0

    def fill_xp(self, goal: float) -> float:
        """Let the XP bar fill up to `goal`; returns how long that takes."""
        self.xp_goal = goal
        return max(0.0, goal - self.shown_xp) * XP_FILL_TIME

    def revive(self, hp: int) -> None:
        """Back on its feet, with its battle-only state and status cleared."""
        self.monster.hp = hp
        self.monster.cure()
        self.stages = dict.fromkeys(STAGE_STATS, 0)
        self.shield, self.charging, self.recharging = 0, None, False
        self.seeded_by, self.seed, self.toxic = None, 0.0, 0
        self.confused, self.flinched, self.focused, self.bound = 0, False, False, 0

    @property
    def flip(self) -> bool:
        return not self.enemy  # sprites face right; the party faces left

    @property
    def draw_x(self) -> float:
        shake = math.sin(self.hit_time * 70) * 2 if self.hit_time else 0.0
        return self.x + (self.step if self.enemy else -self.step) + shake

    @property
    def sprite_feet_y(self) -> int:
        return self.feet_y + self.monster.species.foot_sink

    @property
    def body_rect(self) -> pygame.Rect:
        """The standing pose's body, at its place in line (for cursors, effects)."""
        return self.anims["idle"].body_rect(0, self.x, self.sprite_feet_y - round(self.lift), self.flip)

    @property
    def lift_goal(self) -> float:
        if not self.flier or not self.alive or self.perched:
            return 0.0
        return UP_HIGH_LIFT if self.up_high else HOVER_LIFT

    def play(self, anim: Animation) -> None:
        self.anim, self.anim_time = anim, 0.0

    def stand(self) -> None:
        self.play(self.anims["idle"])

    def update(self, dt: float) -> None:
        self.anim_time += dt
        self.clock += dt
        self.step += (self.step_goal - self.step) * min(1.0, dt * 14)
        self.bob += dt * 3
        goal = self.lift_goal
        if goal == HOVER_LIFT:
            goal += math.sin(self.bob) * HOVER_BOB
        self.lift += (goal - self.lift) * min(1.0, dt * LIFT_RATE)
        self.hit_time = max(0.0, self.hit_time - dt)
        self.heal_time = max(0.0, self.heal_time - dt)
        if not self.hit_time:  # a fainting hit finishes shaking before the fade
            goal = 1.0 if self.alive else 0.0 if self.enemy else FAINTED_OPACITY
            rate = dt / FADE_TIME
            self.opacity += max(-rate, min(rate, goal - self.opacity))
        drain = self.monster.max_hp * dt / HP_DRAIN_TIME
        self.shown_hp += max(-drain, min(drain, self.monster.hp - self.shown_hp))
        self.shown_xp = min(self.xp_goal, self.shown_xp + dt / XP_FILL_TIME)
        if self.evolving:
            self.evolve_time += dt

    def draw(self, surface: pygame.Surface, shadow_color) -> None:
        if self.opacity <= 0:
            return
        x = self.draw_x
        if self.alive:
            high = max(0.3, 1 - self.lift / (UP_HIGH_LIFT * 1.4))  # (smaller the higher it flies)
            shadow = pygame.Rect(0, 0, round(self.body_rect.w * 0.8 * high), round(8 * high))
            shadow.center = (round(x), self.feet_y)
            pygame.draw.ellipse(surface, shadow_color, shadow)
        if self.evolving:
            self._draw_evolving(surface)
            return
        if self.hit_time and int(self.hit_time * 30) % 2:
            return  # flicker
        i = self.anim.index_at(self.anim_time)
        frame = self.anim.frame(i, self.flip)
        box = self.anim.place(i, x, self.sprite_feet_y - round(self.lift), self.flip)
        if self.monster.clone:
            clone_fx.draw(surface, frame, box, self.clock, self.opacity, self.special_ready and self.alive)
        else:
            if self.opacity < 1:
                frame = frame.copy()
                frame.set_alpha(round(255 * self.opacity))
            surface.blit(frame, box)
        hats.draw_worn(surface, self.monster, self.anim, i, box, self.flip, round(255 * self.opacity))
        if self.shield and self.alive:
            self._draw_shield(surface)
        if self.heal_time:
            self._draw_sparkles(surface)

    def _draw_evolving(self, surface: pygame.Surface) -> None:
        """A white silhouette switching between the old and the new form,
        faster and faster (from 1 to 10 times a second)."""
        t = self.evolve_time
        cycles = t + 1.125 * t * t
        anim = self.evolving if math.sin(cycles * 2 * math.pi) > 0 else self.anims["idle"]
        box = anim.place(0, self.draw_x, self.sprite_feet_y - round(self.lift), self.flip)
        surface.blit(_silhouette(anim.frame(0, self.flip)), box)

    def _draw_sparkles(self, surface: pygame.Surface) -> None:
        """Small crosses rising up through the body while it heals."""
        t = 1 - self.heal_time / HEAL_TIME  # 0 → 1
        body = self.body_rect
        for i in range(6):
            phase = (t * 1.6 + i / 6) % 1.0
            x = round(self.draw_x + math.sin(i * 2.4) * body.w * 0.4)
            y = round(body.bottom - phase * (body.h + 8))
            color = HEAL_COLOR if i % 2 else ui.WHITE
            pygame.draw.line(surface, color, (x - 2, y), (x + 2, y))
            pygame.draw.line(surface, color, (x, y - 2), (x, y + 2))

    def _draw_shield(self, surface: pygame.Surface) -> None:
        bubble = self.body_rect.inflate(14, 10)
        bubble.centerx = round(self.draw_x)
        layer = pygame.Surface(bubble.size, pygame.SRCALPHA)
        pygame.draw.ellipse(layer, (150, 240, 140, 50), layer.get_rect())
        pygame.draw.ellipse(layer, (200, 255, 190, 150), layer.get_rect(), 1)
        surface.blit(layer, bubble)


def _hit_count(move: Move) -> int:
    """How many times a move hits this use: 2-5 times as in Gen 1 (2 or 3
    each 3/8 of the time, 4 or 5 each 1/8)."""
    lo, hi = move.hits
    if lo == hi:
        return lo
    weights = {2: 3, 3: 3, 4: 1, 5: 1}
    counts = list(range(lo, hi + 1))
    return random.choices(counts, weights=[weights.get(n, 1) for n in counts])[0]


_silhouettes: dict[pygame.Surface, pygame.Surface] = {}


def _silhouette(frame: pygame.Surface) -> pygame.Surface:
    """`frame` in plain white."""
    if frame not in _silhouettes:
        _silhouettes[frame] = pygame.mask.from_surface(frame).to_surface(setcolor=(255, 255, 255, 255),
                                                                         unsetcolor=(0, 0, 0, 0))
    return _silhouettes[frame]


Choice = Move | Medicine  # what a combatant can do on its turn


@dataclass
class Action:
    """What one combatant will do this round. No choice: it couldn't pick
    one (asleep or frozen), but still gets a turn to wake up or thaw."""
    user: Combatant
    choice: Choice | None
    target: Combatant
    first: bool = False  # gear (Quick Claw) lets it move before the others this round
    special: str = ""    # a replica's: "fire" its special, or "reel" (Broken: a lost turn)


@dataclass
class Popup:
    """A number or word that bounces up from a combatant (damage, "ATK UP")."""
    text: str
    pos: tuple[float, float]  # logical, bottom centre
    color: tuple[int, int, int]
    t: float = 0.0

    @property
    def lift(self) -> float:
        """Height above `pos`: a bounce that settles."""
        return abs(math.sin(self.t * 9)) * 12 * math.exp(-self.t * 4)


def _labels(monsters: list[Monster]) -> list[str]:
    """Names, with A, B, ... added when a species appears more than once."""
    counts = Counter(m.name for m in monsters)
    seen: Counter = Counter()
    labels = []
    for m in monsters:
        if counts[m.name] > 1:
            labels.append(f"{m.name} {chr(ord('A') + seen[m.name])}")
            seen[m.name] += 1
        else:
            labels.append(m.name)
    return labels


def _side(monsters: list[Monster], enemy: bool) -> list[Combatant]:
    slots = PARTY_SLOTS[len(monsters)]
    if enemy:
        slots = [(settings.LOGICAL_SIZE[0] - x, y) for x, y in slots]
    return [Combatant(m, label, pos, enemy)
            for m, label, pos in zip(monsters, _labels(monsters), slots)]


@cache
def _wind_icon(surface: pygame.Surface, wind: str, center: tuple[int, int]) -> None:
    """A small sign for a wind: arrows towards the enemies (a tailwind),
    back at the party (a headwind) or up (an updraft); a dash when calm."""
    x, y = center
    color = WIND_COLORS[wind]
    if wind == "Calm":
        pygame.draw.line(surface, color, (x - 5, y), (x + 5, y), 2)
        return
    for dy in (-3, 3):
        if wind == "Updraft":
            ax = x + dy
            pygame.draw.line(surface, color, (ax, y + 5), (ax, y - 4))
            pygame.draw.lines(surface, color, False, [(ax - 2, y - 2), (ax, y - 4), (ax + 2, y - 2)])
        else:
            d = -1 if wind == "Tailwind" else 1  # (the party faces left, at the enemies)
            pygame.draw.line(surface, color, (x - 5, y + dy), (x + 5, y + dy))
            tip = x + 5 * d
            pygame.draw.lines(surface, color, False, [(tip - 2 * d, y + dy - 2), (tip, y + dy), (tip - 2 * d, y + dy + 2)])


def _background(b: Backdrop) -> pygame.Surface:
    w, _ = settings.LOGICAL_SIZE
    if b.art:
        art = pygame.image.load(settings.ASSETS / "sprites" / "pixellab" / "backdrops" / b.art).convert()
        return pygame.transform.scale(art, (w, PANEL_Y))
    bg = pygame.Surface((w, PANEL_Y))
    for y in range(HORIZON_Y):
        t = y / HORIZON_Y
        pygame.draw.line(bg, [round(a + (c - a) * t) for a, c in zip(b.sky_top, b.sky_bottom)], (0, y), (w, y))
    # Distant hills along the horizon.
    for cx, rw, rh, color in [(80, 260, 60, b.hills[0]), (330, 320, 44, b.hills[1]), (560, 280, 70, b.hills[0])]:
        pygame.draw.ellipse(bg, color, (cx - rw // 2, HORIZON_Y - rh // 2, rw, rh))
    # The field, with stripes spaced further apart towards the viewer.
    for y in range(HORIZON_Y, PANEL_Y):
        t = (y - HORIZON_Y) / (PANEL_Y - HORIZON_Y)
        pygame.draw.line(bg, [round(a + (c - a) * t) for a, c in zip(b.field_far, b.field_near)], (0, y), (w, y))
    y, gap = HORIZON_Y + 4, 4.0
    while y < PANEL_Y:
        pygame.draw.line(bg, b.stripe, (0, round(y)), (w, round(y)))
        y += gap
        gap *= 1.35
    return bg


class BattleScene(CloneBattle, ReactiveBattle, Scene):
    """Runs the menus and the rounds.

    Menus (`self.menu`):
      command  Fight / Skills / Item / Run for the current party member
      skills   the member's moves
      sky      a sky battle's flier: Fly and Perch (`SKY_MOVES`)
      items    medicine from the bag
      target   pick who the chosen move or item is aimed at
      busy     a script is playing (intro, or the round's actions)
      end      one side has no Pokémon left standing

    Scripts are generators that change the scene and yield how many seconds
    to wait before they continue.
    """

    def __init__(self, return_to: Scene, party: list[Monster], enemies: list[Monster], bag: Bag,
                 loot: LootTable | None = None, backdrop: Backdrop = MEADOW_BACKDROP, boss: bool = False,
                 trainer: str = "", bonus: LootTable | None = None, on_win=None, prize: int = 0,
                 evolves=None, wave: tuple[int, int] | None = None, next_battle=None, drops: bool = True,
                 sky: bool = False, reactive: bool = False):
        self.return_to = return_to
        # A reactive battle (reactive.py: the Pokémon League): attacks are
        # parried, dodged and struck on the beat; the party's Focus.
        self.reactive = reactive
        self.reaction = None
        self.focus = 0
        self.resonance = False
        # A gym's arena: (this wave, how many), and what makes the next
        # wave's battle, which follows straight on from a win (None: back
        # to `return_to`).
        self.wave = wave
        self.next_battle = next_battle
        self.backdrop = backdrop
        self.boss = boss  # the area's boss group (changes the intro)
        self.trainer = trainer  # a trainer's team ("" = wild): no running, more XP
        self.bonus = bonus  # rolled once (at the highest enemy level) when the party wins
        self.prize = prize  # Poké Dollars a trainer pays when the party wins
        self.scattered = 0  # Poké Dollars the party's Pay Day scattered, picked up if it wins
        # Called when the party wins; returns (text, detail) rows for the
        # rewards (quest progress: Pokémon counted, quest items dropped).
        self.on_win = on_win
        # Whether a party member that leveled up evolves (its evolution is
        # unlocked by its quest, quests.can_evolve); None: nobody does.
        self.evolves = evolves
        self.party = _side(party, enemy=False)
        self.enemies = _side(enemies, enemy=True)
        # A sky battle (sky.py): the party's fliers get the Sky command, and
        # the wind changes every round; this round's and the next.
        self.sky = sky
        self.commands = SKY_COMMANDS if sky else COMMANDS
        self.wind = self.next_wind = WINDS["Calm"]
        if sky:
            for c in self.party:
                c.flier = "flying" in c.monster.species.types
                c.lift = HOVER_LIFT if c.flier and c.alive else 0.0
            self.wind = WINDS[roll_wind()]
            self.next_wind = WINDS[roll_wind(self.wind.name)]
        self.sky_choice = 0  # the Sky list's cursor
        self.run_tried = False  # (reset each round: `_start_round`)
        self.bag = bag
        self.loot = loot or wild_loot()  # rolled once per enemy when the party wins (at its level)
        self.drops = drops  # False: no loot or worn gear drops (the Battle Tower)
        self.rewards: ui.ListPanel | None = None
        self.command = 0        # cursor positions
        self.skill = 0
        self.ordering = False   # the Skills list's highlighted move is being moved (O)
        self.item = 0
        self.item_top = 0   # first item shown, when the list scrolls
        self.target = 0
        self.aim: Choice | None = None  # the move or item being aimed in the target menu
        self.aim_from = "command"       # menu to go back to from the target menu
        self.blink = 0.0
        self.actions: list[Action] = []
        self.actor_index = 0
        self.message = ""
        self.popups: list[Popup] = []
        self.fx = battle_fx.Fx()  # moves' effects
        self.won = False
        self.stop_evolving = False  # X pressed while a party member evolves
        self.lost = False  # the whole party fainted (running away is neither)
        for i, c in enumerate(c for c in self.enemies if c.monster.clone):
            c.special_wait += i  # (replicas take turns: not all charging in the same round)
        self.challenge = None  # a replica's special being answered (clone_games.py)
        self.answer_options: list[Combatant] = []  # menu "answer": who can answer it ...
        self.answer_index = 0                      # ... and who's picked
        self.menu = "busy"
        self.wait = 0.0
        self.script = self._intro()

    @property
    def everyone(self) -> list[Combatant]:
        return self.party + self.enemies

    # ------------------------------------------------------------- choosing

    @property
    def actor(self) -> Combatant:
        """The party member choosing an action."""
        return self.party[self.actor_index]

    @property
    def choosing(self) -> bool:
        return self.menu in ("command", "skills", "sky", "items", "target")

    def _available(self, medicine: Medicine) -> int:
        """How many are left in the bag, minus those already picked this round."""
        picked = sum(1 for a in self.actions if a.choice is medicine)
        return self.bag.medicine[medicine.name] - picked

    def _medicine(self) -> list[Medicine]:
        """The medicine the current party member can pick from."""
        return [m for m in MEDICINE.values() if not (m.escape or m.valuable or m.repel) and self._available(m) > 0]

    def _start_round(self) -> None:
        self.actions = []
        self.run_tried = False  # one try at running a round (undoing a failed try doesn't give another)
        self.actor_index = -1
        self._next_actor()

    def _next_actor(self) -> None:
        """Move on to the next party member who can choose, or start the round."""
        i = self.actor_index + 1
        while i < len(self.party) and not self.party[i].can_choose:
            i += 1
        if i == len(self.party):
            self._run_round()
        else:
            self.actor_index, self.menu = i, "command"
            self._restore_cursor()

    def _restore_cursor(self) -> None:
        """The menus open where the current member chose last time."""
        c = self.actor
        self.command = c.last_command
        self.skill = min(c.last_skill, max(0, len(c.monster.moves) - 1))
        self.item = self.item_top = 0
        self.ordering = False

    def _previous_actor(self) -> None:
        """Undo the last chosen action and let that party member choose again."""
        if self.actions:
            self.actor_index = self.party.index(self.actions.pop().user)
            self.menu = "command"
            self._restore_cursor()

    def run_chance(self, runner: Combatant) -> int:
        """The % chance that `runner` gets the party away (`RUN_EVEN` ...)."""
        top = max((c.monster.level for c in self.enemies if c.alive), default=0)
        return max(RUN_MIN, min(RUN_MAX, RUN_EVEN + RUN_PER_LEVEL * (runner.monster.level - top)))

    def _try_to_run(self) -> None:
        """The current party member tries to run: away, or it loses its turn."""
        self.run_tried = True
        if random.random() * 100 < self.run_chance(self.actor):
            self.next_scene = Transition(self, self.return_to, flashes=0)
            return
        self.message = "Can't escape!"
        self._popup(self.actor, "FAILED", ui.GREY)
        self.actions.append(Action(self.actor, None, self.actor))  # (its turn is spent)
        self._next_actor()

    def _candidates(self, user: Combatant, choice: Choice) -> list[Combatant]:
        """Who `user` can aim `choice` at."""
        own_side = self.enemies if user.enemy else self.party
        if isinstance(choice, Medicine):  # own side; Revive only on the fainted
            return [c for c in own_side if c.alive != choice.revive]
        if choice.target == "self":
            return [user] if user.alive else []
        side = own_side if choice.target == "ally" else self.party if user.enemy else self.enemies
        return [c for c in side if c.alive]

    def _targets(self) -> list[Combatant]:
        return self._candidates(self.actor, self.aim)

    def _choose(self, choice: Choice) -> None:
        targets = self._candidates(self.actor, choice)
        if isinstance(choice, Move) and choice.target == "self":
            if targets:  # nothing to aim
                self._commit(choice, targets[0])
            return
        if not targets:
            return  # e.g. a Revive with nobody fainted
        self.aim_from, self.aim, self.menu = self.menu, choice, "target"
        self.blink = 0.0
        # Start on whoever it aimed at last (if that's still an option), else itself / the first.
        start = self.actor.last_target if self.actor.last_target in targets else self.actor
        self.target = targets.index(start) if start in targets else 0

    def _commit(self, choice: Choice, target: Combatant) -> None:
        self.actions.append(Action(self.actor, choice, target))
        if self.menu == "target":
            self.actor.last_target = target
        self._next_actor()

    def _tapped(self, pos: tuple[float, float]) -> Combatant | None:
        """The combatant at `pos`: its sprite, or its row in the enemy or party window."""
        x, y = pos
        if PARTY_WINDOW.collidepoint(pos):
            row = int((y - PARTY_WINDOW.y - PAD + 3) // self._party_row_h)
            return self.party[row] if 0 <= row < len(self.party) else None
        if ENEMY_WINDOW.collidepoint(pos) and not self._list_open:
            rows = self._enemy_rows()
            row = int((y - ENEMY_WINDOW.y - PAD + 3) // self._enemy_row_h)
            return rows[row] if 0 <= row < len(rows) else None
        hits = [c for c in self.everyone if c.opacity > 0 and c.body_rect.inflate(12, 12).collidepoint(pos)]
        return max(hits, key=lambda c: c.feet_y, default=None)  # (the one in front)

    def tap(self, pos: tuple[float, float], drag: bool) -> None:
        """Aiming by touch: tapping a target aims at it, tapping it again
        confirms. Tapping an enemy in the command menu fights it."""
        if not drag and (self._react_tap(pos) or self._clone_tap(pos)):
            return
        c = None if drag else self._tapped(pos)
        if c is None:
            return
        if self.menu == "command" and c.enemy and c.alive and not self.actor.dozing:
            self.actor.last_command = 0  # (Fight)
            self._choose(self.actor.monster.basic_attack)  # (aims, unless it hits everyone)
            if self.menu == "target" and c in self._targets():
                self._commit(self.aim, c)
        elif self.menu == "target" and c in self._targets():
            targets = self._targets()
            if self._spread_aim or targets[self.target] is c:  # (a spread move: tapping any of them)
                self._commit(self.aim, c)
            else:
                self.target, self.blink = targets.index(c), 0.0

    def handle_event(self, event: pygame.event.Event) -> None:
        if self._react_key(event) or self._clone_key(event) or event.type != pygame.KEYDOWN:
            return
        key = event.key
        up = key in (pygame.K_UP, pygame.K_LEFT)
        down = key in (pygame.K_DOWN, pygame.K_RIGHT)
        if self.menu == "command":
            self.message = ""  # (e.g. "no running" from the last key)
            if key in (pygame.K_UP, pygame.K_DOWN):
                self.command = (self.command + (1 if key == pygame.K_DOWN else -1)) % len(self.commands)
            elif key in CONFIRM_KEYS:
                command = self.commands[self.command]
                if command != "Run":
                    self.actor.last_command = self.command
                if command in ("Fight", "Skills", "Sky") and self.actor.dozing:  # it sleeps through the turn
                    self.actions.append(Action(self.actor, None, self.actor))
                    self._next_actor()
                elif command == "Fight":
                    self._choose(self.actor.monster.basic_attack)
                elif command == "Skills" and self.actor.monster.moves:
                    self.menu = "skills"
                elif command == "Item" and self._medicine():
                    self.menu = "items"
                elif command == "Sky" and self.actor.flier:
                    self.menu = "sky"
                elif command == "Sky":
                    self.message = f"{self.actor.label} can't fly!"
                elif command == "Run" and self.trainer:
                    self.message = "You can't run from a challenge!"
                elif command == "Run" and self.run_tried:
                    self.message = "Already failed to escape this round!"
                elif command == "Run":
                    self._try_to_run()
            elif key in CANCEL_KEYS:
                self._previous_actor()
        elif self.menu == "skills":
            moves = self.actor.monster.moves
            if self.ordering:  # carrying the highlighted move up or down the list
                if key in (pygame.K_UP, pygame.K_DOWN):
                    self.skill = self._move_skill(self.skill, 1 if key == pygame.K_DOWN else -1)
                elif key in CONFIRM_KEYS or key in CANCEL_KEYS or key == pygame.K_o:
                    self.ordering = False
            elif key in (pygame.K_UP, pygame.K_DOWN):
                self.skill = (self.skill + (1 if key == pygame.K_DOWN else -1)) % len(moves)
            elif key == pygame.K_o and len(moves) > 1:
                self.ordering = True
            elif key in CONFIRM_KEYS:
                self.actor.last_skill = self.skill
                self._choose(moves[self.skill])
            elif key in CANCEL_KEYS:
                self.menu = "command"
        elif self.menu == "sky":
            if key in (pygame.K_UP, pygame.K_DOWN):
                self.sky_choice = (self.sky_choice + (1 if key == pygame.K_DOWN else -1)) % len(SKY_MOVES)
            elif key in CONFIRM_KEYS:
                self._choose(SKY_MOVES[self.sky_choice])
            elif key in CANCEL_KEYS:
                self.menu = "command"
        elif self.menu == "items":
            medicine = self._medicine()
            if key in (pygame.K_UP, pygame.K_DOWN):
                self.item = (self.item + (1 if key == pygame.K_DOWN else -1)) % len(medicine)
                # Scroll to keep the cursor in view.
                self.item_top = min(self.item, max(self.item_top, self.item - LIST_ROWS + 1))
            elif key in CONFIRM_KEYS:
                self._choose(medicine[self.item])
            elif key in CANCEL_KEYS:
                self.menu = "command"
        elif self.menu == "target":
            targets = self._targets()
            if (up or down) and not self._spread_aim:
                self.target = (self.target + (1 if down else -1)) % len(targets)
                self.blink = 0.0
            elif key in CONFIRM_KEYS:
                self._commit(self.aim, targets[self.target])
            elif key in CANCEL_KEYS:
                self.menu = self.aim_from
        elif self.menu == "evolving" and key in CANCEL_KEYS:
            self.stop_evolving = True
        elif self.menu == "end" and (key in CONFIRM_KEYS or key in CANCEL_KEYS):
            if not self.won:
                # Until defeat is handled properly: heal up so the next
                # battle doesn't start with a fainted party.
                for c in self.party:
                    c.monster.hp = c.monster.max_hp
                    c.monster.cure()
            if self.won and self.next_battle:
                self.next_scene = Transition(self, self.next_battle())
            else:
                self.next_scene = Transition(self, self.return_to, flashes=0)

    # ---------------------------------------------------------------- scripts

    def _intro(self):
        if self.wave:
            self.message = f"Wave {self.wave[0]} of {self.wave[1]}: {self.trainer} challenges you!"
        elif self.trainer:
            self.message = f"{self.trainer} challenges you!"
        elif self._clone_intro():
            self.message = self._clone_intro()
        elif self.boss:
            first = self.enemies[0]
            giant = "giant " if first.monster.scale > 1 else ""
            self.message = (f"A {giant}{first.label} blocks the way!" if len(self.enemies) == 1
                            else f"A {giant}{first.label} and its escort block the way!")
        elif len(self.enemies) == 1:
            self.message = f"A wild {self.enemies[0].label} appeared!"
        else:
            self.message = "Wild Pokémon appeared!"
        yield 1.2
        self.message = ""
        yield from self._auras()
        for c in self.everyone:  # e.g. a status from the last battle, cured by a berry
            yield from self._berry(c)
        self.message = ""
        if self.sky:
            yield from self._blow(self.wind)
        self._start_round()

    def _auras(self):
        """The battle's start: talents that may give each foe a status
        (Miasma, Thunder Cloud) or lower their Attack (Intimidate)."""
        for holder in self.everyone:
            m = holder.monster
            if not holder.alive or not m.has_effects:
                continue
            foes = [c for c in (self.party if holder.enemy else self.enemies) if c.alive]
            for status in STATUSES:
                chance = m.talent(f"aura:{status}")
                if not chance:
                    continue
                # A plain status: not the user's status move's extras (Deep Sleep, Nightmare, Contagion ...).
                hit = [c for c in foes if random.random() * 100 < chance and self._inflict(c, status, SELF_HIT)]
                if hit:
                    self.message = " ".join([f"{holder.label}'s {m.talent_name(f'aura:{status}')}!"]
                                            + [STATUSES[status].inflicted.format(c.label) for c in hit])
                    yield STATUS_MESSAGE_TIME
            chance = m.talent("aura:confused")  # (Dazzling Fins)
            hit = [c for c in foes if chance and not c.confused and random.random() * 100 < chance]
            if hit:
                self.message = " ".join([f"{holder.label}'s {m.talent_name('aura:confused')}!"]
                                        + [self._confuse(c) for c in hit])
                yield STATUS_MESSAGE_TIME
            for stat in STAGE_STATS:  # (Intimidate: Attack; Sand Veil: accuracy): each enemy at LOWER_CHANCE
                stages = round(m.talent(f"lower:{stat}"))
                hit = [c for c in foes if stages and random.random() * 100 < LOWER_CHANCE]
                if hit:
                    for c in hit:
                        self._change_stage(c, stat, -stages)
                    names = ", ".join(c.label for c in hit)
                    self.message = f"{holder.label} unnerves {names}! {STAT_NAMES[stat]} fell!"
                    yield STATUS_MESSAGE_TIME

    def _blow(self, wind: Wind):
        """A sky battle: `wind` blows on the fliers this round."""
        for c in self.party:
            c.wind = wind if c.flier else WINDS["Calm"]
        self.message = wind.text
        yield WIND_MESSAGE_TIME
        self.message = ""

    def _fatigue(self):
        """A sky battle's round end: fliers still in the air (not perched)
        tire, losing `FATIGUE` of their max HP."""
        tired = [c for c in self.party if c.flier and c.alive and not c.perched]
        for c in tired:
            if DEV.god_mode:
                continue
            lost = min(c.monster.hp, max(1, round(c.monster.max_hp * FATIGUE)))
            c.monster.hp -= lost
            self._popup(c, str(lost), FATIGUE_COLOR)
        if tired:
            names = " and ".join(c.label for c in tired)
            self.message = f"{names}'s wings are tiring!"
            yield STATUS_MESSAGE_TIME
            for c in tired:
                if not c.alive:
                    yield from self._faint(c)

    def _enemy_action(self, enemy: Combatant) -> Action:
        # Random for now; smarter choices can go here later.
        move = random.choice([enemy.monster.basic_attack] + enemy.monster.moves)
        return Action(enemy, move, random.choice(self._candidates(enemy, move)))

    def _run_round(self) -> None:
        actions = list(self.actions)  # the party's choices
        for c in self.everyone:
            c.acted, c.hit_by = False, set()
        for c in self.everyone:
            if not c.alive:
                continue
            if self._clone_action(c):
                actions.append(self._clone_action(c))
            elif c.charging:
                actions.append(c.charging)
            elif not c.can_choose:
                actions.append(Action(c, None, c))  # recharging
            elif c.enemy:
                actions.append(self._enemy_action(c))
        # Items first, as in the main games; then those whose gear lets them
        # move first; then fastest first. Ties are settled at random.
        for a in actions:
            a.first = random.random() * 100 < a.user.monster.gear_bonus("first")
        actions.sort(key=lambda a: (not isinstance(a.choice, Medicine),
                                    -a.choice.priority if isinstance(a.choice, Move) else 0,
                                    not a.first, -a.user.speed, random.random()))
        for a in actions:  # only worth a mention if it got ahead of someone faster
            a.first = a.first and any(not b.first and b.user.speed > a.user.speed for b in actions)
        self.menu = "busy"
        self.script = self._round(actions)

    def _over(self) -> bool:
        return not any(c.alive for c in self.party) or not any(c.alive for c in self.enemies)

    def _round(self, actions: list[Action]):
        yield ROUND_START_PAUSE
        first = True
        for action in actions:
            if self._over():
                break
            if not action.user.alive:
                continue
            if not first:
                self.message = ""
                yield ACTION_PAUSE
            first = False
            if action.first and action.choice is not None and not isinstance(action.choice, Medicine):
                self.message = f"{action.user.label} is quick to act!"
                self._popup(action.user, "QUICK", ui.YELLOW)
                yield QUICK_MESSAGE_TIME
            yield from self._perform(action)
        self.message = ""
        if not self._over():
            yield from self._status_damage()
        if not self._over():
            yield from self._leech()
        if not self._over():
            yield from self._bind()
        if not self._over():
            yield from self._bleed()
        if not self._over():
            yield from self._afflictions()
        if not self._over():
            yield from self._regen()
        if self.sky and not self._over():
            yield from self._fatigue()
        self.message = ""
        for c in self.everyone:
            c.shield = max(0, c.shield - 1)
            c.taunt = max(0, c.taunt - 1)
            c.flinched = False
        if self._over():
            self.won = any(c.alive for c in self.party)
            self.lost = not self.won
            self.message = self._won_text() if self.won else "Your party has fainted..."
            if self.won:
                yield VICTORY_PAUSE
                leveled = yield from self._give_xp()
                for c in leveled:  # as in Red/Blue: after the battle, on reaching the level
                    if self.evolves and self.evolves(c.monster):
                        yield from self._evolve(c)
                self.message = self._won_text()
                self._give_rewards()
            self.menu = "end"
        else:
            yield from self._telegraph()
            if self.sky:
                self.wind, self.next_wind = self.next_wind, WINDS[roll_wind(self.next_wind.name)]
                yield from self._blow(self.wind)
            self._start_round()

    def _won_text(self) -> str:
        return f"You defeated {self.trainer}!" if self.trainer else "You won!"

    def _give_xp(self):
        """The party members still standing share the XP of all the enemies
        (Gen 1: split evenly). Returns the members who leveled up."""
        standing = sum(1 for c in self.party if c.alive and c.monster.level < MAX_LEVEL) or 1
        share = sum(c.monster.xp_yield for c in self.enemies) * (TRAINER_XP if self.trainer else WILD_XP) / standing
        boost = f" (×{DEV.xp_multiplier})" if DEV.xp_multiplier > 1 else ""
        leveled = []
        for c in self.party:
            m = c.monster
            if not c.alive or m.level >= MAX_LEVEL:
                continue
            # (wild battles: more for a low-level member, `catch_up`)
            xp = round(share * (1.0 if self.trainer else catch_up(m.level))) * DEV.xp_multiplier
            self.message = f"{c.label} gained {xp} XP!{boost}"
            m.xp += xp
            while m.can_level_up:
                yield c.fill_xp(1.0)
                learned = m.level_up()
                if c not in leveled:
                    leveled.append(c)
                c.shown_xp = c.xp_goal = 0.0
                self._popup(c, "LEVEL UP", ui.YELLOW)
                self.message = f"{c.label} grew to Lv{m.level}!"
                yield LEVEL_UP_TIME
                for name in learned:
                    self.message = f"{c.label} learned {name}!"
                    yield LEVEL_UP_TIME
            yield c.fill_xp(c.xp_fraction)
            yield XP_MESSAGE_TIME
        return leveled

    def _evolve(self, c: Combatant):
        """A script: `c` evolves, unless the player stops it (X), in which
        case it tries again the next time it levels up."""
        m, old_name = c.monster, c.monster.name
        into = SPECIES[m.species.evolution.into]
        self.message = f"What? {c.label} is evolving!"
        yield EVOLVE_INTRO_TIME
        c.evolving, c.evolve_time = animations(into)["idle"], 0.0
        self.menu, self.stop_evolving = "evolving", False
        while c.evolve_time < EVOLVE_TIME and not self.stop_evolving:
            yield 0.02
        c.evolving = None
        self.menu = "busy"
        if self.stop_evolving:
            self.message = f"Huh? {c.label} stopped evolving!"
            yield EVOLVE_MESSAGE_TIME
            return
        old_label = c.label
        learned = m.evolve()
        c.anims = animations(m.species)
        c.stand()
        c.label = c.label.replace(old_name, m.name)
        c.heal_time = HEAL_TIME  # sparkles
        self.message = f"{old_label} evolved into {m.name}!"
        yield EVOLVE_MESSAGE_TIME
        for name in learned:
            self.message = f"{c.label} learned {name}!"
            yield LEVEL_UP_TIME

    def _give_rewards(self) -> None:
        rewards = []
        if self.drops:
            rewards += [r for e in self.enemies for r in self.loot.roll(level=e.monster.level)]
            rewards += [r for e in self.enemies for r in worn_drops(e.monster)]  # bosses' and trainers' gear
        if self.bonus:
            rewards += self.bonus.roll(level=max(e.monster.level for e in self.enemies))
        rewards = merge(rewards)
        if self.prize or self.scattered:
            rewards.insert(0, Reward(money=self.prize + self.scattered))
        for r in rewards:
            r.give(self.bag)
        rows = [r.row() for r in rewards]
        rows += [(text, QUEST_COLOR, detail) for text, detail in (self.on_win() if self.on_win else [])]
        if rows:
            self.rewards = ui.ListPanel("Rewards", rows, (320, 120), footer="")

    def _regen(self):
        """End of the round: gear that restores HP every round, a Lingering
        berry's healing, and cure berries' chances."""
        for c in self.everyone:  # Second Wind: once a battle, at low HP
            share = c.monster.talent("second_wind")
            if share and c.alive and not c.second_wind_used and c.monster.hp * 3 < c.monster.max_hp:
                c.second_wind_used = True
                amount = self._heal(c, max(1, round(c.monster.max_hp * share)))
                self.message = f"{c.label} gets a second wind! It restored {amount} HP."
                yield REGEN_MESSAGE_TIME
        for c in self.everyone:  # Shed Skin
            chance = c.monster.talent("shed")
            if chance and c.alive and c.monster.status and random.random() * 100 < chance:
                self.message = f"{c.label} shed its skin! " + STATUSES[c.monster.status].cured.format(c.label)
                c.monster.cure()
                c.toxic = 0
                yield REGEN_MESSAGE_TIME
        for c in self.everyone:
            side = self.enemies if c.enemy else self.party
            percent = c.monster.gear_bonus("regen")  # (gear, and talents: Photosynthesis, ...)
            percent += max((o.monster.talent("party_regen") for o in side if o.alive), default=0)  # (Nurturing)
            sleepers = sum(1 for o in (self.party if c.enemy else self.enemies) if o.alive and o.status == "sleep")
            percent += c.monster.talent("dream") * 100 * sleepers  # (Dream Eater)
            amount = max(1, round(c.monster.max_hp * percent / 100)) if percent else 0
            if c.berry_regen and c.alive:
                c.berry_regen -= 1
                amount += c.berry_regen_hp
            if not c.alive or not amount or c.monster.hp == c.monster.max_hp:
                continue
            amount = self._heal(c, amount)
            self.message = f"{c.label} restored {amount} HP."
            yield REGEN_MESSAGE_TIME
        for c in self.everyone:
            yield from self._berry(c, round_end=True)

    def _heal(self, c: Combatant, amount: int) -> int:
        """Restore up to `amount` HP, with a popup; returns what was restored."""
        amount = min(amount, c.monster.max_hp - c.monster.hp)
        c.monster.hp += amount
        c.heal_time = HEAL_TIME
        self._popup(c, f"+{amount}", HEAL_COLOR)
        return amount

    def _berry(self, c: Combatant, round_end: bool = False):
        """A script: `c` eats its berry, if it has one left and needs it now:
        a healing berry at half HP (Liechi: 1/4), sooner with Early; a cure
        berry has a chance at the end of every round its holder has its
        status (`round_end`). Then its affixes' extras."""
        gear = c.monster.gear.get("berry")
        if not gear or c.berry_used or not c.alive:
            return
        m, mods = c.monster, gear.mods
        early = mods.get("berry_early")
        notes = []
        if "berry_cure" in mods:
            if not (round_end and m.status in gear.item.cures and random.random() * 100 < mods["berry_cure"]):
                return
            notes.append(STATUSES[m.status].cured.format(c.label))
            m.cure()
            c.toxic = 0
        elif "berry_heal" in mods and m.hp <= m.max_hp * (2 / 3 if early else 1 / 2):
            amount = self._heal(c, mods["berry_heal"])
            notes.append(f"{c.label} restored {amount} HP!")
        elif ("berry_attack" in mods and m.hp <= m.max_hp * (1 / 2 if early else 1 / 4)
              and c.stages["attack"] < MAX_STAGE):
            c.stages["attack"] = min(MAX_STAGE, c.stages["attack"] + mods["berry_attack"])
            self._popup(c, "ATK UP", ui.YELLOW)
            notes.append(f"{c.label}'s attack rose!")
        else:
            return
        # Its affixes.
        if mods.get("berry_juicy") and m.hp < m.max_hp:
            notes.append(f"{c.label} restored {self._heal(c, mods['berry_juicy'])} HP!")
        if m.status and random.random() * 100 < mods.get("berry_lum", 0):
            notes.append(STATUSES[m.status].cured.format(c.label))
            m.cure()
            c.toxic = 0
        for stat in ("attack", "defense", "speed"):
            if mods.get(f"berry_stage:{stat}"):
                notes.append(self._change_stage(c, stat, mods[f"berry_stage:{stat}"]))
        if mods.get("berry_regen"):
            c.berry_regen, c.berry_regen_hp = BERRY_REGEN_ROUNDS, mods["berry_regen"]
        c.berry_used = not random.random() * 100 < mods.get("berry_seed", 0)
        if not c.berry_used:
            notes.append("It has some left!")
        self.message = f"{c.label} ate its {gear.item.name}! " + " ".join(n for n in notes if n)
        yield STATUS_MESSAGE_TIME

    def _status_damage(self):
        """End of the round: burned and poisoned Pokémon lose HP."""
        for c in self.everyone:
            if not c.alive or c.status not in ROUND_DAMAGE or (DEV.god_mode and not c.enemy) or c.guarded:
                continue
            share = c.toxic / 16 if c.status == "poison" and c.toxic else ROUND_DAMAGE[c.status]
            if c.status == "burn":  # (Pyre: the burner's side makes it hurt more)
                share += max((o.monster.talent("pyre") for o in (self.party if c.enemy else self.enemies)
                              if o.alive), default=0)
            if c.toxic:
                c.toxic += 1
            amount = min(c.monster.hp, max(1, round(c.monster.max_hp * share)))
            c.monster.hp -= amount
            c.hit_time = HIT_TIME
            status = STATUSES[c.status]
            self._popup(c, str(amount), status.color)
            what = "its burn" if c.status == "burn" else "poison"
            self.message = f"{c.label} is hurt by {what}!"
            if c.status == "poison" and c.siphon and c.siphon[0].alive:  # Siphoning
                who, part = c.siphon
                if who.monster.hp < who.monster.max_hp:
                    self.message += f" {who.label} drains {self._heal(who, max(1, round(amount * part)))} HP!"
            yield STATUS_MESSAGE_TIME
            yield from self._berry(c)
            if not c.alive:
                yield from self._faint(c)
            if self._over():
                return

    def _leech(self):
        """End of the round: Leech Seed drains the seeded, and heals whoever
        seeded them (if they're still standing)."""
        for c in self.everyone:
            if not c.alive or not c.seeded_by or (DEV.god_mode and not c.enemy) or c.guarded:
                continue
            amount = min(c.monster.hp, max(1, round(c.monster.max_hp * c.seed)))
            c.monster.hp -= amount
            c.hit_time = HIT_TIME
            self._popup(c, str(amount), SEED_COLOR)
            self.message = f"Leech Seed saps {c.label}!"
            seeder = c.seeded_by
            if seeder.alive and seeder.monster.hp < seeder.monster.max_hp:
                self._heal(seeder, amount)
            yield STATUS_MESSAGE_TIME
            yield from self._berry(c)
            if not c.alive:
                yield from self._faint(c)
            if self._over():
                return

    def _can_act(self, user: Combatant):
        """A script: whether `user`'s status lets it act this turn (sleeping,
        frozen or fully paralyzed Pokémon lose their turn)."""
        status = user.status
        if status == "sleep":
            user.monster.sleep_rounds -= 1
            if user.monster.sleep_rounds <= 0:
                user.monster.cure()
                self.message = f"{user.label} woke up!"
            else:
                self.message = f"{user.label} is fast asleep."
        elif status == "freeze":
            if random.random() < THAW_CHANCE:
                user.monster.cure()
                self.message = f"{user.label} thawed out!"
            else:
                self.message = f"{user.label} is frozen solid!"
        elif status == "paralysis" and random.random() < FULLY_PARALYZED:
            self.message = f"{user.label} is fully paralyzed! It can't move!"
        else:
            return (yield from self._confusion(user))
        self._popup(user, STATUSES[status].abbrev, STATUSES[status].color)
        yield STATUS_MESSAGE_TIME
        return False

    def _doze(self, user: Combatant):
        """A script: an asleep or frozen `user` that used an item still
        spends the turn sleeping (its sleep counts down) or may thaw."""
        if user.status == "sleep":
            user.monster.sleep_rounds -= 1
            if user.monster.sleep_rounds <= 0:
                user.monster.cure()
                self.message = f"{user.label} woke up!"
                yield STATUS_MESSAGE_TIME
        elif user.status == "freeze" and random.random() < THAW_CHANCE:
            user.monster.cure()
            self.message = f"{user.label} thawed out!"
            yield STATUS_MESSAGE_TIME

    def _confusion(self, user: Combatant):
        """A script: whether a confused `user` acts (it may hurt itself instead)."""
        if not user.confused:
            return True
        user.confused -= 1
        if not user.confused:
            user.madness = 0
            self.message = f"{user.label} snapped out of confusion!"
            yield STATUS_MESSAGE_TIME
            return True
        self.message = f"{user.label} is confused!"
        self._popup(user, "CONF", CONFUSED_COLOR)
        yield STATUS_MESSAGE_TIME
        if random.random() >= (user.madness / 100 if user.madness else CONFUSION_SELF_HIT):
            return True
        hurt = 0 if DEV.god_mode and not user.enemy else min(user.monster.hp, damage(user, SELF_HIT, user).damage)
        user.monster.hp -= hurt
        user.hit_time = HIT_TIME
        self._popup(user, str(hurt), ui.WHITE)
        self.message = "It hurt itself in its confusion!"
        yield STATUS_MESSAGE_TIME
        if not user.alive:
            yield from self._faint(user)
        return False

    def _bind(self):
        """End of the round: bound Pokémon (Wrap, Clamp) lose HP."""
        for c in self.everyone:
            if not c.alive or not c.bound:
                continue
            c.bound -= 1
            if (DEV.god_mode and not c.enemy) or c.guarded:
                continue
            amount = min(c.monster.hp, max(1, round(c.monster.max_hp * c.bind_share)))
            c.monster.hp -= amount
            c.hit_time = HIT_TIME
            self._popup(c, str(amount), ui.WHITE)
            self.message = f"{c.label} is hurt by the bind!" if c.bound else f"{c.label} was freed from the bind!"
            yield STATUS_MESSAGE_TIME
            yield from self._berry(c)
            if not c.alive:
                yield from self._faint(c)
            if self._over():
                return

    def _afflictions(self):
        """End of the round: status moves' lasting buffs. Nightmares hurt the
        sleeping, Contagious statuses may spread to a neighbour, and
        Exposing and Spiked count down."""
        for c in self.everyone:
            if not c.alive:
                continue
            if c.nightmare and c.status == "sleep" and not (DEV.god_mode and not c.enemy) and not c.guarded:
                amount = min(c.monster.hp, max(1, round(c.monster.max_hp * c.nightmare)))
                c.monster.hp -= amount
                c.hit_time = HIT_TIME
                self._popup(c, str(amount), STATUSES["sleep"].color)
                self.message = f"{c.label} is tormented by a nightmare!"
                yield STATUS_MESSAGE_TIME
                if not c.alive:
                    yield from self._faint(c)
                    if self._over():
                        return
                    continue
            if c.contagion and random.random() * 100 < c.contagion[0]:
                chance, who, move = c.contagion
                kind = "confusion" if move.confuse else move.status
                still = c.confused if kind == "confusion" else c.status == kind
                free = [n for n in self._neighbours(c)
                        if not (n.confused if kind == "confusion" else n.status)]
                if still and free:
                    other = random.choice(free)
                    note = self._confuse(other) if kind == "confusion" else self._inflict(other, kind, move)
                    if note:
                        self._mark(who, move, other)
                        other.contagion = None  # (it spreads once from each: no chain through the whole side)
                        self.message = f"It spreads! {note}"
                        yield STATUS_MESSAGE_TIME
            c.exposed = max(0, c.exposed - 1)
            c.spikes = max(0, c.spikes - 1)
            if not c.exposed:
                c.expose_share = 0.0
            if not c.spikes:
                c.spikes_share = 0.0

    def _bleed(self):
        """End of the round: wounded Pokémon (Move.bleed) lose HP."""
        for c in self.everyone:
            if not c.alive or not c.bleed:
                continue
            c.bleed -= 1
            if (DEV.god_mode and not c.enemy) or c.guarded:
                continue
            amount = min(c.monster.hp, max(1, round(c.monster.max_hp * c.bleed_share)))
            c.monster.hp -= amount
            c.hit_time = HIT_TIME
            self._popup(c, str(amount), WOUND_COLOR)
            self.message = f"{c.label} is hurt by its wounds!"
            yield STATUS_MESSAGE_TIME
            yield from self._berry(c)
            if not c.alive:
                yield from self._faint(c)
            if self._over():
                return

    def _perform(self, action: Action):
        user, move = action.user, action.choice
        user.acted = True
        if action.special:  # a replica's special, or its Broken turn
            yield from self._special(action)
            return
        if isinstance(move, Medicine):  # items always work: no status, confusion or flinch stops them
            candidates = self._candidates(user, move)
            if candidates:
                # The planned target may have fainted since; aim at someone else.
                target = action.target if action.target in candidates else random.choice(candidates)
                yield from self._use_item(user, move, target)
            yield from self._doze(user)
            return
        if user.recharging:
            user.recharging = False
            self.message = f"{user.label} must recharge!"
            yield STATUS_MESSAGE_TIME
            return
        if user.flinched and move is not None:
            user.flinched = False
            self.message = f"{user.label} flinched!"
            yield STATUS_MESSAGE_TIME
            return
        if not (yield from self._can_act(user)) or move is None:
            return  # (an action without a choice only ever wakes up or thaws)
        if user.perched and not move.perch:
            user.perched = False  # takes off again
        if user.wind.power != 1 and move.type == "flying" and move.damaging:  # (a tailwind)
            move = replace(move, scale=move.scale * user.wind.power)
        candidates = self._candidates(user, move)
        if not candidates:
            return
        main = action.target if action.target in candidates else random.choice(candidates)
        if move.target == "enemy" and not move.spread:  # Taunting Growl: drawn to the taunter
            taunters = [c for c in candidates if c.taunt]
            if taunters and main not in taunters:
                main = taunters[0]
        # A spread move hits them all; on enemies, the one aimed at comes first (it takes full damage).
        targets = [main] + [c for c in candidates if c is not main] if move.spread else [main]
        if move.rally:  # Rallying: a move on the user works on its whole side
            targets = [user] + [c for c in (self.enemies if user.enemy else self.party) if c.alive and c is not user]

        anim = user.anims[user.monster.anim_for(move)]
        charging = (bool(move.charge) and user.charging is None and move.charge_skip not in user.used
                    and not (move.airborne and user.wind.updraft))
        if move.charge:
            half = len(anim.frames) // 2
            anim = anim.sub(0, half) if charging else anim.sub(half, len(anim.frames))
        self.message = (move.charge.format(user=user.label) if charging
                        else f"{user.label} uses {move.name}!")
        self.reaction = self._react_begin(user, move, targets, anim, charging)  # (a reactive battle)
        if self.reaction and self.reaction.kind == "defend":
            yield TELEGRAPH  # (its ring closing in, before it steps forward)

        user.step_goal = ATTACK_STEP
        yield WIND_UP_TIME
        user.play(anim)
        impact = max(0, len(anim.frames) - 2) / anim.fps  # the second-to-last frame
        yield impact
        travel = linger = 0.0
        if charging:
            user.charging = Action(user, move, targets[0])
            linger = self.fx.launch(move, self._fx_ctx(user, move, [user]), charging=True)
        else:
            user.charging = None
            reachable = [t for t in targets if not t.up_high] if move.target == "enemy" else targets
            if not reachable:  # (Fly's first round)
                self.message = f"{targets[0].label} is up high, out of reach!"
            else:
                missed = self._misses(user, move) and not self._react_resonant(user)
                # The effect sets off on the strike frame; the hit lands when it arrives.
                ctx = self._fx_ctx(user, move, reachable)
                travel = self.fx.launch(move, ctx)
                if travel:
                    yield travel
                yield from self._react_settle()  # (a reactive battle: till the answer's in)
                if missed:
                    self.message = f"{user.label}'s attack missed!"
                else:
                    self._apply(user, move, reachable)
                ctx.landed = not missed
                linger = self.fx.land(move, ctx)
                yield from self._react_end(missed)
            if move.self_ko and not (DEV.god_mode and not user.enemy):  # (Self-Destruct: hit or miss)
                user.monster.hp = 0
                user.hit_time = HIT_TIME
            user.used.add(move.name)
            if move.type == user.streak_type:  # (Ripening, Momentum, ...: after this one)
                user.streak += 1
            else:
                user.streak, user.streak_type = 1, move.type
        yield max(anim.duration - impact - travel, 0.0) + max(IMPACT_HOLD, linger)  # finish, and hold the last frame
        if charging:
            user.play(anim.sub(len(anim.frames) - 1, len(anim.frames), loop=True))  # stay charged
        else:
            user.stand()
        user.step_goal = 0.0
        yield STEP_BACK_TIME
        for c in dict.fromkeys([*targets, user]):  # (the user can faint from recoil)
            yield from self._berry(c)
            if not c.alive:
                yield from self._faint(c)

    @staticmethod
    def _fx_ctx(user: Combatant, move: Move, targets: list[Combatant]) -> battle_fx.Ctx:
        """Where `move`'s effect happens (battle_fx): the user faces the
        other side (enemies stand on the left, facing right)."""
        body = user.body_rect.move(round(user.draw_x - user.x), 0)  # (stepped forward to act)
        face = 1 if user.enemy else -1
        mouth = (body.right - body.w * 0.15 if face > 0 else body.left + body.w * 0.15, body.top + body.h * 0.35)
        return battle_fx.Ctx(body, mouth, face, [t.body_rect for t in targets], battle_fx.power_of(move),
                             hits=3 if move.hits[1] > 1 else 1)

    @staticmethod
    def _misses(user: Combatant, move: Move) -> bool:
        """A move misses by its own accuracy (Gen 1's, `Move.accuracy`),
        made worse by the user's lowered accuracy (Sand-Attack); Swift never
        misses."""
        if move.sure_hit:
            return False
        return random.random() >= move.accuracy / 100 * hit_chance(user.stages["accuracy"]) * user.wind.accuracy

    def _faint(self, c: Combatant):
        """A script: `c` has just fainted (which clears its status and seed)."""
        c.monster.cure()
        seeder, spread = c.seeded_by, c.seed_spread
        c.seeded_by, c.toxic, c.confused, c.bound, c.bleed = None, 0, 0, 0, 0
        c.exposed = c.spikes = c.madness = 0
        c.siphon = c.contagion = None
        c.nightmare = c.shock = c.empowered = 0.0
        self.message = f"{c.label} fainted!"
        if spread and seeder and seeder.alive:  # Leech Seed with Spreading
            free = [n for n in self._neighbours(c) if not n.seeded_by]
            if free:
                other = random.choice(free)
                other.seeded_by, other.seed, other.seed_spread = seeder, c.seed, True
                self._popup(other, "SEED", SEED_COLOR)
                self.message += f" The seed jumps to {other.label}!"
        yield HIT_TIME + FADE_TIME + 0.4

    def _use_item(self, user: Combatant, medicine: Medicine, target: Combatant):
        on = "" if target is user else f" on {target.label}"
        self.message = f"{user.label} uses a {medicine.name}{on}!"
        user.step_goal = ATTACK_STEP
        yield WIND_UP_TIME
        if medicine.has_effect(target.monster):
            self.bag.use_medicine(medicine.name)
            amount = medicine.heal_amount(target.monster)
            notes = []
            if medicine.cures_status(target.monster):
                notes.append(STATUSES[target.status].cured.format(target.label))
                target.monster.cure()
            if medicine.revive:
                target.revive(amount)
                notes.append(f"{target.label} was revived!")
            elif amount:
                target.monster.hp += amount
                notes.insert(0, f"{target.label} recovered {amount} HP!")
            self.message = " ".join(notes)
            target.heal_time = HEAL_TIME
            if amount:
                self._popup(target, f"+{amount}", HEAL_COLOR)
            yield HEAL_TIME
        else:
            self.message = "It won't have any effect."  # and it isn't used up
            yield IMPACT_HOLD
        user.step_goal = 0.0
        yield STEP_BACK_TIME

    def _apply(self, user: Combatant, move: Move, targets: list[Combatant]) -> None:
        """The move lands on each of `targets`, then may set off others of
        the user's moves (Move.triggers); what happened goes in the message."""
        notes = self._land(user, move, targets)
        if move.ko_no_recharge and any(not t.alive for t in targets):  # (Hyper Bloom)
            user.recharging = False
        if move.damaging:
            user.empowered = 0.0  # (Empowering: spent on this move)
        if (move.reach or move.spill) and targets and targets[0].enemy != user.enemy:
            notes += self._beside(user, move, targets[0])
        if move.follow_up and user.alive and targets and targets[0].alive and targets[0].enemy != user.enemy:
            basic = user.monster.basic_attack
            plain = replace(basic, reach=0.0, spill=(), triggers=(), spread=False, charge="", recharge=False)
            self._popup(user, basic.name.upper(), TRIGGER_COLOR, offset=(0, -24), delay=0.2)
            notes += [f"{user.label} follows up with {basic.name}!"] + self._hit(user, plain, targets[0], move.follow_up)
        for key, name, chance in move.triggers:
            if not user.alive or random.random() * 100 >= chance or key not in user.monster.known:
                continue
            # A set-off move fires at once, sets off nothing more and only hits
            # the one aimed at (Sweeping or Wide don't carry over).
            extra = replace(user.monster.move(key), charge="", recharge=False, triggers=(), spread=False,
                            reach=0.0, spill=())
            if extra.target == "enemy":
                first = [t for t in targets if t.alive and t.enemy != user.enemy][:1]  # (the one aimed at)
                foes = first + [t for t in self._candidates(user, extra) if t.alive and t not in first]
                aim = foes if extra.spread else first
            else:
                aim = self._candidates(user, extra) if extra.spread else [user]
            if aim:
                self._popup(user, name.upper(), TRIGGER_COLOR, offset=(0, -24), delay=0.2)
                notes += [f"{move.name} set off {name}!"] + self._land(user, extra, aim)
        if notes:
            self.message = " ".join(dict.fromkeys(notes))  # (the same note once, for spread moves)

    def _neighbours(self, target: Combatant) -> list[Combatant]:
        """The Pokémon standing next to `target` on its side (the one before
        and after it in the line), still standing."""
        side = self.enemies if target.enemy else self.party
        i = side.index(target)
        return [c for c in side[max(0, i - 1):i + 2] if c is not target and c.alive]

    def _beside(self, user: Combatant, move: Move, target: Combatant) -> list[str]:
        """A move's area buff past its target (`Move.reach`, `Move.spill`):
        one neighbour hit at a share, or a chance of an effect on each."""
        near = self._neighbours(target)
        if not near or not user.alive:
            return []
        if move.reach:
            other = random.choice(near)
            plain = replace(move, reach=0.0, spill=(), status="", stages=(), confuse=0, flinch=0, bind=0.0,
                            bleed=0.0, drain=0.0, recoil=0.0)
            return self._hit(user, plain, other, move.reach)
        kind, what, chance = move.spill
        notes = []
        for other in near:
            if random.random() * 100 >= chance:
                continue
            if kind == "status":
                notes.append(self._inflict(other, what, move))
            elif kind == "stage":
                notes.append(self._change_stage(other, what, -1))
            else:
                notes.append(self._confuse(other))
        return [n for n in notes if n]

    def _land(self, user: Combatant, move: Move, targets: list[Combatant]) -> list[str]:
        """The move lands on each of `targets`. Returns notes for the message."""
        notes: list[str] = []
        for i, target in enumerate(targets):
            # A spread move's share for all but the one aimed at (the first, on enemies).
            share = move.spread_share if len(targets) > 1 and not (i == 0 and move.target == "enemy") else 1.0
            answered = self._react_factor(user, move, target)  # (a reactive battle: parried, dodged, ...)
            if not answered:
                notes.append(self._react_avoided(target))
                continue
            share *= answered
            notes += (self._hit(user, move, target, share) if move.damaging
                      else self._effect(user, move, target, crowd=len(targets)))
        if move.self_stages and user.alive:
            notes += [self._change_stage(user, stat, change) for stat, change in move.self_stages]
        if move.heal and user.alive and user.monster.hp < user.monster.max_hp:
            amount = self._heal(user, max(1, round(user.monster.max_hp * move.heal)))
            notes.append(f"{user.label} restored {amount} HP!")
        if move.recharge:
            user.recharging = True
        if move.taunt and user.alive:
            user.taunt = move.taunt
            self._popup(user, "TAUNT", ui.YELLOW, offset=(0, -14), delay=0.3)
            notes.append(f"The enemies turn on {user.label}!")
        if move.soothe:
            for c in self.enemies if user.enemy else self.party:
                if c.alive and c.monster.status:
                    notes.append(STATUSES[c.monster.status].cured.format(c.label))
                    c.monster.cure()
                    c.toxic = 0
        if (move.self_confuse and user.alive and not user.confused
                and random.random() * 100 < move.self_confuse_chance):
            user.confused = random.randint(*CONFUSION_ROUNDS)
            self._popup(user, "CONF", CONFUSED_COLOR, offset=(0, -14), delay=0.3)
            notes.append(f"{user.label} became confused due to fatigue!")
        return notes

    def _hit(self, user: Combatant, move: Move, target: Combatant, share: float) -> list[str]:
        """A damaging move hits `target` (once, or several times). Returns
        notes for the message."""
        share *= self._talent_factor(user, move, target)
        hits = [damage(user, move, target, share) for _ in range(_hit_count(move))]
        hit = Hit(sum(h.damage for h in hits), any(h.crit for h in hits), hits[0].effectiveness,
                  [(t, sum(a for h in hits for u, a in h.added if u == t))
                   for t in dict.fromkeys(u for h in hits for u, _ in h.added)])
        if DEV.god_mode:  # the party takes nothing; enemies go down in one hit
            hit = Hit(target.monster.hp if target.enemy else 0, hit.crit, hit.effectiveness, [])
        dealt = min(hit.total, target.monster.hp)
        endured = (dealt == target.monster.hp and dealt > 0 and not DEV.god_mode
                   and random.random() * 100 < target.monster.gear_bonus("endure"))
        guard = None
        if dealt == target.monster.hp and dealt > 0 and not endured:  # World Tree: a partner holds it up
            guard = next((c for c in (self.enemies if target.enemy else self.party) if c is not target and c.alive
                          and c.monster.talent("world_tree") and not c.world_tree_used), None)
            if guard:
                guard.world_tree_used = True
        if endured or guard:
            dealt -= 1  # hangs on with 1 HP
        target.monster.hp -= dealt
        if hit.total:
            target.hit_time = HIT_TIME
        if dealt and user.enemy != target.enemy:
            target.hit_by.add(user)
        thorns = max(target.spikes_share if target.spikes else 0, target.monster.talent("thorns"))
        if thorns and dealt and user.alive and user.enemy != target.enemy and not (DEV.god_mode and not user.enemy):
            spiked = min(user.monster.hp, max(1, round(user.monster.max_hp * thorns)))
            user.monster.hp -= spiked
            user.hit_time = HIT_TIME
            self._popup(user, str(spiked), WOUND_COLOR, offset=(0, -10), delay=0.2)
        if hit.damage:
            self._popup(target, str(hit.damage), ui.YELLOW if hit.crit else ui.WHITE)
        coins = move.pay_day * user.monster.level * len(hits) if hit.effectiveness and not user.enemy else 0
        self.scattered += coins
        for i, (t, amount) in enumerate(hit.added):  # beside the main number, just after it
            self._popup(target, f"+{amount}", COLORS[t], offset=(28 + 24 * i, 8), delay=0.12 * (i + 1))
        notes = [f"Hit {len(hits)} times!"] if len(hits) > 1 and hit.effectiveness else []
        if coins:
            notes.append("Coins scattered everywhere!")
        if hit.crit:
            notes.append("A critical hit!")
        if hit.effectiveness == 0:
            notes.append(f"It doesn't affect {target.label}...")
            return notes
        if hit.effectiveness > 1:
            notes.append("It's super effective!")
        elif hit.effectiveness < 1:
            notes.append("It's not very effective...")
        if endured:
            notes.append(f"{target.label} endured the hit!")
        if guard:
            notes.append(f"{guard.label} holds {target.label} up!")
            share = guard.monster.talent("guard_heal")  # (Queen's Guard)
            if share:
                notes.append(f"{target.label} restored {self._heal(target, max(1, round(target.monster.max_hp * share)))} HP!")
        if dealt and user.alive and user.enemy != target.enemy and target.alive:  # Static, Poison Point, ...
            for status in STATUSES:
                chance = target.monster.talent(f"retaliate:{status}")
                if chance and random.random() * 100 < chance:
                    inflicted = self._inflict(user, status, SELF_HIT)
                    if inflicted:
                        notes.append(inflicted)
        harvest = user.monster.talent(f"harvest:{move.type}")
        if harvest and not target.alive and user.alive and user.monster.hp < user.monster.max_hp:
            amount = self._heal(user, max(1, round(user.monster.max_hp * harvest)))
            notes.append(f"{user.label} harvests {amount} HP!")
        drain = user.monster.gear_bonus("drain") / 100 + move.drain
        if drain and dealt and user.alive and user.monster.hp < user.monster.max_hp:
            amount = self._heal(user, max(1, round(dealt * drain)))
            notes.append(f"{user.label} drained {amount} HP!")
        if move.recoil and dealt and user.alive and not (DEV.god_mode and not user.enemy):
            recoil = min(user.monster.hp, max(1, round(dealt * move.recoil)))
            user.monster.hp -= recoil
            user.hit_time = HIT_TIME
            self._popup(user, str(recoil), ui.WHITE)
            notes.append(f"{user.label} is hit with recoil!")
        if not target.alive:
            return notes
        # Added effects, each hit rolling its own chance.
        status = self._roll_status(user)
        for _ in hits:
            if not status and move.status and random.random() * 100 < move.status_chance:
                status = move.status
        if status:
            inflicted = self._inflict(target, status, move)
            notes.append(inflicted)
            if inflicted and status == move.status:  # (Contagion, Siphon, Nightmare on a damaging move)
                self._mark(user, move, target)
        if move.seed and not set(move.immune) & set(target.monster.species.types):  # (Seed Bomb)
            notes.append(self._plant(user, move, target))
        if move.stages and random.random() * 100 < move.stage_chance:
            notes += [self._change_stage(target, stat, change) for stat, change in move.stages]
        if move.confuse and any(random.random() * 100 < move.confuse for _ in hits):
            notes.append(self._confuse(target))
        if move.flinch and any(random.random() * 100 < move.flinch for _ in hits):
            target.flinched = True  # (only matters if it hasn't moved yet this round)
        if move.bind and not target.bound:
            target.bound, target.bind_share = random.randint(*BIND_ROUNDS), move.bind
            notes.append(f"{target.label} was caught in a bind!")
        if move.bleed:
            notes.append(self._wound(target, move.bleed))
        return [n for n in notes if n]

    def _wound(self, target: Combatant, share: float) -> str:
        target.bleed, target.bleed_share = BLEED_ROUNDS, max(share, target.bleed_share if target.bleed else 0)
        self._popup(target, "WOUND", WOUND_COLOR, offset=(0, -14), delay=0.3)
        return f"{target.label} was wounded!"

    def _effect(self, user: Combatant, move: Move, target: Combatant, crowd: int = 1) -> list[str]:
        """A status move works on `target`. Returns notes for the message.
        A status move that hits every enemy rolls its status and confusion
        chances for each of them, at `SPREAD_STATUS` of the move's when it
        lands on `crowd` 2 or more (on one alone: the move's own chance)."""
        if set(move.immune) & set(target.monster.species.types):
            return [f"It doesn't affect {target.label}..."]
        notes = []
        share = spread_status_share(move) if crowd > 1 else 1.0
        if move.status:
            if random.random() * 100 < move.status_chance * share:
                inflicted = self._inflict(target, move.status, move)
                notes.append(inflicted or f"It didn't affect {target.label}...")
                if inflicted:
                    self._mark(user, move, target)
            else:
                notes.append(f"{target.label} avoided it!")
        if move.confuse:
            if random.random() * 100 < move.confuse * share:
                was = target.confused
                notes.append(self._confuse(target))
                if not was:
                    self._mark(user, move, target)
            else:
                notes.append(f"{target.label} avoided it!")
        for stat, change in move.stages:
            notes.append(self._change_stage(target, stat, change))
        if move.expose and target.enemy != user.enemy:
            target.exposed, target.expose_share = EFFECT_ROUNDS, max(move.expose, target.expose_share)
            self._popup(target, "EXPOSED", WOUND_COLOR, offset=(0, -14), delay=0.3)
            notes.append(f"{target.label} is exposed!")
        if move.empower:
            target.empowered = max(target.empowered, move.empower)
            self._popup(target, "POWER UP", ui.YELLOW, offset=(0, -14), delay=0.3)
            notes.append(f"{target.label} is powering up!")
        if move.spikes:
            target.spikes, target.spikes_share = EFFECT_ROUNDS, max(move.spikes, target.spikes_share)
            notes.append(f"{target.label} bristles with spikes!")
        if move.cleanse and target.monster.status:
            notes.append(STATUSES[target.monster.status].cured.format(target.label))
            target.monster.cure()
            target.toxic = 0
        if move.seed:
            notes.append(self._plant(user, move, target))
        if move.bleed and target.enemy != user.enemy:
            notes.append(self._wound(target, move.bleed))
        if move.shield:
            target.shield = move.shield
            self._popup(target, "SHIELD", (150, 240, 140))
            notes.append(f"Leaves protect {target.label}!")
        if move.focus:
            target.focused = True
            self._popup(target, "FOCUS", ui.YELLOW)
            notes.append(f"{target.label} is getting pumped!")
        if move.perch:
            target.perched = True
            self._popup(target, "PERCH", FATIGUE_COLOR, offset=(0, -14), delay=0.3)
            notes.append(f"{target.label} lands to rest its wings.")
        if move.rest:
            m = target.monster
            m.cure()
            m.hp = m.max_hp
            m.status, m.sleep_rounds = "sleep", REST_ROUNDS - (1 if move.light_sleep else 0)
            target.toxic = 0
            target.heal_time = HEAL_TIME
            self._popup(target, "SLP", STATUSES["sleep"].color)
            notes.append(f"{target.label} slept and became healthy!")
        return notes

    def _plant(self, user: Combatant, move: Move, target: Combatant) -> str:
        """Leech Seed's seed on `target`."""
        if target.seeded_by:
            return f"{target.label} is already seeded!"
        target.seeded_by, target.seed, target.seed_spread = user, move.seed, move.seed_spread
        self._popup(target, "SEED", SEED_COLOR)
        return f"{target.label} was seeded!"

    def _talent_factor(self, user: Combatant, move: Move, target: Combatant) -> float:
        """How talents change a hit's damage. The user's: pinch (Overgrow:
        at low HP), streak (Ripening: moves of the type in a row before
        this one), Ambush, Gang Up, Gale Force (moves that hit every enemy),
        prey (a target with a status). Its side's: spot (a target with a
        lowered stat). The target side's: Ancient Roots; its foes': Sapping
        (against a poisoned user); the target's own Sturdy (its first hit)."""
        m, factor = user.monster, 1.0
        if not m.has_effects and not any(c.monster.has_effects for c in self.everyone):
            return factor
        if m.hp * 3 < m.max_hp:
            factor *= 1 + m.talent(f"pinch:{move.type}")
        if user.streak_type == move.type:
            factor *= 1 + m.talent(f"streak:{move.type}") * min(3, user.streak)
        if not target.acted:
            factor *= 1 + m.talent("ambush")
        if any(h is not user and h.enemy == user.enemy for h in target.hit_by):
            factor *= 1 + m.talent("gang")
        if move.spread:
            factor *= 1 + m.talent("wide")
        if target.status:
            factor *= 1 + m.talent(f"prey:{target.status}")
        if target.confused:
            factor *= 1 + m.talent("prey:confused")
        if target.bound:
            factor *= 1 + m.talent("prey:bound")
        filtering = target.monster.talent("filter")  # (Solid Rock: super-effective hits on it deal less)
        if filtering and move.type and effectiveness(move.type, target.monster.species.types) > 1:
            factor *= 1 - filtering
        own = [c for c in (self.enemies if user.enemy else self.party) if c.alive]
        for stat, stage in target.stages.items():
            if stage < 0:
                factor *= 1 + max((c.monster.talent(f"spot:{stat}") for c in own), default=0)
        foes = self.party if user.enemy else self.enemies
        if user.status == "poison":
            factor *= 1 - max((c.monster.talent("sapping") for c in foes if c.alive), default=0)
        side = self.enemies if target.enemy else self.party
        factor *= 1 - max((c.monster.talent("ancient_roots") for c in side if c.alive), default=0)
        sturdy = target.monster.talent("sturdy")
        if sturdy and not target.sturdy_used:
            target.sturdy_used = True
            factor *= 1 - min(1.0, sturdy)
        return factor

    @staticmethod
    def _mark(user: Combatant, move: Move, target: Combatant) -> None:
        """What comes with a status move's status or confusion (its buffs):
        Siphoning, Nightmare, Shocking, Maddening, Contagious."""
        if move.status == "poison" and move.siphon:
            target.siphon = (user, move.siphon)
        if move.status == "sleep":
            target.nightmare = move.nightmare
        if move.status == "paralysis":
            target.shock = move.shock
        if move.confuse:
            target.madness = move.madness
        target.contagion = (move.contagious, user, move) if move.contagious else None

    def _confuse(self, c: Combatant) -> str:
        if c.confused:
            return f"{c.label} is already confused!"
        c.confused = random.randint(*CONFUSION_ROUNDS)
        self._popup(c, "CONF", CONFUSED_COLOR, offset=(0, -14), delay=0.3)
        return f"{c.label} became confused!"

    def _inflict(self, target: Combatant, status: str, move: Move) -> str:
        """Give `target` a status; returns the message ("" if it didn't take)."""
        if not target.monster.inflict(status):
            return ""
        if status == "sleep":
            target.monster.sleep_rounds += move.sleep_bonus
        badly = status == "poison" and move.toxic
        if badly:
            target.toxic = 1
        info = STATUSES[status]
        self._popup(target, info.abbrev, info.color, offset=(0, -14), delay=0.3)
        return f"{target.label} was badly poisoned!" if badly else info.inflicted.format(target.label)

    def _change_stage(self, c: Combatant, stat: str, change: int) -> str:
        old = c.stages[stat]
        c.stages[stat] = max(-MAX_STAGE, min(MAX_STAGE, old + change))
        name = STAT_NAMES[stat]
        if c.stages[stat] == old:
            return f"{c.label}'s {name} won't go any {'higher' if change > 0 else 'lower'}!"
        rose = change > 0
        self._popup(c, f"{STAT_ABBREV[stat]} {'UP' if rose else 'DOWN'}", ui.YELLOW if rose else (150, 170, 255))
        how = "sharply " if abs(change) > 1 else ""
        return f"{c.label}'s {name} {how}{'rose' if rose else 'fell'}!"

    @staticmethod
    def _roll_status(user: Combatant) -> str:
        """A status `user`'s gear inflicts with this hit, if any."""
        for status in STATUSES:
            if random.random() * 100 < user.monster.gear_bonus(f"status:{status}"):
                return status
        return ""

    def _popup(self, c: Combatant, text: str, color, offset=(0, 0), delay: float = 0.0) -> None:
        body = c.body_rect
        self.popups.append(Popup(text, (body.centerx + offset[0], body.top + 4 + offset[1]), color, -delay))

    def update(self, dt: float) -> None:
        self.blink += dt
        if self.choosing:
            for c in self.party:
                c.step_goal = STEP_FORWARD if c is self.actor else 0.0
        for c in self.everyone:
            c.update(dt)
        for p in self.popups:
            p.t += dt
        self.fx.update(dt)
        self.popups = [p for p in self.popups if p.t < POPUP_TIME]
        if self.challenge:
            self.challenge.update(dt)
        self._react_update(dt)

        if not self.script:
            return
        self.wait -= dt
        while self.script and self.wait <= 0:
            script = self.script
            try:
                self.wait += next(script)
            except StopIteration:
                if self.script is script:  # it may have started the next one
                    self.script = None
        if not self.script:
            self.wait = 0.0  # don't let time spent in the menus count towards the next script

    # ------------------------------------------------------------------- draw

    @property
    def _list_open(self) -> str:
        """"skills", "sky" or "items" while that list covers the enemy and
        command windows (also while aiming what was picked from it), else ""."""
        menu = self.aim_from if self.menu == "target" else self.menu
        return menu if menu in ("skills", "sky", "items") else ""

    @property
    def _listed_moves(self) -> list[Move]:
        """The moves in the open list: the Skills (the actor's) or the Sky list."""
        return list(SKY_MOVES) if self._list_open == "sky" else self.actor.monster.moves

    @property
    def _skill_info(self) -> list[str]:
        """The highlighted skill's description (its talents' changes
        included), wrapped for the info window; [] when no skill list is open."""
        if self.menu == "command" and self.commands[self.command] == "Fight" and not self.actor.enemy:
            return ui.wrap("Fight: " + describe(self.actor.monster.basic_attack), INFO_SIZE, INFO_WINDOW.w - 24)
        if self.menu not in ("skills", "sky") or self.ordering:
            return []
        moves = self._listed_moves
        index = self.sky_choice if self.menu == "sky" else self.skill
        if not 0 <= index < len(moves):
            return []
        return ui.wrap(describe(moves[index]), INFO_SIZE, INFO_WINDOW.w - 24)

    @property
    def _aimed(self) -> list[Combatant]:
        """Who the target menu has picked: the one under the cursor, or
        everyone a spread move on the own side hits; or who answers a replica's special."""
        if self.menu == "answer":
            return [self.answer_options[self.answer_index]]
        if self.menu != "target":
            return []
        targets = self._targets()
        return targets if self._spread_aim else [targets[self.target]]

    @property
    def _splashed(self) -> list[Combatant]:
        """The others a spread move on enemies hits (at its share), besides
        the one aimed at."""
        if self.menu != "target" or not (isinstance(self.aim, Move) and self.aim.spread) or self._spread_aim:
            return []
        return [c for c in self._targets() if c not in self._aimed]

    @property
    def _spread_aim(self) -> bool:
        """A spread move with nobody to pick (on the own side): it just hits them all.
        (One on enemies is aimed: that one takes full damage.)"""
        return isinstance(self.aim, Move) and self.aim.spread and self.aim.target != "enemy"

    @staticmethod
    def _badge_pos(row: int) -> tuple[int, int]:
        return SKILL_WINDOW.x + 118, SKILL_WINDOW.y + PAD + 1 + row * ROW_H

    def _party_badge_pos(self, row: int) -> tuple[int, int]:
        """A status badge, in place of the level."""
        return PARTY_WINDOW.x + 108, PARTY_WINDOW.y + PAD + 1 + row * self._party_row_h

    @property
    def _party_row_h(self) -> int:
        return row_height(len(self.party))

    @staticmethod
    def _enemy_badge_pos(row: int, row_h: int) -> tuple[int, int]:
        return ENEMY_WINDOW.right - 10 - ui.BADGE_SIZE[0], ENEMY_WINDOW.y + PAD + 1 + row * row_h

    @property
    def _enemy_row_h(self) -> int:
        """Rows in the enemy window squeeze together for big groups."""
        return row_height(len(self.enemies))

    @staticmethod
    def _enemy_bar(c: Combatant) -> pygame.Rect:
        """Where an enemy's HP bar goes: under its place in line."""
        bar = pygame.Rect((0, 0), ENEMY_BAR)
        bar.midtop = (round(c.x), c.feet_y + ENEMY_BAR_GAP)
        return bar

    def _enemy_rows(self) -> list[Combatant]:
        """The enemies listed in the enemy window (fainted ones until faded out)."""
        return [c for c in self.enemies if c.opacity > 0]

    def _move_skill(self, index: int, step: int) -> int:
        """Swap the Skills list's move `index` with the one `step` (±1) away
        (the equipped moves' order, kept after the battle); its new index."""
        m = self.actor.monster
        keys = [k for k in m.equipped if k in m.known]  # (as `Monster.moves` lists them)
        other = index + step
        if not 0 <= other < len(keys):
            return index
        a, b = m.equipped.index(keys[index]), m.equipped.index(keys[other])
        m.equipped[a], m.equipped[b] = m.equipped[b], m.equipped[a]
        return other

    @property
    def touch_keys(self):
        return ((pygame.K_o, "Reorder moves"),) if self.menu == "skills" else ()

    def _hint(self) -> str:
        if self.menu == "command" and self.commands[self.command] == "Run" and not self.trainer and not self.run_tried:
            return f"Run: {self.run_chance(self.actor)}% chance to get away   Enter: try   X: back"
        if self.menu == "skills" and self.ordering:
            return "Up/Down: move the skill   Enter / O: put it down"
        if self.menu == "target" and self._spread_aim:
            return "Hits all of them   Enter / tap: confirm   X: back"
        if self.menu == "target" and self._splashed:
            share = round(self.aim.spread_share * 100)
            return f"Arrows or tap: main target (the others take {share}%)   Enter / tap again: confirm   X: back"
        if self.menu == "command" and self.choosing and self.actor.dozing:
            what = "asleep" if self.actor.status == "sleep" else "frozen"
            return f"{self.actor.label} is {what}: only items work (Fight / Skills: skip the turn)   X: back"
        return {
            "command": "Up/Down: choose   Enter: confirm   X: back",
            "skills": "Up/Down: choose skill   Enter: confirm   O: reorder   X: back",
            "sky": "Fly: up high for a round, then strike   Perch: land and rest   X: back",
            "items": "Up/Down: choose item   Enter: confirm   X: back",
            "target": "Arrows or tap: choose target   Enter / tap again: confirm   X: back",
        }.get(self.menu, "")

    def draw(self, canvas: pygame.Surface) -> None:
        canvas.fill(ui.SHADOW)
        canvas.blit(_background(self.backdrop), (0, 0))
        self.fx.draw_back(canvas)
        for c in sorted(self.everyone, key=lambda c: c.feet_y):
            c.draw(canvas, self.backdrop.shadow)
        self.fx.draw_front(canvas)
        dx, dy = self.fx.offset
        if dx or dy:  # a shake: the field jolts
            field = canvas.subsurface((0, 0, canvas.get_width(), PANEL_Y))
            field.scroll(dx, dy)
        for c in self.enemies:  # HP bars under the enemies (gone with the fade once fainted)
            if c.opacity >= 1 or c.shown_hp > 0:
                ui.hp_bar(canvas, self._enemy_bar(c), c.shown_hp / c.monster.max_hp)
        self._react_draw(canvas)
        if self.challenge:
            self.challenge.draw(canvas)

        for rect in (ENEMY_WINDOW, COMMAND_WINDOW, PARTY_WINDOW):
            ui.window_box(canvas, rect)
        if self.choosing:
            ui.cursor(canvas, COMMAND_WINDOW.x + 16, COMMAND_WINDOW.y + PAD + 5 + self.command * ROW_H)
        if self._list_open:
            ui.window_box(canvas, SKILL_WINDOW)
            row = {"skills": self.skill, "sky": self.sky_choice}.get(self._list_open, self.item - self.item_top)
            ui.cursor(canvas, SKILL_WINDOW.x + 16, SKILL_WINDOW.y + PAD + 5 + row * ROW_H)
        if self._list_open == "items":  # scroll arrows
            x = SKILL_WINDOW.right - 10
            if self.item_top > 0:
                pygame.draw.polygon(canvas, ui.WHITE, [(x - 3, SKILL_WINDOW.y + 9), (x + 3, SKILL_WINDOW.y + 9),
                                                       (x, SKILL_WINDOW.y + 5)])
            if self.item_top + LIST_ROWS < len(self._medicine()):
                y = SKILL_WINDOW.bottom - 9
                pygame.draw.polygon(canvas, ui.WHITE, [(x - 3, y), (x + 3, y), (x, y + 4)])
        if self._list_open in ("skills", "sky"):
            for i, move in enumerate(self._listed_moves):
                if move.type:
                    ui.badge(canvas, self._badge_pos(i), COLORS[move.type])
        if self.menu == "items":
            ui.window_box(canvas, INFO_WINDOW)
        info = self._skill_info
        if info:
            ui.window_box(canvas, INFO_WINDOW.inflate(0, (len(info) - 1) * INFO_LINE_H).move(0, (len(info) - 1) * INFO_LINE_H // 2))
        for i, c in enumerate(self.party):
            row_h = self._party_row_h
            bar = pygame.Rect(PARTY_WINDOW.x + 168, PARTY_WINDOW.y + PAD + 3 + i * row_h, 90, 6 if row_h > 12 else 5)
            ui.hp_bar(canvas, bar, c.shown_hp / c.monster.max_hp)
            ui.bar(canvas, pygame.Rect(bar.x, bar.bottom + 1, bar.w, 4 if row_h > 12 else 2), c.shown_xp, XP_COLOR)
            if c.status:
                ui.badge(canvas, self._party_badge_pos(i), STATUSES[c.status].color)
        if not self._list_open:
            for i, c in enumerate(self._enemy_rows()):
                if c.status:
                    ui.badge(canvas, self._enemy_badge_pos(i, self._enemy_row_h), STATUSES[c.status].color)

        # A bouncing arrow over each one's head: big over the one aimed at,
        # small over the others a spread move also hits.
        for aimed, size in [(c, 7) for c in self._aimed] + [(c, 4) for c in self._splashed]:
            body = aimed.body_rect
            tip = body.top - 4 - round(abs(math.sin(self.blink * 6)) * 5)
            x, h = body.centerx, size + 3
            pygame.draw.polygon(canvas, ui.SHADOW, [(x - size + 1, tip - h + 1), (x + size + 1, tip - h + 1), (x + 1, tip + 2)])
            pygame.draw.polygon(canvas, ui.YELLOW, [(x - size, tip - h), (x + size, tip - h), (x, tip)])
            pygame.draw.polygon(canvas, ui.SHADOW, [(x - size, tip - h), (x + size, tip - h), (x, tip)], 1)
        if self.sky and not self.rewards:
            ui.window_box(canvas, WIND_WINDOW)
            for row, wind in enumerate((self.wind, self.next_wind)):
                _wind_icon(canvas, wind.name, (WIND_WINDOW.x + 14, WIND_WINDOW.y + 11 + row * 16))
        if self.message:
            ui.window_box(canvas, MESSAGE_WINDOW)
        if self.rewards:
            self.rewards.draw(canvas)

    def draw_overlay(self, window: pygame.Surface) -> None:
        if self.choosing and not self.message:
            hint = self._clone_hint()
            if hint:
                ui.text(window, hint, (8, 6), color=ui.YELLOW, size=22)
            else:
                ui.text(window, self._hint(), (8, 6), color=ui.SHADOW, size=22, shadow=False)
        self._draw_clone_tags(window)
        if self.message:
            ui.text(window, self.message, (MESSAGE_WINDOW.x + 12, MESSAGE_WINDOW.y + PAD))
            key_hint = {"end": "Enter: continue", "evolving": "X: stop"}.get(self.menu)
            if key_hint:
                ui.text(window, key_hint, (MESSAGE_WINDOW.right - 12, MESSAGE_WINDOW.y + PAD), ui.GREY,
                        align="right")
        aimed = self._aimed
        if self.choosing:  # who the party members before this one aimed at (a spread move: all of them)
            aiming: dict[Combatant, list[str]] = {}
            for a in self.actions:
                if isinstance(a.choice, Move) and a.choice.target == "self":
                    continue
                spread = isinstance(a.choice, Move) and a.choice.spread
                for target in self._candidates(a.user, a.choice) if spread else [a.target]:
                    aiming.setdefault(target, []).append(a.user.label)
            for c, users in aiming.items():
                body = c.body_rect
                top = max(body.bottom, self._enemy_bar(c).bottom) if c.enemy else body.bottom  # under the HP bar
                for i, label in enumerate(users):
                    ui.text(window, label, (body.centerx, top + 4 + 11 * i), TARGETED_COLOR, size=20,
                            align="center")

        if self.sky and not self.rewards:
            for row, (label, wind) in enumerate((("Wind", self.wind), ("Next", self.next_wind))):
                y = WIND_WINDOW.y + 4 + row * 16
                ui.text(window, f"{label}: {wind.name}", (WIND_WINDOW.x + 26, y), WIND_COLORS[wind.name] if row == 0
                        else ui.GREY, size=20)
                ui.text(window, wind.effect, (WIND_WINDOW.right - 8, y + 1), ui.WHITE if row == 0 else ui.GREY,
                        size=16, align="right")
        if self.rewards:
            self.rewards.draw_overlay(window)
        if self.menu == "items":
            description = self._medicine()[self.item].description
            ui.text(window, description, (INFO_WINDOW.x + 12, INFO_WINDOW.y + PAD))
        for i, line in enumerate(self._skill_info):
            ui.text(window, line, (INFO_WINDOW.x + 12, INFO_WINDOW.y + PAD + i * INFO_LINE_H), size=INFO_SIZE)

        if self._list_open == "items":  # covers the enemy and command windows
            shown = self._medicine()[self.item_top:self.item_top + LIST_ROWS]
            for i, medicine in enumerate(shown):
                y = SKILL_WINDOW.y + PAD + i * ROW_H
                ui.text(window, medicine.name, (SKILL_WINDOW.x + 22, y))
                ui.text(window, f"x{self._available(medicine)}", (SKILL_WINDOW.x + 210, y), align="right")
                ui.text(window, "Fainted" if medicine.revive else "Ally", (SKILL_WINDOW.x + 222, y), ui.GREY)
        elif self._list_open in ("skills", "sky"):
            for i, move in enumerate(self._listed_moves):
                if move.type == "flying" and move.damaging and self.actor.flier:  # (a tailwind: shown stronger)
                    move = replace(move, scale=move.scale * self.wind.power)
                y = SKILL_WINDOW.y + PAD + i * ROW_H
                carried = self.ordering and i == self.skill
                ui.text(window, move.name, (SKILL_WINDOW.x + 22, y), ui.YELLOW if carried else ui.WHITE)
                if move.type:
                    ui.badge_text(window, type_name(move.type), self._badge_pos(i))
                power = "1/2" if move.halve else (str(move.fixed_amount) if move.fixed_amount else "Lv") if move.fixed else str(round(move.power * move.scale)) if move.damaging else "-"
                ui.text(window, power, (SKILL_WINDOW.x + 210, y), align="right")
                aim = SPREAD_TEXT.get(move.target) if move.spread else TARGET_TEXT[move.target]
                ui.text(window, aim, (SKILL_WINDOW.x + 222, y), ui.GREY)
        else:
            for i, c in enumerate(self._enemy_rows()):
                color = ui.YELLOW if c in aimed else ui.WHITE
                row_h = self._enemy_row_h
                y, size = ENEMY_WINDOW.y + PAD + i * row_h, 28 if row_h == ROW_H else 24 if row_h == 15 else 21
                hp = f"{math.ceil(c.shown_hp)}/{c.monster.max_hp}"
                # A long name (a replica's) shrinks to end before its HP.
                room = (ENEMY_WINDOW.w - ENEMY_HP_X - 18) * settings.SCALE - ui.font(size - 6).size(hp)[0]
                name_size = size
                while name_size > 16 and ui.font(name_size).size(c.label)[0] > room:
                    name_size -= 1
                ui.text(window, c.label, (ENEMY_WINDOW.x + 12, y + (size - name_size) / 3), color, size=name_size)
                # Its HP left, between the name and the level (draining with the bar).
                ui.text(window, hp, (ENEMY_WINDOW.right - ENEMY_HP_X, y + 2), ui.GREY, size=size - 6, align="right")
                if c.status:  # in place of the level
                    ui.badge_text(window, STATUSES[c.status].abbrev, self._enemy_badge_pos(i, row_h))
                else:
                    ui.text(window, f"Lv{c.monster.level}", (ENEMY_WINDOW.right - 12, y), ui.GREY, size=size,
                            align="right")
            for i, name in enumerate(self.commands):
                unavailable = ((name == "Item" and not self._medicine()) or (name == "Run" and (self.trainer or self.run_tried))
                               or (name == "Skills" and self.choosing and not self.actor.monster.moves)
                               or (name == "Sky" and self.choosing and not self.actor.flier)
                               or (name in ("Fight", "Skills", "Sky") and self.choosing and self.actor.dozing))
                color = ui.GREY if unavailable else ui.WHITE
                y = COMMAND_WINDOW.y + PAD + i * ROW_H
                ui.text(window, name, (COMMAND_WINDOW.x + 22, y), color)

        for i, c in enumerate(self.party):
            row_h = self._party_row_h
            m, y = c.monster, PARTY_WINDOW.y + PAD + i * row_h
            size = 28 if row_h == ROW_H else 24 if row_h == 15 else 21
            if c in aimed or (self.menu in ("command", "skills", "sky", "items") and c is self.actor):
                color = ui.YELLOW
            elif not c.alive:
                color = ui.GREY
            else:
                color = ui.WHITE
            ui.text(window, c.label, (PARTY_WINDOW.x + 12, y), color, size=size)
            if c.status:
                ui.badge_text(window, STATUSES[c.status].abbrev, self._party_badge_pos(i))
            else:
                ui.text(window, f"Lv{m.level}", (PARTY_WINDOW.x + 112, y), color, size=size)
            ui.text(window, f"{math.ceil(c.shown_hp)}/{m.max_hp}", (PARTY_WINDOW.right - 12, y), color, size=size,
                    align="right")

        for p in self.popups:
            if p.t < 0:
                continue  # not shown yet
            ui.text(window, p.text, (p.pos[0], p.pos[1] - 12 - p.lift), p.color, size=32, align="center")
        self._react_overlay(window)
        if self.challenge:
            self.challenge.draw_overlay(window)
