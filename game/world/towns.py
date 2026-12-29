"""Towns: flat, peaceful maps with buildings (no wild Pokémon). Doorways at
their edges lead onto routes. Arriving in a town heals the party (a
stand-in for Mom and Poké Centers).

Buildings are Pixellab sprites (see tileset.building). Poké Marts can be
entered (`Building.inside`, scenes/mart.py); going inside Poké Centers and
gyms comes later. Townsfolk (`Folk`, Pokémon living there) can be talked to:
they chat, and give and move on quests (quests.talk).
"""

import random
import zlib
from dataclasses import dataclass

from ..mechanics.items import ITEMS, Gear, Range
from ..mechanics.pokemon import EVOLUTIONS, SPECIES
from .level import EMPTY, ROWS, SOLID, TILE, Level
from .victory_themes import ROUTE_23 as ROUTE_23_LOOK, VICTORY_CHASM
from .themes import CINNABAR as CINNABAR_LOOK, LAVENDER, MEADOW, SAFFRON as SAFFRON_LOOK, SEA, Theme

GROUND = 4  # tiles of ground


HOUSES, FUNCTIONAL = "houses.png", "functional_buildings.png"  # Pixellab sheets, 2×2 cells of 128×128
DEPT_STORE, MANSION = "dept_store.png", "celadon_mansion.png"  # Celadon's big buildings: 160×160 cells
GAME_CORNER = "game_corner.png"   # 128×128
BATTLE_TOWER = "battle_tower.png"  # 160×256
TOWER = "pokemon_tower.png"  # Lavender's Pokémon Tower: one 160×256 cell (tileset.BUILDING_CELLS)
SILPH = "silph_co.png"  # Saffron's Silph Co. tower: 160×256
POKEMON_MANSION = "pokemon_mansion.png"  # Cinnabar's burnt-out mansion: 160×160
CINNABAR_LAB = "cinnabar_lab.png"  # the Pokémon Lab on Cinnabar Island: 128×128


@dataclass(frozen=True)
class Building:
    name: str                 # shown when standing in front of it ("" = an unnamed house)
    sprite: tuple   # (sheet, cell) or (sheet, cell, scale): see tileset.building
    col: int                  # left edge, in tiles
    # What Up there enters: "mart" (scenes/mart.py), "recruit" (a Recruitment
    # Center, scenes/recruit.py), "dept" (scenes/dept_store.py), "tower" (the
    # Battle Tower's lobby, scenes/battle_tower.py, once open), or "" (nothing).
    inside: str = ""
    note: str = ""  # what Up there says, if nothing else happens there (a shut gym)
    note_after: tuple[str, str] = ()  # (quest key, note): once that quest is done, Up there says this instead
    # A small tree grows over its door until this quest has started (then the
    # first Up there cuts it down: the Vermilion Gym and HM01 Cut).
    tree: str = ""

    @property
    def x(self) -> int:
        return self.col * TILE


ELDER = "elder"  # a Folk's species: the last form of the player's starter's line


@dataclass(frozen=True)
class Folk:
    """Someone living in a town: a Pokémon standing at `col`. Up next to
    them talks: a quest step or a quest they give (quests.talk), else the
    next of their `lines`."""
    key: str     # unique in the game (quest steps "talk" name it; Quest.giver)
    name: str    # shown over them when near; "{}" = their species' name ("Old {}")
    species: str  # their look (its idle animation), or ELDER
    col: int
    # Chat, one line per talk in turn; "{partner}" = the player's starter's name.
    lines: tuple[str, ...] = ()
    asleep: bool = False  # fast asleep (Snorlax): doesn't turn to face the player, Zzz over it
    gone_after: str = ""  # not there any more once this quest is done (or "boss:<route>": that boss is beaten)
    npc: str = ""  # drawn as this NPC's idle animation (props/<npc>.png, tileset.npc_frames), not a species
    blocks: bool = False  # sprawled across the road: the player can't walk past it (but can talk to it from either side)

    @property
    def x(self) -> float:
        return self.col * TILE + TILE / 2

    def species_for(self, starter: str) -> str:
        if self.species != ELDER:
            return self.species
        species = starter
        while species in EVOLUTIONS and EVOLUTIONS[species].into in SPECIES:
            species = EVOLUTIONS[species].into
        return species

    def name_for(self, starter: str) -> str:
        return self.name.format(SPECIES[self.species_for(starter)].name)


def building_mid(b: Building) -> float:
    """The x of a building's middle (where its door is)."""
    from .tileset import building  # (drawing: imported only when needed)
    return b.x + building(b.sprite)[0].get_width() / 2


@dataclass(frozen=True)
class Town:
    key: str
    name: str
    width: int                      # in tiles
    buildings: tuple[Building, ...]
    exits: tuple[tuple[str | int, str], ...]  # (where: "left"/"right" edge or a column, route key)
    home_col: int                   # where a new game starts and a fainted party wakes up
    board_col: int | None = None    # where its quest board stands (see quests.py)
    theme: Theme = MEADOW           # tiles and background
    mart: tuple[str, ...] = ()      # what its Poké Mart sells (medicine names)
    folk: tuple[Folk, ...] = ()     # who lives there (between the buildings)
    # Its Poké Mart's gear counter (Persian): the item levels and rarity
    # weights its pieces come at (None: no gear counter).
    gear: tuple[Range, tuple[tuple[str, int], ...]] | None = None

    def exit_to(self, route: str) -> str | int:
        """Where the exit onto `route` is ("left", "right" or a column)."""
        return next(where for where, r in self.exits if r == route)

    def level(self) -> Level:
        """The town's map: flat ground."""
        surface = [ROWS - GROUND] * self.width
        grid = [[SOLID if row >= surface[col] else EMPTY for col in range(self.width)] for row in range(ROWS)]
        return Level(self.theme, zlib.crc32(self.key.encode()), grid, surface)


GEAR_STOCK = 6  # pieces on Persian's counter at a time


def gear_stock(town: Town, seed: int, visit: int) -> list[Gear]:
    """The pieces on `town`'s gear counter for the player's `visit`-th
    stay there (the same every time for one game, `seed`): any item, at the
    town's item levels and rarities."""
    if not town.gear:
        return []
    rng = random.Random(zlib.crc32(f"{seed}/{town.key}/{visit}".encode()))
    levels, rarities = town.gear
    stock = []
    for _ in range(GEAR_STOCK):
        rarity = rng.choices([r for r, _ in rarities], weights=[w for _, w in rarities])[0]
        item = rng.choice([name for name, i in ITEMS.items() if i.drops_at(rarity)])
        stock.append(Gear.roll(item, rarity, rng, level=rng.randint(*levels)))
    return stock


