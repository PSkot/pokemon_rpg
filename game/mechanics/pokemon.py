"""Pokémon species and individual Pokémon (party members and enemies)."""

import random
from dataclasses import dataclass, field
from functools import cache

import pygame

from .. import settings
from ..engine import hats
from ..engine.animation import Animation, load_sheet
from .items import SLOTS, Gear, boosted
from .moves import Move
from .clones import CLONE_HP, CLONE_STATS
from .talent_core import HM_MOVES
from .talents import MAX_EQUIPPED, TALENT_MODS, TREES, TalentTree, _selects, apply_changes, stand_in_tree
from .status import SLEEP_ROUNDS, STATUSES


@dataclass(frozen=True)
class AnimSpec:
    """Where an animation is in the sprite sheets, and how it plays."""
    sheet: str                 # file in assets/sprites/pixellab/
    row: int
    fps: float = 8
    loop: bool = False
    frames: int | None = None  # use only the first N frames
    baseline: int | tuple[int | None, ...] | None = None  # see Animation
    per_frame_baseline: bool = False
    cell: int = 64             # the sheet's frame size (square)
    # Frames drawn facing left (all of them if True), mirrored on load so
    # every animation faces right.
    mirror: bool | tuple[int, ...] = False


@dataclass(frozen=True)
class Species:
    name: str
    base_hp: int         # Gen 1 base stats
    base_attack: int
    base_defense: int
    base_speed: int
    base_special: int    # Gen 1's Special: attack and defense for Fire, Water, Grass, Electric, Ice and Psychic moves
    types: tuple[str, ...]  # one or two of type_chart.TYPES
    fight_anim: str         # animation for moves without their own
    anims: dict[str, AnimSpec] = field(hash=False, compare=False)
    foot_sink: int = 0   # px the sprite is drawn into the ground (3/4-angle feet)
    # Placeholder art: a reference icon (assets/sprites/pokemon_icons/), used
    # as a still sprite until the species gets a Pixellab sheet.
    icon: str = ""
    base_exp: int = 64  # Gen 1 base experience yield: XP for defeating one
    size: float = 1.0  # drawn this many times its sheet's size (nearest-neighbour: Onix)

    @property
    def key(self) -> str:
        """Its key in `SPECIES` ("bulbasaur")."""
        return _KEYS[self]

    @property
    def evolution(self) -> "Evolution | None":
        """How it evolves by level, if it does and what it evolves into is in
        the game yet."""
        evolution = EVOLUTIONS.get(self.key)
        return evolution if evolution and evolution.into in SPECIES else None

    @property
    def stage(self) -> int:
        """Its evolution stage: 0 for the first of its line (Bulbasaur), 1
        once evolved (Ivysaur), ..."""
        key, stage = self.key, 0
        while key in _EVOLVES_FROM:
            key, stage = _EVOLVES_FROM[key], stage + 1
        line = _LINE_OF.get(self.key)  # (trade and stone forms aren't in EVOLUTIONS: their place in their line)
        return line.species.index(self.key) if line and not stage else stage

    @property
    def tree(self) -> TalentTree:
        """Its line's moves and talents."""
        key = self.key
        while key in _EVOLVES_FROM:
            key = _EVOLVES_FROM[key]
        return TREES.get(key) or _LINE_OF.get(self.key) or stand_in_tree(key)


SPECIES: dict[str, Species] = {}  # filled in below (`_animated`, `_placeholder`)
# Each species' line (its `TalentTree`), by its place in a learnset's line:
# also for forms reached by trade or stone (Alakazam, Gengar, Nidoking), which
# EVOLUTIONS (level evolutions only) doesn't lead back from.
_LINE_OF = {species: tree for tree in TREES.values() for species in tree.species}


def _placeholder(icon: str, name: str, stats: tuple[int, int, int, int, int], types: tuple[str, ...],
                 exp: int) -> Species:
    return Species(name, *stats, types, fight_anim="attack", anims={}, icon=icon, base_exp=exp)


def _animated(key: str, name: str, stats: tuple[int, int, int, int, int], types: tuple[str, ...], exp: int,
              hit: int, size: float = 1.0, mirror: dict[str, bool | tuple[int, ...]] | None = None) -> Species:
    """A species with a PixelLab sheet `<key>.png` (64 px cells): rows idle,
    walk and run (8 frames, looping), attack (9 frames: the still pose,
    then 8 generated) and jump (crouch, rise, fall, land). `hit` is the
    attack frame that strikes; the attack stops one frame later, as battles
    strike on its second-to-last frame. `mirror`: per animation, its frames
    drawn facing left (`AnimSpec.mirror`)."""
    sheet, mirror = f"{key}.png", mirror or {}
    return Species(name, *stats, types, fight_anim="attack", anims={
        "idle": AnimSpec(sheet, 0, fps=6, loop=True, mirror=mirror.get("idle", False)),
        "walk": AnimSpec(sheet, 1, fps=12, loop=True, mirror=mirror.get("walk", False)),
        "run": AnimSpec(sheet, 2, fps=16, loop=True, mirror=mirror.get("run", False)),
        "attack": AnimSpec(sheet, 3, fps=12, frames=hit + 2, mirror=mirror.get("attack", False)),
        "jump": AnimSpec(sheet, 4, fps=1, per_frame_baseline=True, mirror=mirror.get("jump", False)),
    }, base_exp=exp, size=size)


# Sheets whose animations (or some of their frames) PixelLab drew facing left.
_ALL_LEFT = {"idle": True, "walk": True, "run": True, "attack": True, "jump": True}


