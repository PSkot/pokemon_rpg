"""tools/check.py's sections for replicas (`check_clones`) and the touch
controls (`check_touch`). `check` is tools/check.py (it sets it), for its
helpers."""

check = None


def _sky_bot(s) -> None:
    """Plays Skyfall: steers (the short way round the column) to the highest
    rock it can still land on: one under the top of its bounce while
    rising, else the nearest one below."""
    import pygame
    from game.mechanics import clones
    from game.scenes.clone_sky import _across
    live = [r for r in s.rocks if not r.falling]
    if s.vy < 0:
        apex = s.feet - s.vy * s.vy / (2 * clones.GRAVITY)
        ahead = [r for r in live if apex + 4 <= r.y < s.feet]
    else:
        ahead = []
    below = [r for r in live if r.y >= s.feet]
    target = min(ahead, key=lambda r: r.y, default=None) or min(below, key=lambda r: r.y, default=None)
    if target is None:
        s.down = set()
        return
    d = _across(s.x, target.x)
    s.down = {pygame.K_RIGHT} if d > 3 else {pygame.K_LEFT} if d < -3 else set()


def _surf_bot(s) -> None:
    """Plays Tidal Wave: jumps or dives for the next obstacle so that the
    move clears it with as much to spare either side as it can, cutting
    the last move short (the other one) once its obstacle is past."""
    from game.scenes import clone_surf as W
    ahead = [o for o in s.obstacles if s.x_of(o) + o.half >= W.RIDER_X - W.BODY_HALF]
    if not ahead:
        return
    o = ahead[0]
    move = "jump" if o.kind == "reef" else "dive"
    if s.action == move:
        return
    reach = (o.half + W.BODY_HALF) / s.speed
    mid = (s.x_of(o) - W.RIDER_X) / s.speed  # s till it's level with the answerer (it hits from mid - reach)
    # When the move would clear it, pressed now (from the height the answerer is at).
    saved = s.action, s.action_t, s.from_h
    s.from_h, s.action = s.height, move
    clear = []
    for k in range(int((s.jump_time if move == "jump" else s.dive_time) * 200)):
        s.action_t = k / 200
        if s._clear(o):
            clear.append(k / 200)
    s.action, s.action_t, s.from_h = saved
    if clear and mid - reach - clear[0] <= 0.01:  # (late: now)
        s.press(move)
    elif clear and (clear[0] + clear[-1]) / 2 >= mid:
        s.press(move)


def _thorn_bot(s) -> None:
    """Plays Thorn Cage: cuts the vine nearest the answerer, once it's a
    third of the way in (a cut every 0.12 s at most)."""
    if s.whiff or getattr(s, "_bot_wait", 0) > s.time:
        return
    growing = [v for v in s.vines if not v.state and v.grown > 0.33]
    if growing:
        s.press(max(growing, key=lambda v: v.grown).side)
        s._bot_wait = s.time + 0.12


