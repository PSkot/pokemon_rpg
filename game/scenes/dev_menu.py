"""Dev mode's tools, opened from the pause menu and drawn on top of
everything like it:

- the item maker (Add item): any gear or medicine, made to order and put in
  the bag, for testing how items behave. Gear: pick the item, its rarity,
  its item level, up to `MAX_AFFIXES` affixes of your choice, and whether
  every value rolls at random, lowest or highest; or "Random gear": a piece
  rolled as if it dropped (any item, or one slot's, at the rarity and level
  chosen). Medicine: pick it and how many.
- Teleport's list (`destinations`, `teleport`): every town, route, gym,
  dungeon, trial and recruitment ground, and the Safari Zone.
- the quest tool (Quests, `QuestTool`): any quest reset, restarted, or
  stepped back or forward (quests.reset / restart / step_back / step_forward).
"""

import random

import pygame

from .. import settings
from ..dev import PASSWORD
from ..mechanics.pokemon import MAX_LEVEL
from ..engine import ui
from ..mechanics.items import (AFFIX_BY_NAME, EFFECT_CHANCE, EFFECT_COLOR, GEAR_EFFECTS, ITEMS, KEY_ITEMS, STACKING, MEDICINE, RARITIES, SLOT_NAMES, SLOTS,
                               Bag, Gear, Roll, affixes_for, level_factor, mod_text)

