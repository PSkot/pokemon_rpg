"""A quick headless check that the game still runs: run it after a change.

    .venv/bin/python tools/check.py           # everything (about a minute)
    .venv/bin/python tools/check.py --quick   # skips the slow parts (every move's effect, full battles)
    .venv/bin/python tools/check.py places quests   # only those sections

Sections:

- imports: every module in game/ imports;
- places: every town, route, gym, dungeon, trial and recruitment ground
  (dev Teleport's list) and a Safari visit loads, runs and draws; on
  maps the player walks right (and jumps) for a few seconds;
- quests: every quest restarts, steps forward to done, back, and resets;
- saves: a game saves and loads back the same (into a temp folder);
- items: random gear at every rarity and slot rolls; medicine and key items add;
- moves: every move is used in a battle scene (its effect too), drawn;
- battles: a few battles played out round by round to a win or a loss;
- safari: every Safari minigame plays to the end;
- puzzles: the Saffron Gym's warp pads always lead through to the arena;
  Strength's boulders push off their ladders (and don't without it), and
  can be jumped over either way;
- packs: running from a pack puts the player back where they came from;
  a Repel lets the player through weaker wild packs;
- swaps: each swap quest plays through, and nobody's gear is lost;
- clones: a replica's Blackout, Avalanche and Skyfall answered, missed and
  unanswerable, and the Clone Lab's teams.

Prints one line per section and every failure with its traceback; exits
non-zero if anything failed.
"""

from __future__ import annotations

import importlib
import os
import pkgutil
import random
import sys
import tempfile
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

pygame.init()
from game import settings  # noqa: E402

WINDOW = pygame.display.set_mode(settings.WINDOW_SIZE)
CANVAS = pygame.Surface(settings.LOGICAL_SIZE)
DT = 1 / 30

failures: list[str] = []


def fail(what: str) -> None:
    failures.append(what)
    print(f"  FAIL {what}")
    traceback.print_exc(limit=6)


def frame(scene) -> None:
    scene.draw(CANVAS)
    pygame.transform.scale(CANVAS, settings.WINDOW_SIZE, WINDOW)
    scene.draw_overlay(WINDOW)


def new_game():
    from game.mechanics.pokemon import Monster
    from game.world.progress import Game
    g = Game.new("charmander")
    g.party = [Monster.create("charizard", 50), Monster.create("pikachu", 45)]
    g.slots = 2
    g.bag.money = 50_000
    return g


# --------------------------------------------------------------- sections

def check_imports() -> int:
    import game
    n = 0
    for info in pkgutil.walk_packages(game.__path__, "game."):
        if info.name == "game.main" or info.name.endswith("__main__"):
            continue
        try:
            importlib.import_module(info.name)
            n += 1
        except Exception:
            fail(f"import {info.name}")
    return n


class _Held:
    """Keys held (for touch.pressed): the right arrow, and Space now and then."""

    def __init__(self):
        self.t = 0

    def __getitem__(self, key):
        return key == pygame.K_RIGHT or (key == pygame.K_SPACE and self.t % 40 < 10)


def check_places() -> int:
    from game.dev import DEV
    from game.engine import touch
    from game.scenes import dev_menu
    held = _Held()
    real = touch.pressed
    touch.pressed = lambda: held
    DEV.skip = DEV.enabled = True  # (walk through packs: no battles start)
    try:
        dests = dev_menu.destinations()
        for value, *_ in dests:
            try:
                scene = dev_menu.teleport(new_game(), value)
                level = getattr(scene, "level", None)
                assert level is None or level.width >= settings.LOGICAL_SIZE[0], \
                    f"{value}: the map ({level.width}px) is narrower than the screen"
                for i in range(90):  # 3 seconds
                    held.t = i
                    scene.update(DT)
                    if scene.next_scene:  # (a doorway or battle: that's fine)
                        break
                frame(scene)
            except Exception:
                fail(f"place {value}")
    finally:
        touch.pressed = real
        DEV.skip = DEV.enabled = False
    return len(dests)


def check_quests() -> int:
    from game.world import quests
    g = new_game()
    for key, q in quests.QUESTS.items():
        try:
            quests.restart(g, key)
            for _ in range(len(q.steps) + 1):
                quests.step_forward(g, key)
            assert quests.is_done(g, key), f"{key} not done after stepping through"
            quests.step_back(g, key)
            assert quests.is_active(g, key), f"{key} not active after a step back"
            quests.reset(g, key)
            assert quests.step(g, key) is None, f"{key} still started after a reset"
        except Exception:
            fail(f"quest {key}")
    return len(quests.QUESTS)


def check_saves() -> int:
    from game import saves
    from game.scenes import dev_menu
    from game.world import quests
    real = saves.SAVE_DIR
    with tempfile.TemporaryDirectory() as tmp:
        saves.SAVE_DIR = Path(tmp)
        try:
            n = 0
            for where in ("town:pallet", "town:celadon", "route:route_1"):
                g = new_game()
                quests.step_forward(g, "oaks_parcel")
                g.kudos["chansey"] = 40
                scene = dev_menu.teleport(g, where)
                for _ in range(10):
                    scene.update(DT)
                name = saves.save(scene)
                info = next(s for s in saves.list_saves() if s.name == name)
                back = saves.load(info)
                frame(back)
                h = back.game
                assert [m.species.key for m in h.party] == [m.species.key for m in g.party], "party"
                assert h.quests == g.quests and h.kudos == g.kudos and h.bag.money == g.bag.money, "state"
                n += 1
        except Exception:
            fail("saves")
        finally:
            saves.SAVE_DIR = real
    return n


