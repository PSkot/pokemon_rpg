"""Area themes: what a generated map looks like and which Pokémon live there."""

from dataclasses import dataclass, replace

from ..mechanics.items import Range

Color = tuple[int, int, int]


@dataclass(frozen=True)
class Backdrop:
    """The colours of the battle background (sky, distant hills, field)."""
    sky_top: tuple[int, int, int] = (104, 168, 232)
    sky_bottom: tuple[int, int, int] = (196, 228, 244)
    hills: tuple[tuple[int, int, int], tuple[int, int, int]] = ((120, 176, 112), (104, 160, 100))
    field_far: tuple[int, int, int] = (112, 184, 88)
    field_near: tuple[int, int, int] = (84, 160, 68)
    stripe: tuple[int, int, int] = (96, 168, 76)
    shadow: tuple[int, int, int] = (60, 110, 50)  # under the combatants
    # A painted background instead (assets/sprites/pixellab/backdrops/), at
    # half the battle area's size: drawn 2x.
    art: str = ""


MEADOW_BACKDROP = Backdrop(art="meadow.png")


@dataclass(frozen=True)
class PoolEntry:
    """A species that can appear, how often (relative weight), and at what levels."""
    species: str
    weight: int
    levels: Range


@dataclass(frozen=True)
class Palette:
    """Tile colours: the solid ground (fill), its surface (top), and platforms."""
    fill: Color
    fill_dark: Color
    fill_light: Color
    top: Color
    top_dark: Color
    top_light: Color
    platform: Color
    platform_dark: Color
    platform_light: Color


@dataclass(frozen=True)
class CaveLook:
    """The colours of a code-drawn cave's background (tileset.backgrounds)."""
    sky_top: Color = (16, 22, 42)       # the far wall's gradient
    sky_bottom: Color = (40, 56, 92)
    far_rock: Color = (30, 42, 72)      # hanging and standing rock on the far wall
    near_rock: Color = (44, 60, 98)
    glow: tuple[Color, Color] | None = ((60, 100, 150), (150, 220, 255))  # faint crystals (None: none)
    # A painted far wall instead (assets/sprites/pixellab/walls/, 320×180,
    # drawn 2×, mirrored every other time so it joins up), dimmed by `dim`.
    wall: str = ""
    dim: int = 90
    near_rocks: bool = True  # rock drawn in front of an unpainted far wall (not in halls)
    # A built tunnel's far wall instead of rock: courses of wall tiles, and a
    # lamp (in `glow`'s colours) every `lamps` px (the Underground Path).
    lamps: int = 0
    banners: bool = False  # ... and a Team Rocket banner (a red "R") between every two lamps
    graves: bool = False   # ... or rows of gravestones along the foot of the wall (the Pokémon Tower)
    lamp_glow: int = 6     # ... how strong a lamp's pool of light is (alpha per ring)


@dataclass(frozen=True)
class Theme:
    key: str
    name: str
    palette: Palette
    pool: tuple[PoolEntry, ...]
    backdrop: Backdrop                  # battle background
    group_sizes: tuple[tuple[int, int], ...] = ((1, 60), (2, 30), (3, 10))  # (size, weight)
    ceiling: bool = False               # caves have a rocky ceiling
    art: str = "woods"                  # map art (tileset.py): "woods" (Pixellab) or "cave" (drawn in code)
    cave: CaveLook = CaveLook()         # a cave's background colours
    decor: str = ""                     # whose decorations a code-drawn map uses (tileset.DECOR); "" = its own
    doorway: str = "doorway"            # its doorways' prop (tileset.draw_prop); "" = drawn in code
    far: str = ""                       # a painted far layer (pixellab/far/): "woods" maps' sky and hills, the sea's open water
    built: bool = False                 # a built interior (the S.S. Anne): flat floors and ceilings, of planks
    dark: bool = False                  # pitch dark (Rock Tunnel): only Flash's light around the player shows
    # "woods" maps: the sky's gradient (top, bottom; None = the meadow's
    # blue), and a colour the clouds and background strips are multiplied by
    # (Lavender Town's dusk).
    sky: tuple[Color, Color] | None = None
    tint: Color | None = None
    # The skate road: the ground steps down all the way to the right
    # (`level._downhill`), and everyone rides a board (`Player.skating`).
    skate: bool = False
    # A water map (`level._sea`): open water with islands, crossed by Surf
    # (world/hms.py); `water` is its colours (top, deep).
    sea: bool = False
    water: tuple[Color, Color] = ((72, 152, 216), (30, 70, 140))
    # A water map's islands: wild groups standing on land come from here
    # instead of `pool` (Route 21's Tangela grass); () = `pool` everywhere.
    shore_pool: tuple[PoolEntry, ...] = ()
    # px a wild group's back row stands above the ground (overworld._lay_out);
    # 0 where a bright far wall would show the gap (the Seafoam Islands).
    back_row_lift: int = 5

    @property
    def decor_key(self) -> str:
        return self.decor or self.key

    @property
    def levels(self) -> Range:
        """The lowest and highest level its Pokémon come at (chests' item levels)."""
        return min(e.levels[0] for e in self.all_pool), max(e.levels[1] for e in self.all_pool)

    @property
    def all_pool(self) -> tuple[PoolEntry, ...]:
        """Every wild Pokémon met here: the water's and the islands'."""
        return self.pool + self.shore_pool

    def pool_at(self, land: bool) -> tuple[PoolEntry, ...]:
        """Where a wild group's Pokémon come from: an island's own, or the pool."""
        return self.shore_pool if land and self.shore_pool else self.pool


# The meadow: Route 1 (and the look of towns). Its Pokémon are Route 1's
# in Red/Blue: only Pidgey and Rattata.
MEADOW = Theme(
    "meadow", "Meadow",
    Palette(fill=(124, 92, 60), fill_dark=(100, 72, 46), fill_light=(148, 112, 76),
            top=(98, 178, 72), top_dark=(70, 140, 56), top_light=(140, 210, 100),
            platform=(150, 96, 48), platform_dark=(96, 58, 28), platform_light=(186, 128, 72)),
    pool=(
        PoolEntry("pidgey", 55, (2, 4)),
        PoolEntry("rattata", 45, (2, 3)),
    ),
    backdrop=MEADOW_BACKDROP,
    group_sizes=((1, 80), (2, 20)),  # mostly one at a time: the starter starts out alone
)

# Lavender Town: the meadow at dusk, under a purple sky (a town: its pool
# is never met).
LAVENDER = replace(MEADOW, key="lavender", name="Lavender Town",
                   sky=((58, 40, 96), (206, 140, 164)), tint=(176, 146, 200))

# Saffron City: the meadow under a hazy city sky (a town: its pool is never met).
SAFFRON = replace(MEADOW, key="saffron", name="Saffron City",
                  sky=((120, 150, 190), (220, 214, 200)), tint=(214, 210, 205))

# Saffron's gatehouses and Route 7 (short walks into the city, no wild
# Pokémon): the city's look.
ROUTE_7 = replace(SAFFRON, key="route_7", name="Route 7")

