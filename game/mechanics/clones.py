"""Replicas: lab-made copies of Pokémon (Victory Road, later the League).

A replica (`Monster.clone`: its special's key) is stronger than the real
thing (`CLONE_HP`, `CLONE_STATS`) and has a special attack. Every few
rounds it charges one up in plain view (`SPECIAL_EVERY`), and on its next
turn it unleashes it: a party member that can use the special's HM answers
it in a short challenge (scenes/clone_games.py). Answered, the special is
cancelled and the replica is Broken (hurt, it loses its next turn and is
exposed); missed, or with nobody to answer, it hits the whole party.

Which Pokémon can use an HM goes by type (`HM_TYPES`; Cut also a few
clawed or bladed Pokémon of other types, `CUT_SPECIES`).
"""

import math
from dataclasses import dataclass

CLONE_HP = 1.5      # a replica's max HP × this ...
CLONE_STATS = 1.1   # ... and its Attack, Defense, Special and Speed × this
SPECIAL_EVERY = 3   # rounds from one special to the next (the first fires in round 2)

# Answered: the replica takes BREAK_DAMAGE of its max HP, loses its next
# turn and is exposed (takes BREAK_EXPOSE more damage) for BREAK_ROUNDS.
BREAK_DAMAGE = 0.15
BREAK_EXPOSE = 0.5
BREAK_ROUNDS = 2
# Missed: each party member standing loses FAIL_DAMAGE of its max HP.
FAIL_DAMAGE = 0.4

HM_TYPES = {
    "cut": ("grass", "bug"),
    "flash": ("electric", "psychic"),
    "strength": ("fighting", "rock", "ground"),
    "surf": ("water",),
    "fly": ("flying",),
}
CUT_SPECIES = ("charmander", "charmeleon", "charizard", "sandshrew", "sandslash", "meowth", "persian",
               "krabby", "kingler", "kabutops")
HM_NAMES = {"cut": "Cut", "flash": "Flash", "strength": "Strength", "surf": "Surf", "fly": "Fly"}


def can_use(species, hm: str) -> bool:
    """Whether a Pokémon of `species` can use `hm` (by its types)."""
    if any(t in HM_TYPES[hm] for t in species.types):
        return True
    return hm == "cut" and species.key in CUT_SPECIES


def users_text(hm: str) -> str:
    """Who can use `hm`, for the player: "Electric or Psychic"."""
    names = [t.capitalize() for t in HM_TYPES[hm]]
    return " or ".join([", ".join(names[:-1]), names[-1]] if len(names) > 2 else names)


@dataclass(frozen=True)
class Special:
    key: str
    name: str
    hm: str          # who can answer it (`can_use`)
    charge: str      # "{user} is ..." shown when it starts charging
    fail: str        # shown when it hits the party
    answered: str    # shown when it's answered ("{user}": the replica)


SPECIALS = {
    "blackout": Special("blackout", "Blackout", "flash", "{user} drinks in the light! The cave grows dark...",
                        "The darkness crashes over your party!", "The light breaks through! {user} is Broken!"),
    "skyfall": Special("skyfall", "Skyfall", "fly", "{user} bursts up through the cave roof! The rocks begin to crumble...",
                       "{user} dives out of the sky onto your party!", "Caught in mid-air! {user} is Broken!"),
    "tidalwave": Special("tidalwave", "Tidal Wave", "surf", "{user} churns up the water! A huge wave is building...",
                         "The tidal wave crashes over your party!", "Rode it out! {user} is Broken!"),
    "thorns": Special("thorns", "Thorn Cage", "cut", "{user} roots itself in the ground! Thorny vines start to creep...",
                      "The thorns close in on your party!", "Cut free! {user} is Broken!"),
    "avalanche": Special("avalanche", "Avalanche", "strength", "{user} pounds the cave wall! The ceiling rumbles...",
                         "The rocks come crashing down on your party!",
                         "The boulders are smashed to gravel! {user} is Broken!"),
}