def check_items() -> int:
    from game.mechanics.items import KEY_ITEMS, MEDICINE, RARITIES, SLOTS
    from game.scenes import dev_menu
    g = new_game()
    maker = dev_menu.ItemMaker(g.bag)
    maker.item = dev_menu.RANDOM
    n = 0
    for rarity in RARITIES:
        for slot in ["", *SLOTS]:
            maker.rarity, maker.slot, maker.level = rarity, slot, random.choice((5, 30, 60))
            try:
                maker._make()
                n += 1
            except Exception:
                fail(f"random gear {rarity} {slot or 'any'}")
    for item in list(MEDICINE)[:5] + list(KEY_ITEMS)[:5]:
        maker.item = item
        try:
            maker._make()
            n += 1
        except Exception:
            fail(f"item {item}")
    try:  # dev mode's Add Pokémon: every species, into the party then the reserve
        from game.scenes.dev_menu import PokemonMaker
        from game.world import quests
        g = new_game()
        maker = PokemonMaker(g)
        for key, *_ in maker.picker.entries:
            maker.species, maker.level = key, 37
            maker._add()
            n += 1
        assert len(g.party) == quests.active_limit(g) and g.reserve[-1].level == 37
    except Exception:
        fail("Add Pokémon")
    return n


def _battle(party, enemies):
    from game.engine.scene import Scene
    from game.mechanics.items import Bag
    from game.scenes.battle import BattleScene
    b = BattleScene(Scene(), party, enemies, Bag())
    for _ in range(600):
        b.update(DT)
        if not b.script:
            break
    return b


def _run(b, script, limit=900) -> None:
    b.script, b.wait = script, 0.0
    for i in range(limit):
        b.update(DT)
        if i % 3 == 0:
            frame(b)
        if not b.script:
            return


def check_moves() -> int:
    from game.mechanics.moves import MOVES
    from game.mechanics.pokemon import Monster
    from game.scenes import battle as B
    n = 0
    for name, move in MOVES.items():
        try:
            party = [Monster.create("venusaur", 50), Monster.create("pikachu", 50)]
            enemies = [Monster.create("blastoise", 50), Monster.create("rattata", 50)]
            b = _battle(party, enemies)
            user = b.party[0]
            target = b.enemies[0] if move.target == "enemy" else user
            for c in b.everyone:
                c.monster.hp = c.monster.max_hp

            def script():
                if move.charge:
                    yield from b._perform(B.Action(user, move, target))
                yield from b._perform(B.Action(user, move, target))
            _run(b, script())
            n += 1
        except Exception:
            fail(f"move {name}")
    return n


def check_battles() -> int:
    from game.mechanics.pokemon import Monster
    from game.scenes import battle as B
    rng = random.Random(1)
    n = 0
    teams = [(["charizard", "blastoise"], ["onix", "geodude"]), (["pikachu"], ["pidgey", "rattata", "spearow"]),
             (["venusaur", "snorlax", "alakazam"], ["weezing", "koffing", "golbat"]),
             (["dewgong", "slowbro", "kingler"], ["articuno", "slowpoke", "krabby", "seel"])]
    for ours, theirs in teams:
        try:
            b = _battle([Monster.create(s, 30) for s in ours], [Monster.create(s, 28) for s in theirs])
            for _ in range(30):  # rounds
                if b.won or b.lost or not any(c.alive for c in b.enemies):
                    break
                actions = []
                for c in b.everyone:
                    if not c.alive:
                        continue
                    move = rng.choice(c.monster.moves)
                    side = b.party if c.enemy else b.enemies
                    foes = [t for t in side if t.alive]
                    if not foes:
                        break
                    target = rng.choice(foes) if move.target == "enemy" else c
                    actions.append(B.Action(c, move, target))
                _run(b, b._round(actions), limit=3000)
            n += 1
        except Exception:
            fail(f"battle {ours} vs {theirs}")
    return n


def check_safari() -> int:
    from game.engine.scene import Scene
    from game.scenes import safari_games as sg
    from game.world.safari import ZONES
    n = 0
    for species in sg.GAMES:  # (every game: a few taps and drags, keys too)
        cls = sg.game_for(species)
        try:
            g = cls(Scene(), species, ZONES[0].theme.backdrop, lambda s: None, seed=3)
            for i in range(60 * 60):
                g.update(1 / 60)
                if i % 20 == 0:
                    g.pointer((320 + (i % 200) - 100, 200), i % 40 == 0)
                    g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
                    frame(g)
                if g.over:
                    break
            assert g.over, f"{species}'s game never ended"
            n += 1
        except Exception:
            fail(f"safari {species}")
    return n


def check_puzzles() -> int:
    from game.scenes.overworld import OverworldScene
    from game.world.instance import ROUTES, Instance
    n = 0
    for seed in range(20):
        try:
            scene = OverworldScene(Instance(ROUTES["saffron_gym"], "saffron", seed=seed), new_game())
            hall = scene.hall
            for section in range(len(hall.barriers)):  # (the way on, section by section, by stepping on pads)
                pad = next(p for p in hall.pads if p.section == section and p.to.section > section)
                scene.place_player(pad.x)
                hall.standing_on = None
                to = hall.update(DT, scene.player)
                assert to is not None, f"seed {seed}: the pad in section {section} didn't warp"
                scene.place_player(to)
            assert abs(scene.player.x - hall.arena.x) < 1, f"seed {seed}: didn't reach the arena"
            n += 1
        except Exception:
            fail(f"saffron gym pads, seed {seed}")
    import pygame as pg
    from game.engine import touch
    from game.scenes.boulders import STRENGTH
    real = touch.pressed
    touch.pressed = lambda: type("Held", (), {"__getitem__": lambda self, k: k == pg.K_RIGHT})()
    try:
        for key, route in ROUTES.items():
            for i, room in enumerate(route.rooms):
                for target in room.boulders:
                    for strength in (True, False):
                        try:
                            g = new_game()
                            if strength:
                                g.bag.key_items.append(STRENGTH)
                            scene = OverworldScene(Instance(route, route.towns[1], index=i), g)
                            boulder = scene.boulders.boulders[0]
                            ladder = next(t for s, t in scene.stairs if s.to == target)
                            for x in (boulder.rect.left - 11, boulder.rect.right + 11):  # (no reaching past it)
                                scene.place_player(x, -1 if x > boulder.rect.right else 1)
                                at = scene._stair_at_player()
                                assert not (at and at[0].to == target), f"{key}/{room.key}: ladder reached past the boulder"
                            scene.place_player(boulder.rect.left - 24)
                            for f in range(300):
                                if f % 25 == 0:
                                    scene.jump = True
                                scene.update(DT)
                            free = boulder.clear and abs(boulder.ladder - ladder.x) < 1
                            assert free == strength, f"{key}/{room.key}: ladder free {free} with strength {strength}"
                            # ... and, pushed or not, a full jump gets over it: it never shuts the room
                            held = touch.pressed
                            touch.pressed = lambda: type("Held", (), {
                                "__getitem__": lambda self, k: k in (pg.K_RIGHT, pg.K_SPACE)})()
                            scene.wild = []
                            scene.place_player(boulder.rect.left - 24)
                            for f in range(240):
                                if f % 20 == 0:
                                    scene.jump = True
                                scene.update(DT)
                            touch.pressed = held
                            assert scene.player.x > boulder.rect.right, f"{key}/{room.key}: stuck behind the boulder"
                            n += 1
                        except Exception:
                            fail(f"boulder {key}/{room.key} (strength {strength})")
    finally:
        touch.pressed = real
    return n