# Viridian Forest: Red's and Blue's forest Pokémon together, at their Gen 1
# levels. (Same map art as the meadow for now; a darker battle backdrop.)
FOREST = Theme(
    "forest", "Viridian Forest",
    MEADOW.palette,
    pool=(
        PoolEntry("caterpie", 25, (4, 6)),
        PoolEntry("metapod", 20, (5, 7)),
        PoolEntry("weedle", 25, (4, 6)),
        PoolEntry("kakuna", 20, (5, 7)),
        PoolEntry("pikachu", 5, (4, 6)),
    ),
    backdrop=Backdrop(art="forest.png", sky_top=(70, 120, 90), sky_bottom=(140, 180, 130),
                      hills=((52, 104, 64), (44, 92, 56)),
                      field_far=(88, 150, 72), field_near=(62, 122, 56), stripe=(74, 136, 64),
                      shadow=(40, 80, 40)),
    far="forest.png",
)

# Route 22, west of Viridian: its Red/Blue Pokémon (same look as the meadow).
ROUTE_22 = Theme(
    "route_22", "Route 22",
    MEADOW.palette,
    pool=(
        PoolEntry("rattata", 40, (3, 6)),
        PoolEntry("spearow", 15, (4, 6)),
        PoolEntry("nidoran_f", 20, (3, 5)),
        PoolEntry("nidoran_m", 25, (3, 5)),
    ),
    backdrop=MEADOW_BACKDROP,
)

# Route 3, east of Pewter: its Red/Blue Pokémon (Sandshrew from Blue, Ekans
# from Red), at their Gen 1 levels.
ROUTE_3 = Theme(
    "route_3", "Route 3",
    MEADOW.palette,
    pool=(
        PoolEntry("spearow", 35, (11, 13)),
        PoolEntry("jigglypuff", 20, (8, 12)),
        PoolEntry("sandshrew", 25, (11, 13)),
        PoolEntry("ekans", 20, (11, 13)),
    ),
    backdrop=Backdrop(art="route_3.png", field_far=(176, 176, 96), field_near=(150, 150, 76), stripe=(162, 162, 86),
                      shadow=(100, 100, 50)),  # a dry, sandy field
    far="route_3.png",
)

# Route 4, from Mt. Moon's far side down to Cerulean City: the same dry
# hills as Route 3, with its Red/Blue Pokémon a little stronger.
ROUTE_4 = Theme(
    "route_4", "Route 4",
    MEADOW.palette,
    pool=(
        PoolEntry("rattata", 30, (16, 19)),
        PoolEntry("spearow", 30, (16, 19)),
        PoolEntry("ekans", 20, (16, 20)),
        PoolEntry("sandshrew", 20, (16, 20)),
    ),
    backdrop=ROUTE_3.backdrop,
    far="route_3.png",
)

# Route 24 (Nugget Bridge, north of Cerulean) and Route 25 (east to Bill's
# Sea Cottage): their Red/Blue grass Pokémon (Oddish from Red, Bellsprout
# from Blue), Abra, and Venonat on Route 25.
ROUTE_24 = Theme(
    "route_24", "Route 24",
    MEADOW.palette,
    pool=(
        PoolEntry("oddish", 25, (18, 21)),
        PoolEntry("bellsprout", 25, (18, 21)),
        PoolEntry("pidgey", 20, (19, 22)),
        PoolEntry("abra", 10, (17, 20)),
        PoolEntry("caterpie", 10, (16, 18)),
        PoolEntry("weedle", 10, (16, 18)),
    ),
    backdrop=MEADOW_BACKDROP,
)

ROUTE_25 = Theme(
    "route_25", "Route 25",
    MEADOW.palette,
    pool=(
        PoolEntry("oddish", 20, (19, 22)),
        PoolEntry("bellsprout", 20, (19, 22)),
        PoolEntry("venonat", 20, (19, 22)),
        PoolEntry("pidgey", 15, (20, 23)),
        PoolEntry("abra", 10, (18, 21)),
        PoolEntry("metapod", 8, (18, 20)),
        PoolEntry("kakuna", 7, (18, 20)),
    ),
    backdrop=MEADOW_BACKDROP,
)

# Route 5, south of Cerulean City: Red/Blue's Pokémon there (Meowth from
# Blue, Mankey from Red), with Route 24's grass ones.
ROUTE_5 = Theme(
    "route_5", "Route 5",
    MEADOW.palette,
    pool=(
        PoolEntry("meowth", 25, (20, 23)),
        PoolEntry("mankey", 25, (20, 23)),
        PoolEntry("pidgey", 20, (21, 24)),
        PoolEntry("oddish", 15, (20, 23)),
        PoolEntry("bellsprout", 15, (20, 23)),
    ),
    backdrop=MEADOW_BACKDROP,
)

# The Underground Path under Saffron City, from Route 5 to Route 6: a
# lamp-lit tunnel (drawn in code). No wild Pokémon live there in Red/Blue;
# here the Diglett who dug it out again, and what moved in after them.
UNDERGROUND = Theme(
    "underground", "Underground Path",
    Palette(fill=(104, 98, 92), fill_dark=(76, 72, 68), fill_light=(138, 130, 122),
            top=(170, 160, 144), top_dark=(134, 126, 114), top_light=(204, 194, 176),
            platform=(120, 100, 76), platform_dark=(80, 66, 50), platform_light=(160, 136, 104)),
    pool=(
        PoolEntry("diglett", 35, (21, 24)),
        PoolEntry("rattata", 30, (22, 25)),
        PoolEntry("zubat", 20, (22, 25)),
        PoolEntry("ekans", 15, (22, 25)),
    ),
    backdrop=Backdrop(art="underground.png", sky_top=(40, 36, 34), sky_bottom=(84, 78, 72), hills=((96, 90, 84), (86, 80, 74)),
                      field_far=(160, 150, 136), field_near=(138, 128, 116), stripe=(150, 140, 126),
                      shadow=(90, 84, 76)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(30, 28, 28), sky_bottom=(66, 60, 56), far_rock=(54, 50, 48), near_rock=(72, 66, 62),
                  glow=((150, 120, 60), (255, 232, 160)), wall="underground.png", dim=60, near_rocks=False,
                  lamps=96),
    doorway="",
)

# The Underground Path's west-east tunnel under Saffron (Route 8 to Route 7,
# by Celadon City): the same tunnel as the north-south one, deeper in.
UNDERGROUND_WEST = replace(UNDERGROUND, key="underground_west", name="Underground Path", decor="underground", pool=(
    PoolEntry("diglett", 30, (32, 35)),
    PoolEntry("raticate", 20, (33, 35)),
    PoolEntry("zubat", 20, (32, 35)),
    PoolEntry("ekans", 15, (32, 35)),
    PoolEntry("dugtrio", 15, (33, 36)),
))

# Route 6, from the Underground Path's south end down to Vermilion City:
# Route 5's Pokémon, a little stronger, and Psyduck from its pond.
ROUTE_6 = Theme(
    "route_6", "Route 6",
    MEADOW.palette,
    pool=(
        PoolEntry("meowth", 20, (22, 25)),
        PoolEntry("mankey", 20, (22, 25)),
        PoolEntry("pidgey", 20, (23, 26)),
        PoolEntry("oddish", 15, (22, 25)),
        PoolEntry("bellsprout", 15, (22, 25)),
        PoolEntry("psyduck", 10, (22, 25)),
    ),
    backdrop=MEADOW_BACKDROP,
)