PAD = 9
ROW_H = 19
VISIBLE = 10      # rows shown at once in a list; it scrolls
MAX_AFFIXES = 5
COUNTS = (1, 99)  # medicine
LEVELS = (1, 100)  # gear's item level
VALUES = {"random": "Random", "min": "Lowest", "max": "Highest"}
CONFIRM_KEYS = (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z)
BACK_KEYS = (pygame.K_x, pygame.K_BACKSPACE, pygame.K_ESCAPE)
RANDOM = "Random gear"  # the item maker's "item" for a piece rolled as if it dropped
RECT = pygame.Rect(0, 0, 480, PAD * 2 + ROW_H * (VISIBLE + 4) + 8)  # (room for every row and the name)
RECT.center = (settings.LOGICAL_SIZE[0] // 2, settings.LOGICAL_SIZE[1] // 2)

Entry = tuple[str | None, str, tuple[int, int, int], str]  # (value, text, colour, right-hand text)


def _range_text(mod: str, low: int, high: int) -> str:
    """A mod's range, e.g. "Attack +4–8%"."""
    text = mod_text(mod, high)
    return text if low == high else text.replace(str(abs(high)), f"{abs(low)}–{abs(high)}", 1)


def _mods_text(mods: dict) -> str:
    return ", ".join(_range_text(mod, low, high) for mod, (low, high) in mods.items())


class Picker:
    """A scrolling list to pick one entry from (Up/Down, PgUp/PgDn)."""

    RECT = RECT  # (where it's drawn)

    def __init__(self, title: str, entries: list[Entry], current: str | None):
        self.title, self.entries = title, entries
        values = [e[0] for e in entries]
        self.choice = values.index(current) if current in values else 0
        self.top = max(0, self.choice - VISIBLE // 2)
        self.done = False
        self.picked: str | None = None
        self.cancelled = False

    def handle_key(self, key: int) -> None:
        step = {pygame.K_UP: -1, pygame.K_DOWN: 1, pygame.K_PAGEUP: -VISIBLE, pygame.K_PAGEDOWN: VISIBLE}.get(key)
        if step:
            if abs(step) == 1:
                self.choice = (self.choice + step) % len(self.entries)
            else:
                self.choice = max(0, min(len(self.entries) - 1, self.choice + step))
            self.top = min(self.choice, max(self.top, self.choice - VISIBLE + 1))
        elif key in CONFIRM_KEYS:
            self.picked, self.done = self.entries[self.choice][0], True
        elif key in BACK_KEYS:
            self.cancelled = self.done = True

    def draw(self, box: pygame.Surface) -> None:
        ui.cursor(box, 16, PAD + ROW_H + 4 + (self.choice - self.top) * ROW_H + 5)
        x = RECT.w - 10
        if self.top > 0:
            pygame.draw.polygon(box, ui.WHITE, [(x - 3, 9), (x + 3, 9), (x, 5)])
        if self.top + VISIBLE < len(self.entries):
            y = RECT.h - 9
            pygame.draw.polygon(box, ui.WHITE, [(x - 3, y), (x + 3, y), (x, y + 4)])

    def draw_overlay(self, window: pygame.Surface) -> None:
        ui.text(window, self.title, (RECT.x + 12, RECT.y + PAD), ui.YELLOW)
        ui.text(window, "Enter: pick   PgUp/PgDn: scroll   X: back", (RECT.right - 14, RECT.y + PAD + 2), ui.GREY,
                size=20, align="right")
        for row, (_, text, color, side) in enumerate(self.entries[self.top:self.top + VISIBLE]):
            y = RECT.y + PAD + ROW_H + 4 + row * ROW_H
            selected = self.top + row == self.choice
            ui.text(window, text, (RECT.x + 22, y), ui.YELLOW if selected else color)
            ui.text(window, side, (RECT.right - 14, y + 2), ui.GREY, size=22, align="right")


class ItemMaker:
    """Rows: the item, then for gear its rarity, affixes and how values
    roll, or for medicine how many; then "Add to bag"."""

    def __init__(self, bag: Bag):
        self.bag = bag
        self.item = next(i.name for i in ITEMS.values() if i.slot == "head")
        self.rarity = "Common"
        self.affixes: list[str] = []
        self.values = "random"
        self.effect: str | None = None  # its special effect: None rolls for one, "" none
        self.level = 5
        self.slot = ""  # Random gear: from this slot only ("" any)
        self.count = 1
        self.row = 0
        self.picker: Picker | None = None
        self.picking = ""   # what the picker is for: "item" or the affix row's index
        self.closed = False
        self.message: list[tuple[str, tuple[int, int, int]]] = []  # lines about what was just made

    @property
    def is_gear(self) -> bool:
        return self.item in ITEMS or self.item == RANDOM

    def rows(self) -> list[str]:
        rows = ["item"]
        if self.item == RANDOM:
            rows += ["slot", "rarity", "level", "values", "effect"]
        elif self.is_gear:
            rows += ["rarity", "level"]
            if affixes_for(ITEMS[self.item].slot):
                rows += [f"affix{i}" for i in range(min(len(self.affixes) + 1, MAX_AFFIXES))]
            rows += ["values", "effect"]
        elif self.item not in KEY_ITEMS:
            rows.append("count")
        return rows + ["make"]

    # ----------------------------------------------------------------- input

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if self.picker:
            self.picker.handle_key(event.key)
            if self.picker.done:
                if not self.picker.cancelled:
                    self._picked(self.picker.picked)
                self.picker = None
            return
        rows, key = self.rows(), event.key
        row = rows[self.row]
        if key in (pygame.K_UP, pygame.K_DOWN):
            self.row = (self.row + (1 if key == pygame.K_DOWN else -1)) % len(rows)
        elif key in (pygame.K_LEFT, pygame.K_RIGHT):
            self._change(row, 1 if key == pygame.K_RIGHT else -1)
        elif key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN) and row == "level":
            self._change(row, 10 if key == pygame.K_PAGEUP else -10)
        elif key in CONFIRM_KEYS:
            if row == "item":
                self.picking, self.picker = "item", Picker("Item", self._item_entries(), self.item)
            elif row.startswith("affix"):
                i = int(row[5:])
                self.picking = row
                current = self.affixes[i] if i < len(self.affixes) else None
                self.picker = Picker(f"Affix {i + 1}", self._affix_entries(i), current)
            elif row == "make":
                self._make()
            else:
                self._change(row, 1)
        elif key == pygame.K_DELETE and row.startswith("affix"):
            self._picked(None, row)
        elif key in BACK_KEYS:
            self.closed = True

    def _change(self, row: str, step: int) -> None:
        if row == "rarity":
            names = list(RARITIES)
            self.rarity = names[(names.index(self.rarity) + step) % len(names)]
        elif row == "values":
            keys = list(VALUES)
            self.values = keys[(keys.index(self.values) + step) % len(keys)]
        elif row == "effect":
            keys = [None, "", *GEAR_EFFECTS]
            self.effect = keys[(keys.index(self.effect) + step) % len(keys)]
        elif row == "count":
            self.count = max(COUNTS[0], min(COUNTS[1], self.count + step))
        elif row == "level":
            self.level = max(LEVELS[0], min(LEVELS[1], self.level + step))
        elif row == "slot":
            keys = ["", *SLOTS]
            self.slot = keys[(keys.index(self.slot) + step) % len(keys)]

    def _picked(self, value: str | None, row: str | None = None) -> None:
        row = row or self.picking
        if row == "item":
            self.item = value
            allowed = {a.name for a in affixes_for(ITEMS[self.item].slot)} if self.item in ITEMS else set()
            self.affixes = [a for a in self.affixes if a in allowed]
        else:
            i = int(row[5:])
            if value is None:
                if i < len(self.affixes):
                    del self.affixes[i]
            elif i < len(self.affixes):
                self.affixes[i] = value
            else:
                self.affixes.append(value)
        self.row = min(self.row, len(self.rows()) - 1)

    def _item_entries(self) -> list[Entry]:
        gear = sorted(ITEMS.values(), key=lambda i: (SLOTS.index(i.slot), i.name))
        return ([(RANDOM, RANDOM, ui.YELLOW, "Any piece, rolled as if it dropped")] + [(i.name, i.name, ui.WHITE, f"{SLOT_NAMES[i.slot]}   {_mods_text(i.mods)}") for i in gear]
                + [(m.name, m.name, ui.WHITE, f"Medicine   {m.description}") for m in MEDICINE.values()]
                + [(k, k, ui.YELLOW, "Key item") for k in KEY_ITEMS])

    def _affix_entries(self, row: int) -> list[Entry]:
        taken = set(self.affixes) - ({self.affixes[row]} if row < len(self.affixes) else set())
        return [(None, "(none)", ui.GREY, "")] + [
            (a.name, a.name, ui.WHITE, ("Prefix   " if a.prefix else "Suffix   ") + _mods_text(a.mods))
            for a in affixes_for(ITEMS[self.item].slot) if a.name not in taken]

    def _make(self) -> None:
        if self.item in KEY_ITEMS:
            if self.item in self.bag.key_items and self.item not in STACKING:
                self.message = [(f"You already have the {self.item}.", ui.GREY)]
            else:
                self.bag.key_items.append(self.item)
                self.message = [(f"Added the {self.item} (a key item) to the bag.", ui.YELLOW)]
            return
        if not self.is_gear:
            self.bag.add_medicine(self.item, self.count)
            self.message = [(f"Added {self.count} × {self.item} to the bag.", ui.WHITE)]
            return
        if self.item == RANDOM:
            pool = [name for name, i in ITEMS.items() if i.drops_at(self.rarity) and (not self.slot or i.slot == self.slot)]
            if not pool:
                self.message = [(f"No {SLOT_NAMES[self.slot]} drops at {self.rarity}.", ui.GREY)]
                return
            gear = Gear.roll(random.choice(pool), self.rarity, values=self.values, level=self.level,
                             effect=self.effect)
        else:
            gear = Gear.roll(self.item, self.rarity, affixes=self.affixes, values=self.values, level=self.level,
                             effect=self.effect)
        self._add(gear)

    def _add(self, gear: Gear) -> None:
        self.bag.add(gear)
        mods = ", ".join(mod_text(mod, value) for mod, value in gear.mods.items()) or "No stat changes"
        if gear.special:
            mods += f"; {gear.special.name}"
        self.message = [(f"Added {gear.name} (Lv{gear.level} {gear.rarity.name}) to the bag.", gear.rarity.color),
                        (mods, ui.GREY)]

    # ------------------------------------------------------------------ draw

    def draw_overlay(self, window: pygame.Surface) -> None:
        box = pygame.Surface(RECT.size, pygame.SRCALPHA)
        ui.window_box(box, box.get_rect())
        if self.picker:
            self.picker.draw(box)
            ui.blit_scaled(window, box, RECT.topleft)
            self.picker.draw_overlay(window)
            return
        ui.cursor(box, 16, PAD + ROW_H + 4 + self.row * ROW_H + 5)
        ui.blit_scaled(window, box, RECT.topleft)

        left, value_x, right = RECT.x + 22, RECT.x + 110, RECT.right - 14
        ui.text(window, "Add item (dev mode)", (RECT.x + 12, RECT.y + PAD), ui.YELLOW)
        ui.text(window, "Enter: choose / add   Left/Right: change   Del: remove affix   X: back",
                (right, RECT.y + PAD + 2), ui.GREY, size=18, align="right")
        rarity = RARITIES[self.rarity]
        for i, row in enumerate(self.rows()):
            y = RECT.y + PAD + ROW_H + 4 + i * ROW_H
            color = ui.YELLOW if i == self.row else ui.WHITE
            if row == "item":
                ui.text(window, "Item", (left, y), color)
                ui.text(window, self.item, (value_x, y), rarity.color if self.is_gear else ui.WHITE)
                side = ("Add to bag rolls a new one each time" if self.item == RANDOM
                        else f"{SLOT_NAMES[ITEMS[self.item].slot]}   {_mods_text(ITEMS[self.item].mods)}" if self.is_gear
                        else "Key item" if self.item in KEY_ITEMS else "Medicine")
                ui.text(window, side, (right, y + 2), ui.GREY, size=22, align="right")
            elif row == "rarity":
                ui.text(window, "Rarity", (left, y), color)
                ui.text(window, f"< {self.rarity} >", (value_x, y), rarity.color)
                ui.text(window, f"bonuses ×{rarity.factor:g}", (right, y + 2), ui.GREY, size=22, align="right")
            elif row == "level":
                ui.text(window, "Level", (left, y), color)
                ui.text(window, f"< Lv{self.level} >", (value_x, y))
                ui.text(window, f"bonuses ×{level_factor(self.level):.2f} of Lv50's   PgUp/PgDn: ±10",
                        (right, y + 2), ui.GREY, size=22, align="right")
            elif row.startswith("affix"):
                n = int(row[5:])
                ui.text(window, f"Affix {n + 1}", (left, y), color)
                if n < len(self.affixes):
                    affix = AFFIX_BY_NAME[self.affixes[n]]
                    ui.text(window, affix.name, (value_x, y))
                    ui.text(window, _mods_text(affix.mods), (right, y + 2), ui.GREY, size=22, align="right")
                else:
                    ui.text(window, "(none)", (value_x, y), ui.GREY)
            elif row == "values":
                ui.text(window, "Values", (left, y), color)
                ui.text(window, f"< {VALUES[self.values]} >", (value_x, y))
            elif row == "effect":
                ui.text(window, "Effect", (left, y), color)
                effect = GEAR_EFFECTS.get(self.effect or "")
                name = effect.name if effect else "(none)" if self.effect == "" else "Random"
                ui.text(window, f"< {name} >", (value_x, y), EFFECT_COLOR if effect else ui.WHITE)
                if self.effect is None:
                    ui.text(window, f"{EFFECT_CHANCE.get(self.rarity, 0)}% chance at {self.rarity}", (right, y + 2),
                            ui.GREY, size=22, align="right")
            elif row == "slot":
                ui.text(window, "Slot", (left, y), color)
                ui.text(window, f"< {SLOT_NAMES[self.slot] if self.slot else 'Any'} >", (value_x, y))
            elif row == "count":
                ui.text(window, "Count", (left, y), color)
                ui.text(window, f"< {self.count} >", (value_x, y))
            else:
                ui.text(window, "Add to bag", (left, y), color)
        y = RECT.bottom - PAD - ROW_H * 2 - 4
        if self.item in ITEMS:  # the name it will get
            rolls = [Roll(AFFIX_BY_NAME[a], {}) for a in self.affixes]  # enough for its name
            ui.text(window, Gear(ITEMS[self.item], rarity, rolls).name, (left, y), rarity.color, size=24)
            if effect := GEAR_EFFECTS.get(self.effect or ""):  # (and what its effect does)
                y += 13
                ui.text(window, effect.text, (left, y + 2), EFFECT_COLOR, size=20)
        for i, (line, color) in enumerate(self.message):
            ui.text(window, line, (left, y + 15 + i * 13), color, size=20)



class PasswordPrompt:
    """Asks for dev mode's password (`dev.PASSWORD`) before it first switches
    on. Type it on a keyboard (Backspace deletes, Enter checks it), or pick
    letters without one (touch): Up/Down chooses a letter, Space (A) adds
    it, Left deletes, and "OK" at the end of the letters checks it. Esc
    (Menu) cancels. `passed` once right; `closed` when done either way."""

    LETTERS = [chr(c) for c in range(ord("a"), ord("z") + 1)] + ["OK"]
    BOX = pygame.Rect(0, 0, 300, 96)
    BOX.center = RECT.center

    def __init__(self):
        self.typed = ""
        self.pick = 0
        self.passed = self.closed = False
        self.message = ""

    def _check(self) -> None:
        if self.typed == PASSWORD:
            self.passed = self.closed = True
        else:
            self.typed, self.message = "", "Wrong password."

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        key = event.key
        if key == pygame.K_ESCAPE:
            self.closed = True
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self._check()
        elif key == pygame.K_BACKSPACE or key == pygame.K_LEFT:
            self.typed = self.typed[:-1]
        elif key in (pygame.K_UP, pygame.K_DOWN):
            self.pick = (self.pick + (1 if key == pygame.K_DOWN else -1)) % len(self.LETTERS)
        elif key == pygame.K_SPACE:  # (the picked letter, or OK)
            if self.LETTERS[self.pick] == "OK":
                self._check()
            elif len(self.typed) < 24:
                self.typed += self.LETTERS[self.pick]
        elif event.unicode and event.unicode.isprintable() and len(self.typed) < 24:
            self.typed += event.unicode.lower()
            self.message = ""

    def draw_overlay(self, window: pygame.Surface) -> None:
        box = pygame.Surface(self.BOX.size, pygame.SRCALPHA)
        ui.window_box(box, box.get_rect())
        ui.blit_scaled(window, box, self.BOX.topleft)
        x, y = self.BOX.x + 14, self.BOX.y + PAD
        ui.text(window, "Dev mode password", (x, y), ui.YELLOW)
        ui.text(window, "•" * len(self.typed) + "_", (x, y + 22), ui.WHITE)
        pick = self.LETTERS[self.pick]
        ui.text(window, f"Up/Down: < {pick} >  Space: add", (self.BOX.right - 14, y + 24), ui.GREY, size=18,
                align="right")
        ui.text(window, self.message or "Type it, then Enter.   Left: delete   Esc: cancel", (x, y + 48),
                (240, 110, 100) if self.message else ui.GREY, size=18)


# ------------------------------------------------------------------ Teleport

def destinations() -> list[Entry]:
    """Everywhere Teleport goes: towns ("town:<key>"), then every route,
    gym, dungeon, trial and recruitment ground ("route:<key>"; not the
    Battle Tower's floors, entered from its lobby), and the Safari Zone."""
    from ..world.instance import ROUTES
    from ..world.towns import TOWNS

    def ends(route) -> str:
        return " – ".join(TOWNS[t].name for t in route.towns if t in TOWNS)

    entries: list[Entry] = [(f"town:{key}", town.name, ui.WHITE, "Town") for key, town in TOWNS.items()]
    for key, route in ROUTES.items():
        if route.tower:
            continue
        if route.folk:
            kind = f"Trial   from {ends(route)}"
        elif not route.towns:
            kind = "Recruitment ground"
        elif route.building:
            kind = f"{'Gym' if route.waves else 'Inside'}   {route.building}, {TOWNS[route.towns[0]].name}"
        else:
            kind = f"Route   {ends(route)}"
        entries.append((f"route:{key}", route.name, ui.YELLOW if route.waves else ui.WHITE, kind))
    entries.append(("safari", "Safari Zone", ui.WHITE, "Maze   a fresh visit (no fee)"))
    return entries


def teleport(game, where: str):
    """The scene `where` (a `destinations` value) starts with: a town as a
    fresh arrival (it becomes the respawn town), a route's first map (a
    gym or trial as from its building or townsfolk; a route from its first
    end), or a new Safari visit."""
    from ..world.instance import ROUTES, Instance
    from ..world.towns import TOWNS
    from .overworld import OverworldScene
    from .town import TownScene
    kind, _, key = where.partition(":")
    if kind == "town":
        return TownScene(game, TOWNS[key])
    if kind == "safari":
        from ..world.safari import Visit
        from .safari import SafariScene
        return SafariScene(game, Visit())
    route = ROUTES[key]
    if not route.towns:  # (a recruitment ground: back to the last town)
        return OverworldScene(Instance(route, game.town), game)
    if route.building or route.folk:
        return OverworldScene(Instance(route, route.towns[0]), game)
    return OverworldScene(Instance(route, route.towns[1], came_from=route.towns[0]), game)


# ------------------------------------------------------------ Add Pokémon

class PokemonMaker:
    """Any Pokémon in the game, at a chosen level, joins the player (the
    party if it has room, else the reserve), with no talents picked and
    no gear. The list is in Pokédex order; a letter jumps to the next
    species starting with it. Enter picks one, then Left/Right (±1) and
    Up/Down (±10) set its level and Enter adds it."""

    def __init__(self, game):
        from ..mechanics.pokemon import SPECIES
        from ..mechanics.type_chart import name as type_name
        self.game = game
        self.picker = Picker("Add Pokémon (dev mode)", [
            (key, sp.name, ui.WHITE, " / ".join(type_name(t) for t in sp.types)) for key, sp in SPECIES.items()], None)
        self.species: str | None = None  # picked: now choosing its level
        self.level = max((m.level for m in game.party), default=5)
        self.message = ""
        self.closed = False

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        key = event.key
        if self.species is None:
            letter = event.unicode.lower() if event.unicode and event.unicode.isalpha() else ""
            if letter and key not in (pygame.K_x, pygame.K_z):  # (X: back, Z: pick)
                entries = self.picker.entries
                for i in range(1, len(entries) + 1):
                    j = (self.picker.choice + i) % len(entries)
                    if entries[j][1].lower().startswith(letter):
                        self.picker.choice = j
                        self.picker.top = max(0, min(j - VISIBLE // 2, len(entries) - VISIBLE))
                        break
                return
            self.picker.handle_key(key)
            if self.picker.cancelled:
                self.closed = True
            elif self.picker.done:
                self.species, self.message = self.picker.picked, ""
                self.picker.done = False
            return
        step = {pygame.K_LEFT: -1, pygame.K_RIGHT: 1, pygame.K_DOWN: -10, pygame.K_UP: 10}.get(key)
        if step:
            self.level = max(1, min(MAX_LEVEL, self.level + step))
        elif key in CONFIRM_KEYS:
            self._add()
        elif key in BACK_KEYS:
            self.species = None

    def _add(self) -> None:
        from ..mechanics.pokemon import Monster
        from ..world import quests
        monster = Monster.create(self.species, self.level)
        where = self.game.add_member(monster, quests.active_limit(self.game))
        self.message = f"{monster.name} Lv{self.level} joined the {where}."
        self.species = None

    def draw_overlay(self, window: pygame.Surface) -> None:
        box = pygame.Surface(RECT.size, pygame.SRCALPHA)
        ui.window_box(box, box.get_rect())
        self.picker.draw(box)
        ui.blit_scaled(window, box, RECT.topleft)
        self.picker.draw_overlay(window)
        bottom = RECT.bottom - PAD - ROW_H
        if self.species:
            from ..mechanics.pokemon import SPECIES
            panel = pygame.Rect(0, 0, 300, PAD * 2 + ROW_H * 2)
            panel.center = RECT.center
            layer = pygame.Surface(panel.size, pygame.SRCALPHA)
            ui.window_box(layer, layer.get_rect())
            ui.blit_scaled(window, layer, panel.topleft)
            ui.text(window, f"{SPECIES[self.species].name}   Lv < {self.level} >", (panel.centerx, panel.y + PAD),
                    ui.YELLOW, align="center")
            ui.text(window, "Left/Right: ±1   Up/Down: ±10   Enter: add   X: back",
                    (panel.centerx, panel.y + PAD + ROW_H + 2), ui.GREY, size=18, align="center")
        elif self.message:
            ui.text(window, self.message, (RECT.x + 22, bottom), ui.YELLOW, size=22)
        else:
            ui.text(window, "Type a letter to jump to a name", (RECT.x + 22, bottom), ui.GREY, size=20)


# ---------------------------------------------------------------- Clone Lab

# Replica teams to test the specials on (mechanics/clones.py), at the
# party's highest level, in Rock Tunnel's cave.
CLONE_LAB = (
    (("alakazam", "blackout"),),
    (("gengar", "blackout"), ("hypno", "blackout")),
    (("electrode", "blackout"), ("kadabra", "blackout"), ("magneton", "blackout")),
    (("machamp", "avalanche"),),
    (("golem", "avalanche"), ("onix", "avalanche")),
    (("rhydon", "avalanche"), ("primeape", "avalanche"), ("graveler", "avalanche")),
    (("pidgeot", "skyfall"),),
    (("aerodactyl", "skyfall"), ("fearow", "skyfall")),
    (("dragonite", "skyfall"), ("golbat", "skyfall"), ("charizard", "skyfall")),
    (("lapras", "tidalwave"),),
    (("gyarados", "tidalwave"), ("starmie", "tidalwave")),
    (("cloyster", "tidalwave"), ("tentacruel", "tidalwave"), ("golduck", "tidalwave")),
    (("venusaur", "thorns"),),
    (("victreebel", "thorns"), ("tangela", "thorns")),
    (("exeggutor", "thorns"), ("vileplume", "thorns"), ("parasect", "thorns")),
    (("alakazam", "blackout"), ("machamp", "avalanche")),
    (("alakazam", "blackout"), ("machamp", "avalanche"), ("pidgeot", "skyfall")),
    (("alakazam", "blackout"), ("machamp", "avalanche"), ("pidgeot", "skyfall"), ("gyarados", "tidalwave")),
    (("venusaur", "thorns"), ("gyarados", "tidalwave"), ("pidgeot", "skyfall")),
)  # teams: (species, special) per replica


# Reactive battles to try (scenes/reactive.py: the Pokémon League's), at the
# party's highest level: the Elite Four's leads, then a pair.
REACTIVE_LAB = (("lapras",), ("machamp",), ("gengar",), ("dragonite",), ("machamp", "gengar"))


def clone_lab_entries() -> list[Entry]:
    from ..mechanics.clones import HM_NAMES, SPECIALS
    from ..mechanics.pokemon import SPECIES
    entries = [(f"r{i}", "Reactive: " + " + ".join(SPECIES[k].name for k in team), ui.YELLOW,
                "Up: parry, Down: dodge, any: strike on the beat")
               for i, team in enumerate(REACTIVE_LAB)]
    for i, team in enumerate(CLONE_LAB):
        names = "Replica " + " + ".join(SPECIES[k].name for k, _ in team)
        specials = dict.fromkeys(SPECIALS[special] for _, special in team)
        entries.append((str(i), names, ui.WHITE, ", ".join(f"{s.name} ({HM_NAMES[s.hm]})" for s in specials)))
    return entries


def clone_lab(scene, picked: str):
    """A battle against a Clone Lab team (or a reactive battle: "r<n>"), back
    to `scene` (a map) after."""
    from ..mechanics.pokemon import Monster
    from ..world import quests
    from ..world.themes import ROCK_TUNNEL
    from .battle import BattleScene
    game = scene.game
    level = max(m.level for m in game.party)
    if picked.startswith("r"):  # a reactive battle
        enemies = [Monster.create(k, level, talents="half") for k in REACTIVE_LAB[int(picked[1:])]]
        return BattleScene(scene, quests.fighters(game), enemies, game.bag, backdrop=ROCK_TUNNEL.backdrop,
                           drops=False, reactive=True)
    enemies = []
    for species, special in CLONE_LAB[int(picked)]:
        enemy = Monster.create(species, level, talents="half")
        enemy.make_replica(special)
        enemies.append(enemy)
    party = quests.fighters(game)
    return BattleScene(scene, party, enemies, game.bag, backdrop=ROCK_TUNNEL.backdrop, drops=False)


# ---------------------------------------------------------------- quest tool

class QuestTool:
    """Every quest, with where it's at. Enter restarts the one picked (from
    its first step), Del or R resets it (not started: offered again as the
    first time), Left/Right steps it back or forward (forward does the
    step: what it gives, and its rewards if that finishes it)."""

    def __init__(self, game):
        from ..world.quests import QUESTS
        self.game = game
        self.keys = list(QUESTS)
        self.choice = 0
        self.top = 0
        self.closed = False
        self.message: list[tuple[str, tuple[int, int, int]]] = []

    def _status(self, key: str) -> tuple[str, tuple[int, int, int]]:
        from ..world import quests
        at, n = quests.step(self.game, key), len(quests.QUESTS[key].steps)
        if at is None:
            return ("Ready" if quests.ready(self.game, quests.QUESTS[key]) else "Not started", ui.GREY)
        if at >= n:
            return ("Done", (120, 220, 120))
        return (f"Step {at + 1}/{n}", ui.WHITE)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        from ..world import quests
        key = event.key
        step = {pygame.K_UP: -1, pygame.K_DOWN: 1, pygame.K_PAGEUP: -VISIBLE, pygame.K_PAGEDOWN: VISIBLE}.get(key)
        if step:
            if abs(step) == 1:
                self.choice = (self.choice + step) % len(self.keys)
            else:
                self.choice = max(0, min(len(self.keys) - 1, self.choice + step))
            self.top = min(self.choice, max(self.top, self.choice - VISIBLE + 1))
            self.message = []
            return
        if key in BACK_KEYS:
            self.closed = True
            return
        q = self.keys[self.choice]
        name = quests.QUESTS[q].name
        if key in CONFIRM_KEYS:
            self._report(quests.restart(self.game, q), f"Restarted {name}.")
        elif key in (pygame.K_DELETE, pygame.K_r):
            quests.reset(self.game, q)
            self.message = [(f"Reset {name}: not started.", ui.WHITE)]
        elif key == pygame.K_LEFT:
            quests.step_back(self.game, q)
            self.message = [(f"{name}: back a step.", ui.WHITE)]
        elif key == pygame.K_RIGHT:
            self._report(quests.step_forward(self.game, q), f"{name}: forward a step.")

    def _report(self, event, line: str) -> None:
        self.message = [(line, ui.WHITE)]
        from ..world.quests import QUESTS
        for done in event.finished:
            self.message.append((f"Finished {QUESTS[done.key].name}: rewards given.", (120, 220, 120)))
        if event.started:
            self.message.append(("Started: " + ", ".join(QUESTS[k].name for k in event.started), ui.GREY))

    def draw_overlay(self, window: pygame.Surface) -> None:
        from ..world import quests
        box = pygame.Surface(RECT.size, pygame.SRCALPHA)
        ui.window_box(box, box.get_rect())
        ui.cursor(box, 16, PAD + ROW_H + 4 + (self.choice - self.top) * ROW_H + 5)
        x = RECT.w - 10
        if self.top > 0:
            pygame.draw.polygon(box, ui.WHITE, [(x - 3, 9), (x + 3, 9), (x, 5)])
        if self.top + VISIBLE < len(self.keys):
            y = PAD + ROW_H * (VISIBLE + 1) + 6
            pygame.draw.polygon(box, ui.WHITE, [(x - 3, y), (x + 3, y), (x, y + 4)])
        ui.blit_scaled(window, box, RECT.topleft)
        left, right = RECT.x + 22, RECT.right - 14
        ui.text(window, "Quests (dev mode)", (RECT.x + 12, RECT.y + PAD), ui.YELLOW)
        ui.text(window, "Enter: restart   Del/R: reset   Left/Right: step   X: back", (right, RECT.y + PAD + 2),
                ui.GREY, size=18, align="right")
        for row, key in enumerate(self.keys[self.top:self.top + VISIBLE]):
            y = RECT.y + PAD + ROW_H + 4 + row * ROW_H
            status, color = self._status(key)
            selected = self.top + row == self.choice
            ui.text(window, quests.QUESTS[key].name, (left, y), ui.YELLOW if selected else color)
            ui.text(window, status, (right, y + 2), color, size=22, align="right")
        q = self.keys[self.choice]
        s = quests.current(self.game, q)
        y = RECT.y + PAD + ROW_H * (VISIBLE + 1) + 10
        ui.text(window, s.text if s else quests.QUESTS[q].summary, (left, y), ui.GREY, size=20)
        for i, (line, color) in enumerate(self.message):
            ui.text(window, line, (left, y + 15 + i * 13), color, size=20)