def check_packs() -> int:
    """Running from a pack removes it (as if beaten); running from the boss
    puts the player back on the side they met it from, clear of it, with
    it ready to fight again (no running past)."""
    from game.scenes.overworld import OverworldScene
    from game.world.instance import ROUTES, Instance
    n = 0
    ran = type("Ran", (), {"won": False, "lost": False})()
    for key in ("route_1", "route_12", "route_15", "rock_tunnel"):
        try:
            route = ROUTES[key]
            scene = OverworldScene(Instance(route, route.towns[0]), new_game())
            wild = next(w for w in scene.wild if w is not scene.boss)
            scene.place_player(wild.x)
            scene._fight(wild)
            scene._after_battle(wild, ran)
            assert wild not in scene.wild, f"{key}: the pack is still there"
            n += 1
        except Exception:
            fail(f"running from a pack on {key}")
        for side in (-1, 1):
            try:
                scene = OverworldScene(Instance(route, route.towns[0]), new_game())
                boss = scene.boss
                if boss is None:
                    continue
                scene.place_player(boss.x + side * 4)
                scene._fight(boss)
                scene._after_battle(boss, ran)
                body = scene.player.body_rect
                assert boss in scene.wild, f"{key}: the boss is gone"
                assert not boss.touches(body, scene.level), f"{key}: still in the boss group"
                assert (scene.player.x - boss.x) * side > 0, f"{key}: put on the far side"
                assert boss.armed, f"{key}: boss not ready to fight"
                n += 1
            except Exception:
                fail(f"running from the boss on {key} (side {side})")
    for repel in (False, True):  # a Repel: weaker wild packs let the player through (and it wears off)
        try:
            route = ROUTES["route_1"]
            g = new_game()
            g.repel = 30 if repel else 0
            scene = OverworldScene(Instance(route, route.towns[0]), g)
            wild = next(w for w in scene.wild if w is not scene.boss)
            scene.place_player(wild.x, 1)
            scene.update(DT)
            assert bool(scene.next_scene) != repel, f"repel {repel}: battle started {bool(scene.next_scene)}"
            if repel:
                scene._repel_steps(40 * 16)
                assert g.repel == 0, "the Repel didn't wear off"
            n += 1
        except Exception:
            fail(f"repel {repel}")
    return n


def check_swaps() -> int:
    """Each swap quest plays through: the player's Pokémon goes (wearing
    gear), the borrowed one joins (and is given gear), then the player's
    comes back evolved with its gear, and the borrowed one's gear is in the
    bag. A reset mid-swap brings the player's Pokémon home as it went."""
    from game.mechanics.items import ITEMS, Gear
    from game.mechanics.pokemon import Monster
    from game.world import quests, swaps
    n = 0
    for swap in swaps.SWAPS.values():
        for reset in (False, True):
            try:
                g = new_game()
                g.slots = 3
                mine = Monster.create(swap.mine, 45)
                g.party.append(mine)
                worn = Gear.roll(next(iter(ITEMS)), "Rare", level=40)
                g.bag.gear.append(worn)
                g.bag.equip(mine, worn)
                quest = quests.QUESTS[swap.quest]
                for req in quest.requires:
                    while not quests.is_done(g, req):
                        quests.step_forward(g, req)
                quests.talk(g, swap.partner)  # (the offer)
                quests.talk(g, swap.partner)  # (the swap)
                loan = swaps.loaned(g, swap)
                assert loan and swaps.away(g, swap) is mine, "didn't swap"
                given = Gear.roll(list(ITEMS)[3], "Common", level=10)
                g.bag.gear.append(given)
                g.bag.equip(loan, given)
                if reset:
                    quests.reset(g, swap.quest)
                    assert mine in g.party and mine.species.key == swap.mine, "reset lost the Pokémon"
                else:
                    quests.step_forward(g, swap.quest)  # (the trial)
                    quests.talk(g, swap.partner)
                    assert quests.is_done(g, swap.quest), "not done"
                    assert mine in g.party and mine.species.key == swap.into, "didn't come back evolved"
                assert worn in mine.gear.values(), "its gear was lost"
                assert given in g.bag.gear and not swaps.loaned(g, swap), "the loan's gear wasn't returned"
                assert not g.away, "still away"
                n += 1
            except Exception:
                fail(f"swap {swap.quest} (reset {reset})")
    return n