# Route 11, east of Vermilion City to the gate where Snorlax sleeps: its
# Red/Blue Pokémon (Ekans from Red, Sandshrew from Blue), Spearow and
# Drowzee, a few levels under the party after the Thunder Badge.
ROUTE_11 = Theme(
    "route_11", "Route 11",
    MEADOW.palette,
    pool=(
        PoolEntry("drowzee", 30, (26, 29)),
        PoolEntry("spearow", 25, (26, 29)),
        PoolEntry("ekans", 20, (26, 29)),
        PoolEntry("sandshrew", 20, (26, 29)),
        PoolEntry("fearow", 5, (27, 29)),
    ),
    backdrop=MEADOW_BACKDROP,
)

# Route 9, east of Cerulean City to the Route 10 Pokémon Center: Gen 1's
# Rattata, Spearow, Ekans and Sandshrew, their evolved forms, and Voltorb
# from the Power Plant down Route 10, a little under the party.
ROUTE_9 = Theme(
    "route_9", "Route 9",
    MEADOW.palette,
    pool=(
        PoolEntry("rattata", 20, (29, 32)),
        PoolEntry("spearow", 20, (29, 32)),
        PoolEntry("ekans", 15, (29, 32)),
        PoolEntry("sandshrew", 15, (29, 32)),
        PoolEntry("raticate", 10, (31, 33)),
        PoolEntry("fearow", 10, (31, 33)),
        PoolEntry("voltorb", 10, (30, 32)),
    ),
    backdrop=ROUTE_3.backdrop,
    far="route_3.png",
)

# Route 8, west of Lavender Town to the gate at Saffron City's east side:
# Gen 1's Route 8 Pokémon (Red's Growlithe and Ekans, Blue's Meowth and
# Sandshrew), Pidgeotto, Mankey and Abra, a little under the party.
ROUTE_8 = Theme(
    "route_8", "Route 8",
    MEADOW.palette,
    pool=(
        PoolEntry("pidgeotto", 20, (33, 35)),
        PoolEntry("growlithe", 15, (32, 35)),
        PoolEntry("mankey", 15, (32, 35)),
        PoolEntry("meowth", 15, (32, 35)),
        PoolEntry("ekans", 10, (32, 35)),
        PoolEntry("sandshrew", 10, (32, 35)),
        PoolEntry("abra", 10, (31, 33)),
        PoolEntry("kadabra", 5, (34, 36)),
    ),
    backdrop=MEADOW_BACKDROP,
)

# Route 16, west of Celadon City (past the Snorlax asleep across it, quest
# "snorlax_west"): Gen 1's Spearow, Rattata and their evolutions, with
# Pidgeotto riding the cliff winds.
ROUTE_16 = Theme(
    "route_16", "Route 16",
    MEADOW.palette,
    pool=(
        PoolEntry("spearow", 25, (39, 41)),
        PoolEntry("fearow", 15, (41, 43)),
        PoolEntry("rattata", 15, (38, 40)),
        PoolEntry("raticate", 20, (40, 42)),
        PoolEntry("pidgeotto", 25, (40, 42)),
    ),
    backdrop=MEADOW_BACKDROP,
)

# Route 12, from the Route 11 Gate up the coast to Lavender Town (past the
# Snorlax asleep across it): Gen 1's grass Pokémon there (Oddish and
# Bellsprout's evolved forms, Venonat, Pidgeotto) and what washes up from
# the sea (Tentacool, Goldeen, Shellder), a few levels under the party.
ROUTE_12 = Theme(
    "route_12", "Route 12",
    MEADOW.palette,
    pool=(
        PoolEntry("gloom", 15, (40, 43)),
        PoolEntry("weepinbell", 15, (40, 43)),
        PoolEntry("venonat", 15, (40, 42)),
        PoolEntry("pidgeotto", 20, (41, 43)),
        PoolEntry("tentacool", 15, (40, 43)),
        PoolEntry("goldeen", 10, (40, 43)),
        PoolEntry("shellder", 10, (40, 43)),
    ),
    backdrop=MEADOW_BACKDROP,
)

# The Hidden Spring, up the cliffs behind the Route 16 Gate (quest
# "thirsty_guard"): Route 16's cliffs, taken over by Water Pokémon.
HIDDEN_SPRING = Theme(
    "hidden_spring", "Hidden Spring",
    MEADOW.palette,
    pool=(
        PoolEntry("psyduck", 25, (41, 43)),
        PoolEntry("goldeen", 20, (41, 43)),
        PoolEntry("seaking", 10, (42, 44)),
        PoolEntry("horsea", 20, (41, 43)),
        PoolEntry("shellder", 15, (41, 43)),
        PoolEntry("staryu", 10, (41, 43)),
    ),
    backdrop=MEADOW_BACKDROP,
)

# The skate road (Red/Blue's Cycling Road, Routes 17 and 18), from the
# Route 16 Gate down to the Route 18 Gate: downhill all the way. Gen 1's
# Cycling Road Pokémon (Rattata, Spearow and their evolutions) and the
# skaters' own toughs, a few levels under the party.
SKATE_ROAD = Theme(
    "skate_road", "Skate Road",
    MEADOW.palette,
    pool=(
        PoolEntry("raticate", 25, (42, 45)),
        PoolEntry("fearow", 20, (42, 45)),
        PoolEntry("spearow", 15, (41, 43)),
        PoolEntry("primeape", 15, (42, 45)),
        PoolEntry("mankey", 10, (41, 43)),
        PoolEntry("arbok", 15, (42, 45)),
    ),
    backdrop=MEADOW_BACKDROP,
    skate=True,
)

# The Skyward Cliffs, above the Route 16 Gate (the Sky Trial, quest
# "learn_to_fly"): Route 16's windy cliffs (no wild Pokémon).
SKYWARD_CLIFFS = replace(ROUTE_16, key="skyward_cliffs", name="Skyward Cliffs")

# Route 18, from the Route 18 Gate (the skate road's bottom) east to
# Fuchsia City: Red/Blue's Route 18 birds and rats (Spearow, Fearow,
# Rattata, Raticate; Doduo has no art yet), with Pidgeotto off the coast,
# a few levels under the party after Tony.
ROUTE_18 = Theme(
    "route_18", "Route 18",
    MEADOW.palette,
    pool=(
        PoolEntry("fearow", 25, (44, 46)),
        PoolEntry("spearow", 15, (42, 44)),
        PoolEntry("raticate", 25, (44, 46)),
        PoolEntry("rattata", 10, (42, 44)),
        PoolEntry("pidgeotto", 25, (44, 46)),
    ),
    backdrop=MEADOW_BACKDROP,
)