# The other species: Gen 1 base stats (HP, Attack, Defense, Speed), types and
# base experience yield. (Their moves and talents come from their line's
# talents.TREES.) Those met up to Mt. Moon have PixelLab sheets; the rest only
# a reference icon so far.
SPECIES.update({
    # The starters' lines and the Pidgey line.
    "bulbasaur": _animated("bulbasaur", "Bulbasaur", (45, 49, 49, 45, 65), ("grass", "poison"), exp=64, hit=4),
    "ivysaur": _animated("ivysaur", "Ivysaur", (60, 62, 63, 60, 80), ("grass", "poison"), exp=141, hit=5),
    "venusaur": _animated("venusaur", "Venusaur", (80, 82, 83, 80, 100), ("grass", "poison"), exp=208, hit=6),
    "charmander": _animated("charmander", "Charmander", (39, 52, 43, 65, 50), ("fire",), exp=65, hit=4),
    "charmeleon": _animated("charmeleon", "Charmeleon", (58, 64, 58, 80, 65), ("fire",), exp=142, hit=3),
    "charizard": _animated("charizard", "Charizard", (78, 84, 78, 100, 85), ("fire", "flying"), exp=209, hit=4),
    "squirtle": _animated("squirtle", "Squirtle", (44, 48, 65, 43, 50), ("water",), exp=66, hit=5),
    "wartortle": _animated("wartortle", "Wartortle", (59, 63, 80, 58, 65), ("water",), exp=143, hit=3),
    "blastoise": _animated("blastoise", "Blastoise", (79, 83, 100, 78, 85), ("water",), exp=210, hit=4),
    "pidgey": _animated("pidgey", "Pidgey", (40, 45, 40, 56, 35), ("normal", "flying"), exp=55, hit=5),
    "pidgeotto": _animated("pidgeotto", "Pidgeotto", (63, 60, 55, 71, 50), ("normal", "flying"), exp=113, hit=3),
    "pidgeot": _animated("pidgeot", "Pidgeot", (83, 80, 75, 91, 70), ("normal", "flying"), exp=172, hit=3),
    "spearow": _animated("spearow", "Spearow", (40, 60, 30, 70, 31), ("normal", "flying"), exp=58, hit=4),
    "fearow": _animated("fearow", "Fearow", (65, 90, 65, 100, 61), ("normal", "flying"), exp=162, hit=3),
    # (The game's font has no ♀/♂ symbols.)
    "nidoran_f": _animated("nidoran_f", "Nidoran F", (55, 47, 52, 41, 40), ("poison",), exp=59, hit=4),
    "nidoran_m": _animated("nidoran_m", "Nidoran M", (46, 57, 40, 50, 40), ("poison",), exp=60, hit=4),
    "nidorina": _animated("nidorina", "Nidorina", (70, 62, 67, 56, 55), ("poison",), exp=117, hit=5),
    "nidorino": _animated("nidorino", "Nidorino", (61, 72, 57, 65, 55), ("poison",), exp=118, hit=4),
    "rattata": _animated("rattata", "Rattata", (30, 56, 35, 72, 25), ("normal",), exp=57, hit=5),
    "caterpie": _animated("caterpie", "Caterpie", (45, 30, 35, 45, 20), ("bug",), exp=53, hit=5),
    "metapod": _animated("metapod", "Metapod", (50, 20, 55, 30, 25), ("bug",), exp=72, hit=2),
    "butterfree": _animated("butterfree", "Butterfree", (60, 45, 50, 70, 80), ("bug", "flying"), exp=160, hit=3),
    "weedle": _animated("weedle", "Weedle", (40, 35, 30, 50, 20), ("bug", "poison"), exp=52, hit=4),
    "kakuna": _animated("kakuna", "Kakuna", (45, 25, 50, 35, 25), ("bug", "poison"), exp=71, hit=5),
    "beedrill": _animated("beedrill", "Beedrill", (65, 80, 40, 75, 45), ("bug", "poison"), exp=159, hit=5),
    "raticate": _animated("raticate", "Raticate", (55, 81, 60, 97, 50), ("normal",), exp=116, hit=5),
    "oddish": _animated("oddish", "Oddish", (45, 50, 55, 30, 75), ("grass", "poison"), exp=78, hit=4),
    "bellsprout": _animated("bellsprout", "Bellsprout", (50, 75, 35, 40, 70), ("grass", "poison"), exp=84, hit=4),
    "abra": _animated("abra", "Abra", (25, 20, 15, 90, 105), ("psychic",), exp=73, hit=5),
    "kadabra": _animated("kadabra", "Kadabra", (40, 35, 30, 105, 120), ("psychic",), exp=145, hit=5),
    "venonat": _animated("venonat", "Venonat", (60, 55, 50, 45, 40), ("bug", "poison"), exp=75, hit=5),
    "pikachu": _animated("pikachu", "Pikachu", (35, 55, 30, 90, 50), ("electric",), exp=82, hit=5),
    "shellder": _animated("shellder", "Shellder", (30, 65, 100, 40, 45), ("water",), exp=97, hit=4),
    "psyduck": _animated("psyduck", "Psyduck", (50, 52, 48, 55, 50), ("water",), exp=80, hit=3),
    "goldeen": _animated("goldeen", "Goldeen", (45, 67, 60, 63, 50), ("water",), exp=111, hit=4),
    "staryu": _animated("staryu", "Staryu", (30, 45, 55, 85, 70), ("water",), exp=106, hit=5),
    "starmie": _animated("starmie", "Starmie", (60, 75, 85, 115, 100), ("water", "psychic"), exp=207, hit=6),
    "horsea": _animated("horsea", "Horsea", (30, 40, 70, 60, 70), ("water",), exp=83, hit=3),
    # The Pewter Gym and Route 3.
    "geodude": _animated("geodude", "Geodude", (40, 80, 100, 20, 30), ("rock", "ground"), exp=86, hit=5),
    "onix": _animated("onix", "Onix", (35, 45, 160, 70, 30), ("rock", "ground"), exp=108, hit=5, size=1.5),
    "diglett": _animated("diglett", "Diglett", (10, 55, 25, 95, 45), ("ground",), exp=81, hit=4),
    "sandshrew": _animated("sandshrew", "Sandshrew", (50, 75, 85, 40, 30), ("ground",), exp=93, hit=5),
    "ekans": _animated("ekans", "Ekans", (35, 60, 44, 55, 40), ("poison",), exp=62, hit=4),
    "jigglypuff": _animated("jigglypuff", "Jigglypuff", (115, 45, 20, 20, 25), ("normal",), exp=76, hit=4),
    # Mt. Moon.
    "zubat": _animated("zubat", "Zubat", (40, 45, 35, 55, 40), ("poison", "flying"), exp=54, hit=5),
    "paras": _animated("paras", "Paras", (35, 70, 55, 25, 55), ("bug", "grass"), exp=70, hit=4),
    "clefairy": _animated("clefairy", "Clefairy", (70, 45, 48, 35, 60), ("normal",), exp=68, hit=3),
    # Route 5.
    "meowth": _animated("meowth", "Meowth", (40, 45, 35, 90, 40), ("normal",), exp=69, hit=3),
    "mankey": _animated("mankey", "Mankey", (40, 80, 35, 70, 35), ("fighting",), exp=74, hit=5),
    # The S.S. Anne (only met with trainers there).
    "machop": _animated("machop", "Machop", (70, 80, 50, 35, 35), ("fighting",), exp=88, hit=4),
    "tentacool": _animated("tentacool", "Tentacool", (40, 40, 35, 70, 100), ("water", "poison"), exp=105, hit=5),
    "growlithe": _animated("growlithe", "Growlithe", (55, 70, 45, 60, 50), ("fire",), exp=91, hit=5),
    # The Vermilion Gym (only met with trainers there).
    "voltorb": _animated("voltorb", "Voltorb", (40, 30, 50, 100, 55), ("electric",), exp=103, hit=4),
    "magnemite": _animated("magnemite", "Magnemite", (25, 35, 70, 45, 95), ("electric",), exp=89, hit=5),
    "raichu": _animated("raichu", "Raichu", (60, 90, 55, 100, 90), ("electric",), exp=122, hit=6),
    # Route 11 and Diglett's Cave.
    "drowzee": _animated("drowzee", "Drowzee", (60, 48, 45, 42, 90), ("psychic",), exp=102, hit=4),
    "dugtrio": _animated("dugtrio", "Dugtrio", (35, 80, 50, 120, 70), ("ground",), exp=153, hit=5),
    # Snorlax asleep (the townsfolk across the roads to Route 12 and Route
    # 16: a look, never met in battle): its sheet has just the sleeping row,
    # breathing. Awake, woken by the Poké Flute (quest "snorlax_west"), it
    # battles and joins: "snorlax" (its own sheet, standing).
    "snorlax_asleep": Species("Snorlax", 160, 110, 65, 30, 65, ("normal",), fight_anim="idle", anims={
        "idle": AnimSpec("snorlax_asleep.png", 0, fps=2, loop=True)}, base_exp=154, size=1.5),
    "snorlax": _animated("snorlax", "Snorlax", (160, 110, 65, 30, 65), ("normal",), exp=154, hit=4),
})