def check_surf() -> int:
    """HM03 Surf: used from the bag (only with a Water Pokémon), it teaches
    Surf (kept in a save, taught to newcomers); water maps generate, can be
    surfed across and drawn; a water route is shut without it."""
    from game import saves
    from game.mechanics.pokemon import Monster
    from game.scenes.overworld import OverworldScene
    from game.world import hms
    from game.world.instance import Instance, Route
    from game.world.player import Controls
    from game.world.themes import RIVER, SEA
    n = 0
    try:
        g = new_game()
        g.bag.key_items.append(hms.SURF_ITEM)
        assert hms.can_surf(g) and "Water" in hms.use(g, hms.SURF_ITEM) and not g.hms, "no Water Pokémon"
        g.party[1] = Monster.create("wartortle", 40)
        assert "learned Surf" in hms.use(g, hms.SURF_ITEM) and not hms.can_surf(g), "use"
        assert "surf" in g.party[1].known and g.party[1].move("surf").name == "Surf", "taught"
        assert "surf" not in g.party[0].known, "only Water Pokémon"
        g.add_member(Monster.create("staryu", 30), room=1)
        assert "surf" in g.reserve[-1].known, "taught to newcomers"
        back = saves._load_monster(saves._monster(g.party[1]))
        assert "surf" in back.known, "saved"
        assert "surf" not in Monster.create("tentacool", 40).known, "wild ones don't know it"
        from game.world import quests
        from game.world.instance import ROUTES
        from game.world.towns import TOWNS
        sea_route = ROUTES["route_19"]  # (Fuchsia's beach: shut until the Marsh Badge, then by Surf)
        assert sea_route.theme.sea and TOWNS["fuchsia"].exit_to("route_19") and "route_19" in dict(
            (r, w) for w, r in TOWNS["route_20"].exits), "route 19's doorways"
        assert not quests.open_for(g, sea_route.needs), "route 19 open before the Marsh Badge"
        g.quests["marsh_badge"] = len(quests.QUESTS["marsh_badge"].steps)
        assert quests.open_for(g, sea_route.needs), "route 19 shut after the Marsh Badge"
        r2 = ROUTES["route_2_north"]  # (Pewter's road down to Diglett's Cave: only after coming through it)
        assert r2.needs_from == "pewter" and not quests.open_for(g, r2.needs), "route 2 open before the cave"
        g.quests["digletts_cave"] = len(quests.QUESTS["digletts_cave"].steps)
        assert quests.open_for(g, r2.needs), "route 2 shut after the cave"
        n += 1
        for theme in (SEA, RIVER):
            for seed in range(4):
                route = Route(f"check_{theme.key}", theme.name, theme, maps=1, towns=("route_10", "route_10"))
                scene = OverworldScene(Instance(route, "route_10", seed=seed), g)
                scene.wild = []
                surfed = False
                for i in range(int(40 / DT)):  # right along the map, hopping
                    scene.player.update(DT, Controls(right=True, run=True, jump=i % 40 == 0, jump_held=True),
                                        scene.level)
                    surfed |= scene.player.surfing and scene.rider.species.key == "wartortle"
                    if i % 200 == 0:
                        frame(scene)
                assert surfed, f"{theme.key} {seed}: never surfed"
                assert scene.player.x > scene.level.exit_x - 64, f"{theme.key} {seed}: stuck at {scene.player.x:.0f}"
                lv = scene.level  # (chests and balls on platforms over the water are fine)
                assert not any(lv.water_at(x) and abs(y - lv.ground_y(x)) < 1 for x, y in lv.chests + lv.balls), \
                    "a chest or ball on the water"
                n += 1
    except Exception:
        fail("surf")
    return n


def check_seafoam() -> int:
    """Route 20 and the Seafoam Islands: the doorways join up; the dungeon
    is shut until its quest, its rooms join up (ladders both ways, dead
    ends), and only its far doorway walks it through, which finishes the
    quest (its way in doesn't)."""
    from game.scenes.overworld import OverworldScene
    from game.world import quests
    from game.world.instance import ROUTES, Instance
    from game.world.towns import TOWNS
    n = 0
    try:
        assert TOWNS["route_20"].exit_to("route_20") == "right" and TOWNS["seafoam"].exit_to("route_20") == "left"
        cave = ROUTES["seafoam_islands"]
        assert TOWNS["seafoam"].exit_to(cave.key), "the cave's doorway"
        assert cave.maps == len(cave.rooms), "maps"
        rooms = {r.key: r for r in cave.rooms}
        seen, todo = set(), ["1f"]
        while todo:
            room = rooms[todo.pop()]
            seen.add(room.key)
            for st in room.stairs:
                if st.kind != "out":
                    assert any(b.to == room.key for b in rooms[st.to].stairs), f"{room.key} -> {st.to}: no way back"
                    todo += [st.to] if st.to not in seen else []
        assert seen == set(rooms), f"unreachable: {set(rooms) - seen}"
        dead_ends = [r for r in cave.rooms if len(r.stairs) == 1]
        assert len(dead_ends) >= 3, "dead ends"
        n += 1
        g = new_game()
        assert not quests.open_for(g, cave.needs), "open before its quest"
        g.quests["sea_route"] = len(quests.QUESTS["sea_route"].steps)
        g.quests["route_20"] = len(quests.QUESTS["route_20"].steps)
        g.quests["seafoam"] = 0
        assert quests.open_for(g, cave.needs), "shut during its quest"
        for room, done in (("1f", False), ("b4", True)):
            inst = Instance(cave, "seafoam", came_from="seafoam")
            inst.index = next(i for i, r in enumerate(cave.rooms) if r.key == room)
            scene = OverworldScene(inst, g, arrive=cave.rooms[inst.index].stairs[0].to)
            scene._take(next(st for st in inst.room.stairs if st.kind == "out"))
            assert quests.is_done(g, "seafoam") == done, f"out of {room}: done {not done}"
            assert (g.cleared[cave.key] > 0) == done, f"out of {room}: cleared"
            assert scene.next_scene, f"out of {room}: no town"
            n += 1
    except Exception:
        fail("seafoam")
    return n