# Routes 13-15, the coastal road from the Route 11 Gate (past the east
# Snorlax) down to Fuchsia City, as in Red/Blue: fences and flower beds by
# the sea (13), a wooded stretch (14), the bird keepers' road into Fuchsia
# (15). Gen 1's grass Pokémon, Venonat and Venomoth, and Pidgeotto.
ROUTE_13 = Theme(
    "route_13", "Route 13",
    MEADOW.palette,
    pool=(
        PoolEntry("gloom", 20, (42, 45)),
        PoolEntry("weepinbell", 20, (42, 45)),
        PoolEntry("venonat", 15, (42, 44)),
        PoolEntry("pidgeotto", 20, (43, 45)),
        PoolEntry("tentacool", 15, (42, 44)),
        PoolEntry("goldeen", 10, (42, 44)),
    ),
    backdrop=MEADOW_BACKDROP,
)

ROUTE_14 = Theme(
    "route_14", "Route 14",
    MEADOW.palette,
    pool=(
        PoolEntry("gloom", 20, (43, 46)),
        PoolEntry("weepinbell", 20, (43, 46)),
        PoolEntry("venomoth", 20, (44, 46)),
        PoolEntry("venonat", 15, (43, 45)),
        PoolEntry("pidgeotto", 25, (44, 46)),
    ),
    backdrop=FOREST.backdrop,
    far="forest.png",
)

ROUTE_15 = Theme(
    "route_15", "Route 15",
    MEADOW.palette,
    pool=(
        PoolEntry("gloom", 15, (44, 47)),
        PoolEntry("weepinbell", 15, (44, 47)),
        PoolEntry("venomoth", 20, (45, 47)),
        PoolEntry("pidgeotto", 25, (45, 47)),
        PoolEntry("fearow", 15, (45, 47)),
        PoolEntry("parasect", 10, (44, 46)),
    ),
    backdrop=MEADOW_BACKDROP,
)

# Water maps (`Theme.sea`, crossed with Surf: world/hms.py). Their
# Pokémon swim or sit on the rocks (Route 19's levels: a few under the
# party after the Marsh Badge).
SEA_BACKDROP = Backdrop(sky_top=(96, 164, 232), sky_bottom=(200, 230, 246),
                        hills=((150, 196, 220), (130, 180, 210)), field_far=(72, 152, 216),
                        field_near=(52, 128, 200), stripe=(90, 170, 228), shadow=(28, 72, 140))
SEA_POOL = (
    PoolEntry("tentacool", 35, (50, 53)),
    PoolEntry("tentacruel", 10, (52, 54)),
    PoolEntry("goldeen", 15, (50, 53)),
    PoolEntry("shellder", 10, (50, 53)),
    PoolEntry("staryu", 10, (50, 53)),
    PoolEntry("horsea", 10, (50, 53)),
    PoolEntry("seadra", 5, (52, 54)),
    PoolEntry("seaking", 5, (52, 54)),
)

# The open sea (Routes 19 and 20): sandy rock islands, the far sea and
# sky behind (`tileset._open_sea`).
SEA = Theme(
    "sea", "Sea Route",
    Palette(fill=(176, 150, 112), fill_dark=(142, 116, 84), fill_light=(204, 180, 140),
            top=(226, 206, 150), top_dark=(196, 172, 118), top_light=(244, 230, 186),
            platform=(150, 104, 64), platform_dark=(100, 66, 36), platform_light=(186, 140, 92)),
    pool=SEA_POOL,
    backdrop=SEA_BACKDROP,
    art="sea",
    decor="sea",
    sea=True,
)

# Route 20 (west of the Route 20 stop, to the Seafoam Islands): the same
# open sea, its Pokémon a little stronger than Route 19's.
ROUTE_20 = replace(SEA, key="route_20", name="Route 20", pool=tuple(
    replace(e, levels=(e.levels[0] + 2, e.levels[1] + 2)) for e in SEA_POOL))

# Route 20's west half (the Seafoam Islands to Cinnabar Island): the sea's
# Pokémon five levels up on Route 19's.
ROUTE_20_WEST = replace(SEA, key="route_20_west", name="Route 20", pool=tuple(
    replace(e, levels=(e.levels[0] + 5, e.levels[1] + 5)) for e in SEA_POOL))

# Route 21 (Cinnabar Island north to Pallet Town): the sea's Pokémon eight
# levels up on Route 19's, and on its grassy islands, as in Red/Blue,
# Tangela with Pidgeotto, Pidgeot and Raticate (`Theme.shore_pool`).
ROUTE_21 = replace(
    SEA, key="route_21", name="Route 21", decor="route_21",
    palette=replace(SEA.palette, top=(112, 176, 72), top_dark=(80, 140, 52), top_light=(156, 206, 104)),
    pool=tuple(replace(e, levels=(e.levels[0] + 8, e.levels[1] + 8)) for e in SEA_POOL),
    shore_pool=(
        PoolEntry("tangela", 40, (58, 61)),
        PoolEntry("pidgeotto", 25, (58, 61)),
        PoolEntry("raticate", 20, (59, 62)),
        PoolEntry("pidgeot", 15, (60, 62)),
    ))

# Cinnabar Island (a town: its pool is never met): the sandy shore, with the
# island's volcano painted behind it (`far/cinnabar.png`).
CINNABAR = replace(SEA, key="cinnabar", name="Cinnabar Island", far="cinnabar.png")

# The Seafoam Islands: ice caves under the sea's islands (Gen 1's Seel,
# Slowpoke, Krabby, Shellder and their evolutions, Zubat and Golbat),
# frosted rock, icicles and ice crystals (`tileset._ice`, `_icicle`), a
# painted far wall of icy pillars and battle backdrop (`seafoam.png`).
SEAFOAM = Theme(
    "seafoam", "Seafoam Islands",
    Palette(fill=(112, 140, 170), fill_dark=(78, 102, 132), fill_light=(150, 180, 206),
            top=(214, 232, 244), top_dark=(170, 200, 222), top_light=(244, 250, 255),
            platform=(132, 168, 198), platform_dark=(88, 118, 150), platform_light=(186, 214, 236)),
    pool=(
        PoolEntry("seel", 25, (53, 56)),
        PoolEntry("slowpoke", 15, (53, 56)),
        PoolEntry("krabby", 15, (53, 56)),
        PoolEntry("shellder", 10, (53, 56)),
        PoolEntry("zubat", 10, (53, 55)),
        PoolEntry("golbat", 10, (55, 57)),
        PoolEntry("dewgong", 5, (56, 58)),
        PoolEntry("slowbro", 5, (56, 58)),
        PoolEntry("kingler", 5, (56, 58)),
    ),
    backdrop=Backdrop(art="seafoam.png", sky_top=(20, 36, 64), sky_bottom=(70, 108, 150),
                      hills=((96, 130, 166), (84, 118, 154)),
                      field_far=(190, 216, 236), field_near=(160, 192, 220), stripe=(176, 206, 230),
                      shadow=(92, 120, 150)),
    group_sizes=((1, 45), (2, 40), (3, 15)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(10, 20, 40), sky_bottom=(44, 78, 118), far_rock=(30, 52, 84), near_rock=(52, 84, 122),
                  glow=((110, 170, 220), (220, 246, 255)), wall="seafoam.png", dim=60),
    doorway="doorway_cave",
    back_row_lift=0,
)

# A river through the meadow (Route 10, down to the Power Plant): grassy
# banks and islands, the meadow behind.
RIVER = replace(SEA, key="river", name="River", palette=MEADOW.palette, art="woods", decor="",
                water=((70, 150, 210), (28, 74, 132)))