# The later forms and strong Pokémon met in the Battle Tower (and Mew's
# special Pokémon: Dratini, Chansey, Lapras). Gen 1 stats. Magikarp is still
# a placeholder (its icon as a still sprite).
SPECIES.update({
    "arbok": _animated("arbok", "Arbok", (60, 85, 69, 80, 65), ("poison",), exp=147, hit=5),
    "sandslash": _animated("sandslash", "Sandslash", (75, 100, 110, 65, 55), ("ground",), exp=163, hit=4),
    "nidoqueen": _animated("nidoqueen", "Nidoqueen", (90, 82, 87, 76, 75), ("poison", "ground"), exp=194, hit=5),
    "nidoking": _animated("nidoking", "Nidoking", (81, 92, 77, 85, 75), ("poison", "ground"), exp=195, hit=4),
    # (Team Rocket's: the Rocket Hideout's bands)
    "koffing": _animated("koffing", "Koffing", (40, 65, 95, 35, 60), ("poison",), exp=114, hit=6),
    "weezing": _animated("weezing", "Weezing", (65, 90, 120, 60, 85), ("poison",), exp=173, hit=4),
    "grimer": _animated("grimer", "Grimer", (80, 80, 50, 25, 40), ("poison",), exp=90, hit=5,
                        mirror={"attack": (3, 4)}),
    "muk": _animated("muk", "Muk", (105, 105, 75, 50, 65), ("poison",), exp=157, hit=5),
    "golbat": _animated("golbat", "Golbat", (75, 80, 70, 90, 75), ("poison", "flying"), exp=171, hit=3),
    "persian": _animated("persian", "Persian", (65, 70, 60, 115, 65), ("normal",), exp=148, hit=6),
    "primeape": _animated("primeape", "Primeape", (65, 105, 60, 95, 60), ("fighting",), exp=149, hit=4),
    "machoke": _animated("machoke", "Machoke", (80, 100, 70, 45, 50), ("fighting",), exp=146, hit=5),
    "machamp": _animated("machamp", "Machamp", (90, 130, 80, 55, 65), ("fighting",), exp=193, hit=4),
    "graveler": _animated("graveler", "Graveler", (55, 95, 115, 35, 45), ("rock", "ground"), exp=134, hit=5),
    "golem": _animated("golem", "Golem", (80, 110, 130, 45, 55), ("rock", "ground"), exp=177, hit=4),
    "alakazam": _animated("alakazam", "Alakazam", (55, 50, 45, 120, 135), ("psychic",), exp=186, hit=6),
    "magneton": _animated("magneton", "Magneton", (50, 60, 95, 70, 120), ("electric",), exp=161, hit=6),
    "electrode": _animated("electrode", "Electrode", (60, 50, 70, 140, 80), ("electric",), exp=150, hit=3),
    "golduck": _animated("golduck", "Golduck", (80, 82, 78, 85, 80), ("water",), exp=174, hit=4),
    "seaking": _animated("seaking", "Seaking", (80, 92, 65, 68, 80), ("water",), exp=170, hit=4),
    "seadra": _animated("seadra", "Seadra", (55, 65, 95, 85, 95), ("water",), exp=155, hit=4),
    "cloyster": _animated("cloyster", "Cloyster", (50, 95, 180, 70, 85), ("water", "ice"), exp=203, hit=5),
    "venomoth": _animated("venomoth", "Venomoth", (70, 65, 60, 90, 90), ("bug", "poison"), exp=138, hit=4),
    "gloom": _animated("gloom", "Gloom", (60, 65, 70, 40, 85), ("grass", "poison"), exp=132, hit=3),
    "vileplume": _animated("vileplume", "Vileplume", (75, 80, 85, 50, 100), ("grass", "poison"), exp=184, hit=4),
    "weepinbell": _animated("weepinbell", "Weepinbell", (65, 90, 50, 55, 85), ("grass", "poison"), exp=151, hit=5),
    "victreebel": _animated("victreebel", "Victreebel", (80, 105, 65, 70, 100), ("grass", "poison"), exp=191, hit=5),
    "parasect": _animated("parasect", "Parasect", (60, 95, 80, 30, 80), ("bug", "grass"), exp=128, hit=4),
    "tentacruel": _animated("tentacruel", "Tentacruel", (80, 70, 65, 100, 120), ("water", "poison"), exp=205, hit=4),
    "arcanine": _animated("arcanine", "Arcanine", (90, 110, 80, 95, 80), ("fire",), exp=213, hit=4),
    "wigglytuff": _animated("wigglytuff", "Wigglytuff", (140, 70, 45, 45, 50), ("normal",), exp=109, hit=5),
    "clefable": _animated("clefable", "Clefable", (95, 70, 73, 60, 85), ("normal",), exp=129, hit=5),
    "hypno": _animated("hypno", "Hypno", (85, 73, 70, 67, 115), ("psychic",), exp=165, hit=4),
    "dratini": _animated("dratini", "Dratini", (41, 64, 45, 50, 50), ('dragon',), exp=67, hit=5),
    "dragonair": _animated("dragonair", "Dragonair", (61, 84, 65, 70, 70), ('dragon',), exp=144, hit=5, size=1.25),
    "dragonite": _animated("dragonite", "Dragonite", (91, 134, 95, 80, 100), ("dragon", "flying"), exp=218, hit=4,
                           mirror={"idle": True, "walk": True, "run": True, "jump": True, "attack": (0,)}),
    "aerodactyl": _animated("aerodactyl", "Aerodactyl", (80, 105, 65, 130, 60), ("rock", "flying"), exp=202, hit=4,
                            mirror=_ALL_LEFT),
    "magikarp": _placeholder("129_magikarp", "Magikarp", (20, 10, 55, 80, 20), ('water',), exp=20),
    "gyarados": _animated("gyarados", "Gyarados", (95, 125, 79, 81, 100), ("water", "flying"), exp=214, hit=4),
    "lapras": _animated("lapras", "Lapras", (130, 85, 80, 60, 95), ('water', 'ice'), exp=219, hit=4),
    "gastly": _animated("gastly", "Gastly", (30, 35, 30, 80, 100), ("ghost", "poison"), exp=95, hit=4),
    "haunter": _animated("haunter", "Haunter", (45, 50, 45, 95, 115), ("ghost", "poison"), exp=126, hit=5),
    # (the Pokémon Tower's)
    "cubone": _animated("cubone", "Cubone", (50, 50, 95, 35, 40), ("ground",), exp=87, hit=5),
    "marowak": _animated("marowak", "Marowak", (60, 80, 110, 45, 50), ("ground",), exp=124, hit=3),
    "gengar": _animated("gengar", "Gengar", (60, 65, 60, 110, 130), ("ghost", "poison"), exp=190, hit=5),
    "chansey": _animated("chansey", "Chansey", (250, 5, 5, 50, 105), ('normal',), exp=255, hit=4),
    "scyther": _animated("scyther", "Scyther", (70, 110, 80, 105, 55), ('bug', 'flying'), exp=187, hit=4,
                         mirror={"attack": (2, 3, 4, 5)}),
    "kangaskhan": _animated("kangaskhan", "Kangaskhan", (105, 95, 80, 90, 40), ("normal",), exp=175, hit=4),
    "tauros": _animated("tauros", "Tauros", (75, 100, 95, 110, 70), ('normal',), exp=211, hit=5),
    "rhyhorn": _animated("rhyhorn", "Rhyhorn", (80, 85, 95, 25, 30), ("ground", "rock"), exp=135, hit=4),
    "rhydon": _animated("rhydon", "Rhydon", (105, 130, 120, 40, 45), ("ground", "rock"), exp=204, hit=4),
    "exeggcute": _animated("exeggcute", "Exeggcute", (60, 40, 80, 40, 60), ("grass", "psychic"), exp=98, hit=3),
    "exeggutor": _animated("exeggutor", "Exeggutor", (95, 95, 85, 55, 125), ("grass", "psychic"), exp=212, hit=4),
    "hitmonlee": _animated("hitmonlee", "Hitmonlee", (50, 120, 53, 87, 35), ("fighting",), exp=139, hit=4),
    "hitmonchan": _animated("hitmonchan", "Hitmonchan", (50, 105, 79, 76, 35), ("fighting",), exp=140, hit=4),
    "mr_mime": _animated("mr_mime", "Mr. Mime", (40, 45, 65, 90, 100), ("psychic",), exp=136, hit=4),
    "jynx": _animated("jynx", "Jynx", (65, 50, 35, 95, 95), ("ice", "psychic"), exp=137, hit=5,
                      mirror={"idle": True, "walk": True, "run": True, "jump": True, "attack": (0, 1, 2, 3, 4)}),
    "electabuzz": _animated("electabuzz", "Electabuzz", (65, 83, 57, 105, 85), ("electric",), exp=156, hit=4),
    "magmar": _animated("magmar", "Magmar", (65, 95, 57, 93, 85), ("fire",), exp=167, hit=4),
    "pinsir": _animated("pinsir", "Pinsir", (65, 125, 100, 85, 55), ('bug',), exp=200, hit=4),
    "tangela": _animated("tangela", "Tangela", (65, 55, 115, 60, 100), ("grass",), exp=166, hit=4),
    # (the fossils, revived at the Cinnabar Lab)
    "omanyte": _animated("omanyte", "Omanyte", (35, 40, 100, 35, 90), ("rock", "water"), exp=120, hit=5),
    "omastar": _animated("omastar", "Omastar", (70, 60, 125, 55, 115), ("rock", "water"), exp=199, hit=5),
    "kabuto": _animated("kabuto", "Kabuto", (30, 80, 90, 55, 45), ("rock", "water"), exp=119, hit=5),
    "kabutops": _animated("kabutops", "Kabutops", (60, 115, 105, 80, 70), ("rock", "water"), exp=201, hit=3),
    # (Cinnabar Island's: the Pokémon Mansion's Fire Pokémon)
    "vulpix": _animated("vulpix", "Vulpix", (38, 41, 40, 65, 65), ("fire",), exp=63, hit=5),
    "ninetales": _animated("ninetales", "Ninetales", (73, 76, 75, 100, 100), ("fire",), exp=178, hit=3),
    "ponyta": _animated("ponyta", "Ponyta", (50, 85, 55, 90, 65), ("fire",), exp=152, hit=5),
    "rapidash": _animated("rapidash", "Rapidash", (65, 100, 70, 105, 80), ("fire",), exp=192, hit=5),
    # (the Seafoam Islands')
    "seel": _animated("seel", "Seel", (65, 45, 55, 45, 70), ("water",), exp=100, hit=3),
    "dewgong": _animated("dewgong", "Dewgong", (90, 70, 80, 70, 95), ("water", "ice"), exp=176, hit=3),
    "slowpoke": _animated("slowpoke", "Slowpoke", (90, 65, 65, 15, 40), ("water", "psychic"), exp=99, hit=4),
    "slowbro": _animated("slowbro", "Slowbro", (95, 75, 110, 30, 80), ("water", "psychic"), exp=164, hit=3),
    "krabby": _animated("krabby", "Krabby", (30, 105, 90, 50, 25), ("water",), exp=115, hit=5),
    "kingler": _animated("kingler", "Kingler", (55, 130, 115, 75, 50), ("water",), exp=206, hit=4),
    "articuno": _animated("articuno", "Articuno", (90, 85, 100, 85, 125), ("ice", "flying"), exp=215, hit=5),
})

