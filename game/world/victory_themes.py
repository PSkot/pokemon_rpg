"""The looks of the road to the Pokémon League (world/victory_road.py):
Route 23 and Victory Road's rooms, each its own theme (`Room.theme`)."""

from dataclasses import replace

from .themes import ROCK_TUNNEL, ROUTE_3, CaveLook, Palette, PoolEntry, Theme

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
        PoolEntry("golbat", 30, (62, 65)),
        PoolEntry("graveler", 20, (62, 65)),
        PoolEntry("machoke", 20, (62, 65)),
        PoolEntry("onix", 15, (63, 65)),
        PoolEntry("marowak", 15, (63, 65)),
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
