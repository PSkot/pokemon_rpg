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


SPECIALS = {
    "blackout": Special("blackout", "Blackout", "flash", "{user} drinks in the light! The cave grows dark...",
                        "The darkness crashes over your party!"),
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


def input_time(answer_speed: float, clone_speed: float) -> float:
    ratio = answer_speed / clone_speed if clone_speed else SPEED_MAX
    return INPUT_TIME * max(SPEED_MIN, min(SPEED_MAX, ratio))