_KEYS = {species: key for key, species in SPECIES.items()}


@dataclass(frozen=True)
class Evolution:
    into: str   # species key
    level: int  # evolves on reaching this level


# Every evolution by level in Red/Blue (species key -> evolution). Trade and
# stone evolutions aren't here yet. An evolution only happens once the
# species it evolves into is in `SPECIES`.
EVOLUTIONS = {key: Evolution(into, level) for key, into, level in [
    ("bulbasaur", "ivysaur", 16), ("ivysaur", "venusaur", 32),
    ("charmander", "charmeleon", 16), ("charmeleon", "charizard", 36),
    ("squirtle", "wartortle", 16), ("wartortle", "blastoise", 36),
    ("caterpie", "metapod", 7), ("metapod", "butterfree", 10),
    ("weedle", "kakuna", 7), ("kakuna", "beedrill", 10),
    ("pidgey", "pidgeotto", 18), ("pidgeotto", "pidgeot", 36),
    ("rattata", "raticate", 20),
    ("spearow", "fearow", 20),
    ("ekans", "arbok", 22),
    ("sandshrew", "sandslash", 22),
    ("nidoran_f", "nidorina", 16),
    ("nidoran_m", "nidorino", 16),
    ("zubat", "golbat", 22),
    ("oddish", "gloom", 21),
    ("paras", "parasect", 24),
    ("venonat", "venomoth", 31),
    ("diglett", "dugtrio", 26),
    ("meowth", "persian", 28),
    ("psyduck", "golduck", 33),
    ("mankey", "primeape", 28),
    ("poliwag", "poliwhirl", 25),
    ("abra", "kadabra", 16),
    ("machop", "machoke", 28),
    ("bellsprout", "weepinbell", 21),
    ("tentacool", "tentacruel", 30),
    ("geodude", "graveler", 25),
    ("ponyta", "rapidash", 40),
    ("slowpoke", "slowbro", 37),
    ("magnemite", "magneton", 30),
    ("doduo", "dodrio", 31),
    ("seel", "dewgong", 34),
    ("grimer", "muk", 38),
    ("gastly", "haunter", 25),
    ("drowzee", "hypno", 26),
    ("krabby", "kingler", 28),
    ("voltorb", "electrode", 30),
    ("cubone", "marowak", 28),
    ("koffing", "weezing", 35),
    ("rhyhorn", "rhydon", 42),
    ("horsea", "seadra", 32),
    ("goldeen", "seaking", 33),
    ("magikarp", "gyarados", 20),
    ("omanyte", "omastar", 40),
    ("kabuto", "kabutops", 40),
    ("dratini", "dragonair", 30), ("dragonair", "dragonite", 55),
]}

