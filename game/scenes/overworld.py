"""Side-scrolling maps: what every map has (`MapScene`), and the maps of
an instance (`OverworldScene`), such as a route between two towns.

On an instance's maps, touching wild Pokémon starts a battle (beaten ones
are gone for the run), Poké Balls lying around (one item each) and the
rarer chests open with Up, and the doorway at the end of
the map leads on (Up). An instance with a boss ends with a boss group
guarding the doorway out; beating it opens the way and leaves a reward
chest. Towns are in town.py.

A dungeon's rooms (Mt. Moon) have ladders up and down (`Ladder`) to other
rooms and doorways out instead: Up (or Down, at a ladder down) uses them.
"""

import random
import zlib

import pygame

from .. import saves, settings
from ..dev import DEV
from ..engine import touch, ui
from ..engine.scene import Transition
from ..mechanics.items import ITEMS, Gear
from ..mechanics.loot import BOSS_GEAR, TRAINER_GEAR, ball_loot, boss_loot, chest_loot, dress, wild_loot
from ..mechanics.pokemon import SPECIES, Monster, animations
from ..world import fossils, hms, mansion, tileset, tower
from ..world.instance import Instance, Stair, rival_species
from ..world.level import SOLID, TILE, Spawn, extra_member
from ..world.player import FOOT_SINK, Controls
from ..world import quests
from ..world.spinners import layout_of
from ..world.progress import Game
from ..world.towns import TOWNS
from . import quest_ui
from .battle import BattleScene
from .gym import TeamPick
from .power_grid import AMBUSH, PowerGrid
from .spinners import SpinnerFloor
from .ninja import NinjaDojo
from .dig import DigScene, DigSite
from .quiz import STATE_KEY as QUIZ_KEY, QuizHall, QuizPanel
from .mansion import StatueHouse
from .psychic_pads import PsychicHall
from .boulders import STRENGTH, BoulderField
from .spores import SporeGarden
from . import victory_fx
from .rockfall import RockfallCave
from .thorns import CUT_ITEM, ThornWalls
from .undertow import UndertowGrotto
from .chasm import WindChasm
from . import gauntlet
from .map_scene import MapScene  # noqa: F401  (re-exported: town.py, mart.py, ...)
from .map_things import (HELP, SKATE_HELP, CONFIRM_KEYS, BACK_KEYS, WOOD, OUTLINE, TRACKED, EXTRA_FOE_CHANCE, LADDER_SEGMENT, GROUP_OVERLAP, BACK_ROW_SHADE, GROUP_JITTER, MIN_SQUEEZE, GROUP_REACH, FOLK_REACH, EVOLVE_COLOR, QUEST_MARK, EVOLVE_MARK, HAND_IN_MARK, quest_mark, door_label, draw_prompt, WildPokemon, _ghostly, _shaded, Chest, _flash_hole, _darkness, cut_light, Ball, Doorway, Ladder)  # noqa: F401  (re-exported)