def check_cinnabar() -> int:
    """Route 20's west half and Cinnabar Island: the doorways join up, the
    sea is shut until the Seafoam Islands are explored, and arriving in
    Cinnabar finishes its quest."""
    from game.world import quests
    from game.world.instance import ROUTES
    from game.world.towns import TOWNS
    n = 0
    try:
        sea = ROUTES["route_20_west"]
        assert sea.theme.sea and sea.towns == ("seafoam", "cinnabar"), "route"
        assert TOWNS["seafoam"].exit_to(sea.key) == "right" and TOWNS["cinnabar"].exit_to(sea.key) == "left"
        g = new_game()
        for key in ("sea_route", "route_20"):
            g.quests[key] = len(quests.QUESTS[key].steps)
        g.quests["seafoam"] = 0
        assert not quests.open_for(g, sea.needs), "open before the Seafoam Islands"
        quests.step_forward(g, "seafoam")
        assert quests.open_for(g, sea.needs), "shut after the Seafoam Islands"
        assert quests.is_active(g, "cinnabar"), "its quest starts after the Seafoam Islands"
        quests.reach(g, "cinnabar")
        assert quests.is_done(g, "cinnabar"), "arriving finishes its quest"
        n += 1
    except Exception:
        fail("cinnabar")
    return n


def check_route_21() -> int:
    """Route 21: Cinnabar Island's east edge to Pallet Town's west, shut from
    Pallet until the Volcano Badge; its quest starts with the badge and ends
    when it's walked through; island groups are its grass's Pokémon, the
    water's the sea's."""
    from game.world import quests
    from game.world.instance import ROUTES, Instance
    from game.world.towns import TOWNS
    n = 0
    try:
        sea = ROUTES["route_21"]
        assert sea.theme.sea and sea.towns == ("cinnabar", "pallet"), "route"
        assert TOWNS["cinnabar"].exit_to(sea.key) == "right" and TOWNS["pallet"].exit_to(sea.key) == "left"
        assert sea.needs_from == "pallet", "Cinnabar's end is always open"
        g = new_game()
        for key, quest in quests.QUESTS.items():
            if key not in ("volcano_badge", "route_21"):
                g.quests[key] = len(quest.steps)
        g.quests["volcano_badge"] = 0
        assert not quests.open_for(g, sea.needs), "open from Pallet before the Volcano Badge"
        quests.step_forward(g, "volcano_badge")
        assert quests.open_for(g, sea.needs), "shut after the Volcano Badge"
        assert quests.is_active(g, "route_21"), "its quest starts with the Volcano Badge"
        quests.cleared(g, "route_21")
        assert quests.is_done(g, "route_21"), "walking it through finishes its quest"
        shore = {e.species for e in sea.theme.shore_pool}
        water = {e.species for e in sea.theme.pool}
        lands = wets = 0
        for seed in range(6):
            for i in range(sea.maps):
                level = Instance(sea, "cinnabar", seed=seed, index=i).level()
                for spawn in level.spawns:
                    assert {sp for sp, _ in spawn.encounter} <= (shore if spawn.land else water), "wrong pool"
                    lands, wets = lands + spawn.land, wets + (not spawn.land)
        assert lands and wets, f"islands {lands}, water {wets}"
        n += 1
    except Exception:
        fail("route_21")
    return n


def check_cut() -> int:
    """Cut needs the Cascade Badge outside battle (as in Red/Blue): with Cut
    but not the badge, the tree over the Vermilion Gym's door stays."""
    from game.scenes.town import TownScene
    from game.world import hms, quests
    from game.world.towns import TOWNS
    n = 0
    try:
        town = TOWNS["vermilion"]
        gym = next(b for b in town.buildings if b.tree)
        for badge in (False, True):
            g = new_game()
            for key, quest in quests.QUESTS.items():
                if key not in ("thunder_badge", "cascade_badge"):
                    g.quests[key] = len(quest.steps)
            g.quests["thunder_badge"] = 0
            if badge:
                g.quests["cascade_badge"] = len(quests.QUESTS["cascade_badge"].steps)
            assert hms.can_cut(g) == badge, "can_cut"
            scene = TownScene(g, town)
            scene.place_player(gym.x + 8)
            assert scene._building_at_player() is gym, "not at the gym"
            scene.interact()
            assert scene._tree_at(gym) != badge, f"tree {'stays' if badge else 'cut'} with badge={badge}"
        n += 1
    except Exception:
        fail("cut")
    return n


def check_viridian_gym() -> int:
    """The Viridian Gym: shut (saying how many badges are missing) until all
    seven others are won, the Cascade Badge too; its quest then starts on its
    own and opens it; the spinner floor is carved the same every trip, with
    the arena past it; beating the Boss gives the Earth Badge."""
    from game.scenes.overworld import OverworldScene
    from game.world import quests
    from game.world.instance import ROUTES, Instance
    from game.world.level import PLATFORM
    from game.world.spinners import LAYOUTS, START_COL, catwalk_row
    from game.world.tower import BADGES
    n = 0
    try:
        gym = ROUTES["viridian_gym"]
        g = new_game()
        for key, quest in quests.QUESTS.items():
            if key not in BADGES and key != "route_21":
                g.quests[key] = len(quest.steps)
        for b in BADGES[:7]:
            if b != "cascade_badge":
                g.quests[b] = len(quests.QUESTS[b].steps)
        assert not quests.is_active(g, "earth_badge") and not quests.open_for(g, gym.needs), "open at six badges"
        text = quests.blocked_text(g, gym)
        assert "1 more badge." in text, text
        g.quests["cascade_badge"] = 0
        quests.step_forward(g, "cascade_badge")  # (the seventh badge: its quest starts on its own)
        assert quests.is_active(g, "earth_badge"), "its quest didn't start with the seventh badge"
        assert quests.open_for(g, gym.needs), "shut during its quest"
        layout = LAYOUTS["viridian"]
        for seed in (1, 7, 42):
            scene = OverworldScene(Instance(gym, "viridian", seed=seed), g)
            level = scene.level
            row = catwalk_row(level)
            cat = [level.grid[row][START_COL + i] == PLATFORM for i in range(layout.cols)]
            assert cat == [c != " " for c in layout.catwalk], f"catwalk (seed {seed})"
            floor = {level.surface[START_COL + i] for i in range(-2, layout.cols + 2)}
            assert len(floor) == 1, f"the floor isn't flat (seed {seed})"
            assert scene.spinners and scene.boss, "spinners and the arena"
            assert scene.boss.x > (START_COL + layout.cols + 4) * 16, "the arena overlaps the floor"
        event = quests.defeat(g, "viridian_gym")
        assert quests.is_done(g, "earth_badge") and "Earth Badge" in g.bag.key_items, "the Earth Badge"
        assert event
        n += 1
    except Exception:
        fail("viridian_gym")
    return n