# Evolution stones (Gen 1's): a stone, used from the bag, evolves these
# (from -> into, at any level). Stones come from quests, one each, and are
# used up. Trade evolutions aren't in yet.
STONE_EVOLUTIONS = {
    "Leaf Stone": {"gloom": "vileplume", "weepinbell": "victreebel", "exeggcute": "exeggutor"},
    "Moon Stone": {"nidorina": "nidoqueen", "nidorino": "nidoking", "clefairy": "clefable",
                   "jigglypuff": "wigglytuff"},
    "Thunder Stone": {"pikachu": "raichu"},
    "Fire Stone": {"growlithe": "arcanine", "vulpix": "ninetales"},
    "Water Stone": {"shellder": "cloyster", "staryu": "starmie"},
}

# Some later forms (Starmie leads the Cerulean Gym) aren't level
# evolutions: this gives them their line's moves, talents and stage.
LATER_FORMS = {"starmie": "staryu", "raichu": "pikachu"}

_EVOLVES_FROM = {e.into: key for key, e in EVOLUTIONS.items()} | LATER_FORMS

ICON_SCALE = 0.75  # icons share one scale, so species keep their relative sizes


@cache
def _sheet(name: str, cell: int = 64) -> list[list[pygame.Surface]]:
    return load_sheet(settings.ASSETS / "sprites" / "pixellab" / name, cell, cell)