# Rock Tunnel, from the Route 10 Pokémon Center to Lavender Town: pitch
# dark (Flash lights a circle around the player); Gen 1's Zubat, Geodude,
# Machop and Onix.
ROCK_TUNNEL = Theme(
    "rock_tunnel", "Rock Tunnel",
    Palette(fill=(84, 78, 72), fill_dark=(58, 54, 50), fill_light=(116, 108, 100),
            top=(138, 128, 116), top_dark=(104, 96, 88), top_light=(172, 162, 148),
            platform=(102, 94, 86), platform_dark=(66, 60, 56), platform_light=(140, 130, 120)),
    pool=(
        PoolEntry("zubat", 35, (30, 33)),
        PoolEntry("geodude", 30, (30, 33)),
        PoolEntry("machop", 20, (31, 33)),
        PoolEntry("onix", 15, (31, 34)),
    ),
    backdrop=Backdrop(art="rock_tunnel.png", sky_top=(18, 16, 16), sky_bottom=(54, 50, 46),
                      hills=((70, 64, 60), (62, 58, 54)), field_far=(120, 112, 104), field_near=(100, 94, 86),
                      stripe=(110, 102, 94), shadow=(60, 56, 52)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(10, 10, 12), sky_bottom=(36, 34, 32), far_rock=(30, 28, 26), near_rock=(46, 42, 40),
                  glow=None, wall="rock_tunnel.png", dim=30),
    doorway="doorway_cave",
    decor="mt_moon",
    dark=True,
)

# The Battle Tower's floors, by tier of five: built halls (flat floors), each
# grander than the last: marble halls, sky gardens, a storm spire, the
# celestial summit. Their pools are never met.
def _tower(key: str, name: str, palette: Palette, wall: str, look: CaveLook, backdrop: Backdrop) -> Theme:
    return Theme(key, name, palette, pool=(PoolEntry("pidgey", 1, (35, 35)),), backdrop=backdrop, ceiling=True,
                 art="cave", cave=look, doorway="", built=True)


TOWER_THEMES = (
    _tower("tower_1", "Battle Tower",
           Palette(fill=(196, 190, 176), fill_dark=(150, 144, 132), fill_light=(232, 228, 216),
                   top=(236, 230, 214), top_dark=(200, 190, 168), top_light=(252, 248, 236),
                   platform=(214, 180, 90), platform_dark=(150, 120, 50), platform_light=(244, 216, 130)),
           "tower_1.png", CaveLook(sky_top=(120, 116, 110), sky_bottom=(200, 196, 186), far_rock=(150, 146, 140),
                                   near_rock=(170, 166, 160), glow=None, wall="tower_1.png", dim=10,
                                   near_rocks=False),
           Backdrop(art="tower_1.png", sky_top=(200, 196, 186), sky_bottom=(236, 230, 214),
                    hills=((210, 204, 192), (200, 194, 182)), field_far=(232, 226, 210), field_near=(220, 214, 198),
                    stripe=(226, 220, 204), shadow=(180, 174, 160))),
    _tower("tower_2", "Battle Tower",
           Palette(fill=(150, 170, 140), fill_dark=(110, 130, 104), fill_light=(186, 204, 172),
                   top=(212, 222, 196), top_dark=(170, 186, 158), top_light=(236, 244, 222),
                   platform=(200, 160, 90), platform_dark=(140, 104, 50), platform_light=(232, 196, 128)),
           "tower_2.png", CaveLook(sky_top=(250, 200, 150), sky_bottom=(250, 230, 200), far_rock=(200, 180, 160),
                                   near_rock=(170, 160, 140), glow=None, wall="tower_2.png", dim=0,
                                   near_rocks=False),
           Backdrop(art="tower_2.png", sky_top=(250, 200, 150), sky_bottom=(250, 230, 200),
                    hills=((200, 210, 180), (190, 200, 170)), field_far=(212, 222, 196), field_near=(200, 210, 184),
                    stripe=(206, 216, 190), shadow=(160, 170, 150))),
    _tower("tower_3", "Battle Tower",
           Palette(fill=(70, 60, 96), fill_dark=(46, 40, 66), fill_light=(100, 88, 134),
                   top=(120, 108, 156), top_dark=(90, 80, 120), top_light=(150, 140, 190),
                   platform=(90, 200, 220), platform_dark=(40, 120, 150), platform_light=(160, 240, 250)),
           "tower_3.png", CaveLook(sky_top=(30, 20, 50), sky_bottom=(70, 50, 100), far_rock=(50, 40, 70),
                                   near_rock=(60, 50, 84), glow=((120, 220, 255), (220, 250, 255)),
                                   wall="tower_3.png", dim=10, near_rocks=False),
           Backdrop(art="tower_3.png", sky_top=(30, 20, 50), sky_bottom=(70, 50, 100),
                    hills=((60, 50, 90), (54, 44, 80)), field_far=(110, 100, 146), field_near=(96, 86, 130),
                    stripe=(104, 94, 140), shadow=(50, 40, 70))),
    _tower("tower_4", "Battle Tower",
           Palette(fill=(40, 36, 70), fill_dark=(24, 20, 46), fill_light=(66, 60, 106),
                   top=(210, 180, 90), top_dark=(160, 130, 60), top_light=(250, 226, 140),
                   platform=(230, 200, 110), platform_dark=(160, 130, 60), platform_light=(255, 240, 170)),
           "tower_4.png", CaveLook(sky_top=(10, 8, 30), sky_bottom=(40, 30, 80), far_rock=(30, 24, 60),
                                   near_rock=(40, 34, 70), glow=((255, 230, 150), (255, 250, 220)),
                                   wall="tower_4.png", dim=0, near_rocks=False),
           Backdrop(art="tower_4.png", sky_top=(10, 8, 30), sky_bottom=(40, 30, 80),
                    hills=((40, 34, 70), (34, 28, 60)), field_far=(80, 70, 120), field_near=(66, 58, 104),
                    stripe=(74, 64, 112), shadow=(30, 24, 56))),
    _tower("tower_5", "Battle Tower",
           Palette(fill=(28, 22, 26), fill_dark=(14, 10, 14), fill_light=(52, 44, 46),
                   top=(226, 186, 80), top_dark=(170, 130, 50), top_light=(255, 232, 150),
                   platform=(236, 196, 96), platform_dark=(170, 130, 50), platform_light=(255, 240, 170)),
           "tower_5.png", CaveLook(sky_top=(8, 6, 10), sky_bottom=(40, 30, 30), far_rock=(30, 24, 26),
                                   near_rock=(40, 32, 34), glow=((255, 220, 130), (255, 250, 220)),
                                   wall="tower_5.png", dim=0, near_rocks=False),
           Backdrop(art="tower_5.png", sky_top=(8, 6, 10), sky_bottom=(40, 30, 30),
                    hills=((40, 32, 34), (34, 26, 28)), field_far=(70, 60, 56), field_near=(58, 48, 46),
                    stripe=(64, 54, 50), shadow=(24, 18, 20))),
)

