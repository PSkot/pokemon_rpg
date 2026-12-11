"""What every side-scrolling map has (`MapScene`, split from overworld.py):
the player, the camera, the panels shown over the map (dialogue, quest
notices), the location line and the quest tracker. The maps of an instance
are overworld.py's; towns are town.py's.
"""


import pygame

from .. import settings
from ..dev import DEV
from ..engine import touch, ui
from ..engine.scene import Scene
from ..mechanics.pokemon import Monster
from ..world import hms, tileset, water
from ..world.level import Level
from ..world.player import Controls, Player
from ..world import quests
from ..world.progress import Game
from . import quest_ui
from .summary import SummaryScene
from .map_things import (HELP, SKATE_HELP, CONFIRM_KEYS, BACK_KEYS, TRACKED, quest_mark, door_label, draw_prompt, _darkness)


class MapScene(Scene):
    """A map the player walks around: the tiles, the player and the camera,
    the party screen (Tab), and panels (loot, notices, dialogue, a quest
    board) that pause the map, shown one after another. The active quests'
    current steps show under the location (up to TRACKED), and a "!" over
    what they need.
    Subclasses put things on it."""

    touch_map = True
    touch_keys = ((pygame.K_i, "Bag"), (pygame.K_q, "Quests"), (pygame.K_m, "Map"))

    def __init__(self, game: Game, level: Level):
        self.game = game
        quests.fit_party(game)  # (the party's size can change with the story)
        self.party, self.bag = game.party, game.bag
        self.level = level
        self.tiles = tileset.render(level)
        self.backgrounds = tileset.backgrounds(level)
        self.layer = pygame.Surface((level.width, settings.LOGICAL_SIZE[1]), pygame.SRCALPHA)
        self.player = Player(level.start_x, level.ground_y(level.start_x), self.party[0].species)
        self.player.skating = level.theme.skate  # (the skate road: on a board)
        self.has_water = level.has_water
        # The panel showing (a ui.ListPanel, or a quest_ui screen with
        # handle_key); the map waits. Then the queued ones, in turn.
        self.panel = None
        self.after_panel = None  # what closing the panel does next
        self.queue: list[tuple[object, object]] = []  # (panel, after)
        self.camera = 0
        self.t = 0.0
        self.debug = False
        self.jump = False
        self.fps = 0.0

    def place_player(self, x: float, facing: int = 1) -> None:
        self.player.x, self.player.feet_y = x, self.level.ground_y(x)
        self.player.facing = facing
        self._follow()

    # Subclasses fill these in.
    def where(self) -> str:
        """Where the player is, shown on the map and in the save list."""
        return ""

    def location(self) -> dict:
        """Where the player is, for a save (see saves.py)."""
        return {}

    def interact(self) -> None:
        """Up was pressed."""

    def interact_down(self) -> None:
        """Down was pressed."""

    def prompt(self) -> tuple[float, float] | None:
        """(x, top) for a "press Up" arrow, if there's something to do here."""
        return None

    def draw_things(self, layer: pygame.Surface) -> None:
        """What's on the map, behind the player (in map coordinates)."""

    def steer(self, controls: Controls) -> Controls:
        """The player's input this frame, as the map lets it be (a spinner
        pad carries them along)."""
        return controls

    def moved(self) -> None:
        """After the player has moved this frame."""

    def door_here(self) -> tuple[str, float] | None:
        """(where it leads, its x in map coordinates) of the door or stairs
        the player stands at, inside a building (shown over its Up arrow)."""
        return None

    def markers(self) -> list[tuple[float, float, tuple]]:
        """(x, top, mark) in map coordinates of things quests need here: a
        quest to take or a step's place (`quest_mark`), or quests to hand in
        (`HAND_IN_MARK`)."""
        return []

    # ---------------------------------------------------------------- panels

    def show(self, panel, after=None) -> None:
        """Show `panel` now, or after the ones before it; `after` runs when it closes."""
        if self.panel is None:
            self.panel, self.after_panel = panel, after
        else:
            self.queue.append((panel, after))

    def show_event(self, event: quests.Event) -> None:
        """What a quest event brings: its dialogue, then quests finished and started."""
        if event.dialogue:
            self.show(quest_ui.Dialogue(event.dialogue))
        for done in event.finished:
            self.show(quest_ui.finished(done))
        for key in event.started:
            self.show(quest_ui.started(key))

    def _close_panel(self) -> None:
        after = self.after_panel
        self.panel, self.after_panel = None, None
        if after:
            after()
        if self.panel is None and self.queue:
            self.panel, self.after_panel = self.queue.pop(0)

    def save_point(self):
        # Not while the party is about to head off (e.g. after fainting).
        return None if self.after_panel else self

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if self.panel:
            closed = (self.panel.handle_key(event.key) if hasattr(self.panel, "handle_key")
                      else event.key in CONFIRM_KEYS + BACK_KEYS)
            if closed:
                self._close_panel()
            return
        if event.key == pygame.K_UP:
            self.interact()
        elif event.key == pygame.K_DOWN:
            self.interact_down()
        elif event.key == pygame.K_SPACE:
            self.jump = True
        elif event.key == pygame.K_TAB:
            self.next_scene = SummaryScene(self, self.party, self.bag)
        elif event.key == pygame.K_F1:
            self.debug = not self.debug

    def update(self, dt: float) -> None:
        self.fps = 1 / dt if dt else 0.0
        self.t += dt
        if self.panel:
            return
        self.player.become(self.rider.species)  # (it may have evolved since)
        keys = touch.pressed()  # (keyboard and touch buttons)
        self.player.update(dt, self.steer(Controls(
            left=keys[pygame.K_LEFT],
            right=keys[pygame.K_RIGHT],
            run=keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT],
            jump=self.jump,
            jump_held=keys[pygame.K_SPACE],
        )), self.level)
        self.jump = False
        self.player.become(self.rider.species)  # (on the water, or back on land)
        self.moved()
        self._follow()

    @property
    def rider(self) -> Monster:
        """Who the player is: the lead, or on the water the Water Pokémon
        carrying them (world/hms.py)."""
        return (self.player.surfing and hms.surfer(self.game)) or self.party[0]

    def draw_over_dark(self, canvas: pygame.Surface) -> None:
        """What shows over the dark, in screen coordinates (Victory Road's
        replicas' glow, its psychic pulses)."""

    def draw_front(self, layer: pygame.Surface) -> None:
        """What's drawn over the player (the Safari Zone's tall grass)."""

    def _follow(self) -> None:
        """Keep the player in the middle of the view, within the map."""
        view_w = settings.LOGICAL_SIZE[0]
        self.camera = round(max(0, min(self.level.width - view_w, self.player.x - view_w / 2)))

    def draw(self, canvas: pygame.Surface) -> None:
        for layer, factor in self.backgrounds:
            canvas.blit(layer, (-round(self.camera * factor), 0))
        canvas.blit(self.tiles, (-self.camera, 0))
        # Everything on the map is drawn in map coordinates, then the part in
        # view is copied to the screen.
        self.layer.fill((0, 0, 0, 0))
        self.draw_things(self.layer)
        self.player.draw(self.layer, self.debug, self.rider)
        self.draw_front(self.layer)
        if self.has_water:
            water.draw_front(self.layer, self.level, self.t, self.camera, settings.LOGICAL_SIZE[0])
        prompt = None if self.panel else self.prompt()
        if prompt:
            draw_prompt(self.layer, *prompt, self.t)
        canvas.blit(self.layer, (0, 0), pygame.Rect(self.camera, 0, *settings.LOGICAL_SIZE))
        if self.level.theme.dark:  # pitch dark: only Flash's light around the player
            canvas.blit(_darkness(self.player.x - self.camera, self.player.feet_y - 14, self.t), (0, 0))
        self.draw_over_dark(canvas)
        if self.panel:
            self.panel.draw(canvas)

    def draw_overlay(self, window: pygame.Surface) -> None:
        door = None if self.panel else self.door_here()
        if door:  # (inside a building: where its door or stairs lead)
            text, x = door
            prompt = self.prompt()
            door_label(window, text, x - self.camera, (prompt[1] if prompt else self.level.ground_y(x) - 84) + 4)
        ui.text(window, SKATE_HELP if self.player.skating else HELP, (6, 4), size=20)
        ui.text(window, self.where(), (6, 15), ui.WHITE, size=20)
        if DEV.enabled:  # what dev mode has on, after the location
            ui.text(window, DEV.summary(), (6 + ui.font(20).size(self.where())[0] / settings.SCALE + 16, 15),
                    ui.YELLOW, size=20)
        y = 26
        for quest in quests.active(self.game)[:TRACKED]:  # the active quests' next steps
            text = quests.step_text(self.game, quest, quests.step(self.game, quest.key))
            ui.text(window, f"{quest.name}: {text}", (6, y), quest_mark(quest)[1], size=20)
            y += 11
        if self.debug:
            p, level = self.player, self.level
            ui.text(window, f"seed: {level.seed}   state: {p.state}   x: {p.x:.0f}  feet: {p.feet_y:.0f}"
                            f"   fps: {self.fps:.0f}", (6, y), ui.YELLOW, size=20)
        if not self.panel:
            lift = abs((self.t * 2) % 2 - 1) * 4
            marks = list(dict.fromkeys(self.markers()))
            for x, top, (symbol, color) in marks:
                here = [m for m in marks if m[:2] == (x, top)]  # several at one place: side by side
                x += (here.index((x, top, (symbol, color))) - (len(here) - 1) / 2) * 12
                ui.text(window, symbol, (x - self.camera, top - 14 - lift), color, size=32, align="center")
        if self.panel:
            self.panel.draw_overlay(window)