@cache
def icon_frame(icon: str) -> pygame.Surface:
    """A reference icon as a still sprite: cropped, scaled, facing right."""
    image = pygame.image.load(settings.ASSETS / "sprites" / "pokemon_icons" / f"{icon}.png").convert_alpha()
    image = image.subsurface(image.get_bounding_rect()).copy()
    image = pygame.transform.smoothscale_by(image, ICON_SCALE)
    return pygame.transform.flip(image, True, False)  # the icons face left


@cache
def animations(species: Species, scale: int = 1) -> dict[str, Animation]:
    """The species' animations, all facing right (`scale` times bigger, for bosses)."""
    if scale != 1:
        return {name: anim.scaled(scale) for name, anim in animations(species).items()}
    if species.icon:  # a placeholder: the same still frame for everything
        frame = icon_frame(species.icon)
        still = Animation([frame], fps=1, loop=True)
        # Attacks get a few frames, so the battle's timing (impact on the
        # second-to-last frame) still works.
        return {"idle": still, "walk": still, "attack": Animation([frame] * 4, fps=8, loop=False)}
    anims = {}
    for name, spec in species.anims.items():
        frames = _sheet(spec.sheet, spec.cell)[spec.row][:spec.frames]
        heads = hats.head_anchors(spec.sheet, spec.row, len(frames))
        if spec.mirror:
            left = range(len(frames)) if spec.mirror is True else spec.mirror
            frames = [pygame.transform.flip(f, True, False) if i in left else f for i, f in enumerate(frames)]
            if heads:
                heads = [(f.get_width() - 1 - x, y) if i in left else (x, y)
                         for i, (f, (x, y)) in enumerate(zip(frames, heads))]
        anims[name] = Animation(frames, spec.fps, spec.loop,
                                per_frame_baseline=spec.per_frame_baseline, baseline=spec.baseline)
        anims[name].heads = heads
        if species.size != 1:
            anims[name] = anims[name].scaled(species.size)
    return anims


MAX_LEVEL = 100


def line_base(species: str) -> str:
    """The first species of `species`'s evolution line (Metapod → Caterpie)."""
    earlier = _EVOLVES_FROM
    while species in earlier:
        species = earlier[species]
    return species


def xp_for_level(level: int) -> int:
    """Total XP needed to reach `level` (Gen 1's "medium fast" growth rate)."""
    return 0 if level <= 1 else level ** 3


HP_GROWTH = 100  # max HP × (1 + level / HP_GROWTH): it keeps up with damage, which grows with moves and gear