def check_spinners() -> int:
    """Every spinner floor can be got through and never traps the player
    (tools/spinner_solver.py, played with the game's physics)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import spinner_solver
    from game.world.spinners import LAYOUTS
    n = 0
    for key in LAYOUTS:
        try:
            through, traps = spinner_solver.solve(*spinner_solver.level_for(key))
            assert through and not traps, f"{key}: through {through}, traps {traps}"
            n += 1
        except Exception:
            fail(f"spinners {key}")
    return n


def check_mansion() -> int:
    """The Pokémon Mansion: its statues and gates always let the Secret Key
    be reached (in a few throws) and never trap the player; every floor
    loads with its gates shut or open, and a statue swaps them; the key
    comes from beating B1F's guardians."""
    from game.scenes.overworld import OverworldScene
    from game.world import mansion, quests
    from game.world.instance import ROUTES, Instance
    from game.world.level import SOLID, stair_col
    n = 0
    try:
        house = ROUTES["pokemon_mansion"]
        b1f = next(r for r in house.rooms if r.key == "b1f")
        flips, safe = mansion.solve(house, "cinnabar", ("b1f", len(b1f.stairs) - 1))
        assert flips is not None and flips >= 3, f"the key in {flips} throws"
        assert safe, "a trap: somewhere the way out can't be found"
        n += 1
        g = new_game()
        for room in house.rooms:
            lay = mansion.layout(room)
            stairs = [stair_col(st.at, room.width) for st in room.stairs]
            for at, _ in lay.gates:  # (gates clear of the stairs, statues and pages)
                col = stair_col(at, room.width)
                others = stairs + [stair_col(a, room.width) for a in lay.statues + tuple(a for a, _ in lay.journals)]
                assert all(abs(col - c) >= 5 for c in others), f"{room.key}: a gate at {at} is too close"
            for blue in (False, True):
                inst = Instance(house, "cinnabar", came_from="cinnabar")
                inst.index = house.rooms.index(room)
                inst.rooms[mansion.STATE_KEY] = {"blue": blue}
                scene = OverworldScene(inst, g, arrive=room.stairs[0].to)
                gates = scene.house.gates
                row = len(scene.level.grid) - 6  # (above the floor)
                shut = [scene.level.grid[row][col] == SOLID for col, _ in gates]
                assert shut == [not mansion.is_open(c, blue) for _, c in gates], f"{room.key}: gates"
                scene.player.x = scene.house.statues[0]
                scene.interact()
                assert scene.instance.rooms[mansion.STATE_KEY]["blue"] != blue, "the statue's switch"
                assert [scene.level.grid[row][col] == SOLID for col, _ in gates] == [not s for s in shut], "swapped"
                for _ in range(10):
                    scene.update(DT)
                frame(scene)
                n += 1
        g.quests["pokemon_mansion"] = 0
        quests.defeat(g, "pokemon_mansion")
        assert "Secret Key" in g.bag.key_items and quests.is_done(g, "pokemon_mansion"), "the Secret Key"
        n += 1
    except Exception:
        fail("mansion")
    return n


def check_fossils() -> int:
    """Fossils: dig sites only with the Excavation Kit, one map a trip; Mt.
    Moon holds a fossil until both are found; a dig plays out (a wall that
    gives way, a full dig-out) and draws; the quests run (the Lab's kit, a
    dig, the revival; the Old Amber); revived fossils join and can evolve."""
    import random as _random
    from game.scenes.dig import COLS, ROWS, Dig, DigScene
    from game.scenes.overworld import OverworldScene
    from game.engine.scene import Scene
    from game.world import fossils, quests
    from game.world.instance import ROUTES, Instance
    n = 0
    try:
        g = new_game()
        moon = ROUTES["mt_moon_cave"]
        for seed in range(30):
            room = fossils.site_map(moon, seed)
            assert room is not None and not moon.rooms[room].pool, "a site in a bonus room"
            assert fossils.buried(g, moon.key, seed) in fossils.DUG, "Mt. Moon without a fossil"
        assert fossils.site_map(ROUTES["route_1"], 1) is None, "a site outside the caves"
        inst = Instance(moon, "route_4", came_from="mt_moon", seed=3)
        inst.index = fossils.site_map(moon, 3)
        assert OverworldScene(inst, g, arrive="x").dig_site is None, "a site without the kit"
        g.bag.key_items.append(fossils.KIT)
        scene = OverworldScene(inst, g, arrive="x")
        assert scene.dig_site, "no site with the kit"
        frame(scene)
        n += 1
        # The dig: a wall that gives way ends it; digging everything out ends it with all found.
        d = Dig([("Helix Fossil", "fossil"), ("Ruby", "gem")], _random.Random(1))
        while not d.over:
            d.hit(0, 0, "hammer")
        assert d.wall == 0 and not d.found, "the wall"
        d = Dig([("Helix Fossil", "fossil"), ("2 Crystal", "material")], _random.Random(2))
        d.wall = 10 ** 6
        for r in range(ROWS):
            for c in range(COLS):
                for _ in range(3):
                    d.hit(c, r, "pick")
        assert d.over and len(d.found) == 2, "digging it all out"
        got = []
        dig = DigScene(Scene(), [("Dome Fossil", "fossil"), ("Jade", "gem")], got.extend, seed=4)
        for col in range(COLS):
            dig._hit(col, 3)
            dig.update(DT)
            frame(dig)
        dig.dig.over = True
        dig.tap((10, 10), False)
        assert dig.next_scene is not None, "back to the map"
        n += 1
        # The quests: the Lab hands over the kit, a dig moves it on, the Lab revives.
        g = new_game()
        g.quests["cinnabar"] = len(quests.QUESTS["cinnabar"].steps)
        quests.catch_up(g)
        g.quests.setdefault("fossils", 0)
        quests.visit(g, *fossils.LAB)
        assert fossils.KIT in g.bag.key_items, "the kit"
        fossils.give(g, ["Helix Fossil", "Quartz", "2 Crystal"])
        assert g.bag.gems["Quartz"] == 1 and g.bag.materials["Crystal"] == 2, "treasure"
        quests.dug(g)
        assert quests.step(g, "fossils") == 2, "dug"
        before = len(g.party) + len(g.reserve)
        lines = fossils.revive(g, quests.active_limit(g))
        quests.visit(g, *fossils.LAB)
        assert quests.is_done(g, "fossils") and lines, "revived"
        joined = (g.party + g.reserve)[-1]
        assert len(g.party) + len(g.reserve) == before + 1 and joined.species.key == "omanyte", "Omanyte joined"
        assert "Helix Fossil" not in g.bag.key_items and fossils.found(g, "Helix Fossil"), "used up, found"
        assert quests.can_evolve(g, joined), "a fossil evolves without a quest"
        for seed in range(20):  # the Helix found: Mt. Moon holds the Dome
            assert fossils.buried(g, moon.key, seed) == "Dome Fossil", "the other fossil"
        fossils.take(g, "Dome Fossil")
        assert all(fossils.buried(g, moon.key, s) == "" for s in range(20)), "both found: treasure"
        g.quests["old_amber"] = 1  # (its Onix beaten)
        quests.talk(g, "pewter_geodude")
        assert "Old Amber" in g.bag.key_items, "the Old Amber"
        fossils.revive(g, 1)
        assert (g.party + g.reserve)[-1].species.key == "aerodactyl", "Aerodactyl"
        n += 1
    except Exception:
        fail("fossils")
    return n


