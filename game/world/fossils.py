"""Fossils (quest "fossils", Ancient Pokémon): with the Cinnabar Lab's
Excavation Kit, a glinting rock (a dig site) turns up once a trip in caves
walked before: Mt. Moon, Rock Tunnel, Diglett's Cave and the Seafoam
Islands. Up there digs (scenes/dig.py): what's buried is decided here.

- Mt. Moon always holds a fossil while the Helix or the Dome Fossil is still
  to be found (one of them first, at random, then the other); the other
  caves now and then (`FOSSIL_CHANCE`). Otherwise, or once both are found,
  a dig turns up a gem and smith's materials.
- The Old Amber comes from Pewter's Geodude (quest "old_amber").
- The Cinnabar Lab revives every fossil the player carries (`revive`):
  the Pokémon joins at `REVIVE_LEVEL`. Each fossil is found once
  (`Game.trainers` "fossil:<item>" once found).
"""

from __future__ import annotations

import random
import zlib

from ..mechanics.pokemon import SPECIES, Monster

KIT = "Excavation Kit"
FOSSILS = {"Helix Fossil": "omanyte", "Dome Fossil": "kabuto", "Old Amber": "aerodactyl"}
DUG = ("Helix Fossil", "Dome Fossil")  # (the Old Amber isn't dug: Pewter's Geodude has it)
REVIVE_LEVEL = 55
SITES = {"mt_moon_cave": 1.0, "rock_tunnel": 0.35, "digletts_cave": 0.35, "seafoam_islands": 0.35}  # FOSSIL_CHANCE
LAB = ("cinnabar", "Pokémon Lab")
DUG_KEY = "dig"  # Instance.rooms[DUG_KEY]: the trip's site was dug


def found(game, item: str) -> bool:
    return f"fossil:{item}" in game.trainers


def can_dig(game) -> bool:
    return KIT in game.bag.key_items


def site_map(route, seed: int) -> int | None:
    """The map (a dungeon: room index) of `route` with this trip's dig site,
    or None if it has none: a room or map with wild Pokémon, not a bonus
    room behind a boulder."""
    if route.key not in SITES:
        return None
    rng = random.Random(zlib.crc32(f"dig/{route.key}/{seed}".encode()))
    if route.rooms:
        return rng.choice([i for i, r in enumerate(route.rooms) if not r.pool])
    return rng.randrange(route.maps)


def buried(game, route_key: str, seed: int) -> str:
    """What this trip's site in `route_key` holds: a fossil's name, or "" (treasure)."""
    rng = random.Random(zlib.crc32(f"fossil/{route_key}/{seed}".encode()))
    left = [f for f in DUG if not found(game, f) and f not in game.bag.key_items]
    if left and rng.random() < SITES.get(route_key, 0):
        return rng.choice(left)
    return ""


def things(game, route_key: str, seed: int) -> list[tuple[str, str]]:
    """What's buried at this trip's site, as (name, kind) for scenes/dig.py:
    a fossil (with a gem beside it), or a gem and some materials."""
    rng = random.Random(zlib.crc32(f"treasure/{route_key}/{seed}".encode()))
    from .tower import GEMS
    gem = rng.choices(GEMS, weights=(30, 30, 20, 15, 5))[0]
    fossil = buried(game, route_key, seed)
    if fossil:
        return [(fossil, "fossil"), (gem, "gem")]
    material, count = rng.choice((("Crystal", 2), ("Alloy", 4), ("Ether", 1)))
    return [(gem, "gem"), (f"{count} {material}", "material")]


def give(game, names: list[str]) -> None:
    """What was dug out goes into the bag: a fossil (a key item), a gem, or
    materials ("<count> <material>")."""
    from .tower import GEMS
    for name in names:
        if name in FOSSILS:
            take(game, name)
        elif name in GEMS:
            game.bag.gems[name] += 1
        else:
            count, material = name.split(" ", 1)
            game.bag.materials[material] += int(count)


def take(game, item: str) -> None:
    """A fossil was dug up (or given): into the key items, found for good."""
    if item not in game.bag.key_items:
        game.bag.key_items.append(item)
    game.trainers.add(f"fossil:{item}")


def revive(game, room: int) -> list[tuple[str, str]]:
    """At the Cinnabar Lab: every fossil the player carries comes back to
    life and joins (the party if it has room, else the reserve). What's
    said, as dialogue."""
    lines = []
    for item, species in FOSSILS.items():
        if item not in game.bag.key_items:
            continue
        game.bag.key_items.remove(item)
        name = SPECIES[species].name
        where = game.add_member(Monster.create(species, REVIVE_LEVEL), room)
        lines += [("Scientist", f"The {item}! Let me put it in the machine... Whirr... clunk... ding!"),
                  ("Scientist", f"It's alive! A {name}, a Pokémon from ancient times!"),
                  ("", f"{name} joined your {'party' if where == 'party' else 'reserve'} (Lv{REVIVE_LEVEL}).")]
    return lines