def check_clones() -> int:
    """Replicas' Blackout, Avalanche, Skyfall, Tidal Wave and Thorn Cage: answered (Broken), missed, and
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
        enemy = Monster.create({"blackout": "alakazam", "avalanche": "machamp", "tidalwave": "lapras", "thorns": "venusaur"}.get(special, "pidgeot"), 40)
        enemy.make_replica(special)
        b = check._battle(party, [enemy])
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
                due = [x for x in c.boulders if not x.state and abs(c.time - x.arrive) < check.DT]
                for x in due:  # ("wrong": the lane to its right)
                    lane = x.lane if answer == "right" else (x.lane + 1) % 4
                    b.handle_event(pygame.event.Event(pygame.KEYDOWN, key=keys[LANES[lane]]))
            elif special == "skyfall" and c and c.phase == "play" and answer == "right":
                _sky_bot(c)
            elif special == "thorns" and c and c.phase == "play" and answer != "slow":
                if answer == "right":
                    _thorn_bot(c)
                else:  # (the side opposite each vine: whiffs)
                    for v in c.vines:
                        if not v.state:
                            c.press({"left": "right", "right": "left", "up": "down", "down": "up"}[v.side])
            elif special == "tidalwave" and c and c.phase == "play" and answer != "slow":
                _surf_bot(c)
                if answer == "wrong" and c.action:  # (the other move)
                    c.action = "dive" if c.action == "jump" else "jump"
            elif c and getattr(c, "phase", "") == "input" and answer != "slow":
                d = c.sequence[c.entered] if answer == "right" else next(
                    x for x in clones_dirs if x != c.sequence[c.entered])
                b.handle_event(pygame.event.Event(pygame.KEYDOWN, key=keys[d]))
            b.update(check.DT)
            if not b.script:
                break
        check.frame(b)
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
        check.fail("clones: Blackout")
    try:
        b, user, before, hp = play(("golem", "pikachu"), "right", "avalanche")
        assert user.broken == 1 and [c.monster.hp for c in b.party] == before, "avalanche answered: not Broken"
        n += 1
        for answer in ("wrong", "slow"):
            b, user, before, hp = play(("golem", "machoke"), answer, "avalanche")
            assert not user.broken and all(c.monster.hp < h for c, h in zip(b.party, before)), f"avalanche {answer}"
            n += 1
    except Exception:
        check.fail("clones: Avalanche")
    try:
        b, user, before, hp = play(("pidgeot", "golem"), "right", "skyfall")
        assert user.broken == 1 and [c.monster.hp for c in b.party] == before, "skyfall answered: not Broken"
        n += 1
        b, user, before, hp = play(("pidgeot", "fearow"), "slow", "skyfall")  # (doesn't steer: falls)
        assert not user.broken and all(c.monster.hp < h for c, h in zip(b.party, before)), "skyfall missed"
        n += 1
    except Exception:
        check.fail("clones: Skyfall")
    try:
        b, user, before, hp = play(("golduck", "golem"), "right", "tidalwave")
        assert user.broken == 1 and [c.monster.hp for c in b.party] == before, "tidal wave answered: not Broken"
        n += 1
        for answer in ("wrong", "slow"):
            b, user, before, hp = play(("starmie", "cloyster"), answer, "tidalwave")
            assert not user.broken and all(c.monster.hp < h for c, h in zip(b.party, before)), f"tidal wave {answer}"
            n += 1
    except Exception:
        check.fail("clones: Tidal Wave")
    try:
        b, user, before, hp = play(("venusaur", "golem"), "right", "thorns")
        assert user.broken == 1 and [c.monster.hp for c in b.party] == before, "thorn cage answered: not Broken"
        n += 1
        for answer in ("wrong", "slow"):
            b, user, before, hp = play(("scyther", "sandslash"), answer, "thorns")
            assert not user.broken and all(c.monster.hp < h for c, h in zip(b.party, before)), f"thorn cage {answer}"
            n += 1
        assert clones.can_use(SPECIES["scyther"], "cut") and not clones.can_use(SPECIES["pikachu"], "cut")
    except Exception:
        check.fail("clones: Thorn Cage")
    from game.world.progress import Game
    g = Game.new("charmander")
    g.party = [Monster.create("pikachu", 30)]

    class Map(Scene):
        game = g
    for i in range(len(CLONE_LAB)):
        try:
            b = clone_lab(Map(), str(i))
            for _ in range(200):  # (the intro)
                b.update(check.DT)
            check.frame(b)
            n += 1
        except Exception:
            check.fail(f"clones: Clone Lab team {i}")
    return n


def check_victory_road() -> int:
    """The road to the League: Route 23 shut from Viridian until the Earth
    Badge, whose quest then starts the next on its own; the doorways join
    up; reaching the Pokémon League Gate finishes it and opens Victory Road;
    its replica packs and room boss fight as replicas, and its dark room
    (their glow, the psychic pulse) draws."""
    from game.mechanics.pokemon import Monster
    from game.scenes.overworld import OverworldScene
    from game.world import quests
    from game.world.instance import ROUTES, Instance, Stair
    from game.world.towns import TOWNS
    n = 0
    try:
        road, cave = ROUTES["route_23"], ROUTES["victory_road"]
        assert TOWNS["viridian"].exit_to(road.key) and TOWNS["league_gate"].exit_to(road.key) == "left"
        assert TOWNS["league_gate"].exit_to(cave.key) == "right", "the cave's doorway"
        assert road.towns == ("viridian", "league_gate") and cave.towns[0] == "league_gate"
        g = check.new_game()
        for key, quest in quests.QUESTS.items():
            if key not in ("earth_badge", "victory_road"):
                g.quests[key] = len(quest.steps)
        g.quests["earth_badge"] = 0
        assert not quests.open_for(g, road.needs) and not quests.is_active(g, "victory_road"), "open too soon"
        quests.defeat(g, "viridian_gym")
        assert quests.open_for(g, road.needs) and quests.is_active(g, "victory_road"), "not open after the badge"
        assert not quests.open_for(g, cave.needs), "the cave open before the gate is reached"
        quests.reach(g, "league_gate")
        assert quests.is_done(g, "victory_road") and quests.open_for(g, cave.needs), "the gate reached"
        n += 1
        g.party = [Monster.create("alakazam", 66), Monster.create("charizard", 66)]
        scene = OverworldScene(Instance(cave, "league_gate", came_from="league_gate"), g)
        assert scene.level.theme.dark and scene.aura, "a dark room, with the pulse"
        packs = [w for w in scene.wild if w.clones]
        assert len(packs) == len([t for t in cave.trainers if t.map == 0]) + 1 and scene.boss in packs, "packs"
        for wild in packs:
            battle = scene._battle(wild, g.party, wild.encounter, "Replica Pack", 0, boss=wild is scene.boss)
            assert all(e.monster.clone == "blackout" for e in battle.enemies), "replicas in battle"
        for t in (0.5, 3.0, 4.2):  # (the pulse sweeping by)
            scene.t = t
            scene.place_player(packs[0].x - 200)
            check.frame(scene)
        n += 1
        # The Hollow's far ladder goes up to the Rockfall Gallery, where rocks fall on a player standing still
        # (hurting the party, never knocking one out) and its packs fight with Avalanche.
        inst = Instance(cave, "league_gate", came_from="league_gate")
        assert cave.rooms[0].stairs[-1].to == "2f" and inst.room_index("1f") == 1
        inst.index = 1
        scene = OverworldScene(inst, g, arrive="1f")
        assert scene.rockfall and not scene.level.theme.dark, "the Rockfall Gallery"
        packs = [w for w in scene.wild if w.clones]
        battle = scene._battle(packs[-1], g.party, packs[-1].encounter, "Replica Pack", 0, boss=True)
        assert all(e.monster.clone == "avalanche" for e in battle.enemies), "Avalanche replicas"
        for m in g.party:
            m.hp = 3
        scene.place_player(packs[0].x - 150)
        hits = 0
        for i in range(30 * 40):  # (40 s standing still)
            was = scene.rockfall.shake
            scene.rockfall.update(check.DT, scene.player, g.party, pulsed=i % 240 == 0)
            hits += scene.rockfall.shake > was and scene.rockfall.shake_size > 1
        assert hits >= 3, f"only {hits} rocks hit a player standing still"
        assert all(m.hp == 1 for m in g.party), "a rock knocked one out"
        scene.t = 1.0
        check.frame(scene)
        n += 1
        # The Gallery's far ladder goes up to the Thornwood Hollow: walls of thorns block the way until
        # Cut (Up), grow back after a while, and sting (never knocking one out) whoever is in them then.
        from game.scenes import thorns as T
        from game.world.player import Controls
        from game.world import hms
        from game.world.quest_data import QUESTS
        assert cave.rooms[1].stairs[-1].to == "3f"
        inst.index = 2
        scene = OverworldScene(inst, g, arrive="2f")
        assert scene.thorns and len(scene.thorns.walls) >= 3, "the Thornwood Hollow's thorn walls"
        packs = [w for w in scene.wild if w.clones]
        battle = scene._battle(packs[-1], g.party, packs[-1].encounter, "Replica Pack", 0, boss=True)
        assert all(e.monster.clone == "thorns" for e in battle.enemies), "Thorn Cage replicas"
        wall = scene.thorns.walls[0]
        scene.place_player(wall.rect.left - 40)
        for _ in range(60):  # (walking into it: held back)
            scene.player.update(check.DT, Controls(right=True), scene.level)
        assert scene.player.x < wall.rect.left and scene.thorns.wall_at(scene.player) is wall, "a wall holds back"
        scene.interact()
        assert wall.state == "grown", "Cut needs HM01"
        g.bag.key_items.append(T.CUT_ITEM)
        g.quests[hms.CUT_BADGE] = len(QUESTS[hms.CUT_BADGE].steps)
        scene.interact()
        assert wall.state == "cut", "cut down"
        for _ in range(30):
            scene.player.update(check.DT, Controls(right=True), scene.level)
        assert scene.player.x > wall.rect.right, "through a cut wall"
        scene.place_player(wall.x)
        for m in g.party:
            m.hp = 2
        for _ in range(round((T.REGROW + T.CREEP + 0.5) / check.DT)):
            scene.thorns.update(check.DT, scene.player, g.party)
        assert wall.state == "grown" and not wall.rect.colliderect(T.hitbox(scene.player)), "grown back, pushed out"
        assert all(m.hp == 1 for m in g.party), "stung, never knocked out"
        check.frame(scene)
        n += 1
        # The Hollow's far ladder goes up to the Undertow Grotto, a flooded cave: only with Surf. Its water
        # carries a swimmer back, and surges sweep one back (never knocking one out) unless jumped.
        from game.world.level import TILE
        assert cave.rooms[2].stairs[-1].to == "4f"
        scene._take(cave.rooms[2].stairs[-1])
        assert not scene.next_scene and scene.panel, "no going up without Surf"
        g.hms.add("surf")
        g.party[0] = Monster.create("blastoise", 68)
        inst.index = 3
        scene = OverworldScene(inst, g, arrive="3f")
        assert scene.undertow and scene.level.has_water, "the Undertow Grotto"
        packs = [w for w in scene.wild if w.clones]
        battle = scene._battle(packs[-1], g.party, packs[-1].encounter, "Replica Pack", 0, boss=True)
        assert all(e.monster.clone == "tidalwave" for e in battle.enemies), "Tidal Wave replicas"
        lv, u = scene.level, scene.undertow
        col = max(range(8, lv.cols - 20), key=lambda c: sum(lv.water_at((c + k) * TILE + 8) for k in range(-8, 14)))
        scene.place_player(col * TILE + 8)
        u.wait = 99

        def swim(frames, jump_at=None):
            held = 0
            for _ in range(frames):
                d = u.surges[0].x - scene.player.x if u.surges else 999
                jump = jump_at is not None and jump_at[0] < d < jump_at[1] and not held
                held = 12 if jump else max(0, held - 1)
                scene.player.update(check.DT, Controls(jump=jump, jump_held=held > 0), lv)
                u.update(check.DT, scene.player, g.party)

        swim(2)
        x = scene.player.x
        swim(30)
        assert scene.player.surfing and scene.player.x < x - 20, "carried back by the current"
        for m in g.party:
            m.hp = 2
        u._start(scene.player)
        swim(90)
        assert all(m.hp == 1 for m in g.party), "caught by a surge, never knocked out"
        for m in g.party:
            m.hp = m.max_hp
        scene.place_player(col * TILE + 8)
        u.sweep, u.surges = 0.0, []
        u._start(scene.player)
        swim(90, jump_at=(50, 70))
        assert all(m.hp == m.max_hp for m in g.party), "a surge jumped"
        check.frame(scene)
        n += 1
        # The Grotto's far ladder goes up to the Windswept Chasm: only with Fly. Its gaps are too wide to
        # jump, but a Flying Pokémon glides the player across; a fall brings them back (never knocking one out).
        assert cave.rooms[3].stairs[-1].to == "5f"
        g.party[1] = Monster.create("alakazam", 66)  # (nobody to Fly)
        scene._take(cave.rooms[3].stairs[-1])
        assert not scene.next_scene and scene.panel, "no going up without Fly"
        g.party[1] = Monster.create("pidgeot", 68)
        inst.index = 4
        scene = OverworldScene(inst, g, arrive="4f")
        chasm, lv = scene.chasm, scene.level
        assert chasm and len(chasm.gaps) >= 3, "the Windswept Chasm's gaps"
        assert not any(chasm.in_gap(w.x) for w in scene.wild), "nobody stands over a gap"
        packs = [w for w in scene.wild if w.clones]
        battle = scene._battle(packs[-1], g.party, packs[-1].encounter, "Replica Pack", 0, boss=True)
        assert all(e.monster.clone == "skyfall" for e in battle.enemies), "Skyfall replicas"
        chasm.wait = 99

        def leap(gap, glide):
            scene.place_player(gap.left - 24)
            held, fell = 0, False
            for _ in range(150):
                jump = scene.player.on_ground and scene.player.x > gap.left - 12
                held = 12 if jump else max(0, held - 1)
                scene.player.update(check.DT, Controls(right=True, run=True, jump=jump, jump_held=held > 0), lv)
                gliding = glide and scene.player.x < gap.right + 8  # (let go past it: land, as a player would)
                if chasm.update(check.DT, scene.player, g.party, gliding or held > 0, scene._flier()):
                    scene.place_player(chasm.safe_x)
                    fell = True
                if fell or (scene.player.on_ground and scene.player.x > gap.right):
                    return fell
            return fell

        for m in g.party:
            m.hp = m.max_hp
        for gap in chasm.gaps:
            assert not leap(gap, True) and scene.player.x > gap.right, f"glided across the gap at {gap.col}"
        assert all(m.hp == m.max_hp for m in g.party)
        gap = max(chasm.gaps, key=lambda gp: gp.width)
        for m in g.party:
            m.hp = 2
        assert leap(gap, False) and scene.player.x < gap.left, "fell without gliding, carried back"
        assert all(m.hp == 1 for m in g.party), "a fall never knocks one out"
        check.frame(scene)
        n += 1
        # The Chasm's far end comes out at Victory Camp (a Pokémon Center: the checkpoint), and the
        # Summit goes on from there: first the Blackthorn Warren, the first mixed room: pitch dark,
        # walls of thorns to Cut, its packs mixing Blackout and Thorn Cage.
        summit = ROUTES["victory_summit"]
        assert cave.rooms[4].stairs[-1] == Stair("out", "victory_camp", 1) and cave.towns[1] == "victory_camp"
        camp = TOWNS["victory_camp"]
        assert camp.exit_to(cave.key) == "left" and camp.exit_to(summit.key) == "right", "the camp's ways"
        assert any(b.name == "Pokémon Center" for b in camp.buildings), "the camp's Pokémon Center"
        assert summit.towns == ("victory_camp", "indigo_plateau") and summit.rooms[0].stairs[0].to == "victory_camp"
        inst = Instance(summit, "indigo_plateau", came_from="victory_camp")
        assert inst.index == 0
        scene = OverworldScene(inst, g)
        assert scene.level.theme.dark and scene.thorns and scene.thorns.walls, "the Blackthorn Warren"
        packs = [w for w in scene.wild if w.clones]
        assert len(packs) == 4, "three packs and the boss's"
        for pack in packs:
            battle = scene._battle(pack, g.party, pack.encounter, "Replica Pack", 0, boss=pack is packs[-1])
            assert {e.monster.clone for e in battle.enemies} == {"blackout", "thorns"}, "mixed packs"
        wall = scene.thorns.walls[0]
        scene.place_player(wall.x)  # (on its footing: the way up to it can be a jump)
        assert scene.thorns.wall_at(scene.player) is wall
        scene.interact()
        assert wall.state == "cut", "Cut in the dark"
        check.frame(scene)
        n += 1
        # The Warren's far ladder goes up to the Drowned Quarry (Surf first): rocks fall (splashing
        # into the water) while the current runs back; its packs mix Avalanche and Tidal Wave.
        assert summit.rooms[0].stairs[-1].to == "7f"
        inst.index = 1
        scene = OverworldScene(inst, g, arrive="6f")
        assert scene.rockfall and scene.undertow and scene.level.has_water, "the Drowned Quarry"
        packs = [w for w in scene.wild if w.clones]
        for pack in packs:
            battle = scene._battle(pack, g.party, pack.encounter, "Replica Pack", 0, boss=pack is packs[-1])
            assert {e.monster.clone for e in battle.enemies} == {"avalanche", "tidalwave"}, "mixed packs"
        lv = scene.level
        col = next(c for c in range(10, lv.cols - 10) if lv.water_at(c * TILE + 8))
        scene.place_player(col * TILE + 8)
        for m in g.party:
            m.hp = 2
        scene.rockfall.wait, scene.undertow.wait = 0, 99
        for _ in range(30 * 40):  # (standing still: a rock hits sooner or later, never knocking one out)
            scene.player.update(check.DT, Controls(), lv)
            scene.rockfall.update(check.DT, scene.player, g.party)
            scene.undertow.update(check.DT, scene.player, g.party)
            if any(m.hp < 2 for m in g.party):
                break
        assert all(m.hp == 1 for m in g.party), "a rock in the water, never knocking one out"
        check.frame(scene)
        n += 1
        # The Quarry's far ladder goes up to the Starless Rift (Fly first), the last mixed room: the
        # chasm in the dark, every gap still glided across; its packs mix three specials each.
        assert summit.rooms[1].stairs[-1].to == "8f"
        inst.index = 2
        g.party[1] = Monster.create("pidgeot", 66)
        scene = OverworldScene(inst, g, arrive="7f")
        chasm, lv = scene.chasm, scene.level
        assert lv.theme.dark and chasm and len(chasm.gaps) >= 3, "the Starless Rift"
        packs = [w for w in scene.wild if w.clones]
        for pack in packs:
            battle = scene._battle(pack, g.party, pack.encounter, "Replica Pack", 0, boss=pack is packs[-1])
            kinds = {e.monster.clone for e in battle.enemies}
            assert {"skyfall", "blackout"} <= kinds and len(kinds) == len(battle.enemies), "three specials mixed"
        chasm.wait = 99
        for m in g.party:
            m.hp = m.max_hp
        for gap in chasm.gaps:
            assert not leap(gap, True) and scene.player.x > gap.right, f"glided across the gap at {gap.col}"
        check.frame(scene)
        n += 1
        # The Rift's far ladder goes up to the Crystal Heart, the last room: dark all through, a
        # stretch each for thorns, rockfall, a flooded basin and the chasm, in that order; its packs
        # bring three specials, its boss all five; its far doorway comes out at the Indigo Plateau.
        from game.scenes.gauntlet import within
        from game.world.level import TILE
        assert summit.rooms[2].stairs[-1].to == "9f" and summit.rooms[3].stairs[-1].to == "indigo_plateau"
        assert TOWNS["indigo_plateau"].exit_to(summit.key) == "left"
        inst.index = 3
        scene = OverworldScene(inst, g, arrive="8f")
        lv, spans, chasm = scene.level, scene.spans, scene.chasm
        assert lv.theme.dark and list(spans) == ["thorns", "rockfall", "undertow", "chasm"], "the Crystal Heart"
        assert scene.thorns.walls and all(within(spans["thorns"], w.x) for w in scene.thorns.walls), "thorns"
        water = [c for c in range(lv.cols) if lv.water_at(c * TILE + 1)]
        assert len(water) > 10 and all(within(spans["undertow"], c * TILE) for c in water), "the basin"
        assert len(chasm.gaps) >= 2 and all(within(spans["chasm"], gp.left) for gp in chasm.gaps), "the gaps"
        assert scene.crystals.spots, "the crystals"
        scene.place_player(spans["thorns"][0] - 4 * TILE)
        for _ in range(300):  # (out of its stretch, no rocks fall, no surges roll, no gusts blow)
            scene.rockfall.update(check.DT, scene.player, g.party)
            scene.undertow.update(check.DT, scene.player, g.party)
            chasm.update(check.DT, scene.player, g.party, False, None)
        assert not scene.rockfall.rocks and not scene.undertow.surges and not chasm.blow, "hazards out of place"
        packs = [w for w in scene.wild if w.clones]
        assert len(packs) == 5 and len(scene.boss.encounter) == 5
        for pack in packs:
            battle = scene._battle(pack, g.party, pack.encounter, "Replica Pack", 0, boss=pack is scene.boss)
            kinds = {e.monster.clone for e in battle.enemies}
            assert len(kinds) == len(battle.enemies) >= 3, "three specials (five for the boss), all different"
        chasm.wait = 99
        for gap in chasm.gaps:
            assert not leap(gap, True) and scene.player.x > gap.right, f"glided across the gap at {gap.col}"
        check.frame(scene)
        n += 1
    except Exception:
        check.fail("victory_road")
    return n


def check_victory_quests() -> int:
    """Victory Road's two parts: the Trials (a step per room's giant, beaten
    in the room, then out at Victory Camp) open the Summit, whose quest
    takes over to the Indigo Plateau; Victory Camp's Pokémon Center is the
    checkpoint; its Rhydon's side quest; an older save from when the road
    was one route and one quest carries over."""
    from types import SimpleNamespace
    from game import saves
    from game.mechanics.pokemon import Monster
    from game.scenes.overworld import OverworldScene
    from game.scenes.town import TownScene
    from game.world import quests
    from game.world.instance import ROUTES, Instance
    from game.world.towns import TOWNS
    from game.world.victory_quests import TRIALS
    n = 0
    try:
        cave, summit = ROUTES["victory_road"], ROUTES["victory_summit"]
        g = check.new_game()
        for key, quest in quests.QUESTS.items():
            if key not in ("victory_road", "victory_trials", "indigo_plateau", "crystal_shards"):
                g.quests[key] = len(quest.steps)
        g.quests["victory_road"] = 0
        g.party = [Monster.create("alakazam", 66), Monster.create("pidgeot", 66)]
        quests.reach(g, "league_gate")
        assert quests.is_active(g, "victory_trials") and not quests.is_active(g, "indigo_plateau"), "Trials first"
        assert quests.open_for(g, cave.needs) and not quests.open_for(g, summit.needs), "the Summit shut"
        assert quests.blocked_text(g, summit), "why the Summit's shut"
        n += 1
        inst = Instance(cave, "victory_camp", came_from="league_gate")
        for i, (room, _, power, _) in enumerate(TRIALS):  # (each room's giant beaten in its room)
            inst.index = i
            scene = OverworldScene(inst, g)
            assert power in quests.current(g, "victory_trials").text, f"the {power} trial's step"
            scene.battle_event = quests.Event()
            scene._after_battle(scene.boss, SimpleNamespace(won=True, lost=False))
            assert quests.step(g, "victory_trials") == i + 1, f"{room}'s giant beaten: the step done"
        assert not quests.open_for(g, summit.needs), "the Summit shut until the camp's reached"
        n += 1
        camp = TownScene(g, TOWNS["victory_camp"], arrive="victory_road")
        assert quests.is_done(g, "victory_trials") and quests.is_active(g, "indigo_plateau"), "Trials done"
        assert quests.open_for(g, summit.needs) and g.town == "victory_camp", "the Summit open, the camp a checkpoint"
        check.frame(camp)
        n += 1
        event = quests.talk(g, "camp_rhydon")  # (Violet Crystal: rock Pokémon on the Summit drop shards)
        assert quests.is_active(g, "crystal_shards") and event.dialogue, "Rhydon's side quest"
        quests.won_battle(g, "victory_road", ["golem"] * 30)
        assert not g.quest_counts.get("crystal_shards"), "no shards below the Summit"
        for _ in range(40):
            quests.won_battle(g, "victory_summit", ["kabutops", "haunter"])
        assert quests.current(g, "crystal_shards").kind == "talk", "five shards"
        quests.talk(g, "camp_rhydon")
        assert quests.is_done(g, "crystal_shards"), "handed to Rhydon"
        quests.reach(g, "indigo_plateau")
        assert quests.is_done(g, "indigo_plateau"), "the Summit climbed"
        n += 1
        # An older save: one route of nine rooms, the old quest at its only step, three giants beaten,
        # standing in 7F (now the Summit's second room).
        old = check.new_game()
        old.quests.update({k: len(q.steps) for k, q in quests.QUESTS.items()
                           if k not in ("victory_trials", "indigo_plateau", "crystal_shards")})
        old.quests["indigo_plateau"] = 0
        old.trainers |= {"boss:victory_road/1f", "boss:victory_road/2f", "boss:victory_road/6f"}
        where = {"kind": "route", "route": "victory_road", "destination": "indigo_plateau", "map": 6,
                 "rooms": {"5": {"x": 1}, "6": {"x": 2}, "2": {"x": 3}}, "came_from": "league_gate"}
        saves._split_victory_road(old, where)
        assert where["route"] == "victory_summit" and where["map"] == 1 and where["rooms"] == {"0": {"x": 1}, "1": {"x": 2}}
        assert "boss:victory_summit/6f" in old.trainers and "boss:victory_road/6f" not in old.trainers
        assert "indigo_plateau" not in old.quests and old.quests["victory_trials"] == 0
        quests.catch_up(old)
        assert quests.step(old, "victory_trials") == 2, "the giants already beaten: their steps done"
        done = check.new_game()
        done.quests.update({k: len(q.steps) for k, q in quests.QUESTS.items() if k != "victory_trials"})
        done.cleared["victory_road"] = 1
        saves._split_victory_road(done, {"kind": "town", "town": "indigo_plateau"})
        assert quests.is_done(done, "victory_trials") and done.cleared["victory_summit"] == 1, "a finished road"
        n += 1
    except Exception:
        check.fail("victory_quests")
    return n


def check_touch() -> int:
    """The touch stick: dragged, it holds the arrow keys it points to (both
    on a diagonal), and lifted it lets them go; the D-pad's buttons are
    gone, and A and taps still work."""
    from dataclasses import replace
    import pygame
    from game.engine import touch
    n = 0
    saved = touch.layout
    try:
        touch.layout = replace(touch.Layout(), stick=1)
        pygame.event.clear()
        (cx, cy), r = touch._stick_base()

        def keys():
            return {(pygame.key.name(e.key), e.type == pygame.KEYDOWN)
                    for e in pygame.event.get((pygame.KEYDOWN, pygame.KEYUP))}
        touch._finger(7, (cx + 2, cy + 2), False, (), drag=False)
        assert keys() == set(), "the stick's dead centre held a key"
        touch._finger(7, (cx - r * 0.7, cy), False, (), drag=True)
        assert keys() == {("left", True)} and touch.pressed()[pygame.K_LEFT], "dragged left"
        touch._finger(7, (cx - r * 2, cy - r * 2), False, (), drag=True)
        assert keys() == {("up", True)}, "dragged up-left: not both held"
        touch._finger(7, None, False, (), drag=False)
        assert keys() == {("left", False), ("up", False)} and not touch.pressed()[pygame.K_LEFT], "lifted"
        assert not [b for b in touch._buttons(False) if b.key in touch.DPAD and not b.pill], "D-pad still shown"
        n += 1
        a = next(b for b in touch._buttons(False) if b.label == "A")
        touch._finger(9, a.pos, False, (), drag=False)
        assert ("space", True) in keys(), "A with the stick on"
        touch._finger(9, None, False, (), drag=False)
        keys()
        touch.taps()
        touch._finger(10, (touch.view_rect().centerx, 200), False, (), drag=False)
        assert touch.taps(), "a tap off the stick"
        touch._finger(10, None, False, (), drag=False)
        touch.draw(check.WINDOW, False)
        n += 1
    except Exception:
        check.fail("touch: stick")
    finally:
        touch.layout = saved
    return n