def check_cinnabar_gym() -> int:
    """The Cinnabar Gym's quiz: every trip asks different questions, all
    with three answers and one right; a machine is answered once a trip
    (kept in the trip); every wave is fought, a right answer's one
    Pokémon short; the gym opens with its quest."""
    import pygame as _pg
    from game.scenes.overworld import OverworldScene
    from game.scenes.quiz import QuizPanel
    from game.world import quests
    from game.world.instance import ROUTES, Instance
    from game.world.quiz import MACHINES, QUESTIONS, pick
    n = 0
    try:
        assert len({q for q, *_ in QUESTIONS}) == len(QUESTIONS), "a question twice"
        for seed in range(50):
            asked = pick(seed)
            assert len({q for q, _, _ in asked}) == MACHINES, "the same question twice in a trip"
            for q, answers, right in asked:
                assert len(set(answers)) == 3 and 0 <= right < 3, q
        gym = ROUTES["cinnabar_gym"]
        assert len(gym.waves) == MACHINES, "a machine per wave"
        g = new_game()
        assert not quests.open_for(g, gym.needs), "open before its quest"
        g.quests["volcano_badge"] = 0
        assert quests.open_for(g, gym.needs), "shut during its quest"
        inst = Instance(gym, "cinnabar", seed=9)
        scene = OverworldScene(inst, g)
        quiz = scene.quiz
        assert quiz and all(x < scene.boss.x - 15 * 16 for x in quiz.machines), "machines before the arena"
        for i, choose_right in enumerate((True, False, True)):
            scene.panel, scene.queue = None, []
            scene.player.x = quiz.machines[i]
            scene.interact()
            panel = scene.panel
            assert isinstance(panel, QuizPanel), "no question"
            _, _, right = quiz.questions[i]
            target = right if choose_right else (right + 1) % 3
            for _ in range(target):
                panel.handle_key(_pg.K_DOWN)
            panel.handle_key(_pg.K_RETURN)
            assert panel.handle_key(_pg.K_RETURN), "closing the verdict"
            frame(scene)
            assert quiz.answers[i] is choose_right, f"machine {i + 1}"
        assert inst.rooms["quiz"]["answers"] == [True, False, True], "kept in the trip"
        again = OverworldScene(inst, g)  # (back in the gym, the same trip: still answered)
        assert again.quiz.answers == [True, False, True], "forgotten"
        from game.engine.scene import Scene
        chain = []

        def battle(_boss, _team, _encounter, name, *_, next_battle=None, **__):
            chain.append((name, len(_encounter)))  # (each battle of the chain in turn, as if won)
            if next_battle:
                next_battle()
            return Scene()

        again._battle = battle
        again._start_waves(again.boss, g.party)
        expect = [(w.name, len(w.team) - (i != 1)) for i, w in enumerate(gym.waves)]
        assert chain == expect + [(gym.trainer, len(gym.boss_group))], f"waves fought: {chain}"
        n += 1
    except Exception:
        fail("cinnabar_gym")
    return n


def _sky_bot(s) -> None:
    """Plays Skyfall: walks to each rock's edge and jumps, steers to the
    next rock, and flaps when it would fall short."""
    import pygame
    from game.scenes.clone_sky import FOOT
    if s.on:
        s.target = s.rocks[s.rocks.index(s.on) + 1] if not s.on.goal else s.on
        s.down = {pygame.K_RIGHT}
        if s.x >= s.on.x + s.on.w - 2:
            s.jump()
    elif getattr(s, "target", None):
        t = s.target
        cx = t.x + min(t.w / 2, 14)
        s.down = {pygame.K_RIGHT} if s.x < cx - 2 else {pygame.K_LEFT} if s.x > cx + 2 else set()
        if s.vy > 0 and not s.flapped and s.feet > t.y - 10 and s.x < t.x - FOOT:
            s.jump()


