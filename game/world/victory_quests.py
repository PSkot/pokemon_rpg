"""Victory Road's quests (world/victory_road.py), joined into
`quest_data.QUESTS` after the Earth Badge's:

- "victory_road", The Road to the League: Route 23 up to the Pokémon
  League Gate.
- "victory_trials", Victory Road: The Trials (main): the first five rooms,
  one replica special each, each room's giant beaten in turn, out on the
  ledge at Victory Camp (the checkpoint).
- "indigo_plateau", Victory Road: The Summit (main): from Victory Camp
  through the mixed rooms and the Crystal Heart to the Indigo Plateau.
- "crystal_shards", Violet Crystal (side): Victory Camp's Rhydon wants the
  violet crystal rock Pokémon on the Summit have grown in them.
"""

from .quest_data import Quest, Step, collect

# The Trials: each room's giant (`Game.trainers` keeps "boss:<route>/<room>"
# once it's beaten: `OverworldScene._boss_key`), then out at the camp.
TRIALS = (
    ("1f", "Lightless Hollow", "Flash", "The Replica Haunter fades into the dark it made. Flash held it back."),
    ("2f", "Rockfall Gallery", "Strength", "The Replica Machoke crumbles like the rock it brought down. Strength "
                                           "held."),
    ("3f", "Thornwood Hollow", "Cut", "The Replica Tangela's thorns wither. Cut them loose, every time."),
    ("4f", "Undertow Grotto", "Surf", "The Replica Seadra sinks back into the flood. You rode out its wave."),
    ("5f", "Windswept Chasm", "Fly", "The Replica Dragonair drifts apart on the wind. Your flier never let go."),
)

# Rock Pokémon on the Summit (wild and in packs) that carry the violet crystal.
CRYSTAL_SPECIES = ("kabutops", "omastar", "aerodactyl", "golem", "graveler", "onix", "rhydon")

VICTORY_QUESTS = [
    # The road to the Pokémon League (world/victory_road.py): Route 23 north
    # from Viridian City to the Pokémon League Gate, at Victory Road's mouth.
    Quest(
        "victory_road", "The Road to the League",
        "Eight badges won. West of Viridian City, Route 23 climbs north to the Pokémon League Gate, and to "
        "Victory Road beyond it: the last test before the Pokémon League.",
        requires=("earth_badge",),
        steps=(Step("reach", "league_gate", "Take Route 23 (west of Viridian City) north to the Pokémon League "
                                            "Gate"),),
        money=4400, xp=4200,
        rewards=(("medicine", "Hyper Potion", 3), ("medicine", "Max Potion", 2), ("gear", None, "Rare", 66)),
        done_dialogue=(("", "The Pokémon League Gate: a lonely Pokémon Center at the foot of the mountains. Past "
                            "it, Victory Road's cave mouth yawns."),
                       ("", "A pressure pushes at the back of your mind, faint but steady, from somewhere deep "
                            "inside the mountain...")),
    ),
    # Victory Road's first part (route "victory_road"): five rooms, each
    # with one replica special and the HM that answers it, up to Victory
    # Camp. Each room's giant is a step, so the log shows the climb.
    Quest(
        "victory_trials", "Victory Road: The Trials",
        "Strange glowing copies of Pokémon fill Victory Road's caves. Its first five caves each test one of the "
        "old powers: Flash, Strength, Cut, Surf and Fly. Beat the giant copy that guards each one, and climb "
        "out to Victory Camp, halfway up the mountain.",
        requires=("victory_road",),
        steps=tuple(Step("defeat", f"boss:victory_road/{room}", f"The {power} trial: beat the giant replica in "
                                                               f"the {name} (Victory Road {room.upper()})",
                         dialogue=(("", line),))
                    for room, name, power, line in TRIALS)
              + (Step("reach", "victory_camp", "Climb out of the Windswept Chasm to Victory Camp"),),
        money=5000, xp=4500,
        rewards=(("medicine", "Max Potion", 2), ("medicine", "Revive", 2), ("gear", None, "Epic", 67)),
        done_dialogue=(("", "Thin cold air, and sky: Victory Camp, a ledge halfway up the mountain, with a "
                            "Pokémon Center. If your team faints further up, you'll wake up here."),
                       ("", "Five trials passed. Above, the copies won't come one power at a time any more...")),
    ),
    # Victory Road's second part (route "victory_summit"): the mixed rooms
    # and the Crystal Heart, from Victory Camp to the Indigo Plateau. (Its
    # key is the old single Victory Road quest's: saves keep it.)
    Quest(
        "indigo_plateau", "Victory Road: The Summit",
        "Above Victory Camp the copies mix their powers: the dark with thorns, rockfall with flood, the chasm "
        "with all the rest. At the mountain's heart, something made them. Climb on to the Indigo Plateau.",
        requires=("victory_trials",),
        steps=(Step("reach", "indigo_plateau", "Climb Victory Road's Summit (from Victory Camp) to the Indigo "
                                              "Plateau"),),
        money=6000, xp=6000,
        rewards=(("medicine", "Full Restore", 2), ("medicine", "Revive", 2), ("gear", None, "Epic", 68)),
        done_dialogue=(("", "Out of the dark, into thin cold air: the Indigo Plateau. The Pokémon League stands "
                            "at the top of the world."),
                       ("", "Behind you, deep in the mountain, the pressure fades... but it hasn't gone. "
                            "Whatever made those copies is still out there, waiting.")),
    ),
    # Side quest at Victory Camp: the Rhydon digs for the violet crystal
    # the replicas glow with; rock Pokémon on the Summit carry shards of it.
    Quest(
        "crystal_shards", "Violet Crystal",
        "Victory Camp's Rhydon says the copies glow with the same violet as a crystal grown deep in the "
        "mountain, and rock Pokémon on the Summit carry shards of it. It wants five, to find where it grows.",
        requires=("victory_trials",), giver="camp_rhydon",
        offer=(("Rhydon", "GRROHM. You passed the trials. Then you're going up."),
               ("Rhydon", "Up there, the rock Pokémon have violet crystal grown into them. The same glow as the "
                          "copies."),
               ("Rhydon", "Bring me five shards. I'll read the rock, and find where it grows.")),
        steps=(collect("Crystal Shard", 5, "victory_summit", CRYSTAL_SPECIES, 40, "rock Pokémon on the Summit"),
               Step("talk", "camp_rhydon", "Bring the Crystal Shards to Rhydon (Victory Camp)",
                    dialogue=(("Rhydon", "...GRROHM. Warm. Like something alive is pushing through them."),
                              ("Rhydon", "This crystal didn't grow in the mountain. It was grown, from the "
                                         "heart outwards. Whatever did it is still down there... thinking."),
                              ("Rhydon", "Take these. I won't need them where I'm going: nowhere near that "
                                         "heart.")))),
        money=3200, xp=3000,
        rewards=(("medicine", "Max Potion", 2), ("medicine", "Full Restore", 1)),
    ),
]
