"""The Viridian Gym (quest "earth_badge"), the last gym, joining
`instance.ROUTES` (imported at the end of instance.py).

As in Red/Blue, its floor is a maze of spinner pads (`Route.puzzle`
"spinners:viridian", the Rocket Hideout's, harder: world/spinners.py), and
its leader is the Boss of Team Rocket: the Persian met in the Hideout and
at Silph Co., with Gen 1's Giovanni's Ground types. Locked until the
other seven badges are won.
"""

from ..mechanics.loot import MID_BOSS
from .instance import ROUTES, Route, Wave
from .themes import VIRIDIAN_GYM

ROUTES.update({r.key: r for r in [
    Route("viridian_gym", "Viridian Gym", VIRIDIAN_GYM, maps=1, towns=("viridian", "viridian"), boss=True,
          boss_group=(("persian", 65), ("rhydon", 60), ("nidoking", 59), ("nidoqueen", 59)), boss_scale=2,
          trainer="Rocket Boss", boss_chest="fancy", prize=99, boss_loot=MID_BOSS,
          waves=(Wave("Earth Shakers", (("dugtrio", 59), ("marowak", 59)), 30),
                 Wave("Rock Crushers", (("rhyhorn", 60), ("graveler", 60)), 35)),
          wave_team=3, wild=False, building="Viridian Gym", cols=130, puzzle="spinners:viridian",
          needs=("earth_badge", "active"),
          blocked="The Viridian Gym's door is locked. A sign: \"Gym Leader: away on business. Challengers "
                  "must hold seven badges.\" You need {missing}.",
          blocked_done="The Viridian Gym stands empty. Its leader is gone, and Team Rocket with him."),
]})