def check_clones() -> int:
    """Replicas' Blackout, Avalanche and Skyfall: answered (Broken), missed, and
    with nobody to answer it; the answer menu when several can; the Clone
    Lab's teams."""
    import pygame
    from game.mechanics import clones
    from game.mechanics.pokemon import SPECIES, Monster
    from game.scenes import battle as B
    from game.scenes.clone_games import LANES
    from game.scenes.dev_menu import CLONE_LAB, clone_lab
    from game.engine.scene import Scene
    n = 0
    keys = {"up": pygame.K_UP, "down": pygame.K_DOWN, "left": pygame.K_LEFT, "right": pygame.K_RIGHT}

    def play(party_keys, answer: str, special: str = "blackout"):
        party = [Monster.create(k, 40) for k in party_keys]
        enemy = Monster.create({"blackout": "alakazam", "avalanche": "machamp"}.get(special, "pidgeot"), 40)
        enemy.clone = special
        b = _battle(party, [enemy])
        user = b.enemies[0]
        user.special_ready = True
        before = [c.monster.hp for c in b.party]
        hp = user.monster.hp
        script = b._special(B.Action(user, None, user, special="fire"))
        b.script, b.wait = script, 0.0
        for _ in range(4000):
            if b.menu == "answer":
                b.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
            c = b.challenge
            if special == "avalanche" and c and c.phase == "play" and answer != "slow":
                due = [x for x in c.boulders if not x.state and abs(c.time - x.arrive) < DT]
                for x in due:  # ("wrong": the lane to its right)
                    lane = x.lane if answer == "right" else (x.lane + 1) % 4
                    b.handle_event(pygame.event.Event(pygame.KEYDOWN, key=keys[LANES[lane]]))
            elif special == "skyfall" and c and c.phase == "play" and answer == "right":
                _sky_bot(c)
            elif c and getattr(c, "phase", "") == "input" and answer != "slow":
                d = c.sequence[c.entered] if answer == "right" else next(
                    x for x in clones_dirs if x != c.sequence[c.entered])
                b.handle_event(pygame.event.Event(pygame.KEYDOWN, key=keys[d]))
            b.update(DT)
            if not b.script:
                break
        frame(b)
        return b, user, before, hp

    clones_dirs = ("up", "down", "left", "right")
    try:
        b, user, before, hp = play(("pikachu", "charizard"), "right")
        assert user.broken == 1 and user.monster.hp < hp and user.exposed, "answered: not Broken"
        assert [c.monster.hp for c in b.party] == before, "answered: the party was hurt"
        n += 1
        for answer in ("wrong", "slow"):
            b, user, before, hp = play(("pikachu", "kadabra"), answer)  # (two can answer: the menu)
            assert not user.broken and all(c.monster.hp < h for c, h in zip(b.party, before)), f"{answer}: no damage"
            n += 1
        b, user, before, hp = play(("charizard", "blastoise"), "right")  # nobody can answer
        assert b.challenge is None and all(c.monster.hp < h for c, h in zip(b.party, before)), "no answerer"
        n += 1
        assert clones.can_use(SPECIES["pikachu"], "flash") and not clones.can_use(SPECIES["charizard"], "flash")
        assert clones.can_use(SPECIES["sandslash"], "cut") and clones.can_use(SPECIES["onix"], "strength")
        n += 1
    except Exception:
        fail("clones: Blackout")
    try:
        b, user, before, hp = play(("golem", "pikachu"), "right", "avalanche")
        assert user.broken == 1 and [c.monster.hp for c in b.party] == before, "avalanche answered: not Broken"
        n += 1
        for answer in ("wrong", "slow"):
            b, user, before, hp = play(("golem", "machoke"), answer, "avalanche")
            assert not user.broken and all(c.monster.hp < h for c, h in zip(b.party, before)), f"avalanche {answer}"
            n += 1
    except Exception:
        fail("clones: Avalanche")
    try:
        b, user, before, hp = play(("pidgeot", "golem"), "right", "skyfall")
        assert user.broken == 1 and [c.monster.hp for c in b.party] == before, "skyfall answered: not Broken"
        n += 1
        b, user, before, hp = play(("pidgeot", "fearow"), "slow", "skyfall")  # (stands still: the rocks crumble)
        assert not user.broken and all(c.monster.hp < h for c, h in zip(b.party, before)), "skyfall missed"
        n += 1
    except Exception:
        fail("clones: Skyfall")
    from game.world.progress import Game
    g = Game.new("charmander")
    g.party = [Monster.create("pikachu", 30)]

    class Map(Scene):
        game = g
    for i in range(len(CLONE_LAB)):
        try:
            b = clone_lab(Map(), str(i))
            for _ in range(200):  # (the intro)
                b.update(DT)
            frame(b)
            n += 1
        except Exception:
            fail(f"clones: Clone Lab team {i}")
    return n


SECTIONS = {
    "imports": check_imports, "places": check_places, "quests": check_quests, "saves": check_saves,
    "items": check_items, "moves": check_moves, "battles": check_battles, "safari": check_safari,
    "puzzles": check_puzzles, "packs": check_packs, "swaps": check_swaps,
    "surf": check_surf, "seafoam": check_seafoam, "cinnabar": check_cinnabar,
    "mansion": check_mansion, "fossils": check_fossils,
    "cinnabar_gym": check_cinnabar_gym, "route_21": check_route_21,
    "cut": check_cut, "viridian_gym": check_viridian_gym, "spinners": check_spinners,
    "clones": check_clones,
}
SLOW = {"moves", "battles", "spinners"}


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    quick = "--quick" in sys.argv
    names = args or [s for s in SECTIONS if not (quick and s in SLOW)]
    unknown = [n for n in names if n not in SECTIONS]
    if unknown:
        print(f"Unknown section(s): {', '.join(unknown)}. Sections: {', '.join(SECTIONS)}")
        return 2
    random.seed(0)
    start = time.perf_counter()
    for name in names:
        t = time.perf_counter()
        before = len(failures)
        count = SECTIONS[name]()
        bad = len(failures) - before
        print(f"{name:8s} {count:4d} checked  {'OK' if not bad else f'{bad} FAILED'}  ({time.perf_counter() - t:.1f}s)")
    print(f"\n{'All OK' if not failures else f'{len(failures)} failure(s)'} in {time.perf_counter() - start:.0f}s")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
