"""The road to the Pokémon League (quest "victory_road", once the Earth
Badge is won): Route 23 from Viridian City up to the Pokémon League Gate,
and Victory Road beyond it. They join `instance.ROUTES` (imported at the
end of instance.py).

Victory Road is where Mewtwo's power is first felt. The replicas made in
the Pokémon Mansion's lab (mechanics/clones.py) have spread through its
caves, and something far stronger stirs behind them. Each of its first
rooms brings in one replica special, its room shaped by the HM that
answers it (the dark for Flash, ...); later rooms mix them, and the last
has all five.

Built so far: the Lightless Hollow (Flash's Blackout), the Rockfall
Gallery (Strength's Avalanche), the Thornwood Hollow (Cut's Thorn Cage), the Undertow Grotto (Surf's
Tidal Wave), the Windswept Chasm (Fly's Skyfall) and the mixed rooms the Blackthorn Warren
(Blackout and Thorn Cage) and the Drowned Quarry (Avalanche and Tidal Wave). Until the rest is built, the last one's
far doorway comes back out at the gate (as the Seafoam Islands' does).
"""

from ..mechanics.loot import MID_BOSS
from .instance import ROUTES, Room, Route, Stair, Trainer
from .victory_themes import ROUTE_23, VICTORY_DARK, VICTORY_ROCKFALL, VICTORY_CHASM, VICTORY_THORNS, VICTORY_UNDERTOW, VICTORY_BLACKTHORN, VICTORY_QUARRY

BLACKOUT, AVALANCHE, THORNS, TIDALWAVE, SKYFALL = "blackout", "avalanche", "thorns", "tidalwave", "skyfall"