def sequence_length(level: int) -> int:
    """Blackout: how many lights the player repeats (4 at Lv15 or below, one
    more every 15 levels: 6 at Lv45, at most 8)."""
    return max(4, min(8, 3 + level // 15))


# Blackout's pace: each light shows SHOW_TIME (with SHOW_GAP between), then
# the player has INPUT_TIME per press, × the answerer's Speed over the
# replica's (between SPEED_MIN and SPEED_MAX).
SHOW_TIME = 0.5
SHOW_GAP = 0.15
INPUT_TIME = 1.4
SPEED_MIN, SPEED_MAX = 0.75, 1.5


def speed_factor(answer_speed: float, clone_speed: float) -> float:
    """The answerer's Speed over the replica's, between SPEED_MIN and
    SPEED_MAX: how much more time (or leeway) its challenge gives."""
    ratio = answer_speed / clone_speed if clone_speed else SPEED_MAX
    return max(SPEED_MIN, min(SPEED_MAX, ratio))


def input_time(factor: float) -> float:
    """Blackout: seconds for each press."""
    return INPUT_TIME * factor


# Avalanche (Strength): boulders fall down 4 lanes; the player smashes each
# with its lane's arrow as it crosses the line, within HIT_WINDOW seconds
# either side (× the speed factor). A boulder let through, or a press with
# no boulder there, is a miss; MAX_MISSES are allowed (one more fails).
HIT_WINDOW = 0.14
MAX_MISSES = 2
BOULDER_GAP = (0.4, 0.75)  # seconds between one boulder and the next (at random)


def boulder_count(level: int) -> int:
    """Avalanche: how many boulders (8 + level ÷ 10, between 8 and 16: 12 at Lv45)."""
    return max(8, min(16, 8 + level // 10))


def fall_time(level: int) -> float:
    """Avalanche: seconds a boulder takes to fall to the line (1.8 − level ×
    0.015, at least 0.9: 1.13 s at Lv45)."""
    return max(0.9, 1.8 - level * 0.015)


# Skyfall (Fly): the replica flies up out of the cave and the answerer
# bounces up after it, from rock to rock (each drops away once bounced on),
# the view scrolling up with it; the player only steers left and right
# (off one side, it comes back on the other). Falling off the bottom of the
# view is a miss (a rock appears under it to bounce on): MAX_MISSES are
# allowed, one more fails. Reaching the replica's perch at the top answers it.
GRAVITY = 1100        # px/s²
BOUNCE_SPEED = 420    # px/s up off a rock: a bounce about 80 px high
MOVE_SPEED = 150      # px/s left or right
ROCK_WIDTH = 40       # px, × the speed factor (between ROCK_MIN and ROCK_MAX)
ROCK_MIN, ROCK_MAX = 30, 56
ROCK_REACH = 100      # px across, at most, from one rock to the next


def rock_count(level: int) -> int:
    """Skyfall: rocks to bounce up before the replica's perch (12 + level
    ÷ 10, between 12 and 20: 16 at Lv45)."""
    return max(12, min(20, 12 + level // 10))


def rock_rise(level: int) -> tuple[int, int]:
    """Skyfall: px up from one rock to the next (at random): 40 to 52 +
    level ÷ 5, at most 66 (61 at Lv45)."""
    return 40, min(66, 52 + level // 5)


def reach(rise: float) -> float:
    """Skyfall: px across, at most, to a rock `rise` px higher: what a bounce
    can cover in the time it's above that height (× 0.85, for room), at
    most ROCK_REACH."""
    v, g = BOUNCE_SPEED, GRAVITY
    t = (v + math.sqrt(max(0.0, v * v - 2 * g * rise))) / g
    return min(ROCK_REACH, MOVE_SPEED * t * 0.85)


def rock_width(factor: float) -> int:
    return round(max(ROCK_MIN, min(ROCK_MAX, ROCK_WIDTH * factor)))


# Tidal Wave (Surf): the answerer rides the replica's wave towards it, the
# sea scrolling past at WAVE_SPEED; reefs jut up from the water (jump over
# them: Up) and the replica's water blasts fly at head height (dive under
# them: Down). A jump lasts JUMP_TIME and a dive DIVE_TIME (× the speed
# factor); one clears its obstacle while JUMP_CLEAR px up or DIVE_CLEAR px
# down. The other move cuts one short (a plunge out of a jump, a leap out
# of a dive), easing over from where the answerer was in SWITCH_BLEND.
# The obstacles come in bursts of WAVE_BURST: a reef and a blast
# WAVE_SWITCH s apart, two of a kind the move's time + WAVE_SPARE apart;
# WAVE_BREATHER between bursts. Hitting one is a miss: MAX_MISSES are
# allowed, one more fails. Past the last one, the answerer catches the
# replica.
JUMP_TIME = 0.45
DIVE_TIME = 0.45
JUMP_HEIGHT = 46      # px, at the top of a jump
DIVE_DEPTH = 34       # px, at the bottom of a dive
JUMP_CLEAR = 14
DIVE_CLEAR = 14
SWITCH_BLEND = 0.08   # s
WAVE_BURST = (2, 4)            # obstacles in a burst
WAVE_SWITCH = (0.36, 0.52)     # s from one obstacle to the next of the other kind, in a burst
WAVE_SPARE = (0.1, 0.3)        # s more than the move's time from one to the next of the same kind
WAVE_BREATHER = (0.75, 1.05)   # s from a burst's last obstacle to the next one (at least as above)


def wave_count(level: int) -> int:
    """Tidal Wave: obstacles to get past (16 + level ÷ 6, between 16 and
    28: 23 at Lv45)."""
    return max(16, min(28, 16 + level // 6))


def wave_speed(level: int) -> float:
    """Tidal Wave: px/s the sea scrolls by (180 + level × 2, at most 320:
    270 at Lv45). (Not too fast: the next few obstacles stay in view.)"""
    return min(320, 180 + level * 2)


# Thorn Cage (Cut): thorny vines creep in from the four sides towards the
# answerer; the player cuts each before it reaches it, with its side's
# arrow key (or a tap on that side). An arrow with no vine on that side
# is a whiff: the answerer can't cut for WHIFF_TIME. Thick vines take
# THICK_CUTS cuts. A vine that reaches the answerer is a miss: MAX_MISSES
# are allowed, one more fails ("Caged!").
WHIFF_TIME = 0.25
THICK_KNOCK = 0.3   # a thick vine's first cut knocks it back this share of the way
EASY_VINES = 3      # the first few come one at a time (+0.9 s between)
THICK_CUTS = 2
VINE_GAP = (0.22, 0.6)   # s from one vine to the next (at random)


def vine_count(level: int) -> int:
    """Thorn Cage: vines to cut (12 + level ÷ 10, between 12 and 20: 16 at
    Lv45)."""
    return max(12, min(20, 12 + level // 10))


def grow_time(level: int, factor: float) -> float:
    """Thorn Cage: seconds a vine takes to reach the answerer (2.2 − level
    × 0.015, at least 1.0: 1.53 s at Lv45), × the speed factor."""
    return max(1.0, 2.2 - level * 0.015) * factor


def thick_chance(level: int) -> float:
    """Thorn Cage: the chance a vine is thick (level ÷ 200, at most 0.4:
    0.22 at Lv45)."""
    return min(0.4, level / 200)
