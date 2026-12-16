"""The looks of the road to the Pokémon League (world/victory_road.py):
Route 23 and Victory Road's rooms, each its own theme (`Room.theme`)."""

from dataclasses import replace

from .themes import DIGLETTS_CAVE, ROCK_TUNNEL, ROUTE_3, SEAFOAM, CaveLook, Palette, PoolEntry, Theme

# Route 23: the dry, rugged road from Viridian City north to the Pokémon
# League Gate (Route 3's hills), with Red/Blue's Route 23 Pokémon, fully grown.
ROUTE_23 = replace(ROUTE_3, key="route_23", name="Route 23", pool=(
    PoolEntry("fearow", 25, (60, 63)),
    PoolEntry("arbok", 20, (60, 63)),
    PoolEntry("sandslash", 20, (60, 63)),
    PoolEntry("primeape", 20, (61, 63)),
    PoolEntry("spearow", 15, (58, 60)),
))

# Victory Road's Lightless Hollow: pitch dark (Flash lights a circle round
# the player); cold violet rock and faint lavender crystal, the replicas'
# glow showing through the dark. Red/Blue's Victory Road Pokémon.
VICTORY_DARK = Theme(
    "victory_dark", "Lightless Hollow",
    Palette(fill=(64, 58, 78), fill_dark=(42, 38, 54), fill_light=(92, 84, 110),
            top=(116, 106, 136), top_dark=(86, 78, 104), top_light=(150, 140, 176),
            platform=(84, 76, 102), platform_dark=(54, 48, 68), platform_light=(122, 112, 146)),
    pool=(
        PoolEntry("golbat", 30, (62, 64)),
        PoolEntry("graveler", 20, (62, 64)),
        PoolEntry("machoke", 20, (62, 64)),
        PoolEntry("onix", 15, (63, 64)),
        PoolEntry("marowak", 15, (63, 64)),
    ),
    backdrop=replace(ROCK_TUNNEL.backdrop, sky_top=(14, 10, 22), sky_bottom=(44, 36, 60), shadow=(40, 34, 52)),
    group_sizes=((1, 40), (2, 45), (3, 15)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(8, 6, 14), sky_bottom=(34, 28, 48), far_rock=(26, 22, 36), near_rock=(40, 34, 54),
                  glow=((120, 90, 180), (210, 180, 255)), wall="rock_tunnel.png", dim=40),
    doorway="doorway_cave",
    decor="mt_moon",
    dark=True,
)

# Victory Road's Rockfall Gallery (the Strength room): a crumbling cavern of
# warm, cracked sandstone, lit, hazy with dust; rocks break off its ceiling
# (scenes/rockfall.py). Red/Blue's Victory Road Pokémon, the rock-hard ones.
VICTORY_ROCKFALL = Theme(
    "victory_rockfall", "Rockfall Gallery",
    Palette(fill=(112, 82, 58), fill_dark=(80, 56, 38), fill_light=(150, 114, 80),
            top=(170, 134, 94), top_dark=(132, 100, 68), top_light=(206, 172, 124),
            platform=(128, 96, 66), platform_dark=(86, 62, 42), platform_light=(170, 132, 92)),
    pool=(
        PoolEntry("graveler", 25, (63, 65)),
        PoolEntry("machoke", 25, (63, 65)),
        PoolEntry("onix", 20, (64, 65)),
        PoolEntry("primeape", 15, (63, 65)),
        PoolEntry("marowak", 15, (64, 65)),
    ),
    backdrop=replace(DIGLETTS_CAVE.backdrop, art="victory_rockfall.png", sky_top=(56, 38, 24), sky_bottom=(120, 88, 58)),
    group_sizes=((1, 35), (2, 45), (3, 20)),
    ceiling=True,
    art="cave",
    cave=replace(DIGLETTS_CAVE.cave, sky_top=(40, 28, 18), sky_bottom=(96, 70, 46), wall="victory_rockfall.png", dim=20),
    doorway="doorway_cave",    decor="digletts_cave",
)

