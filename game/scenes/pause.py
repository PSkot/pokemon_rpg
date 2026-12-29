"""The pause menu, opened with Esc over whichever scene is active."""

import pygame

from .. import saves, settings
from ..dev import DEV, XP_BOOSTS
from ..engine import fullscreen, touch, ui
from ..mechanics.items import money_text
from ..saves import LoadError
from .controls_menu import ControlsMenu
from .bag import BagScreen
from .dev_menu import ItemMaker, PasswordPrompt, Picker, PokemonMaker, QuestTool, clone_lab, clone_lab_entries, destinations, teleport
from ..world.towns import TOWNS
from .quest_ui import QuestLog
from .town_map import TownMap
from .town import TownScene
from .save_menu import DELETE_PILL, NEW_SAVE, SaveList

PAD = 9
ROW_H = 19
OPTIONS = ["Resume", "Save game", "Load game", "Dev mode", "Quit game"]
DEV_OPTIONS = ["XP boost", "God mode", "Skip packs", "Open all", "Add item", "Add Pokémon", "Teleport", "Quests", "Clone Lab"]  # shown under "Dev mode" while it's on
CONFIRM_KEYS = (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z)
BACK_KEYS = (pygame.K_ESCAPE, pygame.K_x, pygame.K_BACKSPACE)  # resume (B on touch screens)
WIDTH = 216


def _fly_from(scene) -> str:
    """"" if Fly can be used from `scene` (a town, or out on a route), else
    why not (indoors: caves, tunnels, buildings, gyms and trials)."""
    instance = getattr(scene, "instance", None)
    if instance is None:
        return ""
    route = instance.route
    if route.rooms or route.theme.ceiling or route.building or route.folk or route.tower or route.waves:
        return "You can't Fly from here: get outside first."
    return ""