# The Celadon Gym: Erika's greenhouse, all glass and flowers (built: a flat
# floor of flagstones and moss, with trellis platforms).
CELADON_GYM = Theme(
    "celadon_gym", "Celadon Gym",
    Palette(fill=(104, 96, 84), fill_dark=(74, 68, 60), fill_light=(140, 132, 116),
            top=(112, 170, 90), top_dark=(80, 130, 64), top_light=(160, 210, 120),
            platform=(236, 236, 226), platform_dark=(160, 170, 160), platform_light=(255, 255, 250)),
    pool=(PoolEntry("oddish", 1, (34, 36)),),
    backdrop=Backdrop(art="celadon_gym.png", sky_top=(170, 214, 200), sky_bottom=(220, 240, 220),
                      hills=((150, 196, 140), (140, 186, 130)), field_far=(130, 180, 110), field_near=(110, 160, 96),
                      stripe=(120, 170, 104), shadow=(70, 110, 60)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(150, 200, 190), sky_bottom=(210, 236, 214), far_rock=(120, 160, 120),
                  near_rock=(110, 150, 110), glow=None, wall="celadon_gym.png", dim=20, near_rocks=False),
    doorway="",
    built=True,
)

# The Fuchsia Gym: Koga's ninja dojo (painted wall and backdrop): shoji
# screens, lanterns, weapon racks, a purple haze; a flat wooden floor
# (`puzzle` "ninja": invisible walls and poison vents, scenes/ninja.py).
FUCHSIA_GYM = Theme(
    "fuchsia_gym", "Fuchsia Gym",
    Palette(fill=(74, 54, 46), fill_dark=(50, 36, 32), fill_light=(104, 78, 64),
            top=(150, 112, 76), top_dark=(112, 82, 56), top_light=(186, 146, 104),
            platform=(120, 84, 120), platform_dark=(80, 54, 84), platform_light=(160, 120, 164)),
    pool=(PoolEntry("koffing", 1, (44, 46)),),
    backdrop=Backdrop(art="fuchsia_gym.png", sky_top=(46, 30, 60), sky_bottom=(96, 70, 110),
                      hills=((80, 60, 90), (72, 54, 82)), field_far=(150, 112, 76), field_near=(126, 92, 62),
                      stripe=(138, 102, 68), shadow=(70, 50, 40)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(40, 26, 56), sky_bottom=(90, 60, 110), far_rock=(60, 44, 70), near_rock=(70, 52, 80),
                  glow=None, wall="fuchsia_gym.png", dim=30, near_rocks=False),
    doorway="",
    built=True,
)

# The Saffron Gym: Sabrina's psychic hall (painted wall and backdrop),
# cut up by psychic barriers and warp pads (scenes/psychic_pads.py).
SAFFRON_GYM = Theme(
    "saffron_gym", "Saffron Gym",
    Palette(fill=(70, 46, 90), fill_dark=(48, 30, 64), fill_light=(98, 68, 124),
            top=(170, 120, 200), top_dark=(128, 86, 160), top_light=(210, 164, 236),
            platform=(200, 90, 170), platform_dark=(140, 56, 120), platform_light=(240, 140, 210)),
    pool=(PoolEntry("kadabra", 1, (50, 52)),),
    backdrop=Backdrop(art="saffron_gym.png", sky_top=(40, 24, 64), sky_bottom=(96, 60, 130),
                      hills=((80, 50, 110), (70, 44, 98)), field_far=(150, 110, 180), field_near=(124, 88, 156),
                      stripe=(136, 98, 168), shadow=(60, 40, 80)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(34, 20, 56), sky_bottom=(90, 56, 124), far_rock=(60, 40, 80), near_rock=(70, 46, 92),
                  glow=None, wall="saffron_gym.png", dim=20, near_rocks=False),
    doorway="",
    built=True,
)

# Saffron's Fighting Dojo (quest "fighting_dojo"): a wooden training hall
# (painted wall and backdrop), its black belts' bands and the Karate Master.
FIGHTING_DOJO = Theme(
    "fighting_dojo", "Fighting Dojo",
    Palette(fill=(110, 76, 48), fill_dark=(80, 54, 34), fill_light=(140, 100, 64),
            top=(200, 170, 110), top_dark=(160, 132, 84), top_light=(230, 204, 148),
            platform=(150, 60, 40), platform_dark=(100, 38, 26), platform_light=(196, 96, 66)),
    pool=(PoolEntry("machop", 1, (50, 52)),),
    backdrop=Backdrop(art="fighting_dojo.png", sky_top=(70, 46, 30), sky_bottom=(140, 100, 66),
                      hills=((110, 76, 48), (96, 66, 42)), field_far=(200, 170, 110), field_near=(170, 140, 90),
                      stripe=(184, 154, 100), shadow=(90, 62, 40)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(60, 40, 26), sky_bottom=(130, 92, 60), far_rock=(90, 62, 40), near_rock=(100, 70, 46),
                  glow=None, wall="fighting_dojo.png", dim=15, near_rocks=False),
    doorway="",
    built=True,
)

# Team Rocket's Hideout under the Celadon Game Corner: steel corridors
# (painted wall and backdrop): wall plates, R banners and consoles, a flat
# built floor. No wild Pokémon: only Rockets.
ROCKET_HIDEOUT = Theme(
    "rocket_hideout", "Rocket Hideout",
    Palette(fill=(70, 72, 82), fill_dark=(46, 48, 56), fill_light=(100, 104, 116),
            top=(132, 136, 148), top_dark=(98, 102, 114), top_light=(170, 174, 186),
            platform=(150, 60, 60), platform_dark=(96, 36, 40), platform_light=(200, 96, 90)),
    pool=(PoolEntry("koffing", 1, (36, 38)),),
    backdrop=Backdrop(art="rocket_hideout.png", sky_top=(30, 30, 38), sky_bottom=(62, 62, 74), hills=((52, 52, 62), (46, 46, 56)),
                      field_far=(104, 106, 118), field_near=(84, 86, 98), stripe=(96, 98, 110),
                      shadow=(54, 56, 66)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(26, 26, 34), sky_bottom=(56, 56, 68), far_rock=(40, 40, 50), near_rock=(30, 30, 38),
                  glow=None, wall="rocket_hideout.png", dim=25, near_rocks=False),
    doorway="",
    built=True,
)

# Silph Co.'s tower in Saffron City, taken over by Team Rocket (quest
# "silph_co"): office floors (painted wall and backdrop); no wild Pokémon,
# only Rockets' bands.
SILPH_CO = Theme(
    "silph_co", "Silph Co.",
    Palette(fill=(86, 92, 108), fill_dark=(60, 64, 78), fill_light=(118, 126, 146),
            top=(150, 160, 180), top_dark=(112, 120, 140), top_light=(190, 198, 214),
            platform=(70, 110, 160), platform_dark=(44, 72, 110), platform_light=(110, 150, 200)),
    pool=(PoolEntry("koffing", 1, (48, 50)),),
    backdrop=Backdrop(art="silph_co.png", sky_top=(40, 46, 62), sky_bottom=(80, 88, 108), hills=((60, 66, 82), (54, 60, 76)),
                      field_far=(116, 124, 142), field_near=(96, 104, 122), stripe=(106, 114, 132),
                      shadow=(60, 64, 78)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(34, 38, 52), sky_bottom=(70, 78, 96), far_rock=(50, 56, 70), near_rock=(40, 44, 56),
                  glow=None, wall="silph_co.png", dim=15, near_rocks=False),
    doorway="",
    built=True,
)