def max_hp_at(base_hp: int, level: int) -> int:
    """Max HP at `level` without gear: the Gen 1 formula, × (1 + level /
    `HP_GROWTH`) (Lv10 ×1.1, Lv30 ×1.3, Lv50 ×1.5)."""
    return (base_hp * 2 * level // 100 + level + 10) * (HP_GROWTH + level) // HP_GROWTH


def _stat(base: int, level: int) -> int:
    # The Gen 1 formula without IVs/EVs.
    return base * 2 * level // 100 + 5


@dataclass
class Monster:
    """One Pokémon: its species, level, XP, current HP, status, equipped
    gear, the talents picked (keys, from its line's `TalentTree`) and the
    moves it has equipped (its known moves come with its level)."""
    species: Species
    level: int
    hp: int = -1  # -1 = full
    gear: dict[str, Gear] = field(default_factory=dict)  # slot -> gear
    status: str = ""       # a key of status.STATUSES, or "" for none
    sleep_rounds: int = 0  # rounds left asleep
    xp: int = -1  # total; -1 = just reached its level
    talents: list[str] = field(default_factory=list)   # talent keys picked (one per tier at most)
    equipped: list[str] = field(default_factory=list)  # keys of the moves it uses, besides Fight
    scale: int = 1  # drawn this many times bigger (bosses); not saved
    loan: str = ""  # on loan from townsfolk: the swap quest's key (world/swaps.py)
    hms: list[str] = field(default_factory=list)  # HM moves it was taught (talent_core.HM_MOVES keys)
    clone: str = ""  # a replica (clones.py): its special's key; stronger stats; not saved

    def __post_init__(self):
        if self.hp < 0:
            self.hp = self.max_hp
        if self.xp < 0:
            self.xp = xp_for_level(self.level)
        known = self.known
        self.equipped = [k for k in dict.fromkeys(self.equipped) if k in known and k != self.tree.basic.key]
        self.talents = [k for k in self.talents if self.tree.tier_of(k)]

    @classmethod
    def create(cls, species: str, level: int, talents: str = "none") -> "Monster":
        """A Pokémon that builds itself: its last 4 moves equipped (as in
        Gen 1), and `talents`: "none" (wild ones; and ones that join the
        player, who picks them), "half" (trainers' and bosses' Pokémon: a
        talent in every other open tier) or "all" (every open tier), mostly
        along one path (picked at random)."""
        monster = cls(SPECIES[species], level)
        known = monster.known[1:]
        monster.equipped = known[-MAX_EQUIPPED:]
        tree = monster.tree
        if tree.paths and talents != "none":
            main = random.randrange(len(tree.paths))
            step = 2 if talents == "half" else 1
            for tier in range(0, tree.open_tiers(level), step):
                path = main if random.random() < 0.75 else random.randrange(len(tree.paths))
                for p in (path, main, *range(len(tree.paths))):
                    if not tree.why_not(monster.talents, tier, p, level):
                        monster.talents.append(tree.tiers[tier][p].key)
                        break
        return monster

    @property
    def name(self) -> str:
        return self.species.name

    @property
    def alive(self) -> bool:
        return self.hp > 0

    # ------------------------------------------------------ moves and talents

    @property
    def tree(self) -> TalentTree:
        return self.species.tree

    @property
    def known(self) -> list[str]:
        """The keys of the moves it knows (by its level and evolution stage),
        then the HM moves it was taught."""
        return self.tree.known(self.level, self.species.stage) + [k for k in self.hms if k in HM_MOVES]

    def _learn_new(self, before: list[str]) -> list[str]:
        """Moves known now but not in `before`: equipped while there's room.
        Returns their names."""
        new = [k for k in self.known if k not in before]
        for key in new:
            if len(self.equipped) < MAX_EQUIPPED and key != self.tree.basic.key:
                self.equipped.append(key)
        return [self.tree.learned(k).name for k in new]

    @property
    def open_picks(self) -> int:
        """Open tiers without a talent picked (a reminder on the party screen)."""
        picked = self.tree.picks(self.talents)
        return sum(1 for t in range(self.tree.open_tiers(self.level)) if t not in picked)

    def why_not(self, tier: int, path: int) -> str:
        """Why the talent at (`tier`, `path`) can't be picked ("" if it can)."""
        return self.tree.why_not(self.talents, tier, path, self.level)

    def pick(self, tier: int, path: int) -> bool:
        """Pick a tier's talent (in place of the tier's other pick). Picks
        in later tiers that need this path's earlier talents and no longer
        have them are taken back."""
        if self.why_not(tier, path):
            return False
        tree = self.tree
        self.talents = [k for k in self.talents if tree.tier_of(k)[0] != tier] + [tree.tiers[tier][path].key]
        while True:  # (taking one back can leave another without what it needs)
            bad = [k for k in self.talents if tree.why_not([o for o in self.talents if o != k], *tree.tier_of(k),
                                                           self.level)]
            if not bad:
                return True
            self.talents.remove(bad[0])

    def reset_talents(self) -> None:
        self.talents = []

    def talent(self, flag: str) -> float:
        """The value of a talent's battle effect (`Talent.flags`), 0 if it has
        none. Talents with the same effect don't add up: the strongest counts
        (Fortress after Shell Formation, Unbreakable after Tenacity, ...)."""
        sources = [*self.tree.chosen_talents(self.talents), *self.gear_effects]
        return max((v for t in sources for f, v in t.flags if f == flag), default=0)

    def talent_name(self, flag: str) -> str:
        """The name of the talent (or gear effect) `talent(flag)` reads its value from."""
        sources = [*self.tree.chosen_talents(self.talents), *self.gear_effects]
        best = max(((v, t) for t in sources for f, v in t.flags if f == flag), key=lambda vt: vt[0], default=None)
        return best[1].name if best else ""

    @property
    def has_effects(self) -> bool:
        """Whether it has talents or gear special effects (whose battle
        effects `talent` reads)."""
        return bool(self.talents) or bool(self.gear_effects)

    @property
    def gear_effects(self) -> list:
        """The special effects (`items.GEAR_EFFECTS`) of its equipped gear."""
        return [g.special for slot in SLOTS if (g := self.gear.get(slot)) and g.special]

    def move(self, key: str) -> Move:
        """Move `key`, as its talents change it, then its gear's special effects."""
        move = self.tree.effective_move(self.talents, key)
        basic = key == self.tree.basic.key
        for effect in self.gear_effects:
            for selector, changes in effect.moves:
                if _selects(selector, move, basic):
                    move = apply_changes(move, changes)
        return move

    @property
    def basic_attack(self) -> Move:
        """What Fight does: the first move it knows."""
        return self.move(self.tree.basic.key)

    @property
    def moves(self) -> list[Move]:
        """The equipped moves (the battle's Skills menu)."""
        known = self.known
        return [self.move(key) for key in self.equipped if key in known]

    @property
    def xp_yield(self) -> int:
        """XP for defeating it (the Gen 1 formula for wild Pokémon)."""
        return self.species.base_exp * self.level // 7

    @property
    def xp_progress(self) -> tuple[int, int]:
        """(XP gained since its level, XP that level needs to the next)."""
        if self.level >= MAX_LEVEL:
            return 0, 0
        start = xp_for_level(self.level)
        return self.xp - start, xp_for_level(self.level + 1) - start

    @property
    def can_level_up(self) -> bool:
        return self.level < MAX_LEVEL and self.xp >= xp_for_level(self.level + 1)

    @property
    def can_evolve(self) -> bool:
        evolution = self.species.evolution
        return bool(evolution) and self.level >= evolution.level

    def evolve(self, into: str = "") -> list[str]:
        """Become what its species evolves into (or `into`: a stone's
        evolution). Like a level up, the HP it gains is added to its current HP."""
        missing, before = self.max_hp - self.hp, self.known
        self.species = SPECIES[into or self.species.evolution.into]
        self._set_missing_hp(missing)
        return self._learn_new(before)

    def level_up(self) -> list[str]:
        """One level up. The HP it gains is added to its current HP, so the
        damage taken stays the same. Returns the names of moves it learns."""
        missing, before = self.max_hp - self.hp, self.known
        self.level += 1
        self._set_missing_hp(missing)
        return self._learn_new(before)

    def inflict(self, status: str) -> bool:
        """Give it `status`, unless it already has one or its type is immune."""
        if self.status or not self.alive or STATUSES[status].immune in self.species.types:
            return False
        self.status = status
        if status == "sleep":
            self.sleep_rounds = random.randint(*SLEEP_ROUNDS)
        return True

    def cure(self) -> None:
        self.status, self.sleep_rounds = "", 0

    def anim_for(self, move: Move) -> str:
        """The move's own animation if this species has one (placeholders
        don't), else its basic attack."""
        return move.anim if move.anim in self.species.anims else self.species.fight_anim

    def equip(self, gear: Gear) -> Gear | None:
        """Put on `gear`; returns what was in its slot before."""
        missing = self.max_hp - self.hp
        old = self.gear.get(gear.slot)
        self.gear[gear.slot] = gear
        self._set_missing_hp(missing)
        return old

    def unequip(self, slot: str) -> Gear | None:
        missing = self.max_hp - self.hp
        old = self.gear.pop(slot, None)
        self._set_missing_hp(missing)
        return old

    def _set_missing_hp(self, missing: int) -> None:
        # Gear changes keep the damage taken, so a full-HP Pokémon stays full.
        if self.alive:
            self.hp = max(1, self.max_hp - missing)

    def gear_bonus(self, mod: str) -> float:
        """Total of `mod` (see `items.MOD_TEXT`) from equipped gear, and for a
        few battle mods also from talents (Head Start: "first", ...)."""
        total = sum(self.gear[slot].mods.get(mod, 0) for slot in SLOTS if slot in self.gear)
        if mod in TALENT_MODS or mod.startswith("status:"):  # (talents' and gear effects')
            total += self.talent(mod)
        return total

    def make_replica(self, special: str) -> None:
        """Turn it into a replica (clones.py) with `special`, at its (boosted) full HP."""
        self.clone = special
        self.hp = self.max_hp

    def _cloned(self, stat: int) -> int:
        return round(stat * CLONE_STATS) if self.clone else stat

    # Stats without gear (a replica's boosted).
    @property
    def base_max_hp(self) -> int:
        hp = max_hp_at(self.species.base_hp, self.level)
        return round(hp * CLONE_HP) if self.clone else hp

    @property
    def base_attack(self) -> int:
        return self._cloned(_stat(self.species.base_attack, self.level))

    @property
    def base_defense(self) -> int:
        return self._cloned(_stat(self.species.base_defense, self.level))

    @property
    def base_speed(self) -> int:
        return self._cloned(_stat(self.species.base_speed, self.level))

    @property
    def base_special(self) -> int:
        return self._cloned(_stat(self.species.base_special, self.level))

    # Stats with gear: what battles use.
    @property
    def max_hp(self) -> int:
        return boosted(self.base_max_hp, self.gear_bonus("hp"))

    @property
    def attack(self) -> int:
        return boosted(self.base_attack, self.gear_bonus("attack"))

    @property
    def defense(self) -> int:
        return boosted(self.base_defense, self.gear_bonus("defense"))

    # Special moves (`combat.SPECIAL_TYPES`) use Special both ways; gear's
    # Attack and Defense bonuses go on whichever stat a move uses.
    @property
    def special_attack(self) -> int:
        return boosted(self.base_special, self.gear_bonus("attack"))

    @property
    def special_defense(self) -> int:
        return boosted(self.base_special, self.gear_bonus("defense"))

    @property
    def speed(self) -> int:
        return boosted(self.base_speed, self.gear_bonus("speed"))