class PauseMenu:
    """Freezes the game (the main loop stops updating the scene) and offers
    Resume, Save, Load, Fullscreen (in the browser), Dev mode or Quit. Esc
    (or X / B) again resumes, so a stray Esc does no harm. It also hosts the
    in-game screens opened straight from a map (the bag: I, the quest log:
    Q, the Town Map: M), which close back to the game. Dev mode's settings (dev.py) are toggled here, with
    Enter or Left/Right.

    `save_point` is what the scene underneath can be saved as (see
    `Scene.save_point`); None greys out "Save game". `bag` is where "Add
    item" puts what it makes (None greys it out).
    """

    def __init__(self, save_point=None, bag=None):
        self.save_point = save_point
        self.bag = bag
        self.choice = 0
        self.done = False   # closed: resume the game
        self.quit = False   # "Quit game" chosen
        self.loaded = None  # the scene of a loaded save, to switch to
        self.saves: SaveList | None = None  # the save or load list, when open
        self.items: ItemMaker | None = None  # dev mode's item maker, when open
        self.maker: PokemonMaker | None = None  # dev mode: Add Pokémon, when open
        self.password: PasswordPrompt | None = None  # asked before dev mode first switches on
        self.log: QuestLog | None = None     # the quest log, when open
        self.town_map: TownMap | None = None  # the Town Map, when open
        self.controls: ControlsMenu | None = None  # the touch controls' layout, when open
        self.bag_screen: BagScreen | None = None   # the bag, when open
        self.only = False  # opened straight from the map for one screen (bag, quest log): closing it resumes
        self.teleport: Picker | None = None  # dev mode: Teleport's list, when open
        self.lab: Picker | None = None  # dev mode: the Clone Lab's teams, when open
        self.quest_tool: QuestTool | None = None  # dev mode: the quest tool, when open
        self.message = ""

    @property
    def options(self) -> list[str]:
        options = OPTIONS
        if touch.enabled:  # (only with touch controls)
            i = options.index("Dev mode")
            options = options[:i] + ["Controls"] + options[i:]
        if fullscreen.available():  # (only in a browser that allows it)
            i = options.index("Dev mode")
            options = options[:i] + ["Fullscreen"] + options[i:]
        if not DEV.enabled:
            return options
        i = options.index("Dev mode") + 1
        return options[:i] + DEV_OPTIONS + options[i:]

    @property
    def touch_keys(self):
        return DELETE_PILL if self.saves else ()

    @property
    def editing_controls(self) -> bool:
        """The touch controls' layout is open (they show every button)."""
        return self.controls is not None

    @property
    def rect(self) -> pygame.Rect:
        rect = pygame.Rect(0, 0, WIDTH, PAD * 2 + ROW_H * (len(self.options) + 2))
        rect.center = (settings.LOGICAL_SIZE[0] // 2, settings.LOGICAL_SIZE[1] // 2)
        return rect

    def _available(self, option: str) -> bool:
        return {"Save game": self.save_point is not None,
                "Teleport": self.save_point is not None, "Quests": self.save_point is not None,
                "Clone Lab": self.save_point is not None, "Add Pokémon": self.save_point is not None,
                "Add item": self.bag is not None}.get(option, True)

    def open_bag(self) -> None:
        """Just the bag (I on a map): closing it resumes."""
        self.bag_screen, self.only = BagScreen(self.save_point, self.bag), True

    def open_quests(self) -> None:
        """Just the quest log (Q on a map): closing it resumes."""
        self.log, self.only = QuestLog(self.save_point.game), True

    def open_map(self) -> None:
        """Just the Town Map (M on a map): closing it resumes. Once Fly is
        learned, it flies to a town too (`TownMap.fly_to`)."""
        from ..world import quests, townmap
        game = self.save_point.game
        fly = None if not quests.is_done(game, "learn_to_fly") else (quests.can_fly(game) or _fly_from(self.save_point))
        self.town_map, self.only = TownMap(game, townmap.here(self.save_point), fly), True

    def _label(self, option: str) -> str:
        if option == "Dev mode":
            return f"Dev mode: {'On' if DEV.enabled else 'Off'}"
        if option == "Fullscreen":
            return f"Fullscreen: {'On' if fullscreen.is_on() else 'Off'}"
        if option == "XP boost":
            return f"XP boost: ×{DEV.xp_boost}"
        if option == "God mode":
            return f"God mode: {'On' if DEV.god else 'Off'}"
        if option == "Skip packs":
            return f"Skip packs: {'On' if DEV.skip else 'Off'}"
        if option == "Open all":
            return f"Open all: {'On' if DEV.open_all else 'Off'}"
        if option in ("Add item", "Add Pokémon", "Controls", "Teleport", "Quests", "Clone Lab"):
            return f"{option}..."
        return option

    def handle_event(self, event: pygame.event.Event) -> None:
        if self.bag_screen:
            self.bag_screen.handle_event(event)
            if self.bag_screen.loaded:  # Escape Rope (a town) or an evolution (the party screen)
                self.loaded = self.bag_screen.loaded
                if hasattr(self.loaded, "location"):  # (a map: the town the rope led back to)
                    saves.autosave(self.loaded)
                self.done = True
            elif self.bag_screen.closed:
                self.bag_screen = None
                self.done = self.only
            return
        if self.saves:
            self._handle_saves(event)
            return
        if self.items:
            self.items.handle_event(event)
            if self.items.closed:
                self.items = None
            return
        if self.maker:
            self.maker.handle_event(event)
            if self.maker.closed:
                self.maker = None
            return
        if self.teleport:
            if event.type == pygame.KEYDOWN:
                self.teleport.handle_key(event.key)
            if self.teleport.done:
                if not self.teleport.cancelled:  # there, as a fresh arrival
                    self.loaded = teleport(self.save_point.game, self.teleport.picked)
                    self.done = True
                self.teleport = None
            return
        if self.lab:
            if event.type == pygame.KEYDOWN:
                self.lab.handle_key(event.key)
            if self.lab.done:
                if not self.lab.cancelled:
                    self.loaded = clone_lab(self.save_point, self.lab.picked)
                    self.done = True
                self.lab = None
            return
        if self.quest_tool:
            self.quest_tool.handle_event(event)
            if self.quest_tool.closed:
                self.quest_tool = None
            return
        if self.password:
            self.password.handle_event(event)
            if self.password.closed:
                if self.password.passed:
                    DEV.unlocked = True
                    self._toggle("Dev mode", 1)
                self.password = None
            return
        if self.log:
            if event.type == pygame.KEYDOWN and self.log.handle_key(event.key):
                self.log = None
                self.done = self.only
            return
        if self.town_map:
            if event.type == pygame.KEYDOWN and self.town_map.handle_key(event.key):
                if self.town_map.fly_to:  # Fly: into that town (it becomes the respawn town)
                    self.loaded = TownScene(self.save_point.game, TOWNS[self.town_map.fly_to])
                    saves.autosave(self.loaded)
                self.town_map = None
                self.done = self.only or bool(self.loaded)
            return
        if self.controls:
            self.controls.handle_event(event)
            if self.controls.closed:
                self.controls = None
            return
        if event.type != pygame.KEYDOWN:
            return
        option = self.options[self.choice]
        if event.key in BACK_KEYS:
            self.done = True
        elif event.key in (pygame.K_UP, pygame.K_DOWN):
            self.choice = (self.choice + (1 if event.key == pygame.K_DOWN else -1)) % len(self.options)
            self.message = ""
        elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
            self._toggle(option, 1 if event.key == pygame.K_RIGHT else -1)
        elif event.key in CONFIRM_KEYS:
            if option == "Save game":
                if self.save_point:
                    self.saves = SaveList("save")
                else:
                    self.message = "Can't save right now."
            elif option == "Load game":
                self.saves = SaveList("load")
            elif option == "Controls":
                self.controls = ControlsMenu()
            elif option == "Add item":
                if self.bag is not None:
                    self.items = ItemMaker(self.bag)
                else:
                    self.message = "No bag to add to here."
            elif option == "Add Pokémon":
                if self.save_point:
                    self.maker = PokemonMaker(self.save_point.game)
                else:
                    self.message = "Not during a battle."
            elif option in ("Teleport", "Quests", "Clone Lab"):
                if not self.save_point:
                    self.message = "Not during a battle."
                elif option == "Clone Lab":
                    self.lab = Picker("Clone Lab: fight replicas, or try a reactive battle", clone_lab_entries(), None)
                elif option == "Teleport":
                    self.teleport = Picker("Teleport to", destinations(), None)
                else:
                    self.quest_tool = QuestTool(self.save_point.game)
            elif option in ("Fullscreen", "Dev mode", "XP boost", "God mode", "Skip packs", "Open all"):
                self._toggle(option, 1)
            else:
                self.quit = option == "Quit game"
                self.done = True

    def _toggle(self, option: str, step: int) -> None:
        if option == "Fullscreen":
            fullscreen.toggle()
            return
        if option == "Dev mode":
            if not DEV.enabled and not DEV.unlocked:  # (the password first, once a session)
                self.password = PasswordPrompt()
                return
            DEV.enabled = not DEV.enabled
        elif option == "XP boost":
            DEV.xp_boost = XP_BOOSTS[(XP_BOOSTS.index(DEV.xp_boost) + step) % len(XP_BOOSTS)]
        elif option == "God mode":
            DEV.god = not DEV.god
        elif option == "Skip packs":
            DEV.skip = not DEV.skip
        elif option == "Open all":
            DEV.open_all = not DEV.open_all
        else:
            return
        prefs = saves.load_prefs()  # remembered for the next start (in the browser: its localStorage)
        prefs["dev"] = DEV.prefs()
        saves.save_prefs(prefs)
        pygame.display.set_caption(" ".join(p for p in (settings.TITLE, DEV.summary() and f"[{DEV.summary()}]") if p))

    def _handle_saves(self, event: pygame.event.Event) -> None:
        self.saves.handle_event(event)
        picked = self.saves.picked
        if self.saves.closed:
            self.saves = None
        elif picked and self.saves.mode == "save":
            name = saves.save(self.save_point, over=None if picked == NEW_SAVE else picked)
            self.message = f"Saved as {name}."
            self.saves = None
        elif picked:
            try:
                self.loaded = saves.load(picked)
                self.done = True
            except LoadError as e:
                self.saves.picked = None
                self.saves.message = str(e)

    def _row_y(self, i: int) -> int:
        return self.rect.y + PAD + ROW_H * (i + 1) + 4

    def draw_overlay(self, window: pygame.Surface) -> None:
        """Dim everything the scene drew (sprites and text), then draw the menu
        window at the logical resolution and scale it up on top."""
        dim = pygame.Surface(window.get_size(), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 120))
        window.blit(dim, (0, 0))
        if self.bag_screen:
            self.bag_screen.draw_overlay(window)
            return
        if self.saves:
            self.saves.draw_overlay(window)
            return
        if self.items:
            self.items.draw_overlay(window)
            return
        if self.maker:
            self.maker.draw_overlay(window)
            return
        picker = self.teleport or self.lab
        if picker:
            box = pygame.Surface(Picker.RECT.size, pygame.SRCALPHA)
            ui.window_box(box, box.get_rect())
            picker.draw(box)
            ui.blit_scaled(window, box, Picker.RECT.topleft)
            picker.draw_overlay(window)
            return
        if self.quest_tool:
            self.quest_tool.draw_overlay(window)
            return
        if self.password:
            self.password.draw_overlay(window)
            return
        if self.log:
            self.log.draw_overlay(window)
            return
        if self.town_map:
            self.town_map.draw_overlay(window)
            return
        if self.controls:
            self.controls.draw_overlay(window)
            return
        rect = self.rect
        box = pygame.Surface(rect.size, pygame.SRCALPHA)
        ui.window_box(box, box.get_rect())
        ui.cursor(box, 16, self._row_y(self.choice) - rect.y + 5)
        ui.blit_scaled(window, box, rect.topleft)
        ui.text(window, "Paused", (rect.centerx, rect.y + PAD), ui.YELLOW, align="center")
        if self.bag is not None:
            ui.text(window, money_text(self.bag.money), (rect.right - 12, rect.y + PAD + 3), ui.YELLOW, size=22,
                    align="right")
        for i, option in enumerate(self.options):
            dev = option in DEV_OPTIONS  # indented under "Dev mode"
            color = ui.GREY if not self._available(option) else ui.YELLOW if dev else ui.WHITE
            ui.text(window, self._label(option), (rect.x + (32 if dev else 22), self._row_y(i)), color,
                    size=24 if dev else 28)
        if self.message:
            ui.text(window, self.message, (rect.centerx, self._row_y(len(self.options)) + 2), ui.GREY, size=22,
                    align="center")