# Cinnabar Island's Pokémon Mansion: a burnt-out house of scientists,
# charred panelling and ash (painted wall and backdrop). Red/Blue's Mansion
# Pokémon: Grimer, Koffing and their evolutions, the Fire Pokémon that
# moved in after the fire (Vulpix, Ponyta, Growlithe, Magmar), Raticate.
POKEMON_MANSION = Theme(
    "pokemon_mansion", "Pokémon Mansion",
    Palette(fill=(84, 62, 52), fill_dark=(58, 42, 36), fill_light=(112, 84, 70),
            top=(140, 108, 84), top_dark=(104, 78, 60), top_light=(176, 140, 110),
            platform=(96, 64, 44), platform_dark=(62, 40, 28), platform_light=(132, 92, 64)),
    pool=(
        PoolEntry("grimer", 18, (57, 60)),
        PoolEntry("koffing", 18, (57, 60)),
        PoolEntry("vulpix", 14, (57, 60)),
        PoolEntry("ponyta", 14, (57, 60)),
        PoolEntry("growlithe", 10, (57, 60)),
        PoolEntry("raticate", 8, (58, 60)),
        PoolEntry("muk", 6, (59, 61)),
        PoolEntry("weezing", 6, (59, 61)),
        PoolEntry("magmar", 6, (59, 61)),
    ),
    group_sizes=((1, 45), (2, 40), (3, 15)),
    backdrop=Backdrop(art="pokemon_mansion.png", sky_top=(40, 26, 22), sky_bottom=(86, 58, 46),
                      hills=((62, 44, 36), (56, 40, 32)),
                      field_far=(124, 94, 74), field_near=(104, 78, 60), stripe=(114, 86, 66),
                      shadow=(58, 42, 36)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(36, 24, 20), sky_bottom=(78, 54, 44), far_rock=(56, 40, 34), near_rock=(44, 32, 28),
                  glow=None, wall="pokemon_mansion.png", dim=25, near_rocks=False),
    doorway="",
    built=True,
)

# The Cinnabar Gym (quest "volcano_badge"): Blaine's hall inside the
# volcano, basalt and lava (painted wall and backdrop), with his quiz
# machines on the walk (scenes/quiz.py).
CINNABAR_GYM = Theme(
    "cinnabar_gym", "Cinnabar Gym",
    Palette(fill=(70, 40, 34), fill_dark=(46, 26, 22), fill_light=(100, 58, 46),
            top=(120, 84, 70), top_dark=(90, 60, 50), top_light=(160, 112, 88),
            platform=(180, 80, 40), platform_dark=(120, 48, 24), platform_light=(230, 130, 60)),
    pool=(PoolEntry("growlithe", 1, (60, 62)),),
    backdrop=Backdrop(art="cinnabar_gym.png", sky_top=(40, 16, 12), sky_bottom=(110, 40, 20),
                      hills=((70, 30, 20), (60, 26, 18)), field_far=(110, 70, 56), field_near=(90, 56, 44),
                      stripe=(100, 62, 50), shadow=(50, 26, 20)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(36, 14, 10), sky_bottom=(100, 38, 20), far_rock=(60, 28, 20), near_rock=(70, 34, 24),
                  glow=None, wall="cinnabar_gym.png", dim=20, near_rocks=False),
    doorway="",
    built=True,
)

# The Viridian Gym (quest "earth_badge"): the last gym, Team Rocket's
# Boss's: sandstone halls hung with dark red banners (painted wall and
# backdrop), its floor a maze of spinner pads (world/spinners.py).
VIRIDIAN_GYM = Theme(
    "viridian_gym", "Viridian Gym",
    Palette(fill=(88, 66, 48), fill_dark=(60, 44, 32), fill_light=(120, 92, 66),
            top=(150, 120, 86), top_dark=(116, 90, 64), top_light=(186, 156, 116),
            platform=(120, 46, 46), platform_dark=(78, 28, 30), platform_light=(170, 80, 70)),
    pool=(PoolEntry("dugtrio", 1, (62, 64)),),
    backdrop=Backdrop(art="viridian_gym.png", sky_top=(34, 24, 18), sky_bottom=(84, 60, 40),
                      hills=((70, 50, 34), (60, 44, 30)), field_far=(140, 110, 78), field_near=(118, 90, 62),
                      stripe=(128, 100, 70), shadow=(70, 52, 36)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(30, 22, 16), sky_bottom=(70, 50, 34), far_rock=(52, 38, 28), near_rock=(44, 32, 24),
                  glow=None, wall="viridian_gym.png", dim=25, near_rocks=False),
    doorway="",
    built=True,
)

# Lavender Town's Pokémon Tower: a hall of graves, seven floors high: dim
# violet stone, candles and gravestones (painted wall and backdrop). Its
# ghosts (Gastly, Haunter) and the Cubone that mourn there.
POKEMON_TOWER = Theme(
    "pokemon_tower", "Pokémon Tower",
    Palette(fill=(72, 62, 86), fill_dark=(48, 40, 60), fill_light=(100, 88, 118),
            top=(132, 120, 150), top_dark=(100, 90, 118), top_light=(168, 156, 186),
            platform=(110, 96, 130), platform_dark=(70, 60, 88), platform_light=(150, 136, 170)),
    pool=(
        PoolEntry("gastly", 50, (37, 40)),
        PoolEntry("haunter", 20, (39, 41)),
        PoolEntry("cubone", 30, (37, 40)),
    ),
    backdrop=Backdrop(art="pokemon_tower.png", sky_top=(26, 20, 36), sky_bottom=(58, 46, 76), hills=((44, 36, 58), (40, 32, 52)),
                      field_far=(96, 86, 112), field_near=(78, 68, 94), stripe=(88, 78, 104),
                      shadow=(46, 38, 58)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(22, 16, 32), sky_bottom=(52, 42, 70), far_rock=(38, 30, 52), near_rock=(30, 24, 42),
                  glow=None, wall="pokemon_tower.png", dim=15, near_rocks=False),
    doorway="",
    built=True,
)

# Route 2's north end, between Diglett's Cave and Pewter City: a short walk
# (no wild Pokémon: its Gen 1 ones are far below the party by now).
ROUTE_2 = Theme(
    "route_2", "Route 2",
    MEADOW.palette,
    pool=(PoolEntry("pidgey", 1, (5, 7)),),
    backdrop=MEADOW_BACKDROP,
)