class OverworldScene(MapScene):
    """One map of an instance."""

    def __init__(self, instance: Instance, game: Game, arrive: str = ""):
        """`arrive` (a dungeon room): the room or town key the player came
        from; they arrive at the stair or doorway from there."""
        super().__init__(game, instance.level())
        self.instance = instance
        level, palette = self.level, self.level.theme.palette
        route = instance.route
        # Victory Road's Windswept Chasm: its gaps carved out first (the tiles
        # drawn again; wild groups in the way moved aside), gusts.
        # Its last room, the Crystal Heart: a stretch of the room per puzzle
        # (the basin flooded first), crystals glowing in the dark.
        room = instance.room
        self.spans = (dict(zip(room.puzzles, gauntlet.spans(level, len(room.puzzles))))
                      if room and room.zoned else {})
        if "undertow" in self.spans:
            gauntlet.flood(level, self.spans["undertow"], random.Random(instance.seed + 1),
                           [(c + 0.5) * TILE for c in level.stairs])
            self.has_water = level.has_water
        self.chasm = None
        if room and "chasm" in room.puzzles:
            self.chasm = WindChasm(level, [(c + 0.5) * TILE for c in level.stairs] + [x for x, _ in level.balls]
                                   + [x for x, _ in level.chests], random.Random(instance.seed),
                                   self.spans.get("chasm"))
        if self.chasm or self.spans:
            self.tiles = tileset.render(level)
        game.visited.add(route.key)
        # Trainers stand in for some of the map's wild groups (each always at
        # the same one, beaten or not); a gym has nothing else.
        trainers = [t for t in route.trainers if t.map == instance.index]
        first = [t for t in trainers if t.first][:1]  # (the rival: at the first spot)
        rest = [t for t in trainers if t not in first]
        placed = dict(zip([0] if first else [], first))
        offset = len(placed)
        placed |= {offset + i: t for i, t in zip(_spread(len(level.spawns) - offset, len(rest)), rest)}
        for i, trainer in placed.items():
            if i < len(level.spawns):  # (the rival's starter depends on the player's)
                level.spawns[i].encounter = [(rival_species(sp, game.rival_starter), lv) for sp, lv in trainer.team]
        # Each one fighting after the first gives every wild group a chance
        # (`EXTRA_FOE_CHANCE`) of one more Pokémon: with two, about half have
        # one more; with three, one more on average (the same ones each time
        # this map is shown).
        chances = quests.active_limit(game) - 1
        if route.wild and chances:
            rng = random.Random(instance.seed * 7919 + instance.index)
            for i, spawn in enumerate(level.spawns):
                for _ in range(chances):
                    if i not in placed and rng.random() < EXTRA_FOE_CHANCE:
                        spawn.encounter = list(spawn.encounter) + [extra_member(level.theme, rng, spawn.land)]
        self.wild = []
        for i, spawn in enumerate(level.spawns):
            trainer = placed.get(i)
            if (trainer and not quests.trainer_beaten(game, trainer.key)) or (not trainer and route.wild):
                self.wild.append(WildPokemon(spawn, level=level))
                self.wild[-1].trainer = trainer
                self.wild[-1].clones = trainer.clones if trainer else ()
        room = instance.room
        self.trainer = room.trainer if room else route.trainer  # whose team the boss group is ("" = wild)
        # A boss is a boss once: beaten, it's an ordinary group there on later
        # trips (its normal size; no boss loot, no chest, the way out open),
        # unless a quest wants it beaten (again).
        # (The Battle Tower's masters are there every run.)
        beaten = not route.tower and (level.boss and self._boss_key() in game.trainers
                                      or game.cleared[route.key] > 0) and not quests.boss_wanted(game, route.key)
        if level.boss and route.boss_after and (route.boss_after[0] in game.trainers
                                                or (route.boss_after[0] in quests.QUESTS
                                                    and quests.is_done(game, route.boss_after[0]))):
            level.boss.encounter, self.trainer = list(route.boss_after[1]), ""  # the quest's boss is beaten
        elif level.boss and route.boss_extra and quests.active_limit(game) >= 2:
            level.boss.encounter = list(level.boss.encounter) + list(route.boss_extra)  # (more of them for a pair)
        if level.boss:  # the rival's starter depends on the player's
            level.boss.encounter = [(rival_species(species, game.rival_starter), lv) for species, lv in level.boss.encounter]
        if level.boss and beaten:
            if not route.boss_after:  # (the group it led, without the extras for a pair)
                level.boss.encounter = [(rival_species(sp, game.rival_starter), lv) for sp, lv in (room.boss_group if room else
                                                                                route.boss_group or level.boss.encounter)]
            self.trainer = ""
            self.wild.append(WildPokemon(level.boss, level=level))
            self.wild[-1].trainer = None
            self.boss = None
        else:
            scale = (room.boss_scale if room and room.boss_scale else instance.route.boss_scale)
            self.boss = WildPokemon(level.boss, boss=True, scale=scale, level=level) if level.boss else None
            if self.boss and room:
                self.boss.clones = room.boss_clones
        if self.boss:
            self.wild.append(self.boss)
            # A one-of-a-kind piece its leader wears (Tony's Bike Helmet), shown on the map, until won.
            if self._boss_wears():
                self.boss.hat = ITEMS[route.boss_wears[0]].sprite
        # No roadside chests (the map still has spots for them): chests are
        # special, only bosses leave one (`_boss_beaten`).
        self.chests: list[Chest] = []
        self.balls = [Ball(x, y) for x, y in level.balls] if route.wild else []
        # The Vermilion Gym's trash cans and electric fence (solved once, it stays open).
        self.grid = (PowerGrid(level, random.Random(instance.seed), self._puzzle_key() in game.trainers)
                     if route.puzzle == "trash_cans" and self.boss else None)
        # The Celadon Gym's drifting spore clouds.
        # (the Power Plant's loose sparks work the same way; both need the arena's boss)
        # The Rocket Hideout's spinner floors.
        layout = layout_of(instance.room.puzzle if instance.room else route.puzzle)
        self.spinners = SpinnerFloor(level, layout) if layout else None
        self.spores = (SporeGarden(level, random.Random(instance.seed), sparks=route.puzzle == "sparks")
                       if route.puzzle in ("spores", "sparks") and level.boss else None)
        # The Fuchsia Gym's invisible walls and poison vents (carved in now: the tiles are already drawn).
        self.dojo = NinjaDojo(level, random.Random(instance.seed)) if route.puzzle == "ninja" and level.boss else None
        # The Saffron Gym's psychic barriers and warp pads (carved in now too).
        self.hall = (PsychicHall(level, random.Random(instance.seed)) if route.puzzle == "psychic" and level.boss
                     else None)
        # The Pokémon Mansion's gates and statue switches (carved in now too; which gates are open is the trip's).
        lay = mansion.layout(instance.room)
        self.house = (StatueHouse(level, lay, instance.rooms.get(mansion.STATE_KEY, {}).get("blue", False))
                      if lay else None)
        # The Cinnabar Gym's quiz machines (one per wave; answered this trip, they stay answered).
        self.quiz = (QuizHall(level, instance.seed, instance.rooms.get(QUIZ_KEY, {}).get("answers"))
                     if route.puzzle == "quiz" and self.boss else None)
        # A glinting rock to dig at (world/fossils.py): once a trip, with the Excavation Kit.
        self.dig_site = (DigSite.place(level, self.balls) if fossils.can_dig(game) and fossils.DUG_KEY not in
                         instance.rooms and fossils.site_map(route, instance.seed) == instance.index else None)
        # The doorways in and out; a dungeon room has its stairs instead.
        art = level.theme.doorway
        self.entry = Doorway(level.entry_x, level.ground_y(level.entry_x), palette, art=art)
        self.exit = Doorway(level.exit_x, level.ground_y(level.exit_x), palette, sealed=bool(self.boss), art=art)
        self.stairs: list[tuple[Stair, Doorway | Ladder]] = []
        if room:
            for i, (stair, col) in enumerate(zip(room.stairs, level.stairs)):
                x = col * TILE + TILE / 2
                sealed = bool(self.boss) and i == len(room.stairs) - 1  # the boss guards the last one
                thing = (Doorway(x, level.ground_y(x), palette, sealed, art) if stair.kind == "out"
                         else Ladder(stair.kind, x, level.ground_y(x), self._ceiling_y(col), sealed))
                self.stairs.append((stair, thing))
            self.exit = self.stairs[-1][1]  # (what the boss guards)
            here = next((thing for stair, thing in self.stairs if stair.to == (arrive or instance.came_from)), None)
            if here:
                self.place_player(here.x, 1 if here.x < level.width / 2 else -1)
        # Strength's boulders, over the stairs they block (`Room.boulders`; carved in now too).
        covered = [thing.x for stair, thing in self.stairs if room and stair.to in room.boulders]
        self.boulders = BoulderField(level, covered, zlib.crc32(route.key.encode())) if covered else None
        # Who stands in a dungeon room to talk to (`Room.folk`: the S.S. Anne's Captain).
        self.folk = [(folk, col * TILE + TILE / 2) for (_, folk), col in zip(room.folk, level.folk_cols)
                     if not (folk.gone_after and quests.gone(game, folk.gone_after))] if room else []
        self.chats: dict[str, int] = {}  # their key -> chat lines said
        self.aura = victory_fx.PsychicAura() if victory_fx.has_aura(route.key) else None  # (Mewtwo, felt)
        # Victory Road's Rockfall Gallery: rocks breaking off the ceiling.
        self.rockfall = (RockfallCave(level, random.Random(instance.seed), self.spans.get("rockfall"))
                         if room and "rockfall" in room.puzzles else None)
        # ... and its Thornwood Hollow: walls of thorns to Cut (they grow back).
        self.thorns = (ThornWalls(level, [thing.x for _, thing in self.stairs] + [w.x for w in self.wild]
                                  + [c.x for c in self.chests] + [b.x for b in self.balls], self.spans.get("thorns"))
                       if room and "thorns" in room.puzzles else None)
        # ... and its Undertow Grotto: the water runs back, surges roll through.
        self.undertow = (UndertowGrotto(level, random.Random(instance.seed), self.spans.get("undertow"))
                         if room and "undertow" in room.puzzles else None)
        self.crystals = (gauntlet.Crystals(level, [thing.x for _, thing in self.stairs]) if self.spans else None)
        self.fighting: tuple[WildPokemon, BattleScene] | None = None
        self.battle_event = quests.Event()  # quests started by the last battle's drops
        if str(instance.index) in instance.rooms:  # back in a room left earlier this trip
            self._apply_room_state(instance.rooms[str(instance.index)])

    def _ceiling_y(self, col: int) -> float:
        """The bottom of the cave's ceiling over `col` (a ladder up reaches it)."""
        row = 0
        while row < len(self.level.grid) and self.level.grid[row][col] == SOLID:
            row += 1
        return max(row * TILE, self.level.ground_y(col * TILE) - 9 * TILE)

    def where(self) -> str:
        inst = self.instance
        if inst.route.tower:
            text = f"Battle Tower {inst.route.name}"
        elif inst.room:
            text = f"{inst.route.name} {inst.room.name}"
        else:
            text = f"{inst.route.name}   map {inst.index + 1}/{inst.maps}   to {TOWNS[inst.destination].name}"
        if self.boss and inst.route.tower:
            text += "   the master awaits!" if self.boss in self.wild else "   floor cleared!"
        elif self.boss:
            text += "   the way out is guarded!" if self.boss in self.wild else "   the way out is open"
        return text

    def _ball_at_player(self) -> Ball | None:
        return next((b for b in self.balls if not b.taken and self.player.body_rect.colliderect(b.rect)), None)

    def _chest_at_player(self) -> Chest | None:
        """A closed chest the player is standing at."""
        return next((c for c in self.chests if not c.opened and self.player.body_rect.colliderect(c.rect)),
                    None)

    def _at_exit(self) -> bool:
        return not self.exit.sealed and self.player.body_rect.colliderect(self.exit.rect)

    def _stair_at_player(self) -> tuple[Stair, Doorway | Ladder] | None:
        """The (open) stair or doorway of a dungeon room the player stands at."""
        return next(((stair, thing) for stair, thing in self.stairs
                     if not thing.sealed and self.player.body_rect.colliderect(thing.rect)
                     and not (self.boulders and self.boulders.covers(thing.x))), None)

    def _folk_at_player(self):
        """(folk, x) of who the player stands next to, if anyone."""
        return next(((f, x) for f, x in self.folk if abs(self.player.x - x) < FOLK_REACH), None)

    def _folk_anim(self, folk):
        species = SPECIES[folk.species_for(self.game.starter)]
        return species, animations(species)["idle"]

    def _folk_top(self, folk, x: float) -> float:
        species, anim = self._folk_anim(folk)
        return anim.body_rect(0, x, self.level.ground_y(x) + species.foot_sink + FOOT_SINK).top

    def markers(self) -> list[tuple[float, float, tuple]]:
        """Over a room's folk: a quest step that waits for them."""
        near = self._folk_at_player()
        return [(x, self._folk_top(folk, x) - 4, quest_mark(quest)) for folk, x in self.folk
                if not (near and near[0] is folk) for quest in quests.folk_quests(self.game, folk.key)]

    def _talk(self, folk) -> None:
        """A quest step that waits for them, else their next chat line."""
        event = quests.talk(self.game, folk.key)
        if event:
            self.show_event(event)
            saves.autosave(self)
        elif folk.lines:
            said = self.chats.get(folk.key, 0)
            self.chats[folk.key] = said + 1
            self.show(quest_ui.Dialogue([(folk.name_for(self.game.starter), folk.lines[said % len(folk.lines)])]))

    def _ask(self, i: int) -> None:
        """Quiz machine `i` (the Cinnabar Gym): its question, once a trip."""
        quiz = self.quiz
        if quiz.answers[i] is not None:
            line = ("The machine's screen reads: CORRECT! Its wave will fight one short." if quiz.answers[i] else
                    "The machine's screen reads: WRONG! Its wave waits in the arena at full strength.")
            self.show(quest_ui.Dialogue([("", line)]))
            return

        def answered(right: bool) -> None:
            quiz.answers[i] = right
            self.instance.rooms[QUIZ_KEY] = {"answers": quiz.answers}
            saves.autosave(self)

        self.show(QuizPanel(i + 1, quiz.questions[i], answered))

    def _dig(self) -> None:
        """Dig at the glinting rock (scenes/dig.py); it's gone for the trip after."""
        inst = self.instance

        def done(names: list[str]) -> None:
            fossils.give(self.game, names)
            inst.rooms[fossils.DUG_KEY] = {"done": True}
            self.dig_site = None
            if any(n in fossils.FOSSILS for n in names):
                self.show_event(quests.dug(self.game))
            saves.autosave(self)

        things = fossils.things(self.game, inst.route.key, inst.seed)
        self.next_scene = Transition(self, DigScene(self, things, done, seed=inst.seed), flashes=0)

    def _puzzle_key(self) -> str:
        return f"puzzle:{self.instance.route.key}"

    def _search(self, i: int) -> None:
        """Rummage in trash can `i` (the gym's puzzle)."""
        lines, ambush = self.grid.search(i)
        if self.grid.open:
            self.game.trainers.add(self._puzzle_key())
        if not ambush:
            self.show(quest_ui.Dialogue([("", line) for line in lines]))
            return
        x = self.grid.cans[i]  # out it pops: a wild group standing there, which fights at once
        voltorb = WildPokemon(Spawn(x, self.level.ground_y(x), list(AMBUSH)), level=self.level)
        voltorb.armed = False
        self.wild.append(voltorb)
        self.show(quest_ui.Dialogue([("", line) for line in lines]), after=lambda: self._fight(voltorb))

    @property
    def rider(self):
        """On the map: as MapScene's, but gliding over the Windswept Chasm, the bird carrying the player."""
        if self.chasm and self.chasm.gliding and (flier := self._flier()):
            return flier
        return super().rider

    def _flier(self):
        """The party's first Flying Pokémon (it glides the player over the Chasm), or None."""
        return next((m for m in self.party if "flying" in m.species.types), None)

    def interact(self) -> None:
        chest, ball = self._chest_at_player(), self._ball_at_player()
        folk = self._folk_at_player()
        can = self.grid.can_at(self.player.x) if self.grid else None
        statue = self.house.statue_at(self.player.x) if self.house else None
        journal = self.house.journal_at(self.player.x) if self.house else None
        machine = self.quiz.machine_at(self.player.x) if self.quiz else None
        thorns = self.thorns.wall_at(self.player) if self.thorns else None
        if thorns:
            self.thorns.cut(thorns, CUT_ITEM in self.bag.key_items and hms.can_cut(self.game), self.party)
        elif machine is not None:
            self._ask(machine)
        elif self.dig_site and self.dig_site.at(self.player.x):
            self._dig()
        elif statue is not None:
            lines = self.house.flip()
            self.instance.rooms[mansion.STATE_KEY] = {"blue": self.house.blue}
            self.show(quest_ui.Dialogue([("", line) for line in lines]))
        elif journal:
            self.show(quest_ui.Dialogue([("", line) for line in journal[1]]))
        elif can is not None:
            self._search(can)
        elif self.grid and self.grid.at_fence(self.player.x):
            self.show(quest_ui.Dialogue([("", line) for line in self.grid.SIGN]))
        elif folk:
            self._talk(folk[0])
        elif ball:
            self._pick_up(ball)
        elif chest:
            self._open(chest)
        elif self.stairs:
            at = self._stair_at_player()
            if at:
                self._take(at[0])
        elif self._at_exit():
            self._go_on()

    def interact_down(self) -> None:
        at = self._stair_at_player()
        if at and at[0].kind == "down":
            self._take(at[0])

    def prompt(self) -> tuple[float, float] | None:
        thorns = self.thorns.wall_at(self.player) if self.thorns else None
        if thorns:
            return thorns.x, self.player.feet_y - 44
        if self.dig_site and self.dig_site.at(self.player.x):
            return self.dig_site.x, self.dig_site.ground - 44
        machine = self.quiz.machine_at(self.player.x) if self.quiz else None
        if machine is not None:
            x = self.quiz.machines[machine]
            return x, self.level.ground_y(x) - 64
        if self.house:
            x = self.house.statue_at(self.player.x) or (self.house.journal_at(self.player.x) or (None,))[0]
            if x is not None:
                return x, self.level.ground_y(x) - 52
        can = self.grid.can_at(self.player.x) if self.grid else None
        if can is not None:
            x = self.grid.cans[can]
            return x, self.level.ground_y(x) - 34
        if self.grid and self.grid.at_fence(self.player.x):
            return self.grid.fence_x - 30, self.level.ground_y(self.grid.fence_x) - 44
        folk = self._folk_at_player()
        if folk:
            return folk[1], self._folk_top(*folk) - 12
        ball = self._ball_at_player()
        if ball:
            return ball.x, ball.feet_y - 26
        chest = self._chest_at_player()
        if chest:
            return chest.x, chest.feet_y - 62
        if self.stairs:
            at = self._stair_at_player()
            if not at:
                return None
            thing = at[1]
            return thing.x, (thing.prompt_top if isinstance(thing, Ladder) else thing.feet_y - 66)
        if self._at_exit():
            return self.exit.x, self.exit.feet_y - 66
        return None

    def _pick_up(self, ball: Ball) -> None:
        ball.taken = True
        rewards = ball_loot().roll()
        for r in rewards:
            r.give(self.bag)
        self.show(ui.ListPanel("You found:", [r.row() for r in rewards], (320, 140)))
        saves.autosave(self)

    def _open(self, chest: Chest) -> None:
        chest.opened = True
        rewards = chest.loot.roll(level=random.randint(*chest.levels))
        for r in rewards:
            r.give(self.bag)
        self.show(ui.ListPanel("The chest contained:", [r.row() for r in rewards], (320, 140)))
        saves.autosave(self)

    def _take(self, stair: Stair) -> None:
        """Up or down a ladder to another room of the dungeon, or out of a
        doorway into a town (going through to the far end clears it). The
        room left keeps what's been beaten and opened for this trip."""
        inst = self.instance
        inst.rooms[str(inst.index)] = self.room_state()
        if stair.kind == "out":
            through = inst.through(stair)
            if through:
                self.game.cleared[inst.route.key] += 1
            next_map = town_scene(self.game, TOWNS[stair.to], arrive=inst.route.key)
            if through:  # (a quest step to walk it through)
                next_map.show_event(quests.cleared(self.game, inst.route.key))
        else:
            here = inst.room.key
            index = next(i for i, room in enumerate(inst.route.rooms) if room.key == stair.to)
            to = inst.route.rooms[index]
            why = ((hms.can_surf(self.game) if to.theme and to.theme.sea or "undertow" in to.puzzles else "")
                   or (quests.can_fly(self.game) if "chasm" in to.puzzles else ""))  # (water: Surf first; a chasm: Fly)
            if why and not DEV.open_doors:
                self.show(quest_ui.Dialogue([("", why)]))
                return
            inst.index = next(i for i, room in enumerate(inst.route.rooms) if room.key == stair.to)
            next_map = OverworldScene(inst, self.game, arrive=here)
        saves.autosave(next_map)
        self.next_scene = Transition(self, next_map, flashes=0)

    def _go_on(self) -> None:
        """Through the doorway: the next map, or into the town at the end of
        the route after the last. Either way, autosave where the player arrives."""
        inst = self.instance
        if inst.route.tower:  # (the Battle Tower: on up, or stop)
            self._tower_choice()
            return
        if inst.final:
            self.game.cleared[inst.route.key] += 1
            town = TOWNS[inst.destination]
            next_map = town_scene(self.game, town, arrive=inst.route.key)
            next_map.show_event(quests.cleared(self.game, inst.route.key))
        else:
            inst.index += 1
            next_map = OverworldScene(inst, self.game)
        saves.autosave(next_map)
        self.next_scene = Transition(self, next_map, flashes=0)

    def _after_battle(self, wild: WildPokemon, battle: BattleScene) -> None:
        if battle.won:
            self.wild.remove(wild)
            if wild.trainer:  # beaten for good (and maybe a quest step: the rival)
                self.game.trainers.add(wild.trainer.key)
            self.show_event(self.battle_event)
            if wild.trainer:
                self.show_event(quests.defeat(self.game, wild.trainer.key))
            if wild is self.boss and self.instance.route.tower:  # a Battle Tower floor cleared
                self._boss_beaten()
                self._tower_choice()
            elif wild is self.boss:
                self.game.trainers.add(self._boss_key())  # (an ordinary group from now on)
                route = self.instance.route
                if route.boss_key and self.trainer and route.boss_key not in self.game.trainers:
                    self.game.trainers.add(route.boss_key)  # a one-time boss trainer (the Rocket): its gift
                    if route.boss_gift:
                        self.bag.add_medicine(route.boss_gift, 1)
                    self.show_event(quests.Event(dialogue=list(route.boss_dialogue)))
                self._boss_beaten()
                self.show_event(quests.defeat(self.game, route.key))
                if self.instance.room:  # (a dungeon room's boss: Victory Road's trials)
                    self.show_event(quests.defeat(self.game, self._boss_key()))
            saves.autosave(self)
        elif not battle.lost and wild is self.boss:  # ran from the boss: back off, it's still in the way
            self._back_off(wild)
        elif not battle.lost:  # ran from a pack: it's gone, as if beaten (no rewards)
            self.wild.remove(wild)
        else:
            town = TOWNS[self.game.town]
            if self.instance.route.tower:
                self.show(ui.ListPanel("Your party fainted...", [("The run is over: no chest this time.", ui.WHITE, ""),
                                                                 (f"You hurry back to {town.name}.", ui.WHITE, "")],
                                       (320, 140)), after=self._fainted)
                return
            self.show(ui.ListPanel("Your party fainted...", [(f"You hurry back to {town.name}.", ui.WHITE, "")],
                                   (320, 140)), after=self._fainted)

    def _repelled(self, wild: WildPokemon) -> bool:
        """A Repel is on and `wild` is a wild pack (no trainer) all below the lead's level."""
        return (self.game.repel > 0 and not wild.trainer and not self.instance.route.tower
                and max(level for _, level in wild.encounter) < self.party[0].level)

    def _repel_steps(self, walked: float) -> None:
        """A Repel wears off by steps: a tile walked is a step."""
        if self.game.repel <= 0 or not walked:
            return
        self._repel_walked = getattr(self, "_repel_walked", 0.0) + walked
        steps, self._repel_walked = divmod(self._repel_walked, TILE)
        self.game.repel = max(0, self.game.repel - int(steps))
        if self.game.repel == 0:
            self.show(quest_ui.Dialogue([("", "The Repel's effect wore off.")]))

    def _back_off(self, wild: WildPokemon) -> None:
        """After running from `wild`: put the player clear of it, on the side
        they met it from (so running away never gets anyone past a pack),
        and have it ready to fight again."""
        x = self.player.x
        for _ in range(40):
            self.place_player(x, -wild.came_from)
            if not wild.touches(self.player.body_rect, self.level):
                break
            x = min(max(x + wild.came_from * TILE / 2, TILE), self.level.width - TILE)
        self.place_player(min(max(x + wild.came_from * TILE, TILE), self.level.width - TILE), -wild.came_from)
        wild.armed = True

    def _tower_choice(self) -> None:
        """A Battle Tower floor is cleared: on up to the next (no healing),
        or stop and claim the run's chest, back in the lobby."""
        from . import battle_tower  # (it builds on this module)
        floor = self.instance.route.tower
        self.game.tower_best = max(self.game.tower_best, floor)
        choice = battle_tower.TowerChoice(floor, tower.top_floor(self.game))

        def chosen():
            if choice.picked == "climb":
                inst = Instance(tower.TOWER_ROUTES[tower.floor_key(floor + 1)], tower.LOBBY_TOWN)
                self.next_scene = Transition(self, OverworldScene(inst, self.game), flashes=0)
            elif choice.picked == "claim":
                self.show(battle_tower.claim(self.game, floor), after=self._to_lobby)
        self.show(choice, after=chosen)

    def _to_lobby(self) -> None:
        from .battle_tower import TowerLobbyScene
        lobby = TowerLobbyScene(self.game)
        saves.autosave(lobby)
        self.next_scene = Transition(self, lobby, flashes=0)

    def _boss_wears(self) -> tuple | None:
        """(item, rarity, item level) the boss's leader wears and drops for
        sure (`Route.boss_wears`), if it hasn't been won yet."""
        route = self.instance.route
        if route.boss_wears and route.boss_key not in self.game.trainers:
            return route.boss_wears
        return None

    def _boss_key(self) -> str:
        """What `Game.trainers` keeps once this map's boss is beaten."""
        room = self.instance.room
        return f"boss:{self.instance.route.key}" + (f"/{room.key}" if room else "")

    def _boss_beaten(self) -> None:
        """The way out opens, and the boss leaves its chest (`Route.boss_chest`):
        a plain one (a chest's loot, at the boss's rarities) or a gym's fancy
        one (the boss loot); none if its loot comes with the battle, or there
        is none."""
        self.exit.sealed = False
        route, room = self.instance.route, self.instance.room
        kind = (room.boss_chest if room and room.boss_chest else route.boss_chest)  # (a bonus room's own)
        rarities = room.boss_loot if room and room.boss_loot else route.boss_loot
        if kind not in ("plain", "fancy"):
            return
        fancy = kind == "fancy"
        x = self.level.boss_chest_x
        top = max(lv for _, lv in self.level.boss.encounter)  # the boss group's highest level
        loot = boss_loot(rarities) if fancy else chest_loot(rarities)
        self.chests.append(Chest(x, self.level.ground_y(x), loot, (top, top), fancy=fancy))

    def _fainted(self) -> None:
        """Back to the last town visited, where the party is healed."""
        town = town_scene(self.game, TOWNS[self.game.town], arrive="home")
        saves.autosave(town)
        self.next_scene = Transition(self, town, flashes=0)

    def update(self, dt: float) -> None:
        # Back from a battle. (Not while still heading into it: a gym's waves
        # start from the team pick, closed by a key press, and the map is
        # updated once more in that frame.)
        if self.fighting and not self.next_scene:
            self._after_battle(*self.fighting)
            self.fighting = None
        before = self.player.x
        super().update(dt)
        self._repel_steps(abs(self.player.x - before))
        if self.grid:  # the electric fence holds the player back
            self.player.x = self.grid.blocks(self.player.x)
        if self.panel:
            return
        if self.spores:
            self.spores.update(dt, self.t, self.player.body_rect, self.party, random)
        if self.dojo:
            self.dojo.update(dt, self.t, self.player, self.party, random)
        pulsed = bool(self.aura) and self.aura.crossed(self.t - dt, self.t)  # (Mewtwo's psychic pulse)
        if self.rockfall:
            self.rockfall.update(dt, self.player, self.party, pace=(self.player.x - before) / dt if dt else 0.0,
                                 pulsed=pulsed)
        if self.crystals:
            self.crystals.update(dt, pulsed)
        if self.thorns:
            self.thorns.update(dt, self.player, self.party)
        if self.chasm and self.chasm.update(dt, self.player, self.party, touch.pressed()[pygame.K_SPACE],
                                            self._flier(), pulsed=pulsed):
            self.place_player(self.chasm.safe_x)  # (fell: carried back)
            self.player.vy = 0.0
        if self.undertow:
            self.undertow.update(dt, self.player, self.party, pulsed=pulsed)
        if self.boulders:
            keys = touch.pressed()
            pressing = (1 if keys[pygame.K_RIGHT] else 0) - (1 if keys[pygame.K_LEFT] else 0)
            self.boulders.update(dt, self.player, pressing, STRENGTH in self.bag.key_items, self.party[0].name)
        if self.house:
            self.house.update(dt)
        if self.hall:
            to = self.hall.update(dt, self.player)
            if to is not None:  # warped
                self.place_player(to, self.player.facing)
        for wild in self.wild:
            wild.facing = 1 if self.player.x > wild.x else -1
            touching = wild.touches(self.player.body_rect, self.level)
            if (DEV.skip_packs or self._repelled(wild)) and wild is not self.boss:  # (dev mode, or a Repel:
                wild.armed = not touching   # walk straight through, and not caught in it once it's off)
                continue
            if touching and wild.armed:
                if wild is self.boss and self.instance.route.waves:  # a gym's arena: pick the team first
                    pick = TeamPick(self.instance.route, self.party, quests.active_limit(self.game))
                    self.show(pick, after=lambda: pick.team and self._start_waves(wild, pick.team))
                else:
                    self._fight(wild)
            wild.armed = not touching

    def _battle(self, wild: WildPokemon, party: list[Monster], encounter: list[tuple[str, int]],
                trainer: str, prize: int, boss: bool, **extra) -> BattleScene:
        """A battle against `encounter` (the battle `wild` is fought for)."""
        # Trainers' and bosses' Pokémon have some talents (every other open tier); wild ones none.
        enemies = [Monster.create(species, level, talents="half" if boss or trainer else "none")
                   for species, level in encounter]
        for enemy, special in zip(enemies, self._clones(wild)):  # replicas (Victory Road's packs)
            if special:
                enemy.make_replica(special)
        if boss:
            for enemy, scale in zip(enemies, wild.scales):
                enemy.scale = scale
        route = self.instance.route
        if route.tower:  # the Battle Tower: talents and gear by its tier, nothing dropped, no prize
            enemies = [Monster.create(species, level, talents=tower.TALENTS[tower.tier(route.tower)])
                       for species, level in encounter]
            if boss:
                for enemy, scale in zip(enemies, wild.scales):
                    enemy.scale = scale
            for i, enemy in enumerate(enemies):
                tower.dress_up(enemy, route.tower, master=boss and i == 0)
            extra.setdefault("drops", False)
            prize = 0
        elif boss or trainer:  # they wear gear (the boss itself 2 pieces), which can drop
            for i, enemy in enumerate(enemies):
                dress(enemy, route.boss_loot if boss else route.loot, BOSS_GEAR if boss and i == 0 else TRAINER_GEAR)
            if boss and self._boss_wears():  # (Tony's helmet: on his head, and it always drops)
                item, rarity, level = self._boss_wears()
                enemies[0].equip(Gear.roll(item, rarity, level=level))
        battle = BattleScene(self, party, enemies, self.bag, loot=wild_loot(route.boss_loot if boss else route.loot),
                             backdrop=self.level.theme.backdrop, boss=boss, trainer=trainer,
                             prize=prize_money(prize, encounter) if trainer and prize else 0,
                             bonus=None if route.tower else boss_loot(route.boss_loot) if (boss and route.boss_chest == "battle") or (
                                 wild.trainer and wild.trainer.boss_loot) else None,
                             on_win=lambda key=route.key, defeated=[s for s, _ in encounter], wild=not (boss or trainer):
                                 quests.won_battle(self.game, key, defeated, self.battle_event, recruits=wild),
                             evolves=lambda m: quests.can_evolve(self.game, m), sky=route.sky, **extra)
        self.fighting = (wild, battle)
        return battle

    def _clones(self, wild: WildPokemon) -> tuple[str, ...]:
        """Which of `wild`'s members are replicas: each one's special ("": real)."""
        if wild.trainer:
            return wild.trainer.clones
        room = self.instance.room
        return room.boss_clones if room and wild is self.boss else ()

    def _fight(self, wild: WildPokemon) -> None:
        """Into battle with a group on the map, the active party members
        (`quests.fighters`)."""
        boss = wild is self.boss
        wild.came_from = -1 if self.player.x < wild.x else 1  # (the player's side: back there after running)
        boss_prize = self.instance.room.prize if self.instance.room else self.instance.route.prize
        trainer, prize = (self.trainer, boss_prize) if boss else (
            (wild.trainer.name, wild.trainer.prize) if wild.trainer else ("", 0))
        self.battle_event = quests.Event()  # quests a battle's drops start
        self.next_scene = Transition(self, self._battle(wild, quests.fighters(self.game), wild.encounter, trainer, prize,
                                                        boss))

    def _start_waves(self, boss: WildPokemon, team: list[Monster]) -> None:
        """A gym's arena: its waves, then the boss group, one battle straight
        after another (no healing in between), fought by `team` alone. Losing
        any of them is losing the gym; the last one is the boss battle."""
        route = self.instance.route
        # (the Cinnabar Gym: a right answer sends its wave in one Pokémon short)
        waves = [(w.name, self.quiz.wave_team(i, w.team) if self.quiz else list(w.team), w.prize)
                 for i, w in enumerate(route.waves)]
        waves += [(self.trainer, boss.encounter, route.prize)]

        def battle(i: int) -> BattleScene:
            name, encounter, prize = waves[i]
            last = i == len(waves) - 1
            return self._battle(boss, team, encounter, name, prize, boss=last, wave=(i + 1, len(waves)),
                                next_battle=None if last else lambda: battle(i + 1))

        self.battle_event = quests.Event()
        self.next_scene = Transition(self, battle(0))

    def steer(self, controls: Controls) -> Controls:
        return self.spinners.steer(controls) if self.spinners else controls

    def moved(self) -> None:
        if self.spinners:
            self.spinners.update(self.player)

    def draw_things(self, layer: pygame.Surface) -> None:
        if self.stairs:
            for _, thing in self.stairs:
                thing.draw(layer)
        else:
            self.entry.draw(layer)
            self.exit.draw(layer)
        if self.grid:
            self.grid.draw(layer, self.t)
        if self.spinners:
            self.spinners.draw(layer, self.t)
        if self.spores:
            self.spores.draw(layer, self.t)
        if self.dojo:
            self.dojo.draw(layer, self.t)
        if self.hall:
            self.hall.draw(layer, self.t, self.level)
        if self.house:
            self.house.draw(layer, self.t)
        if self.dig_site:
            self.dig_site.draw(layer, self.t)
        if self.crystals:
            self.crystals.draw(layer, self.camera)
        if self.rockfall:
            self.rockfall.draw_back(layer, self.t, self.camera)
        if self.quiz:
            self.quiz.draw(layer, self.t)
        if self.thorns:
            self.thorns.draw(layer, self.t)
        if self.undertow:
            self.undertow.draw_back(layer, self.t, self.camera)
        if self.chasm:
            self.chasm.draw_back(layer, self.t, self.camera)
        if self.boulders:
            self.boulders.draw(layer)
        for chest in self.chests:
            chest.draw(layer)
        for ball in self.balls:
            if not ball.taken:
                ball.draw(layer)
        for wild in self.wild:
            wild.draw(layer, self.level, self.debug, self.t)
        for folk, x in self.folk:  # facing the player
            species, anim = self._folk_anim(folk)
            flip, index = self.player.x < x, anim.index_at(self.t)
            layer.blit(anim.frame(index, flip), anim.place(index, x, self.level.ground_y(x) + species.foot_sink + FOOT_SINK,
                                                           flip))

    def draw_front(self, layer: pygame.Surface) -> None:
        if self.rockfall:  # (falling rocks, over everyone)
            self.rockfall.draw_front(layer)
        if self.undertow:  # (surges, over everyone)
            self.undertow.draw_front(layer, self.t)
        if self.chasm:  # (the wind)
            self.chasm.draw_front(layer, self.player, self.t, self.camera)
        if self.thorns and self.thorns.flash:  # (stung: a red flash)
            tint = pygame.Surface(layer.get_size(), pygame.SRCALPHA)
            tint.fill((200, 30, 60, round(160 * self.thorns.flash)))
            layer.blit(tint, (0, 0))

    def draw(self, canvas: pygame.Surface) -> None:
        super().draw(canvas)
        if self.rockfall and self.rockfall.shake:  # (a rock crashing down shakes the screen)
            canvas.scroll(*self.rockfall.offset())

    def draw_over_dark(self, canvas: pygame.Surface) -> None:
        if self.level.theme.dark and (self.thorns or self.chasm or self.crystals or any(w.clones for w in self.wild)):
            glows = pygame.Surface(settings.LOGICAL_SIZE, pygame.SRCALPHA)  # (replicas, thorn buds, gaps glow)
            for wild in self.wild:
                if wild.clones:
                    wild.draw_glow(glows, self.camera, self.t)
            if self.thorns:
                self.thorns.draw_glow(glows, self.camera, self.t)
            if self.chasm:
                self.chasm.draw_glow(glows, self.camera, self.t)
            if self.undertow:
                self.undertow.draw_glow(glows, self.camera)
            if self.crystals:
                self.crystals.draw_glow(glows, self.camera, self.t)
            cut_light(glows, self.player.x - self.camera, self.player.feet_y - 14, self.t)
            canvas.blit(glows, (0, 0))
        if self.aura:
            self.aura.draw(canvas, self.t)

    def draw_overlay(self, window: pygame.Surface) -> None:
        super().draw_overlay(window)
        if self.panel:
            return
        if self.spores and self.spores.toast_t:  # what a spore cloud just did
            ui.text(window, self.spores.toast, (320, 300), ui.WHITE, size=24, align="center")
        if self.rockfall and self.rockfall.toast_t:  # a falling rock hit the team
            ui.text(window, self.rockfall.toast, (320, 300), ui.WHITE, size=24, align="center")
        if self.thorns and self.thorns.toast_t:  # Cut, or the thorns growing back
            ui.text(window, self.thorns.toast, (320, 300), ui.WHITE, size=24, align="center")
        if self.chasm and self.chasm.toast_t:  # a fall
            ui.text(window, self.chasm.toast, (320, 300), ui.WHITE, size=24, align="center")
        if self.undertow and self.undertow.toast_t:  # a surge caught the player
            ui.text(window, self.undertow.toast, (320, 300), ui.WHITE, size=24, align="center")
        if self.dojo and self.dojo.toast_t:  # an invisible wall bumped, or a puff of gas
            ui.text(window, self.dojo.toast, (320, 300), ui.WHITE, size=24, align="center")
        if self.boulders and self.boulders.toast_t:  # Strength
            ui.text(window, self.boulders.toast, (320, 300), ui.WHITE, size=24, align="center")
        if self.hall and self.hall.toast_t:  # a warp pad
            ui.text(window, self.hall.toast, (320, 300), ui.WHITE, size=24, align="center")
        if self.house and self.house.toast_t:  # the Mansion's gates
            ui.text(window, self.house.toast, (320, 300), ui.WHITE, size=24, align="center")
        self._draw_door_label(window)
        near = self._folk_at_player()
        if near:  # their name, over them
            ui.text(window, near[0].name_for(self.game.starter), (near[1] - self.camera, self._folk_top(*near) - 26),
                    ui.WHITE, size=26, align="center")
        for wild in self.wild:  # whose team it is, over trainers' groups
            name = self.trainer if wild is self.boss else wild.trainer.name if wild.trainer else ""
            if name:
                box = wild.body_rect
                top = box.top - (round(16 * wild.scales[0]) if wild.hat >= 0 else 0)  # (over its hat)
                ui.text(window, name, (box.centerx - self.camera, top - 14), ui.YELLOW, size=24,
                        align="center")

    def _draw_door_label(self, window: pygame.Surface) -> None:
        """Standing at a way on: where it leads (the next map, the town at
        the end, or a dungeon room's stair: its floor or town)."""
        inst, route = self.instance, self.instance.route
        at = self._stair_at_player() if self.stairs else None
        if at:
            stair, thing = at
            if stair.kind == "out":
                text = TOWNS[stair.to].name
            else:
                room = next((r for r in route.rooms if r.key == stair.to), None)
                text = f"{route.name} {room.name}" if room else stair.to
            top = thing.prompt_top + 12 if isinstance(thing, Ladder) else thing.rect.top
            door_label(window, text, thing.x - self.camera, top)
        elif not self.stairs and self._at_exit():
            if route.tower:
                text = "Climb on, or claim the chest"
            elif inst.final:
                text = TOWNS[inst.destination].name
            else:
                text = f"{route.name}, map {inst.index + 2}/{inst.maps}"
            door_label(window, text, self.exit.x - self.camera, self.exit.rect.top)

    # ----------------------------------------------------------------- saves

    def save_point(self):
        # Not right after a battle, or while the party is about to head home.
        return None if self.fighting else super().save_point()

    def room_state(self) -> dict:
        """What's been beaten and opened on this map."""
        return {
            "beaten": [i for i, s in enumerate(self.level.spawns) if all(w.spawn is not s for w in self.wild)],
            "boss_beaten": bool(self.boss) and self.boss not in self.wild,
            "opened": [i for i, c in enumerate(self.chests) if c.opened],
            "balls": [i for i, b in enumerate(self.balls) if b.taken],
            "boulders": self.boulders.cols if self.boulders else [],
        }

    def location(self) -> dict:
        """Where the run is at: the map, what's been beaten and opened on it
        (in a dungeon: in every room visited), and where the player stands."""
        inst, p = self.instance, self.player
        if inst.route.tower:  # (a Battle Tower run isn't saved: outside the tower)
            from .battle_tower import lobby_location
            return lobby_location()
        return {
            "kind": "route", "route": inst.route.key, "destination": inst.destination,
            "seed": inst.seed, "map": inst.index, **self.room_state(),
            "rooms": inst.rooms, "came_from": inst.came_from,
            "player": [p.x, p.feet_y, p.facing],
        }

    def _apply_room_state(self, state: dict) -> None:
        beaten = [self.level.spawns[i] for i in state["beaten"]]
        self.wild = [w for w in self.wild if all(w.spawn is not s for s in beaten)]
        if state["boss_beaten"] and self.boss in self.wild:
            self.wild.remove(self.boss)
            self._boss_beaten()
        # (Indexes past the end: a save from before the map's chests changed.)
        for i in state["opened"]:
            if i < len(self.chests):
                self.chests[i].opened = True
        for i in state.get("balls", []):
            if i < len(self.balls):
                self.balls[i].taken = True
        if self.boulders and state.get("boulders"):  # (where they were pushed to)
            self.boulders.place(state["boulders"])

    def restore(self, state: dict) -> None:
        """Back to a saved `location` on this map."""
        self._apply_room_state(state)
        p = self.player
        p.x, p.feet_y, p.facing = state["player"]
        self._follow()
        for wild in self.wild:  # don't start a battle just by loading next to a group
            wild.armed = not wild.touches(p.body_rect, self.level)


def _spread(spawns: int, n: int) -> list[int]:
    """`n` of a map's spawn indices, spread out evenly (for trainers)."""
    spots = []
    for k in range(n):
        i = min(spawns - 1, max(0, round((k + 1) * spawns / (n + 1)) - 1))
        while i in spots and i < spawns - 1:
            i += 1
        spots.append(i)
    return spots


def prize_money(base: int, team) -> int:
    """A trainer's prize: its base × its last Pokémon's level (Gen 1's rule),
    halved like the shop's prices."""
    return base * team[-1][1] // 2


def town_scene(game: Game, town, arrive: str) -> MapScene:
    # Imported here: town.py builds on this module.
    from .town import TownScene
    return TownScene(game, town, arrive)