# Victory Road's Thornwood Hollow (the Cut room): a cave the replicas'
# thorns have overgrown, dank moss-green rock under hanging thorny vines
# budding violet; walls of thorns bar the way (scenes/thorns.py).
VICTORY_THORNS = Theme(
    "victory_thorns", "Thornwood Hollow",
    Palette(fill=(62, 74, 50), fill_dark=(40, 50, 34), fill_light=(88, 104, 68),
            top=(96, 120, 64), top_dark=(70, 90, 46), top_light=(130, 158, 88),
            platform=(80, 92, 58), platform_dark=(52, 62, 38), platform_light=(112, 128, 80)),
    pool=(
        PoolEntry("venomoth", 25, (64, 65)),
        PoolEntry("parasect", 20, (64, 65)),
        PoolEntry("gloom", 20, (64, 65)),
        PoolEntry("weepinbell", 20, (64, 65)),
        PoolEntry("golbat", 15, (64, 65)),
    ),
    backdrop=replace(DIGLETTS_CAVE.backdrop, art="victory_thorns.png", sky_top=(20, 30, 20), sky_bottom=(58, 76, 48),
                     hills=((60, 76, 48), (52, 66, 42)), field_far=(96, 118, 70), field_near=(80, 100, 58),
                     stripe=(88, 108, 64), shadow=(48, 60, 36)),
    group_sizes=((1, 35), (2, 45), (3, 20)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(14, 22, 16), sky_bottom=(40, 56, 36), far_rock=(30, 42, 28), near_rock=(44, 58, 38),
                  glow=((130, 80, 180), (210, 160, 255)), wall="victory_thorns.png", dim=35),
    doorway="doorway_cave",
    decor="victory_thorns",
)

# Victory Road's Undertow Grotto (the Surf room): a flooded cave, dark
# slate-blue rock over deep teal water with a violet sheen, crossed by Surf;
# its water runs back towards the way in and surges roll through it
# (scenes/undertow.py).
VICTORY_UNDERTOW = Theme(
    "victory_undertow", "Undertow Grotto",
    Palette(fill=(58, 70, 88), fill_dark=(38, 46, 60), fill_light=(84, 100, 122),
            top=(104, 124, 146), top_dark=(76, 94, 114), top_light=(140, 162, 184),
            platform=(72, 86, 106), platform_dark=(46, 56, 70), platform_light=(108, 126, 150)),
    pool=(
        PoolEntry("tentacruel", 25, (64, 66)),
        PoolEntry("golduck", 20, (64, 66)),
        PoolEntry("seaking", 20, (64, 65)),
        PoolEntry("dewgong", 15, (65, 66)),
        PoolEntry("golbat", 20, (64, 65)),
    ),
    backdrop=replace(SEAFOAM.backdrop, art="victory_undertow.png", sky_top=(14, 24, 40), sky_bottom=(44, 70, 100)),
    group_sizes=((1, 35), (2, 45), (3, 20)),
    ceiling=True,
    art="cave",
    cave=CaveLook(sky_top=(8, 16, 28), sky_bottom=(30, 52, 76), far_rock=(22, 36, 54), near_rock=(34, 52, 74),
                  glow=((120, 90, 190), (200, 180, 255)), wall="victory_undertow.png", dim=35),
    doorway="doorway_cave",
    decor="seafoam",
    sea=True,
    water=((50, 120, 150), (16, 44, 76)),
    back_row_lift=0,
)

# Victory Road's Windswept Chasm (the Fly room): a broken ridge high in the
# mountain, open to the sky, pale wind-scoured rock over gaps too wide to
# jump; gusts blow through it (scenes/chasm.py).
VICTORY_CHASM = Theme(
    "victory_chasm", "Windswept Chasm",
    Palette(fill=(118, 112, 116), fill_dark=(86, 80, 86), fill_light=(152, 146, 150),
            top=(180, 176, 172), top_dark=(146, 140, 138), top_light=(212, 208, 202),
            platform=(132, 124, 126), platform_dark=(92, 86, 90), platform_light=(170, 162, 164)),
    pool=(
        PoolEntry("fearow", 30, (65, 66)),
        PoolEntry("golbat", 25, (65, 66)),
        PoolEntry("pidgeot", 20, (65, 66)),
        PoolEntry("venomoth", 15, (65, 66)),
        PoolEntry("aerodactyl", 10, (66, 66)),
    ),
    backdrop=replace(SEAFOAM.backdrop, art="victory_chasm.png", sky_top=(24, 30, 44), sky_bottom=(70, 84, 104),
                     shadow=(40, 48, 62)),
    group_sizes=((1, 35), (2, 45), (3, 20)),
    art="cave",
    cave=CaveLook(sky_top=(70, 110, 170), sky_bottom=(186, 208, 232), far_rock=(118, 128, 150),
                  near_rock=(92, 100, 122), glow=((150, 120, 210), (230, 210, 255)),
                  wall="victory_chasm.png", dim=35),
    doorway="doorway_cave",
    decor="mt_moon",
)