def smith(col: int) -> Folk:
    """The smith: a Machamp at his anvil and furnace (from Lavender Town on,
    in the major towns). His quest (quest_data.SMITH, "A Hammer Fit for a
    Smith") opens his menu (scenes/smith.py)."""
    return Folk("smith", "Machamp", "machop", col, (
        "HAH! You call that a grip? Four arms, kid. Four.",
        "A good smith listens to the metal. Mostly it says CLANG.",
    ), npc="machamp_smith")


TOWNS = {t.key: t for t in [
    Town("pallet", "Pallet Town", 50, (
        Building("Your House", (HOUSES, 0), 7),
        Building("Rival's House", (HOUSES, 1), 18),
        Building("Professor Oak's Lab", (FUNCTIONAL, 3), 29),
    ), exits=(("left", "route_21"), ("right", "route_1")), home_col=10, board_col=15,
       folk=(Folk("pallet_pidgey", "Pidgey", "pidgey", 41, (
           "Coo! Professor Oak's lab is just up the road.",
           "Route 1 is to the east. The grass there is full of Pidgey like me!",
       )),)),
    Town("viridian", "Viridian City", 82, (
        Building("", (HOUSES, 2), 8),
        Building("Pokémon Center", (FUNCTIONAL, 0), 17),
        Building("Poké Mart", (FUNCTIONAL, 2), 30, inside="mart"),
        Building("Recruitment Center", (HOUSES, 3), 42, inside="recruit"),
        Building("Viridian Gym", (FUNCTIONAL, 1), 53),
    ), exits=(("left", "route_1"), ("right", "viridian_forest"), (39, "route_22"), (4, "route_23")), home_col=21, board_col=50,
       mart=("Potion", "Antidote", "Paralyze Heal", "Burn Heal"),
       gear=((5, 9), (("Common", 1),)),
       folk=(
           Folk("viridian_rattata", "Rattata", "rattata", 27, (
               "Squeak! The Recruitment Center up the road finds you new friends.",
               "Viridian Forest is to the east. Bugs everywhere. Yuck!",
           )),
           # The feud on Route 22: the Pidgey flock's leader and the Spearow's,
           # glaring at each other (quests feud_pidgey / feud_spearow).
           Folk("viridian_pidgeotto", "Pidgeotto", "pidgeotto", 62, (
               "The Spearow on Route 22 peck at my flock all day. Somebody should teach them manners.",
               "A Pidgey that stands up to those bullies grows strong. Strong enough to fly like me.",
           )),
           Folk("viridian_fearow", "Fearow", "fearow", 66, (
               "Hmph. The Pidgey think the sky belongs to them. My Spearow know better.",
               "A Spearow that wins its fights grows a long beak. Like mine.",
           )),
           # Evolution quests: Nidoran F -> Nidorina, Nidoran M -> Nidorino.
           Folk("viridian_nidorina", "Nidorina", "nidorina", 72, (
               "The Nidoran on Route 22 are such sweet little things. Somebody has to look after them.",
               "When your Nidoran F is ready to grow up (Lv16), come and see me.",
           )),
           Folk("viridian_nidorino", "Nidorino", "nidorino", 76, (
               "Hmph. My horn's sharper than any Spearow beak. Want to see?",
               "A Nidoran M with a strong horn (Lv16) can grow into one of us. Come back then.",
           )),
       )),
    Town("pewter", "Pewter City", 80, (
        Building("", (HOUSES, 3), 7),
        Building("Pokémon Center", (FUNCTIONAL, 0), 19),
        Building("Poké Mart", (FUNCTIONAL, 2), 32, inside="mart"),
        Building("Pewter Gym", (FUNCTIONAL, 1), 45),
        Building("Recruitment Center", (HOUSES, 2), 58, inside="recruit"),
    ), exits=(("left", "viridian_forest"), ("right", "route_3"), (67, "route_2_north")), home_col=23, board_col=15,
       mart=("Potion", "Super Potion", "Escape Rope", "Antidote", "Burn Heal", "Awakening", "Paralyze Heal"),
       gear=((11, 15), (("Common", 75), ("Uncommon", 25))),
       folk=(
           Folk("pewter_elder", "Old {}", ELDER, 29, (
               "I was young once, like your {partner}. Every Pokémon grows up in its own time.",
               "When your {partner} is strong enough (Lv16), come and see me. I'll show it the way.",
           )),
           Folk("pewter_geodude", "Geodude", "geodude", 55, (
               "Grr! The Boulder Gang runs the gym. Rock beats everything!",
               "Well... except Water and Grass. Don't tell anyone.",
           )),
           # Evolution quests: Metapod -> Butterfree, Kakuna -> Beedrill.
           Folk("pewter_butterfree", "Butterfree", "butterfree", 42, (
               "Flutter... The flowers here grow on rocks. Tough flowers, for a tough town.",
               "Every Metapod dreams of flying. When yours is ready (Lv10), come and see me.",
           )),
           Folk("pewter_beedrill", "Beedrill", "beedrill", 72, (
               "Bzzz. The hive is deep in Viridian Forest. Keep away, unless you're one of us.",
               "A Kakuna that serves the hive (Lv10) earns its stingers. Bzzz.",
           )),
       )),
    # The Pokémon Center at the foot of Mt. Moon (Gen 1: on Route 4), where
    # Route 3 ends: the last stop before the cave.
    Town("mt_moon", "Mt. Moon Pokémon Center", 44, (
        Building("Pokémon Center", (FUNCTIONAL, 0), 18),
    ), exits=(("left", "route_3"), ("right", "mt_moon_cave")), home_col=14,
       folk=(Folk("mt_moon_clefairy", "Clefairy", "clefairy", 32, (
           "Clefairy! Clefairy come from the moon, you know. Up in the crater, on clear nights, we dance.",
           "Fairy... The cave's Zubat are so rude. They never come to the dances.",
       )),
             # Evolution quest: Sandshrew -> Sandslash.
             Folk("mt_moon_sandslash", "Sandslash", "sandslash", 8, (
                 "Shhh-rrk. Route 3 is all sand and stones. A Sandslash's paradise.",
                 "My spines? They grow back. Takes a week, though. Don't ask how I know.",
             )))),
    # Route 4, out of Mt. Moon's far side: a stop at the cave's exit, where
    # the road on (route_4_east) runs down to Cerulean City.
    Town("route_4", "Route 4", 40, (), exits=(("left", "mt_moon_cave"), ("right", "route_4_east")), home_col=8,
         # Evolution quest: Ekans -> Arbok.
         folk=(Folk("route_4_arbok", "Arbok", "arbok", 24, (
             "Hsss... Mt. Moon's mouth is a fine place to sun yourself. Nobody bothers an Arbok.",
             "Ssss. Cerulean City is down the hill. Too many people. Too few rocks to coil on.",
         )),)),
    # Cerulean City: the water gym, Bill's road north over Nugget Bridge and
    # the burgled house.
    Town("cerulean", "Cerulean City", 100, (
        Building("Bike Shop", (HOUSES, 1), 6),
        Building("Pokémon Center", (FUNCTIONAL, 0), 18),
        Building("Poké Mart", (FUNCTIONAL, 2), 30, inside="mart"),
        Building("Cerulean Gym", (FUNCTIONAL, 1), 44),
        Building("Recruitment Center", (HOUSES, 3), 57, inside="recruit"),
        Building("Burgled House", (HOUSES, 0), 70),
    ), exits=(("left", "route_4_east"), ("right", "nugget_bridge"), (82, "route_5_south"), (89, "route_9")),
       home_col=22, board_col=41,
       mart=("Potion", "Super Potion", "Escape Rope", "Antidote", "Burn Heal", "Awakening", "Paralyze Heal",
             "Ice Heal", "Repel"),
       gear=((17, 22), (("Common", 60), ("Uncommon", 40))),
       folk=(
           Folk("cerulean_sandshrew", "Sandshrew", "sandshrew", 15, (
               "Phew, you made it through Mt. Moon! Route 4 is all downhill from there.",
               "The Bike Shop sells bicycles. Nobody can afford one, though.",
           )),
           Folk("cerulean_psyduck", "Psyduck", "psyduck", 54, (
               "Psy...? The gym is full of water. And Water Pokémon. My head hurts.",
               "Someone broke into the house at the end of the street last night. Psyduck...",
           )),
           # Evolution quest: Abra -> Kadabra.
           Folk("cerulean_kadabra", "Kadabra", "kadabra", 67, (
               "...I bent this spoon with my mind. Yes, it's mine. No, you can't have it.",
               "An Abra sleeps most of the day. Yours will wake up for good once it's ready (Lv16).",
           )),
           # Evolution quest: Oddish -> Gloom.
           Folk("cerulean_gloom", "Gloom", "gloom", 94, (
               "Glooom... Don't mind the smell. Everyone says it's lovely, really. From far away.",
               "An Oddish grows into a Gloom once it's ready (Lv21), and once it's proved itself.",
           )),
           # Evolution quest: Psyduck -> Golduck.
           Folk("cerulean_golduck", "Golduck", "golduck", 78, (
               "Duck. The headache's gone, you know. All that pressure went into swimming. Fast swimming.",
               "A Psyduck grows into a Golduck once it's ready (Lv33), and once its headache clears for good.",
           )),
       )),
    # The top of Route 24, past Nugget Bridge: a stop where Route 25 turns
    # east to Bill's Sea Cottage.
    Town("route_24", "Route 24", 40, (), exits=(("left", "nugget_bridge"), ("right", "route_25")), home_col=10,
         folk=(Folk("route_24_pidgey", "Pidgey", "pidgey", 22, (
             "Coo! You crossed Nugget Bridge? Route 25 runs east from here, to the sea.",
             "A Pokémaniac called Bill lives by the sea. Strange noises come from his cottage.",
         )),
           # Evolution quest: Bellsprout -> Weepinbell.
           Folk("route_24_weepinbell", "Weepinbell", "weepinbell", 32, (
             "Weepin'... Mmm, bugs. Route 25's full of them. A Bellsprout's best friend.",
             "A Bellsprout grows into a Weepinbell once it's ready (Lv21), and once it's earned it.",
         )),
           # Evolution quest: Venonat -> Venomoth.
           Folk("route_24_venomoth", "Venomoth", "venomoth", 15, (
               "Flutter... Mind the dust on my wings. A pinch of it and you'll sneeze for a week.",
               "A Venonat grows into a Venomoth once it's ready (Lv31), and once its wings have something to prove.",
           )),)),
    # The bottom of Route 5: the Day Care, Saffron City's gate (shut) and the
    # Underground Path to Route 6 (being dug out: the next part).
    Town("route_5", "Route 5", 48, (
        Building("Day Care", (HOUSES, 1), 8),
    ), exits=(("left", "route_5_south"), (26, "saffron_north"), ("right", "underground_path")), home_col=5,
       folk=(
           Folk("route_5_guard", "Gate Guard", "nidorino", 22, (
               "The gate to Saffron City is shut. Orders from up high. Nobody gets through.",
               "Phew, I'm parched. Standing guard all day is thirsty work...",
           ), gone_after="saffron_gates"),
           Folk("route_5_diglett", "Diglett", "diglett", 34, (
               "Dig dig! We dug the Underground Path out again. It runs under Saffron City to Route 6.",
               "Dig...? Some of us stayed down in the tunnel. They don't like being stepped on. Dig dig!",
           )),
           # Evolution quest: Paras -> Parasect.
           Folk("route_5_parasect", "Parasect", "parasect", 40, (
               "...The mushroom says hello. I mostly do what the mushroom says.",
               "...The Day Care's garden has the softest soil. The mushroom likes it there.",
           )),
       )),
    # The top of Route 6, at the Underground Path's south end: Saffron
    # City's south gate (shut too), and the road on down to Vermilion.
    Town("route_6", "Route 6", 40, (), exits=(("left", "underground_path"), (27, "saffron_south"),
                                             ("right", "route_6_south")), home_col=8,
         folk=(Folk("route_6_psyduck", "Psyduck", "psyduck", 22, (
             "Psy...? The gate to Saffron City is shut on this side too. Everyone has to go under it.",
             "Vermilion City is down the road. It smells of the sea... Psyduck likes that.",
         )),
               # Evolution quest: Zubat -> Golbat.
               Folk("route_6_golbat", "Golbat", "golbat", 31, (
                   "Skree! The Underground Path is dark and cool. Perfect for hanging upside down.",
                   "Skreee... Every Zubat dreams of a mouth as big as mine. Give it time.",
               )))),
    # Vermilion City, the port: Lt. Surge's gym (a little tree blocks its
    # door, as in Red/Blue: Cut comes from the S.S. Anne), the Pokémon Fan
    # Club and the dock where the S.S. Anne lies (the next part).
    Town("vermilion", "Vermilion City", 90, (
        Building("Pokémon Center", (FUNCTIONAL, 0), 10),
        Building("Pokémon Fan Club", (HOUSES, 1), 22,
                 note="A sign on the door: \"Pokémon Fan Club. Members only. Meetings: whenever the chairman "
                      "feels like talking.\""),
        Building("Poké Mart", (FUNCTIONAL, 2), 34, inside="mart"),
        Building("Recruitment Center", (HOUSES, 3), 46, inside="recruit"),
        Building("Vermilion Gym", (FUNCTIONAL, 1), 60, tree="thunder_badge"),
        Building("", (HOUSES, 2), 72),
    ), exits=(("left", "route_6_south"), ("right", "ss_anne"), (81, "route_11")), home_col=14, board_col=57,
       mart=("Potion", "Super Potion", "Escape Rope", "Antidote", "Burn Heal", "Awakening", "Paralyze Heal",
             "Ice Heal", "Repel"),
       gear=((22, 26), (("Common", 50), ("Uncommon", 45), ("Rare", 5))),
       folk=(
           Folk("vermilion_jigglypuff", "Jigglypuff", "jigglypuff", 31, (
               "Puff! The Pokémon Fan Club meets next door. The chairman talks about his Pokémon for hours.",
               "Jiggly... Everyone's here for the S.S. Anne. It only comes to port once a year!",
           )),
           # Evolution quest: Meowth -> Persian.
           Folk("vermilion_persian", "Persian", "persian", 44, (
               "Mrrrow. The Fan Club's chairman feeds me the finest fish in Vermilion. Naturally.",
               "Purr... A Meowth chases coins. A Persian has them brought to it.",
           )),
           Folk("vermilion_pikachu", "Pikachu", "pikachu", 69, (
               "Pika! Lt. Surge's gym is full of Electric Pokémon. He says only a full team can stand the shocks.",
               "The gym's leader, Lt. Surge, uses Electric Pokémon. Pika pika! Ground types don't mind them at all.",
           )),
           Folk("vermilion_shellder", "Shellder", "shellder", 84, (
               "Clack! The S.S. Anne is in port, at the dock just past here. Only passengers with a ticket may board.",
               "Clack clack. The sailors on the S.S. Anne have strong Pokémon from all over the world.",
           )),
       )),
    # The east end of Route 11: the mouth of Diglett's Cave, and the road on
    # to Route 12 (up to Lavender Town), where a Snorlax sleeps across it (as
    # in Red/Blue: it takes the Poké Flute, quest "snorlax_west" or
    # "snorlax_second").
    Town("route_11", "Route 11 Gate", 50, (), exits=(("left", "route_11"), (22, "digletts_cave"), (47, "route_13"),
                                                    ("right", "route_12")),
         home_col=6,
         folk=(
             Folk("route_11_diglett", "Diglett", "diglett", 28, (
                 "Dig! That's Diglett's Cave. We dug it all the way to Route 2, near Pewter City!",
                 "Dig dig... The Dugtrio deep inside don't like visitors. Watch your feet.",
             )),
             Folk("route_12_snorlax", "Snorlax", "snorlax_asleep", 43, (
                 "A huge Pokémon is fast asleep, sprawled right across the road to Route 12. It won't budge.",
                 "Snorlax is snoring loudly. Pushing, shouting... nothing wakes it. (Maybe something will, one "
                 "day.)",
             ), asleep=True, gone_after="boss:snorlax_wakes_east", blocks=True),
             # Evolution quest: Drowzee -> Hypno.
             Folk("route_11_hypno", "Hypno", "hypno", 13, (
                 "Look into the pendulum... no? Pity. You'd have slept so well.",
                 "That Snorlax has the sweetest dreams in Kanto. I've been snacking on them for a week.",
             )),
         )),
    # Route 2's north end, at the far end of Diglett's Cave: Professor Oak's
    # aide waits by the cave with HM05 Flash (as in Red/Blue).
    Town("route_2", "Route 2", 40, (), exits=(("left", "route_2_north"), ("right", "digletts_cave")), home_col=30,
         folk=(Folk("route_2_aide", "Oak's Aide", "kadabra", 20, (
             "I'm one of Professor Oak's aides. I study Pokémon that live in caves... from the outside.",
             "Pewter City is just up the road. The Professor says hello!",
         )),)),
    # The Pokémon Center at the end of Route 9 (Gen 1: on Route 10), the
    # last stop before Rock Tunnel.
    Town("route_10", "Route 10 Pokémon Center", 44, (
        Building("Pokémon Center", (FUNCTIONAL, 0), 18),
    ), exits=(("left", "route_9"), ("right", "rock_tunnel"), (27, "power_plant")), home_col=14,
         folk=(Folk("route_10_voltorb", "Voltorb", "voltorb", 36, (
             "Bzzt! The Power Plant is down the river from here. It's been shut for ages... Bzzt.",
             "Rock Tunnel is right there. Pitch dark! Even we Voltorb don't glow enough to light it.",
         )),
               # Evolution quest: Geodude -> Graveler.
               Folk("route_10_graveler", "Graveler", "graveler", 9, (
                   "Grrrock. Rock Tunnel's my home. Dark, cool, full of rocks. What more could you want?",
                   "Four arms, and I still can't scratch my own back. It's a rock thing.",
               )),
               # Evolution quest: Voltorb -> Electrode.
               Folk("route_10_electrode", "Electrode", "electrode", 32, (
                   "BZZRT! Don't startle me. Things get... explosive when I'm startled.",
                   "A Voltorb grows into an Electrode once it's ready (Lv30), and once it's proved it can hold a charge.",
               )))),
    # Lavender Town, at Rock Tunnel's south end: a small, quiet town, home
    # of the Pokémon Tower, where Pokémon are laid to rest (its ghosts are
    # for later: the tower is shut for now).
    Town("lavender", "Lavender Town", 72, (
        Building("Pokémon Center", (FUNCTIONAL, 0), 6),
        Building("Poké Mart", (FUNCTIONAL, 2), 18, inside="mart"),
        # (walked from: route "pokemon_tower", once the Silph Scope is in hand)
        Building("Pokémon Tower", (TOWER, 0), 28),
        Building("Mr. Fuji's House", (HOUSES, 0), 46,
                 note="Nobody's home. A note on the door: \"Gone to the Tower. Back soon. - Mr. Fuji\"",
                 note_after=("pokemon_tower", "Mr. Fuji smiles and waves from his window. The Pokémon he cares "
                                              "for play in the yard.")),
    ), exits=(("left", "rock_tunnel"), ("right", "route_8"), (67, "route_12")), home_col=14, board_col=41,
       theme=LAVENDER,
       mart=("Potion", "Super Potion", "Hyper Potion", "Revive", "Escape Rope", "Antidote", "Burn Heal", "Awakening",
             "Paralyze Heal", "Ice Heal", "Repel", "Super Repel"),
       gear=((30, 34), (("Common", 40), ("Uncommon", 45), ("Rare", 15))),
       folk=(
           Folk("lavender_drowzee", "Drowzee", "drowzee", 26, (
               "Drowzee... The tower's full of ghosts these days. They give even me bad dreams.",
               "Mr. Fuji looks after the Pokémon that lost their trainers. He's up in the tower every day.",
           )),
           # Evolution quest: Machop -> Machoke (the smith's apprentice).
           Folk("lavender_machoke", "Machoke", "machoke", 38, (
               "HUP! I'm the smith's apprentice. Well, I carry his coal. Someday he'll let me swing the hammer!",
               "Rock Tunnel's boulders make the best weights. Two hundred lifts before breakfast!",
           )),
           # Swap quest: Graveler -> Golem (world/swaps.py).
           Folk("lavender_haunter", "Haunter", "haunter", 35, (
               "Hee hee hee! Since Mr. Fuji came home, the tower's ghosts are nice and calm. Boring!",
               "Rocks are so SOLID. I've always wondered what being solid feels like. Hee hee.",
           )),
           Folk("lavender_jigglypuff", "Jigglypuff", "jigglypuff", 56, (
               "Puff... Lavender Town is so quiet. Everyone whispers here.",
               "Jiggly... Some say a lost Pokémon's mother still waits at the top of the tower.",
           )),
           smith(62),
       )),
    # The west end of Route 8: Saffron City's east gate (shut, its guard
    # thirsty, as in Red/Blue) and the Underground Path's doorway west.
    Town("route_8_gate", "Route 8 Gate", 44, (), exits=(("left", "route_8"), (29, "saffron_east"),
                                                     ("right", "underground_west")),
         home_col=8,
         folk=(Folk("route_8_guard", "Gate Guard", "nidorino", 24, (
             "Saffron City is shut. Nobody in, nobody out. I'm so thirsty I could drink a Psyduck...",
             "Want to go west? Take the Underground Path. It comes out on Route 7, right by Celadon City.",
         ), gone_after="saffron_gates"),
               # Evolution quest: Mankey -> Primeape.
               Folk("route_8_primeape", "Primeape", "primeape", 34, (
                   "WHAT ARE YOU LOOKING AT?! ...Sorry. I'm working on it. Deep breaths.",
                   "A Mankey grows into a Primeape once it's ready (Lv28), and once it's angry enough. Grrr.",
               )))),
    # Celadon City, the city of rainbow dreams (as in Red/Blue), in three
    # parts joined by doorways ("town:<key>" exits): the east end, where the
    # Underground Path comes up (the Pokémon Center and the huge Department
    # Store, its floors in scenes/dept_store.py); the square (the Game
    # Corner, Team Rocket's later; Erika's gym, the next part; the
    # Recruitment Center and the smith); and the west end (the Celadon
    # Mansion and the Battle Tower, opening later).
    Town("celadon", "Celadon City", 64, (
        Building("Pokémon Center", (FUNCTIONAL, 0), 6),
        Building("Department Store", (DEPT_STORE, 0), 19, inside="dept"),
    ), exits=(("right", "underground_west"), (58, "route_7"), ("left", "town:celadon_square")), home_col=12, board_col=34,
       mart=("Potion", "Super Potion", "Hyper Potion", "Revive", "Escape Rope", "Antidote", "Burn Heal", "Awakening",
             "Paralyze Heal", "Ice Heal", "Repel", "Super Repel", "Max Repel"),
       gear=((34, 38), (("Common", 30), ("Uncommon", 45), ("Rare", 25))),
       folk=(
           Folk("celadon_bellsprout", "Bellsprout", "bellsprout", 40, (
               "Sprout! The Department Store sells everything! Well, everything a Bellsprout needs. Water.",
               "Erika's gym is on the square, past the Game Corner. She waters every one of her Pokémon herself.",
           )),
           # Evolution quest: Pidgeotto -> Pidgeot.
           Folk("celadon_pidgeot", "Pidgeot", "pidgeot", 52, (
               "Kaw! From the store's roof you can see all of Celadon. Even the Battle Tower out west!",
               "The drinks on the roof are the best in Kanto. Kaw! Thirsty gate guards would kill for one.",
           )),
       )),
    Town("celadon_square", "Celadon Square", 72, (
        Building("Game Corner", (GAME_CORNER, 0), 6,
                 note="The Game Corner. Slot machines jingle and clatter inside. A grumpy-looking man in black "
                      "stands by a poster at the back..."),
        Building("Celadon Gym", (FUNCTIONAL, 1), 22,
                 note="The Celadon Gym: a great glasshouse, overgrown with flowers."),
        Building("Recruitment Center", (HOUSES, 1), 36, inside="recruit"),
    ), exits=(("right", "town:celadon"), ("left", "town:celadon_west")), home_col=48,
       folk=(
           Folk("celadon_meowth", "Meowth", "meowth", 18, (
               "Meowth! The Game Corner pays out in coins. I've never seen anyone win, though...",
               "Mrrr. The men in black by the Game Corner don't smile much. Meowth doesn't like them.",
           )),
           Folk("celadon_oddish", "Oddish", "oddish", 46, (
               "Oddish! Erika's gym smells wonderful. All those flowers... Oddish could nap there forever.",
               "Ish... The square is the heart of Celadon. The rich folk live out west, by the Mansion.",
           )),
           smith(60),
       )),
    Town("celadon_west", "Celadon West End", 56, (
        Building("Celadon Mansion", (MANSION, 0), 6,
                 note="The Celadon Mansion. A sign: \"Residents only. The Pokémon here are very well fed.\""),
        Building("Battle Tower", (BATTLE_TOWER, 0), 30, inside="tower",
                 note="The Battle Tower. A banner over its doors: \"GRAND OPENING SOON! Twenty-five floors "
                      "of the toughest battles in Kanto!\""),
    ), exits=(("left", "route_16"), ("right", "town:celadon_square")), home_col=24,
       folk=(
           # Asleep across the road west to Route 16, until it's woken with
           # a feast and the Poké Flute (quest "snorlax_west"): then it joins.
           Folk("celadon_snorlax", "Snorlax", "snorlax_asleep", 3, (
               "A huge Pokémon is fast asleep, sprawled right across the road west. It won't budge.",
               "Snorlax is snoring like thunder. Its belly rumbles even in its sleep.",
           ), asleep=True, gone_after="boss:snorlax_wakes"),
           # ... and an old Hypno who knows a thing or two about sleep.
           Folk("celadon_hypno", "Old Hypno", "hypno", 46, (
               "Sleep is a fine thing. A Snorlax sleeps better than anyone. And eats better, too.",
               "I've watched a great many dreams, young one. That Snorlax only ever dreams of food.",
           )),
           # The starters' last evolutions: a master of the player's starter's
           # line, retired to the Mansion (quests master_<form>).
           Folk("celadon_master", "Master {}", ELDER, 19, (
               "Your first partner has come far. The last step is the hardest: it must face what it will become.",
               "When it's strong enough (Lv32 for an Ivysaur, Lv36 for a Charmeleon or Wartortle), come and see me.",
           )),
           Folk("celadon_clefairy", "Clefairy", "clefairy", 24, (
           "Clefairy! The Battle Tower goes up and up. They say only the strongest teams reach the top.",
           "Fairy... Someone pink and tiny was floating around the tower last night. Clefairy saw it!",
       )),
       )),
    # The Route 16 Gate, at the west end of Route 16: the road on (Cycling
    # Road, down to Fuchsia City) is for later.
    Town("route_16", "Route 16 Gate", 44, (), exits=(("right", "route_16"), ("left", "skate_road")), home_col=14,
         folk=(Folk("route_16_guard", "Gate Guard", "fearow", 24, (
             "Kaw... The road past this gate runs downhill all the way south. Steep. Fast. Fun.",
             "Route 16 is a windy one. The bird Pokémon round here ride the gusts off the cliffs.",
         )),
               # Teaches a Pokémon to Fly (quest "learn_to_fly").
               Folk("route_16_pidgeot", "Old Pidgeot", "pidgeot", 34, (
                   "Kaaw... The cliffs here have the best winds in Kanto. I learned to fly on them, long ago.",
                   "Any Pokémon with wings strong enough to learn Fly can carry its trainer. Bring me one.",
               )),
               # The skate road's board maker (quest "skate_board").
               Folk("route_16_primeape", "Skater Primeape", "primeape", 8, (
                   "Grrr-ad! The skate road's the best ride in Kanto. Top to bottom without touching the brakes!",
                   "Tony rules the bottom of the hill. Nobody's out-skated him. Nobody's even come close.",
               )))),
    # The Route 18 Gate, at the bottom of the skate road (Fuchsia City lies
    # on past it, later).
    Town("route_18", "Route 18 Gate", 40, (), exits=(("left", "skate_road"), ("right", "route_18_east")), home_col=10,
         folk=(Folk("route_18_raticate", "Raticate", "raticate", 26, (
             "Squeak! You came down the whole skate road? And you beat TONY? Respect.",
             "Fuchsia City is on past here, along Route 18, by the sea. Watch out for the bird keepers. Squeak.",
         )),)),
    # Saffron City, at the heart of Kanto (as in Red/Blue): its gates open
    # once the Soul Badge is won (quest "saffron_gates"); Team Rocket holds
    # Silph Co. (quest "silph_co"). Sabrina's gym and the Fighting Dojo stay
    # shut while it does.
    Town("saffron", "Saffron City", 104, (
        Building("Pokémon Center", (FUNCTIONAL, 0), 5),
        Building("Poké Mart", (FUNCTIONAL, 2), 15, inside="mart"),
        Building("Silph Co.", (SILPH, 0), 31),
        Building("Saffron Gym", (FUNCTIONAL, 1), 56,
                 note="Sabrina's gym. The doors won't budge: a strange force holds them shut. A sign: \"Closed "
                      "while the city is in danger.\""),
        Building("Fighting Dojo", (HOUSES, 2), 72,
                 note="The Fighting Dojo. Nobody's training: the master marched into Silph Co. to throw the "
                      "Rockets out, and hasn't come back."),
        Building("Mr. Psychic's House", (HOUSES, 0), 88,
                 note="A voice from inside: \"I knew you'd knock. ...I also know I'm not opening the door today.\""),
    ), exits=(("left", "route_7"), (24, "saffron_north"), (47, "saffron_south"), ("right", "saffron_east")),
       home_col=8, theme=SAFFRON_LOOK,
       mart=("Super Potion", "Hyper Potion", "Max Potion", "Revive", "Full Heal", "Escape Rope", "Antidote",
             "Burn Heal", "Awakening", "Paralyze Heal", "Ice Heal", "Super Repel", "Max Repel"),
       gear=((48, 52), (("Uncommon", 40), ("Rare", 50), ("Epic", 10))),
       folk=(
           Folk("saffron_kadabra", "Kadabra", "kadabra", 44, (
               "Team Rocket marched into Silph Co. and locked the doors. The whole city's holding its breath.",
               "Sabrina has sealed her gym until the city's safe. Even I can't bend those doors.",
           )),
           Folk("saffron_machoke", "Machoke", "machoke", 66, (
               "OSS! The master went up into Silph Co. alone. He said: \"Train until I'm back.\" So I train.",
               "Hup! Hup! ...It's been three days. Hup.",
           )),
           Folk("saffron_pidgeotto", "Pidgeotto", "pidgeotto", 96, (
               "Coo! From up on the roofs you can see Rockets in every window of Silph Co.",
               "Silph makes the Poké Balls everyone uses. The Rockets want their newest one. Coo.",
           )),
       )),
    # The coastal road's stops (Routes 13-15, quest "coastal_road"):
    # Silence Bridge, between Routes 13 and 14, and the Route 15 Gate.
    Town("silence_bridge", "Silence Bridge", 40, (), exits=(("left", "route_13"), ("right", "route_14")), home_col=8,
         folk=(Folk("silence_bridge_psyduck", "Psyduck", "psyduck", 18, (
             "Psy...? Shhh. This is Silence Bridge. Nobody talks here. Except me. Psy.",
             "Route 14 runs on through the woods. The bikers there are LOUD. Psyduck doesn't like loud.",
         )), Folk("silence_bridge_venonat", "Venonat", "venonat", 28, (
             "Bzz... Mama Venomoth lives on Route 14. She has LOTS of friends.",
             "The flower beds back on Route 13 are the best in Kanto. Bzz. Don't step on them.",
         )))),
    Town("route_15", "Route 15 Gate", 40, (), exits=(("left", "route_14"), ("right", "route_15")), home_col=8,
         folk=(Folk("route_15_tangela", "Tangela", "tangela", 22, (
             "Vines... vines everywhere. A Victreebel and its gang have overgrown the end of Route 15.",
             "Fuchsia City is just past them. Bring something that burns. Or flies.",
         )),)),
    # Fuchsia City, by the sea at Route 18's east end (as in Red/Blue):
    # Koga's gym, the Warden's house, and the Safari Zone (`inside`
    # "safari": scenes/safari.py).
    Town("fuchsia", "Fuchsia City", 108, (
        Building("Pokémon Center", (FUNCTIONAL, 0), 8),
        Building("Poké Mart", (FUNCTIONAL, 2), 20, inside="mart"),
        Building("Recruitment Center", (HOUSES, 3), 32, inside="recruit"),
        Building("Fuchsia Gym", (FUNCTIONAL, 1), 50,
                 note="The Fuchsia Gym. The doors are shut, and something hisses on the other side. A sign: "
                      "\"Closed for ninja training. Intruders will be poisoned.\""),
        Building("Warden's House", (HOUSES, 0), 66,
                 note="The Safari Zone Warden's house. Someone inside is mumbling: \"My teeth... where did I put "
                      "my teeth...\""),
        Building("Safari Zone", (FUNCTIONAL, 3), 95, inside="safari"),
    ), exits=(("left", "route_18_east"), ("right", "route_15"), (79, "route_19")), home_col=12, board_col=44,
       mart=("Super Potion", "Hyper Potion", "Revive", "Full Heal", "Escape Rope", "Antidote", "Burn Heal",
             "Awakening", "Paralyze Heal", "Ice Heal", "Super Repel", "Max Repel"),
       gear=((42, 46), (("Common", 20), ("Uncommon", 45), ("Rare", 35))),
       folk=(
           Folk("fuchsia_venomoth", "Venomoth", "venomoth", 30, (
               "Flutter... Koga's gym is full of Poison Pokémon. And walls you can't see. Bring Antidotes.",
               "The gym's ninjas are always training. You'll hear them before you see them. If you see them.",
           )),
           Folk("fuchsia_kangaskhan", "Kangaskhan", "kangaskhan", 60, (
               "The Safari Zone is at the east end of town. Rare Pokémon live deep inside. Like me! Well, my cousins.",
               "My cousin Tony rides the skate road. He never takes that helmet off. Not even to sleep.",
           )),
           Folk("fuchsia_seaking", "Seaking", "seaking", 75, (
               "Blub. Fuchsia's by the sea. The fishing's the best in Kanto, if you've got the patience.",
               "Blub. Route 19 starts at the beach, right here. Strong swimmers only: the lifeguard checks for badges.",
               "Blub blub. The Warden lost his teeth again. He talks very strangely without them.",
           )),
           smith(86),
       )),
    # The stop at the end of Route 19, a sandy island where Route 20 starts
    # (west, by the Seafoam Islands, to Cinnabar Island).
    Town("route_20", "Route 20", 40, (), exits=(("left", "route_19"), ("right", "route_20")), home_col=8, theme=SEA,
         folk=(Folk("route_20_staryu", "Staryu", "staryu", 18, (
             "Hyah! The Seafoam Islands are just west of here. Ice-cold caves, and something colder still inside.",
             "Cinnabar Island is past the Seafoam Islands. There's a volcano there! Hyah!",
         )), Folk("route_20_tentacool", "Tentacool", "tentacool", 28, (
             "Blooop... The swimmers on Route 19 train every day. Rain or shine. Blooop.",
             "Fuchsia's back the way you came. Follow the islands. Mind the jellyfish. That's me.",
         )))),
    # The Seafoam Islands, at Route 20's west end: an icy shore with the ice
    # caves' doorway (route "seafoam_islands", which comes back out here).
    # The way west to Cinnabar Island needs them explored (quest "seafoam").
    Town("seafoam", "Seafoam Islands", 44, (), exits=(("left", "route_20"), (24, "seafoam_islands"),
                                                     ("right", "route_20_west")), home_col=8,
         theme=SEA,
         folk=(Folk("seafoam_seel", "Seel", "seel", 14, (
             "Arf arf! The caves go down and down. Some ladders just lead to ice and more ice. Arf!",
             "It's been warmer down there lately. Something very cold used to live at the bottom. Arf...",
         )), Folk("seafoam_slowpoke", "Slowpoke", "slowpoke", 34, (
             "...Yawn... The currents out west... too strong to swim... Go through the caves... ...Yawn.",
             "...Cinnabar Island...? ...It's that way... ...I think... ...Zzz.",
         )))),
    # Cinnabar Island, at the end of Route 20 (quest "cinnabar"), under its
    # volcano: a Pokémon Center, a Poké Mart, the Pokémon Lab (fossils,
    # later), the burnt-out Pokémon Mansion and Blaine's gym, locked (its
    # key is lost in the Mansion: later parts).
    Town("cinnabar", "Cinnabar Island", 88, (
        Building("Pokémon Center", (FUNCTIONAL, 0), 6),
        Building("Poké Mart", (FUNCTIONAL, 2), 17, inside="mart"),
        Building("Pokémon Lab", (CINNABAR_LAB, 0), 31,
                 note="The Pokémon Lab. A scientist peers up from a microscope: \"Found any fossils? Glinting "
                      "rocks, in old caves. Bring them here!\""),
        Building("Pokémon Mansion", (POKEMON_MANSION, 0), 47,
                 note="The Pokémon Mansion. Burnt out years ago. Something moves behind the windows."),
        Building("Cinnabar Gym", (FUNCTIONAL, 1), 68),
    ), exits=(("left", "route_20_west"), ("right", "route_21")), home_col=10, theme=CINNABAR_LOOK,
       mart=("Super Potion", "Hyper Potion", "Max Potion", "Full Restore", "Revive", "Full Heal", "Escape Rope",
             "Burn Heal", "Ice Heal", "Awakening", "Paralyze Heal", "Super Repel", "Max Repel"),
       gear=((56, 60), (("Uncommon", 30), ("Rare", 55), ("Epic", 15))),
       folk=(
           Folk("cinnabar_growlithe", "Growlithe", "growlithe", 27, (
               "Arf! Blaine runs the gym here. He's hot-headed, and he loves riddles. Arf arf!",
               "Blaine lost the gym's key ages ago. Folks say it's somewhere in the old Mansion. Grr...",
           )),
           Folk("cinnabar_koffing", "Koffing", "koffing", 42, (
               "Koff... The Mansion burned down long ago. Scientists lived there. Doing what, nobody says.",
               "Koff koff... Strange Pokémon moved in after the fire. Like me. Don't tell anyone.",
           )),
           Folk("cinnabar_slowbro", "Slowbro", "slowbro", 61, (
               "...The Lab... brings back Pokémon from long ago... from fossils... ...I saw one once.",
               "...Old fossils turn up in deep caves... Mt. Moon has lots... ...or so I heard... Yawn.",
           )),
           Folk("cinnabar_tentacool", "Tentacool", "tentacool", 80, (
               "Blooop. The sea round the island is warm from the volcano. Best swimming in Kanto.",
               "Seafoam's that way, back east. Cold, cold, cold. I don't go there. Blooop.",
           )),
           smith(78),
       )),
    # The Pokémon League Gate, at Route 23's north end (quest "victory_road"):
    # the last Pokémon Center before Victory Road's cave mouth. A Machamp
    # checks badges (Red/Blue's guards); an Alakazam feels something vast
    # deep in the road (Mewtwo, not met here).
    Town("league_gate", "Pokémon League Gate", 46, (
        Building("Pokémon Center", (FUNCTIONAL, 0), 14),
    ), exits=(("left", "route_23"), ("right", "victory_road")), home_col=10, theme=ROUTE_23_LOOK,
       folk=(Folk("league_machamp", "Machamp", "machamp", 30, (
           "OSS! Eight badges! Victory Road is open to you. The Pokémon League waits beyond it.",
           "Strange Pokémon have come out of the road lately. Copies, glowing and cold. They don't fight fair.",
           "Their tricks can only be answered with the old powers: Flash, Strength, Cut, Surf and Fly. The first "
           "hollow is pitch dark. Bring an Electric or Psychic Pokémon!",
           "Past the dark, the caves are crumbling. Rocks fall from the ceiling: keep moving! And bring a Fighting, "
           "Rock or Ground Pokémon. Strength holds up against an avalanche.",
           "Deeper still, thorns have overgrown the road. Cut them down, and go, quick: they grow back! A Grass "
           "or Bug Pokémon cuts free of their thorns.",
           "The deepest caves are flooded, and the water's running wild: surges roll through it. Jump them, or get "
           "up on the rocks! A Water Pokémon rides out a tidal wave.",
           "And at the top, the mountain's split open to the sky. Only a Flying Pokémon gets you across: run, jump "
           "and hold on! Mind the gusts.",
       )), Folk("league_alakazam", "Alakazam", "alakazam", 37, (
           "...Do you feel it? A mind, deep beyond the road. Vast. Cold. Angry.",
           "...It was not born. It was made. The copies in the caves are only its echo.",
           "...The closer you come to it, the louder it grows. I would not go further than the League.",
       )))),
    # Victory Camp, halfway up Victory Road: the Windswept Chasm's far end
    # comes out on a ledge under the open sky. A Pokémon Center (the
    # checkpoint between the Trials below and the Summit above); a Rhydon
    # who keeps the way up shut until the five Trials are passed, and digs
    # for the crystal the replicas carry (quest "crystal_shards"); a Chansey
    # who looks after climbers.
    Town("victory_camp", "Victory Camp", 40, (
        Building("Pokémon Center", (FUNCTIONAL, 0), 12),
    ), exits=(("left", "victory_road"), ("right", "victory_summit")), home_col=8, theme=VICTORY_CHASM,
       folk=(Folk("camp_rhydon", "Rhydon", "rhydon", 30, (
           "GRROHM. Five trials below. The dark, the rockfall, the thorns, the flood, the chasm. You passed them all?",
           "Above, the copies don't come one power at a time. Dark and thorns together. Rock and flood. All of them, "
           "at the heart.",
           "The crystal deep in the mountain glows the same violet as the copies. Something grew them there.",
       )), Folk("camp_chansey", "Chansey", "chansey", 22, (
           "Chansey! You climbed all the way up here? Rest! The Pokémon Center is right there.",
           "If your team faints up on the Summit, you'll wake up here, not back at the gate. Chansey!",
           "Climbers used to rest here before the copies came. Now it's just me... and Rhydon. Chaaansey.",
       )))),
    # The Indigo Plateau, out of Victory Road's last room: the Pokémon League
    # at the top of the mountains, with a Pokémon Center. (The League itself
    # comes next; for now its doors stay shut.)
    Town("indigo_plateau", "Indigo Plateau", 40, (
        Building("Pokémon Center", (FUNCTIONAL, 0), 10),
    ), exits=(("left", "victory_summit"),), home_col=6, theme=ROUTE_23_LOOK,
       folk=(Folk("league_doors_machamp", "Machamp", "machamp", 28, (
           "OSS! You came through Victory Road? All of it? ...Then you've earned your place here.",
           "The Pokémon League waits past these doors. The Elite Four are getting ready. Come back soon!",
           "Those glowing copies came from the mountain's heart. Whatever made them is still out there.",
       )),)),
    # Bill's Sea Cottage at the end of Route 25. Bill got mixed up with a
    # Clefairy in his teleporter (quest "bill").
    Town("sea_cottage", "Sea Cottage", 40, (
        Building("Bill's Sea Cottage", (HOUSES, 2), 16,
                 note="Bill's Sea Cottage. Nobody answers the door."),
    ), exits=(("left", "route_25"),), home_col=8,
       folk=(Folk("bill_clefairy", "Clefairy", "clefairy", 28, (
           "Clefairy! (It hops around the garden.)",
           "Clefai...? (It keeps an eye on the cottage door.)",
       )),)),
]}
