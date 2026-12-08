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


# Skyfall (Fly): the answerer chases the replica across floating rocks in
# the sky, which crumble CRUMBLE_TIME (× the speed factor) after it first
# lands on each; it jumps, and flaps once more in the air. Falling off is a
# miss (it's back on the next rock): MAX_MISSES are allowed, one more fails.
# Reaching the replica's perch at the end answers it.
GRAVITY = 1100        # px/s² (as on the map)
JUMP_SPEED = 370      # px/s up: a jump about 62 px high ...
FLAP_SPEED = 290      # ... and a flap in the air (once a jump) about 38 px more
MOVE_SPEED = 120      # px/s left or right
ROCK_GAP = (22, 58)   # px between one rock and the next (at random; wider at higher levels)


def rock_count(level: int) -> int:
    """Skyfall: rocks between the start and the replica's perch (7 + level
    ÷ 10, between 7 and 13: 11 at Lv45)."""
    return max(7, min(13, 7 + level // 10))


def crumble_time(level: int) -> float:
    """Skyfall: seconds a rock holds once landed on (1.2 − level × 0.01, at
    least 0.45: 0.75 s at Lv45), before the speed factor."""
    return max(0.45, 1.2 - level * 0.01)


def gap_bonus(level: int) -> int:
    """Skyfall: px added to the widest gap (level ÷ 5, at most 16)."""
    return min(16, level // 5)