# Victory Road's Blackthorn Warren (the first mixed room: Flash and Cut): the
# Thornwood's thorns grown on into the dark, pitch black but for Flash's light
# and the violet buds; walls of thorns to Cut (scenes/thorns.py).
VICTORY_BLACKTHORN = replace(
    VICTORY_THORNS, key="victory_blackthorn", name="Blackthorn Warren",
    palette=Palette(fill=(44, 46, 48), fill_dark=(28, 30, 32), fill_light=(66, 70, 70),
                    top=(70, 88, 62), top_dark=(50, 64, 44), top_light=(98, 120, 84),
                    platform=(58, 62, 56), platform_dark=(36, 40, 36), platform_light=(84, 92, 78)),
    pool=(
        PoolEntry("haunter", 25, (65, 67)),
        PoolEntry("venomoth", 20, (65, 67)),
        PoolEntry("parasect", 20, (65, 67)),
        PoolEntry("golbat", 20, (65, 67)),
        PoolEntry("gloom", 15, (65, 66)),
    ),
    backdrop=replace(VICTORY_THORNS.backdrop, art="victory_blackthorn.png", sky_top=(8, 10, 8),
                     sky_bottom=(30, 36, 28), shadow=(26, 30, 24)),
    cave=replace(VICTORY_THORNS.cave, sky_top=(6, 8, 8), sky_bottom=(22, 28, 22), dim=55),
    dark=True,
)

# Victory Road's Drowned Quarry (the second mixed room: Strength and Surf):
# a sandstone quarry the sea has broken into, warm cracked rock over murky
# green water; rocks break off its ceiling into the water (scenes/rockfall.py)
# while its current runs back and surges roll through (scenes/undertow.py).
VICTORY_QUARRY = replace(
    VICTORY_UNDERTOW, key="victory_quarry", name="Drowned Quarry",
    palette=VICTORY_ROCKFALL.palette,
    pool=(
        PoolEntry("kabutops", 20, (66, 67)),
        PoolEntry("omastar", 20, (66, 67)),
        PoolEntry("golduck", 20, (66, 67)),
        PoolEntry("kingler", 20, (66, 67)),
        PoolEntry("tentacruel", 20, (66, 67)),
    ),
    backdrop=replace(VICTORY_UNDERTOW.backdrop, art="victory_quarry.png", sky_top=(40, 30, 20),
                     sky_bottom=(96, 80, 58), shadow=(70, 52, 34)),
    cave=replace(VICTORY_ROCKFALL.cave, wall="victory_quarry.png", dim=30),
    decor="digletts_cave",
    water=((70, 120, 110), (24, 52, 50)),
)

# Victory Road's Starless Rift (the last mixed room: Fly and Flash): the
# broken ridge again, high up in a night with no stars, pitch dark but for
# Flash's light, the gaps' lips and the motes on their updraft glowing
# faintly (scenes/chasm.py).
VICTORY_RIFT = replace(
    VICTORY_CHASM, key="victory_rift", name="Starless Rift",
    palette=Palette(fill=(70, 66, 84), fill_dark=(48, 44, 60), fill_light=(96, 92, 114),
                    top=(118, 112, 140), top_dark=(90, 84, 110), top_light=(150, 144, 176),
                    platform=(84, 80, 102), platform_dark=(56, 52, 70), platform_light=(116, 110, 140)),
    pool=(
        PoolEntry("golbat", 25, (66, 67)),
        PoolEntry("haunter", 25, (66, 67)),
        PoolEntry("fearow", 20, (66, 67)),
        PoolEntry("venomoth", 15, (66, 67)),
        PoolEntry("aerodactyl", 15, (67, 67)),
    ),
    backdrop=replace(VICTORY_CHASM.backdrop, art="victory_rift.png", sky_top=(6, 6, 16),
                     sky_bottom=(26, 24, 46), shadow=(30, 26, 44)),
    cave=replace(VICTORY_CHASM.cave, sky_top=(6, 6, 16), sky_bottom=(26, 24, 46), dim=60),
    dark=True,
)

# Victory Road's last room, the Crystal Heart (all five specials; one
# stretch per puzzle: scenes/gauntlet.py): a vast cavern of glowing crystal
# at the mountain's core, pitch dark, a basin of black water half-way.
VICTORY_CRYSTAL = replace(
    VICTORY_DARK, key="victory_crystal", name="Crystal Heart",
    palette=Palette(fill=(56, 48, 82), fill_dark=(36, 30, 56), fill_light=(84, 74, 118),
                    top=(126, 140, 196), top_dark=(92, 100, 150), top_light=(176, 200, 240),
                    platform=(78, 70, 112), platform_dark=(48, 42, 74), platform_light=(120, 112, 168)),
    pool=(
        PoolEntry("haunter", 20, (66, 67)),
        PoolEntry("golbat", 20, (66, 67)),
        PoolEntry("golem", 15, (66, 67)),
        PoolEntry("electrode", 15, (66, 67)),
        PoolEntry("kabutops", 15, (66, 67)),
        PoolEntry("venomoth", 15, (66, 67)),
    ),
    backdrop=replace(VICTORY_DARK.backdrop, art="victory_crystal.png", sky_top=(10, 8, 24),
                     sky_bottom=(40, 32, 70), shadow=(30, 24, 52)),
    cave=replace(VICTORY_DARK.cave, wall="victory_crystal.png", dim=45, glow=((110, 150, 230), (200, 220, 255))),
    water=((60, 90, 160), (14, 18, 50)),
)
