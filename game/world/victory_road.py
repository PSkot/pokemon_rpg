"""The road to the Pokémon League (quest "victory_road", once the Earth
Badge is won): Route 23 from Viridian City up to the Pokémon League Gate,
and Victory Road beyond it, in two parts with a rest stop between: the
Trials (route "victory_road", 1F-5F, a special each, quest
"victory_trials") up to Victory Camp, then the Summit (route
"victory_summit", 6F-9F, the specials mixed, quest "indigo_plateau") up to
the Indigo Plateau. They join `instance.ROUTES` (imported at the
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
(Blackout and Thorn Cage) and the Drowned Quarry (Avalanche and Tidal Wave) and the
Starless Rift (Skyfall and Blackout with a third), then the last room, the Crystal Heart:
pitch dark, a stretch for each of the other four (thorns, rockfall, a flooded basin, the
chasm; scenes/gauntlet.py), its packs with three specials each and its boss with all five.
Its far doorway comes out at the Indigo Plateau.

Victory Camp sits between the two (towns.py), where the Windswept Chasm's
far end comes out on a ledge under the open sky: a Pokémon Center, the
checkpoint before the Summit.
"""

from ..mechanics.loot import MID_BOSS
from .instance import ROUTES, Room, Route, Stair, Trainer
from .victory_themes import ROUTE_23, VICTORY_DARK, VICTORY_ROCKFALL, VICTORY_CHASM, VICTORY_THORNS, VICTORY_UNDERTOW, VICTORY_BLACKTHORN, VICTORY_QUARRY, VICTORY_RIFT, VICTORY_CRYSTAL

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
    # Victory Road's Trials, from the Pokémon League Gate up to Victory Camp.
    # Its rooms bring in the replicas' specials one at a time.
    Route("victory_road", "Victory Road", VICTORY_DARK, maps=5, towns=("league_gate", "victory_camp"),
          boss_loot=MID_BOSS, needs=("victory_road", "done"),
          blocked="Machamp: OSS! Victory Road is closed to those without all eight badges.",
          rooms=(
              # 1F, the Lightless Hollow (Flash): pitch dark. A lone replica, a pair, then a giant
              # Replica Haunter's pack guards the way on. All of them unleash Blackout.
              Room("1f", "Lightless Hollow", 110, (Stair("out", "league_gate", 0), Stair("up", "2f", 1)),
                   boss_group=(("haunter", 66), ("kadabra", 65), ("electrode", 65)), boss_scale=2,
                   boss_clones=(BLACKOUT, BLACKOUT, BLACKOUT), trainer="Replica Pack",
                   boss_chest="fancy", boss_loot=MID_BOSS, theme=VICTORY_DARK),
              # 2F, the Rockfall Gallery (Strength): a crumbling cavern, rocks breaking off the ceiling
              # (`puzzle` "rockfall", scenes/rockfall.py). A lone replica, a pair, a trio, then a giant
              # Replica Machoke's pack. All of them unleash Avalanche.
              Room("2f", "Rockfall Gallery", 120, (Stair("down", "1f", 0), Stair("up", "3f", 1)),
                   boss_group=(("machoke", 66), ("graveler", 65), ("primeape", 65)), boss_scale=2,
                   boss_clones=(AVALANCHE, AVALANCHE, AVALANCHE), trainer="Replica Pack",
                   boss_chest="fancy", boss_loot=MID_BOSS, theme=VICTORY_ROCKFALL, puzzle="rockfall"),
              # 3F, the Thornwood Hollow (Cut): walls of thorns bar the way; Cut them down, but they
              # grow back (`puzzle` "thorns", scenes/thorns.py). A lone replica, a pair, a trio, then a
              # giant Replica Tangela's pack. All of them unleash Thorn Cage.
              Room("3f", "Thornwood Hollow", 120, (Stair("down", "2f", 0), Stair("up", "4f", 1)),
                   boss_group=(("tangela", 66), ("weepinbell", 65), ("parasect", 65)), boss_scale=2,
                   boss_clones=(THORNS, THORNS, THORNS), trainer="Replica Pack",
                   boss_chest="fancy", boss_loot=MID_BOSS, theme=VICTORY_THORNS, puzzle="thorns"),
              # 4F, the Undertow Grotto (Surf): a flooded cave, its water running back to the way in, surges
              # rolling through (`puzzle` "undertow", scenes/undertow.py). A lone replica, a pair, a trio,
              # then a giant Replica Seadra's pack. All of them unleash Tidal Wave.
              Room("4f", "Undertow Grotto", 130, (Stair("down", "3f", 0), Stair("up", "5f", 1)),
                   boss_group=(("seadra", 67), ("kingler", 65), ("golduck", 65)), boss_scale=2,
                   boss_clones=(TIDALWAVE, TIDALWAVE, TIDALWAVE), trainer="Replica Pack",
                   boss_chest="fancy", boss_loot=MID_BOSS, theme=VICTORY_UNDERTOW, puzzle="undertow"),
              # 5F, the Windswept Chasm (Fly): a broken ridge open to the sky, gaps too wide to jump (glide
              # across them with a Flying Pokémon), gusts blowing back (`puzzle` "chasm", scenes/chasm.py).
              # A lone replica, a pair, a trio, then a giant Replica Dragonair's pack. All unleash Skyfall.
              Room("5f", "Windswept Chasm", 140, (Stair("down", "4f", 0), Stair("out", "victory_camp", 1)),
                   boss_group=(("dragonair", 67), ("fearow", 66), ("golbat", 66)), boss_scale=2,
                   boss_clones=(SKYFALL, SKYFALL, SKYFALL), trainer="Replica Pack",
                   boss_chest="fancy", boss_loot=MID_BOSS, theme=VICTORY_CHASM, puzzle="chasm"),
          ),
          trainers=(  # (`map`: the room's place in `rooms`)
              Trainer("victory_1f_1", "Lone Replica", (("electrode", 64),), 0, 0, clones=(BLACKOUT,)),
              Trainer("victory_1f_2", "Replica Pair", (("hypno", 64), ("magneton", 64)), 0, 0,
                      clones=(BLACKOUT, BLACKOUT)),
              Trainer("victory_2f_1", "Lone Replica", (("golem", 65),), 1, 0, clones=(AVALANCHE,)),
              Trainer("victory_2f_2", "Replica Pair", (("rhydon", 65), ("primeape", 65)), 1, 0,
                      clones=(AVALANCHE, AVALANCHE)),
              Trainer("victory_2f_3", "Rubble Trio", (("graveler", 64), ("machoke", 64), ("primeape", 64)), 1, 0,
                      clones=(AVALANCHE, AVALANCHE, AVALANCHE)),
              Trainer("victory_3f_1", "Lone Replica", (("vileplume", 65),), 2, 0, clones=(THORNS,)),
              Trainer("victory_3f_2", "Replica Pair", (("victreebel", 65), ("parasect", 65)), 2, 0,
                      clones=(THORNS, THORNS)),
              Trainer("victory_3f_3", "Bramble Trio", (("tangela", 65), ("exeggutor", 65), ("venomoth", 65)), 2, 0,
                      clones=(THORNS, THORNS, THORNS)),
              Trainer("victory_4f_1", "Lone Replica", (("cloyster", 66),), 3, 0, clones=(TIDALWAVE,)),
              Trainer("victory_4f_2", "Replica Pair", (("golduck", 66), ("kingler", 66)), 3, 0,
                      clones=(TIDALWAVE, TIDALWAVE)),
              Trainer("victory_4f_3", "Riptide Trio", (("seadra", 65), ("tentacruel", 65), ("starmie", 65)), 3, 0,
                      clones=(TIDALWAVE, TIDALWAVE, TIDALWAVE)),
              Trainer("victory_5f_1", "Lone Replica", (("aerodactyl", 66),), 4, 0, clones=(SKYFALL,)),
              Trainer("victory_5f_2", "Replica Pair", (("pidgeot", 66), ("fearow", 66)), 4, 0,
                      clones=(SKYFALL, SKYFALL)),
              Trainer("victory_5f_3", "Gale Trio", (("golbat", 66), ("butterfree", 66), ("fearow", 66)), 4, 0,
                      clones=(SKYFALL, SKYFALL, SKYFALL)),
          )),
    # Victory Road's Summit, from Victory Camp up to the Indigo Plateau, once
    # the Trials are done: rooms that mix the specials, then the Crystal Heart.
    Route("victory_summit", "Victory Road", VICTORY_BLACKTHORN, maps=4, towns=("victory_camp", "indigo_plateau"),
          boss_loot=MID_BOSS, needs=("victory_trials", "done"), needs_from="victory_camp",
          blocked="A Rhydon plants itself in the cave mouth. \"Not yet. Five trials lie below: the dark, the "
                  "rockfall, the thorns, the flood and the chasm. Pass them all, then climb.\"",
          rooms=(
              # 6F, the Blackthorn Warren (Flash and Cut), the first mixed room: the thorns grown on
              # into the dark, pitch black, walls of thorns to Cut. Its packs mix Blackout and Thorn
              # Cage: a pair, two trios, then a giant Replica Haunter's pack.
              Room("6f", "Blackthorn Warren", 140, (Stair("out", "victory_camp", 0), Stair("up", "7f", 1)),
                   boss_group=(("haunter", 68), ("weepinbell", 66), ("venomoth", 66)), boss_scale=2,
                   boss_clones=(BLACKOUT, THORNS, THORNS), trainer="Replica Pack",
                   boss_chest="fancy", boss_loot=MID_BOSS, theme=VICTORY_BLACKTHORN, puzzle="thorns"),
              # 7F, the Drowned Quarry (Strength and Surf): a quarry the sea broke into, rocks falling into
              # water that runs back, surges rolling through. Its packs mix Avalanche and Tidal Wave: a
              # pair, two trios, then a giant Replica Kabutops's pack.
              Room("7f", "Drowned Quarry", 140, (Stair("down", "6f", 0), Stair("up", "8f", 1)),
                   boss_group=(("kabutops", 68), ("graveler", 67), ("golduck", 67)), boss_scale=2,
                   boss_clones=(TIDALWAVE, AVALANCHE, AVALANCHE), trainer="Replica Pack",
                   boss_chest="fancy", boss_loot=MID_BOSS, theme=VICTORY_QUARRY, puzzle="rockfall+undertow"),
              # 8F, the Starless Rift (Fly and Flash), the last mixed room: the broken ridge in a night
              # with no stars, pitch dark, gaps to glide. Its packs mix three specials each: Skyfall and
              # Blackout with one more. A pair, two trios, then a giant Replica Aerodactyl's pack.
              Room("8f", "Starless Rift", 150, (Stair("down", "7f", 0), Stair("up", "9f", 1)),
                   boss_group=(("aerodactyl", 68), ("kadabra", 67), ("machoke", 67)), boss_scale=2,
                   boss_clones=(SKYFALL, BLACKOUT, AVALANCHE), trainer="Replica Pack",
                   boss_chest="fancy", boss_loot=MID_BOSS, theme=VICTORY_RIFT, puzzle="chasm"),
              # 9F, the Crystal Heart, the last room: a cavern of glowing crystal at the mountain's core,
              # pitch dark (Flash), a stretch for each of the others in turn: thorn walls (Cut), the
              # crumbling ceiling (Strength), a flooded basin (Surf), the chasm (Fly). Its packs bring
              # three specials each; then a giant Replica Dragonair with four half-made copies (middle
              # evolutions): all five specials.
              Room("9f", "Crystal Heart", 230, (Stair("down", "8f", 0), Stair("out", "indigo_plateau", 1)),
                   boss_group=(("dragonair", 66), ("kadabra", 57), ("machoke", 57), ("ivysaur", 57),
                               ("wartortle", 57)), boss_scale=2,
                   boss_clones=(SKYFALL, BLACKOUT, AVALANCHE, THORNS, TIDALWAVE), trainer="Replica Pack",
                   boss_chest="fancy", boss_loot=MID_BOSS, theme=VICTORY_CRYSTAL,
                   puzzle="thorns>rockfall>undertow>chasm"),
          ),
          trainers=(  # (`map`: the room's place in `rooms`)
              Trainer("victory_6f_1", "Replica Pair", (("haunter", 66), ("vileplume", 66)), 0, 0,
                      clones=(BLACKOUT, THORNS)),
              Trainer("victory_6f_2", "Nightshade Trio", (("hypno", 66), ("parasect", 66), ("golbat", 66)), 0, 0,
                      clones=(BLACKOUT, THORNS, BLACKOUT)),
              Trainer("victory_6f_3", "Briar Trio", (("tangela", 66), ("haunter", 66), ("exeggutor", 66)), 0, 0,
                      clones=(THORNS, BLACKOUT, THORNS)),
              Trainer("victory_7f_1", "Replica Pair", (("kabutops", 67), ("golduck", 67)), 1, 0,
                      clones=(AVALANCHE, TIDALWAVE)),
              Trainer("victory_7f_2", "Quarry Trio", (("seadra", 67), ("golduck", 67), ("kingler", 67)), 1, 0,
                      clones=(TIDALWAVE, AVALANCHE, TIDALWAVE)),
              Trainer("victory_7f_3", "Breakwater Trio", (("onix", 67), ("cloyster", 67), ("kabutops", 67)), 1, 0,
                      clones=(AVALANCHE, TIDALWAVE, AVALANCHE)),
              Trainer("victory_8f_1", "Replica Pair", (("aerodactyl", 67), ("haunter", 67)), 2, 0,
                      clones=(SKYFALL, BLACKOUT)),
              Trainer("victory_8f_2", "Eclipse Trio", (("golbat", 67), ("hypno", 67), ("golem", 67)), 2, 0,
                      clones=(SKYFALL, BLACKOUT, AVALANCHE)),
              Trainer("victory_8f_3", "Tempest Trio", (("pidgeot", 67), ("electrode", 67), ("vileplume", 67)), 2, 0,
                      clones=(SKYFALL, BLACKOUT, THORNS)),
              Trainer("victory_9f_1", "Thornlight Trio", (("vileplume", 67), ("electrode", 67), ("golem", 67)), 3, 0,
                      clones=(THORNS, BLACKOUT, AVALANCHE)),
              Trainer("victory_9f_2", "Shatter Trio", (("rhydon", 67), ("cloyster", 67), ("hypno", 67)), 3, 0,
                      clones=(AVALANCHE, TIDALWAVE, BLACKOUT)),
              Trainer("victory_9f_3", "Deepwater Trio", (("kingler", 67), ("aerodactyl", 67), ("parasect", 67)), 3, 0,
                      clones=(TIDALWAVE, SKYFALL, THORNS)),
              Trainer("victory_9f_4", "Skybreak Trio", (("fearow", 66), ("starmie", 66), ("haunter", 66)), 3, 0,
                      clones=(SKYFALL, TIDALWAVE, BLACKOUT)),
          )),
]})