# Diglett's Cave: a long tunnel dug by Diglett, from Route 11 to Route 2
# (soft brown earth, roots overhead). Diglett and, deeper in, Dugtrio.
DIGLETTS_CAVE = Theme(
    "digletts_cave", "Diglett's Cave",
    Palette(fill=(104, 76, 54), fill_dark=(74, 52, 36), fill_light=(140, 104, 74),
            top=(150, 112, 78), top_dark=(116, 84, 58), top_light=(186, 146, 104),
            platform=(120, 88, 60), platform_dark=(80, 58, 38), platform_light=(160, 122, 86)),
    pool=(
        PoolEntry("diglett", 70, (26, 29)),
        PoolEntry("dugtrio", 30, (28, 31)),
    ),
    backdrop=Backdrop(art="digletts_cave.png", sky_top=(44, 32, 24), sky_bottom=(92, 68, 50),
                      hills=((102, 76, 56), (92, 68, 50)), field_far=(150, 114, 82), field_near=(130, 98, 70),
                      stripe=(140, 106, 76), shadow=(90, 66, 46)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(30, 22, 16), sky_bottom=(70, 52, 38), far_rock=(56, 42, 30), near_rock=(76, 56, 40),
                  glow=((150, 110, 60), (255, 220, 150)), wall="digletts_cave.png", dim=50),
    doorway="doorway_cave",
)

# The S.S. Anne: a luxury liner's corridors (polished planks, a painted
# wall of portholes and brass). No wild Pokémon live aboard: its pool is
# never met (`Route.wild`).
SS_ANNE = Theme(
    "ss_anne", "S.S. Anne",
    Palette(fill=(110, 72, 44), fill_dark=(78, 50, 30), fill_light=(146, 98, 60),
            top=(176, 120, 72), top_dark=(138, 92, 54), top_light=(210, 154, 96),
            platform=(150, 104, 60), platform_dark=(98, 66, 38), platform_light=(196, 146, 88)),
    pool=(PoolEntry("tentacool", 1, (24, 26)),),
    backdrop=Backdrop(art="ss_anne.png", sky_top=(220, 206, 180), sky_bottom=(200, 186, 160),
                      hills=((120, 80, 50), (110, 74, 46)), field_far=(170, 116, 70), field_near=(150, 100, 60),
                      stripe=(160, 108, 66), shadow=(100, 66, 40)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(60, 44, 30), sky_bottom=(110, 84, 60), far_rock=(80, 60, 44), near_rock=(96, 70, 50),
                  glow=None, wall="ss_anne.png", dim=40, near_rocks=False),
    doorway="",
    built=True,
)

# The Vermilion Gym: Lt. Surge's army-style hall of steel (flat floors,
# a painted wall of hazard stripes and pylons). Its pool is never met.
VERMILION_GYM = Theme(
    "vermilion_gym", "Vermilion Gym",
    Palette(fill=(92, 96, 100), fill_dark=(62, 66, 70), fill_light=(130, 136, 140),
            top=(168, 172, 160), top_dark=(126, 130, 120), top_light=(210, 214, 196),
            platform=(200, 170, 60), platform_dark=(120, 100, 30), platform_light=(240, 214, 100)),
    pool=(PoolEntry("voltorb", 1, (25, 27)),),
    backdrop=Backdrop(art="vermilion_gym.png", sky_top=(80, 86, 70), sky_bottom=(120, 126, 104),
                      hills=((96, 100, 84), (90, 94, 78)), field_far=(150, 154, 150), field_near=(130, 134, 130),
                      stripe=(140, 144, 140), shadow=(80, 84, 80)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(40, 44, 36), sky_bottom=(80, 86, 70), far_rock=(60, 64, 56), near_rock=(76, 80, 70),
                  glow=None, wall="vermilion_gym.png", dim=50, near_rocks=False),
    doorway="",
    built=True,
)

# The Pewter Gym: an indoor rock hall (drawn in code). Its pool is never
# met: gyms have only their trainers (`Route.wild`).
PEWTER_GYM = Theme(
    "pewter_gym", "Pewter Gym",
    Palette(fill=(112, 92, 72), fill_dark=(84, 68, 54), fill_light=(150, 126, 100),
            top=(176, 156, 120), top_dark=(140, 120, 92), top_light=(208, 190, 152),
            platform=(128, 104, 80), platform_dark=(84, 68, 54), platform_light=(170, 144, 112)),
    pool=(PoolEntry("geodude", 1, (10, 12)),),
    backdrop=Backdrop(art="pewter_gym.png", sky_top=(58, 46, 40), sky_bottom=(96, 80, 66),
                      hills=((110, 92, 76), (98, 82, 68)),
                      field_far=(168, 146, 110), field_near=(146, 124, 92), stripe=(158, 136, 100),
                      shadow=(96, 80, 60)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(34, 26, 24), sky_bottom=(70, 56, 46), far_rock=(56, 44, 38), near_rock=(84, 68, 56),
                  glow=None, wall="pewter_gym.png", near_rocks=False),
    doorway="",
)

# The Cerulean Gym: an indoor pool hall (drawn in code, with a painted
# far wall). Like the Pewter Gym, its pool is never met.
CERULEAN_GYM = Theme(
    "cerulean_gym", "Cerulean Gym",
    Palette(fill=(70, 96, 140), fill_dark=(50, 70, 108), fill_light=(110, 140, 184),
            top=(206, 222, 236), top_dark=(160, 184, 210), top_light=(240, 248, 255),
            platform=(96, 150, 200), platform_dark=(60, 100, 150), platform_light=(160, 200, 236)),
    pool=(PoolEntry("goldeen", 1, (17, 19)),),
    backdrop=Backdrop(art="cerulean_gym.png", sky_top=(60, 110, 170), sky_bottom=(120, 170, 220),
                      hills=((90, 140, 190), (80, 128, 176)),
                      field_far=(200, 216, 232), field_near=(176, 196, 218), stripe=(188, 206, 226),
                      shadow=(110, 130, 160)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(30, 50, 80), sky_bottom=(60, 96, 140), far_rock=(50, 76, 110), near_rock=(70, 100, 140),
                  glow=None, wall="cerulean_gym.png", near_rocks=False, dim=70),
    doorway="",
)

# Mt. Moon: a grey-violet cave with faint moonstone glints; its Red/Blue
# Pokémon, a few levels up (the party comes in around Lv18).
MT_MOON = Theme(
    "mt_moon", "Mt. Moon",
    Palette(fill=(88, 82, 100), fill_dark=(64, 60, 76), fill_light=(120, 114, 136),
            top=(150, 144, 164), top_dark=(116, 110, 130), top_light=(186, 180, 200),
            platform=(110, 104, 124), platform_dark=(72, 68, 84), platform_light=(150, 144, 166)),
    pool=(
        PoolEntry("zubat", 45, (14, 18)),
        PoolEntry("geodude", 30, (14, 17)),
        PoolEntry("paras", 18, (15, 19)),
        PoolEntry("clefairy", 7, (15, 19)),
    ),
    backdrop=Backdrop(art="mt_moon.png", sky_top=(22, 20, 34), sky_bottom=(58, 54, 76),
                      hills=((74, 70, 92), (66, 62, 82)),
                      field_far=(132, 126, 146), field_near=(110, 104, 124), stripe=(120, 114, 134),
                      shadow=(70, 66, 82)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(14, 12, 24), sky_bottom=(42, 38, 58), far_rock=(30, 28, 44), near_rock=(48, 44, 64),
                  glow=((90, 80, 140), (210, 200, 255)), wall="mt_moon.png"),
    doorway="doorway_cave",
)

THEMES = {t.key: t for t in (MEADOW, ROUTE_22, FOREST, ROUTE_3, PEWTER_GYM, MT_MOON)}
