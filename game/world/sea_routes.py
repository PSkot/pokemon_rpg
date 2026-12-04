"""The sea routes south and west of Fuchsia City (Red/Blue's Routes 19
and 20) and the Seafoam Islands' ice caves between them and Cinnabar
Island, Route 20's west half on to Cinnabar Island, and Route 21 north
from there home to Pallet Town. They join `instance.ROUTES` (imported at the end of instance.py).

The Seafoam Islands are a dungeon (as Mt. Moon) that comes out where it
went in: its deepest room's doorway leads back to the stop it was entered
from ("seafoam"), which walks it through (`Instance.through`, quest step
"clear").
"""

from ..mechanics.loot import MID_BOSS
from .instance import ROUTES, Room, Route, Stair, Trainer
from .themes import ROUTE_20, ROUTE_20_WEST, ROUTE_21, SEA, SEAFOAM, PoolEntry

ROUTES.update({r.key: r for r in [
    # Route 19 (Red/Blue's sea route south of Fuchsia), once the Marsh
    # Badge is won and with Surf (`Theme.sea`): open water and sandy
    # islands, Gen 1's Swimmers and a Beauty as bands, to the stop where
    # Route 20 starts (west to the Seafoam Islands and Cinnabar).
    Route("route_19", "Route 19", SEA, maps=2, towns=("fuchsia", "route_20"),
          needs=("marsh_badge", "done"),
          blocked="A Golduck lifeguard blows its whistle. \"Rip currents out there, and tough swimmers! Come back "
                  "with Sabrina's Marsh Badge.\"",
          trainers=(
              Trainer("route_19_swimmer_1", "Riptide Racers", (("tentacruel", 55), ("tentacool", 54), ("tentacool", 54)),
                      0, 5),
              Trainer("route_19_beauty", "Goldfish Bowl", (("seaking", 55), ("goldeen", 54)), 0, 70),
              Trainer("route_19_swimmer_2", "Star Divers", (("starmie", 56), ("staryu", 55)), 1, 5),
              Trainer("route_19_swimmer_3", "Shell Shock", (("cloyster", 56), ("shellder", 55), ("horsea", 55)), 1, 5),
          )),
    # Route 20, from the Route 20 stop west across the sea to the Seafoam
    # Islands (quest "route_20"): Gen 1's Swimmers, Beauties, a Bird Keeper
    # and a Picnicker, as bands, a level up on Route 19's. (Its key is also
    # the stop's at its start: a town.)
    Route("route_20", "Route 20", ROUTE_20, maps=2, towns=("route_20", "seafoam"),
          trainers=(
              Trainer("route_20_swimmer_1", "Cold Current", (("tentacruel", 56), ("seadra", 56)), 0, 5),
              Trainer("route_20_beauty_1", "Pearl Divers", (("seaking", 56), ("goldeen", 55), ("staryu", 55)), 0, 70),
              Trainer("route_20_bird_keeper", "Gull Wing", (("pidgeot", 57), ("fearow", 56)), 1, 25),
              Trainer("route_20_beauty_2", "Shell Collectors", (("cloyster", 57), ("shellder", 56)), 1, 70),
              Trainer("route_20_jr_trainer", "Island Hoppers", (("horsea", 56), ("seadra", 57)), 1, 20),
          )),
    # The Seafoam Islands (quest "seafoam"), Red/Blue's ice caves: three
    # ladders down from 1F, two of them to dead ends; the way on goes down
    # B1F's east room to B2F and B3F, where a giant Dewgong's pod guards the
    # ladder down to the Frozen Chamber at the bottom. Something legendary
    # lived there once (Articuno: not met here). The chamber's doorway
    # comes out back at the Seafoam Islands stop.
    Route("seafoam_islands", "Seafoam Islands", SEAFOAM, maps=10, towns=("seafoam", "seafoam"),
          boss_chest="plain", boss_loot=MID_BOSS, needs=("seafoam", "started"),
          blocked="An icy wind howls out of the cave. Better to go in with a reason to.",
          rooms=(
              Room("1f", "1F", 100, (Stair("out", "seafoam", 0), Stair("down", "b1_west", 0.3),
                                     Stair("down", "b1_east", 0.6), Stair("down", "b1_nook", 0.85))),
              Room("b1_west", "B1F", 60, (Stair("up", "1f", 0.2), Stair("down", "b2_west", 0.8))),
              Room("b1_nook", "B1F", 44, (Stair("up", "1f", 0.5),)),
              Room("b1_east", "B1F", 80, (Stair("up", "1f", 0.15), Stair("down", "b2", 0.5),
                                          Stair("down", "b2_floe", 0.9))),
              Room("b2_west", "B2F", 70, (Stair("up", "b1_west", 0.15),)),
              Room("b2_floe", "B2F", 50, (Stair("up", "b1_east", 0.5),)),
              Room("b2", "B2F", 90, (Stair("up", "b1_east", 0.1), Stair("down", "b3", 0.9))),
              Room("b3", "B3F", 100, (Stair("up", "b2", 0.1), Stair("down", "b4_grotto", 0.45),
                                      Stair("down", "b4", 1)),
                   boss_group=(("dewgong", 58), ("slowbro", 54), ("cloyster", 54)), boss_scale=2,
                   boulders=("b4_grotto",)),
              # Strength's bonus room (behind B3F's boulder): a frozen grotto, stronger Pokémon, and a
              # giant Cloyster with its pod guarding a fancy chest.
              Room("b4_grotto", "Frozen Grotto", 70, (Stair("up", "b3", 0.1), Stair("up", "b3", 1)),
                   boss_group=(("cloyster", 61), ("dewgong", 57), ("kingler", 57), ("slowbro", 57)), boss_scale=2,
                   boss_chest="fancy", boss_loot=MID_BOSS,
                   pool=(PoolEntry("dewgong", 25, (56, 59)), PoolEntry("slowbro", 25, (56, 59)),
                         PoolEntry("kingler", 25, (56, 59)), PoolEntry("golbat", 25, (56, 58)))),
              # The bottom: the Frozen Chamber, where something legendary once nested. Its doorway comes
              # out back at the Seafoam Islands stop.
              Room("b4", "Frozen Chamber", 60, (Stair("up", "b3", 0.1), Stair("out", "seafoam", 1))),
          ),
          trainers=(  # (`map`: the room's place in `rooms`)
              Trainer("seafoam_swimmer_1", "Ice Breakers", (("seel", 55), ("shellder", 55), ("seel", 55)), 0, 5),
              Trainer("seafoam_swimmer_2", "Slow Tide", (("slowpoke", 56), ("slowbro", 57)), 3, 5),
              Trainer("seafoam_fisher", "Pincer Pair", (("kingler", 57), ("krabby", 56)), 4, 35),
              Trainer("seafoam_swimmer_3", "Frost Bite", (("dewgong", 57), ("golbat", 56), ("seel", 56)), 6, 5),
          )),
    # Route 20's west half, from the Seafoam Islands to Cinnabar Island
    # (quest "cinnabar"): the currents calm once the caves are explored.
    # Swimmers, a Bird Keeper and a Fisherman as bands, a few levels up on
    # the east half's.
    Route("route_20_west", "Route 20", ROUTE_20_WEST, maps=2, towns=("seafoam", "cinnabar"),
          needs=("seafoam", "done"), needs_from="seafoam",
          blocked="The currents west of the islands are far too strong to swim. The caves might hold another "
                  "way.",
          trainers=(
              Trainer("route_20w_swimmer_1", "Warm Current", (("tentacruel", 59), ("seadra", 58)), 0, 5),
              Trainer("route_20w_bird_keeper", "Ash Gulls", (("fearow", 59), ("pidgeot", 59)), 0, 25),
              Trainer("route_20w_swimmer_2", "Starfall", (("starmie", 60), ("staryu", 58), ("staryu", 58)), 1, 5),
              Trainer("route_20w_fisher", "Volcanic Haul", (("kingler", 60), ("seaking", 59), ("cloyster", 59)),
                      1, 35),
          )),
    # Route 21, as in Red/Blue: Surf north from Cinnabar Island home to
    # Pallet Town (quest "route_21", once the Volcano Badge is won), past
    # grassy islands where Tangela live (`Theme.shore_pool`). Shut from
    # Pallet's end until then. Fishermen, Swimmers and a Cue Ball as bands,
    # level with a party fresh from Blaine's gym.
    Route("route_21", "Route 21", ROUTE_21, maps=2, towns=("cinnabar", "pallet"),
          needs=("volcano_badge", "done"), needs_from="pallet",
          blocked="A Pidgey perched on the jetty flaps at you. \"Coo! The sea south of here runs all the way to "
                  "Cinnabar Island. Far too rough for anyone short of seven badges!\"",
          trainers=(
              Trainer("route_21_fisher_1", "Tangled Lines", (("tangela", 61), ("seaking", 61), ("tentacruel", 60)),
                      0, 35),
              Trainer("route_21_swimmer_1", "Pallet Paddlers", (("starmie", 62), ("seadra", 61)), 0, 5),
              Trainer("route_21_cue_ball", "Bald Brawlers", (("primeape", 62), ("machoke", 61), ("raticate", 61)), 1, 25),
              Trainer("route_21_swimmer_2", "Homeward Tide", (("cloyster", 62), ("tentacruel", 61), ("kingler", 61)),
                      1, 5),
              Trainer("route_21_fisher_2", "The Big One", (("gyarados", 63), ("seaking", 61)), 1, 35),
          )),
]})