ROUTES.update({r.key: r for r in [
    # Route 23, west of Viridian City then north (Red/Blue's badge checks:
    # here, a Machamp at the gate), once all eight badges are won.
    Route("route_23", "Route 23", ROUTE_23, maps=2, towns=("viridian", "league_gate"),
          needs=("earth_badge", "done"), needs_from="viridian",
          blocked="A Machamp guard folds all four arms. \"The road to the Pokémon League. Only for trainers "
                  "with all eight badges.\"",
          trainers=(
              Trainer("route_23_1", "Summit Seekers", (("sandslash", 64), ("fearow", 63)), 0, 35),
              Trainer("route_23_2", "Cliff Rangers", (("primeape", 64), ("arbok", 64)), 0, 35),
              Trainer("route_23_3", "The Last Hurdle", (("fearow", 65), ("sandslash", 64), ("arbok", 64)), 1, 40),
          )),
    # Victory Road, from the Pokémon League Gate. Its rooms bring in the
    # replicas' specials one at a time.
    Route("victory_road", "Victory Road", VICTORY_DARK, maps=7, towns=("league_gate", "league_gate"),
          boss_loot=MID_BOSS, needs=("victory_road", "done"),
          blocked="Machamp: OSS! Victory Road is closed to those without all eight badges.",
          rooms=(
              # 1F, the Lightless Hollow (Flash): pitch dark. A lone replica, a pair, then a giant
              # Replica Alakazam's pack guards the way on. All of them unleash Blackout.
              Room("1f", "Lightless Hollow", 110, (Stair("out", "league_gate", 0), Stair("up", "2f", 1)),
                   boss_group=(("alakazam", 68), ("gengar", 66), ("electrode", 66)), boss_scale=2,
                   boss_clones=(BLACKOUT, BLACKOUT, BLACKOUT), trainer="Replica Pack",
                   boss_chest="fancy", boss_loot=MID_BOSS, theme=VICTORY_DARK),
              # 2F, the Rockfall Gallery (Strength): a crumbling cavern, rocks breaking off the ceiling
              # (`puzzle` "rockfall", scenes/rockfall.py). A lone replica, a pair, a trio, then a giant
              # Replica Machamp's pack. All of them unleash Avalanche.
              Room("2f", "Rockfall Gallery", 120, (Stair("down", "1f", 0), Stair("up", "3f", 1)),
                   boss_group=(("machamp", 68), ("golem", 66), ("primeape", 66)), boss_scale=2,
                   boss_clones=(AVALANCHE, AVALANCHE, AVALANCHE), trainer="Replica Pack",
                   boss_chest="fancy", boss_loot=MID_BOSS, theme=VICTORY_ROCKFALL, puzzle="rockfall"),
              # 3F, the Thornwood Hollow (Cut): walls of thorns bar the way; Cut them down, but they
              # grow back (`puzzle` "thorns", scenes/thorns.py). A lone replica, a pair, a trio, then a
              # giant Replica Venusaur's pack. All of them unleash Thorn Cage.
              Room("3f", "Thornwood Hollow", 120, (Stair("down", "2f", 0), Stair("up", "4f", 1)),
                   boss_group=(("venusaur", 69), ("exeggutor", 67), ("victreebel", 67)), boss_scale=2,
                   boss_clones=(THORNS, THORNS, THORNS), trainer="Replica Pack",
                   boss_chest="fancy", boss_loot=MID_BOSS, theme=VICTORY_THORNS, puzzle="thorns"),
              # 4F, the Undertow Grotto (Surf): a flooded cave, its water running back to the way in, surges
              # rolling through (`puzzle` "undertow", scenes/undertow.py). A lone replica, a pair, a trio,
              # then a giant Replica Gyarados's pack. All of them unleash Tidal Wave.
              Room("4f", "Undertow Grotto", 130, (Stair("down", "3f", 0), Stair("up", "5f", 1)),
                   boss_group=(("gyarados", 69), ("lapras", 67), ("starmie", 67)), boss_scale=2,
                   boss_clones=(TIDALWAVE, TIDALWAVE, TIDALWAVE), trainer="Replica Pack",
                   boss_chest="fancy", boss_loot=MID_BOSS, theme=VICTORY_UNDERTOW, puzzle="undertow"),
              # 5F, the Windswept Chasm (Fly): a broken ridge open to the sky, gaps too wide to jump (glide
              # across them with a Flying Pokémon), gusts blowing back (`puzzle` "chasm", scenes/chasm.py).
              # A lone replica, a pair, a trio, then a giant Replica Dragonite's pack. All unleash Skyfall.
              Room("5f", "Windswept Chasm", 140, (Stair("down", "4f", 0), Stair("up", "6f", 1)),
                   boss_group=(("dragonite", 72), ("aerodactyl", 70), ("pidgeot", 70)), boss_scale=2,
                   boss_clones=(SKYFALL, SKYFALL, SKYFALL), trainer="Replica Pack",
                   boss_chest="fancy", boss_loot=MID_BOSS, theme=VICTORY_CHASM, puzzle="chasm"),
              # 6F, the Blackthorn Warren (Flash and Cut), the first mixed room: the thorns grown on
              # into the dark, pitch black, walls of thorns to Cut. Its packs mix Blackout and Thorn
              # Cage: a pair, two trios, then a giant Replica Gengar's pack.
              Room("6f", "Blackthorn Warren", 140, (Stair("down", "5f", 0), Stair("up", "7f", 1)),
                   boss_group=(("gengar", 73), ("victreebel", 71), ("venomoth", 71)), boss_scale=2,
                   boss_clones=(BLACKOUT, THORNS, THORNS), trainer="Replica Pack",
                   boss_chest="fancy", boss_loot=MID_BOSS, theme=VICTORY_BLACKTHORN, puzzle="thorns"),
              # 7F, the Drowned Quarry (Strength and Surf): a quarry the sea broke into, rocks falling into
              # water that runs back, surges rolling through. Its packs mix Avalanche and Tidal Wave: a
              # pair, two trios, then a giant Replica Blastoise's pack.
              Room("7f", "Drowned Quarry", 140, (Stair("down", "6f", 0), Stair("out", "league_gate", 1)),
                   boss_group=(("blastoise", 70), ("kabutops", 68), ("golduck", 68)), boss_scale=2,
                   boss_clones=(TIDALWAVE, AVALANCHE, AVALANCHE), trainer="Replica Pack",
                   boss_chest="fancy", boss_loot=MID_BOSS, theme=VICTORY_QUARRY, puzzle="rockfall+undertow"),
          ),
          trainers=(  # (`map`: the room's place in `rooms`)
              Trainer("victory_1f_1", "Lone Replica", (("electrode", 65),), 0, 0, clones=(BLACKOUT,)),
              Trainer("victory_1f_2", "Replica Pair", (("hypno", 65), ("magneton", 65)), 0, 0,
                      clones=(BLACKOUT, BLACKOUT)),
              Trainer("victory_2f_1", "Lone Replica", (("golem", 66),), 1, 0, clones=(AVALANCHE,)),
              Trainer("victory_2f_2", "Replica Pair", (("rhydon", 66), ("primeape", 66)), 1, 0,
                      clones=(AVALANCHE, AVALANCHE)),
              Trainer("victory_2f_3", "Rubble Trio", (("graveler", 65), ("machoke", 65), ("primeape", 65)), 1, 0,
                      clones=(AVALANCHE, AVALANCHE, AVALANCHE)),
              Trainer("victory_3f_1", "Lone Replica", (("vileplume", 67),), 2, 0, clones=(THORNS,)),
              Trainer("victory_3f_2", "Replica Pair", (("victreebel", 67), ("parasect", 67)), 2, 0,
                      clones=(THORNS, THORNS)),
              Trainer("victory_3f_3", "Bramble Trio", (("tangela", 66), ("exeggutor", 66), ("venomoth", 66)), 2, 0,
                      clones=(THORNS, THORNS, THORNS)),
              Trainer("victory_4f_1", "Lone Replica", (("cloyster", 68),), 3, 0, clones=(TIDALWAVE,)),
              Trainer("victory_4f_2", "Replica Pair", (("golduck", 68), ("kingler", 68)), 3, 0,
                      clones=(TIDALWAVE, TIDALWAVE)),
              Trainer("victory_4f_3", "Riptide Trio", (("seadra", 67), ("tentacruel", 67), ("starmie", 67)), 3, 0,
                      clones=(TIDALWAVE, TIDALWAVE, TIDALWAVE)),
              Trainer("victory_5f_1", "Lone Replica", (("aerodactyl", 69),), 4, 0, clones=(SKYFALL,)),
              Trainer("victory_5f_2", "Replica Pair", (("pidgeot", 69), ("fearow", 69)), 4, 0,
                      clones=(SKYFALL, SKYFALL)),
              Trainer("victory_5f_3", "Gale Trio", (("golbat", 69), ("butterfree", 69), ("fearow", 69)), 4, 0,
                      clones=(SKYFALL, SKYFALL, SKYFALL)),
              Trainer("victory_6f_1", "Replica Pair", (("haunter", 70), ("vileplume", 70)), 5, 0,
                      clones=(BLACKOUT, THORNS)),
              Trainer("victory_6f_2", "Nightshade Trio", (("hypno", 70), ("parasect", 70), ("golbat", 70)), 5, 0,
                      clones=(BLACKOUT, THORNS, BLACKOUT)),
              Trainer("victory_6f_3", "Briar Trio", (("tangela", 70), ("haunter", 70), ("exeggutor", 70)), 5, 0,
                      clones=(THORNS, BLACKOUT, THORNS)),
              Trainer("victory_7f_1", "Replica Pair", (("kabutops", 70), ("golduck", 70)), 6, 0,
                      clones=(AVALANCHE, TIDALWAVE)),
              Trainer("victory_7f_2", "Quarry Trio", (("seadra", 69), ("golduck", 69), ("kingler", 69)), 6, 0,
                      clones=(TIDALWAVE, AVALANCHE, TIDALWAVE)),
              Trainer("victory_7f_3", "Breakwater Trio", (("onix", 69), ("cloyster", 69), ("kabutops", 69)), 6, 0,
                      clones=(AVALANCHE, TIDALWAVE, AVALANCHE)),
          )),
]})
