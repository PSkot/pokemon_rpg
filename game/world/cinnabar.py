"""Cinnabar Island's places (they join `instance.ROUTES`, imported at the
end of instance.py): the Pokémon Mansion, Red/Blue's burnt-out house of
scientists, and the Cinnabar Gym, both walked from their buildings in town.

The Mansion is a dungeon of four floors whose gates are swapped by its
statues (`Room.puzzle` "statues", world/mansion.py has the gates and
statues, scenes/mansion.py works them). A giant Magmar's band guards the
east end of B1F, where the gym's Secret Key lies (quest "pokemon_mansion"),
and a back door out to the town.
"""

from ..mechanics.loot import MID_BOSS
from .instance import ROUTES, Room, Route, Stair, Trainer, Wave
from .themes import CINNABAR_GYM, POKEMON_MANSION

ROUTES.update({r.key: r for r in [
    Route("pokemon_mansion", "Pokémon Mansion", POKEMON_MANSION, maps=4, towns=("cinnabar", "cinnabar"),
          boss_chest="plain", boss_loot=MID_BOSS, building="Pokémon Mansion",
          needs=("pokemon_mansion", "started"),
          blocked="The Mansion's front door is boarded up. Something scuttles about inside.",
          rooms=(
              # (where the stairs are must match world/mansion.LAYOUTS' gates: tools/check.py solves it)
              Room("1f", "1F", 96, (Stair("out", "cinnabar", 0), Stair("up", "2f", 0.30), Stair("down", "b1f", 0.62)),
                   puzzle="statues"),
              Room("2f", "2F", 90, (Stair("down", "1f", 0.05), Stair("up", "3f", 0.55)), puzzle="statues"),
              Room("3f", "3F", 90, (Stair("down", "2f", 0.05), Stair("down", "b1f", 0.56)), puzzle="statues"),
              # (the Burnt Guardians guard the Secret Key, and the back door out)
              Room("b1f", "B1F", 120, (Stair("up", "1f", 0.04), Stair("up", "3f", 0.40),
                                       Stair("out", "cinnabar", 1)),
                   puzzle="statues",
                   boss_group=(("magmar", 64), ("muk", 60), ("weezing", 60), ("rapidash", 54)), boss_scale=2,
                   trainer="Burnt Guardians", prize=60),
          ),
          trainers=(  # (`map`: the room's place in `rooms`; Red/Blue's Burglars and Scientists)
              Trainer("mansion_1f", "Cat Burglars", (("growlithe", 58), ("vulpix", 58), ("ponyta", 58)), 0, 45),
              Trainer("mansion_2f", "Lab Leftovers", (("grimer", 59), ("koffing", 59), ("muk", 59)), 1, 50),
              Trainer("mansion_3f", "Arson Squad", (("ponyta", 59), ("magmar", 60)), 2, 45),
              Trainer("mansion_3f_2", "Failed Experiments", (("weezing", 59), ("electrode", 59), ("magneton", 59)),
                      2, 50),
              Trainer("mansion_b1f", "Night Shift", (("raticate", 60), ("muk", 60), ("vulpix", 59)), 3, 50),
          )),
    # The Cinnabar Gym (quest "volcano_badge"), as in Red/Blue: Blaine's
    # quiz. A quiz machine stands before each of the three waves on the walk
    # (scenes/quiz.py): a right answer skips its wave. Then Blaine's Flame
    # Circle, led by a giant Arcanine (Gen 1's Blaine's team).
    Route("cinnabar_gym", "Cinnabar Gym", CINNABAR_GYM, maps=1, towns=("cinnabar", "cinnabar"), boss=True,
          boss_group=(("arcanine", 63), ("rapidash", 58), ("ninetales", 57), ("magmar", 57)), boss_scale=2,
          trainer="Flame Circle", boss_chest="fancy", prize=99, boss_loot=MID_BOSS,
          waves=(Wave("Hothead Trainees", (("growlithe", 58), ("vulpix", 58), ("ponyta", 58)), 30),
                 Wave("Fire Breathers", (("magmar", 59), ("charmeleon", 59), ("weezing", 59)), 35),
                 Wave("Flame Riders", (("rapidash", 60), ("ninetales", 60)), 40)),
          wave_team=3, wild=False, building="Cinnabar Gym", cols=84, puzzle="quiz",
          needs=("volcano_badge", "active"),
          blocked="The Cinnabar Gym's door is locked. A sign: \"Gym Leader: Blaine, the hotheaded quiz master. "
                  "Lost my key. -B\"",
          blocked_done="Arcanine: Rrrowf! The Volcano Badge burns bright on you. Blaine says: come back for a "
                       "rematch quiz anytime... once he's written new questions."),
]})
