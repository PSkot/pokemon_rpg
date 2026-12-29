"""Saving and loading: one autosave (overwritten each time) and any number
of manual saves, as JSON files in saves/, next to the player's settings
(settings.json: not a save).

A save holds the player's progress (`world.Game`) and where the player is:
in a town, or on a map of a route or dungeon run (`MapScene.location`).
Maps aren't stored: the run's seed generates the same maps again.

In the browser (pygbag) files don't outlast the page, so each save file is
also kept in the browser's localStorage and written back on start.
"""

import json
import os
import sys
import time
from collections import Counter
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

from . import settings
from .mechanics.items import AFFIX_BY_NAME, GEAR_EFFECTS, GEAR_VERSION, ITEMS, RARITIES, Bag, Gear, Roll, updated_gear
from .mechanics.pokemon import SPECIES, Monster
from .mechanics.talents import MAX_EQUIPPED
from .world.progress import ACTIVE_STEPS, Game

SAVE_DIR = settings.ROOT / "saves"
AUTOSAVE = SAVE_DIR / "autosave.json"
PREFS = SAVE_DIR / "settings.json"  # the player's settings (e.g. touch controls), not a save
VERSION = 2
NOTICE_TIME = 2.0  # seconds "Autosaved" stays on screen

_autosaved_at = -NOTICE_TIME  # time.monotonic() of the last autosave

WEB = sys.platform == "emscripten"
WEB_PREFIX = "pokemon_rpg/saves/"  # localStorage key = prefix + file name


@dataclass
class SaveInfo:
    """A save file, as listed in the save and load menus."""
    path: Path
    saved_at: datetime
    where: str                      # "Pallet Town", "Route 1   map 1/2   to Viridian City"
    party: list[tuple[str, int]]    # (name, level)

    @property
    def auto(self) -> bool:
        return self.path == AUTOSAVE

    @property
    def number(self) -> int:
        """A manual save's number (save_3.json -> 3); 0 for the autosave."""
        return 0 if self.auto else int(self.path.stem.split("_")[1])

    @property
    def name(self) -> str:
        return "Autosave" if self.auto else f"Save {self.number}"


# ------------------------------------------------------------ to and from JSON

def _gear(g: Gear) -> dict:
    return {"item": g.item.name, "rarity": g.rarity.name, "level": g.level,
            "rolls": [{"affix": r.affix.name if r.affix else None, "mods": r.mods} for r in g.rolls],
            "v": GEAR_VERSION, **({"effect": g.effect} if g.effect else {}), **({"plus": g.plus} if g.plus else {})}


def _load_gear(d: dict) -> Gear:
    # (an affix the game no longer has: dropped; the piece is rolled again below)
    rolls = [Roll(AFFIX_BY_NAME[r["affix"]] if r["affix"] else None, r["mods"]) for r in d["rolls"]
             if not r["affix"] or r["affix"] in AFFIX_BY_NAME]
    effect = d.get("effect", "") if d.get("effect") in GEAR_EFFECTS else ""
    gear = Gear(ITEMS[d["item"]], RARITIES[d["rarity"]], rolls, d.get("level", 1), effect, d.get("plus", 0))
    if d.get("v", 1) < GEAR_VERSION:
        gear = replace(updated_gear(gear), plus=gear.plus)
    return gear  # (older saves: today's rules)


TALENTS_VERSION = 8  # saves from before talents (skill trees) keep their equipped moves, and no talents


def _monster(m: Monster) -> dict:
    return {"species": m.species.key, "level": m.level, "xp": m.xp, "hp": m.hp, "status": m.status,
            "sleep_rounds": m.sleep_rounds, "gear": {slot: _gear(g) for slot, g in m.gear.items()},
            "talents": m.talents, "equipped": m.equipped, "sv": TALENTS_VERSION, "loan": m.loan,
            "hms": m.hms}


def _load_monster(d: dict) -> Monster:
    gear = {slot: _load_gear(g) for slot, g in d["gear"].items()}
    # Talents and moves its line no longer has are dropped (`Monster.__post_init__`).
    talents = d.get("talents", []) if d.get("sv", 1) >= TALENTS_VERSION else []
    m = Monster(SPECIES[d["species"]], d["level"], hp=d["hp"], gear=gear, status=d["status"],
                sleep_rounds=d["sleep_rounds"], xp=d["xp"], talents=list(talents),
                equipped=list(d.get("equipped", [])), hms=list(d.get("hms", [])))
    m.loan = d.get("loan", "")
    if not m.equipped:  # (nothing equipped: e.g. a line that only had Tackle until its moves came in)
        m.equipped = m.known[1:][-MAX_EQUIPPED:]
    return m


def snapshot(scene) -> dict:
    """The game's state, with the player on `scene`'s map (a `MapScene`)."""
    game = scene.game
    return {
        "version": VERSION,
        "saved_at": datetime.now().isoformat(timespec="seconds"),
        "summary": {"where": scene.where(), "party": [[m.name, m.level] for m in game.party]},
        "party": [_monster(m) for m in game.party],
        "reserve": [_monster(m) for m in game.reserve],
        "defeated": dict(game.defeated),
        "bag": {"gear": [_gear(g) for g in game.bag.gear], "medicine": dict(game.bag.medicine),
                "key_items": game.bag.key_items, "money": game.bag.money,
                "materials": dict(game.bag.materials), "gems": dict(game.bag.gems)},
        "town": game.town,
        "cleared": dict(game.cleared),
        "starter": game.starter,
        "quests": game.quests,
        "quest_counts": game.quest_counts,
        "trainers": sorted(game.trainers),
        "seed": game.seed,
        "slots": game.slots,
        "tower_best": game.tower_best,
        "repel": game.repel,
        "away": {key: _monster(m) for key, m in game.away.items()},
        "visited": sorted(game.visited),
        "kudos": game.kudos,
        "hms": sorted(game.hms),
        "shop_visits": game.shop_visits,
        "shop_bought": game.shop_bought,
        "location": scene.location(),
    }


# ------------------------------------------------------------------- files

def _web_storage():
    import platform  # pygbag's: gives access to the page (`window`)
    return platform.window.localStorage


def _restore_web_saves() -> None:
    """Write the saves kept in localStorage back into SAVE_DIR."""
    SAVE_DIR.mkdir(exist_ok=True)
    storage = _web_storage()
    for i in range(storage.length):
        key = storage.key(i)
        if key.startswith(WEB_PREFIX):
            (SAVE_DIR / key[len(WEB_PREFIX):]).write_text(storage.getItem(key))


def _write(path: Path, data: dict) -> None:
    """Write via a temporary file, so a crash mid-save can't ruin the old save."""
    SAVE_DIR.mkdir(exist_ok=True)
    text = json.dumps(data, indent=1)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)
    if WEB:
        _web_storage().setItem(WEB_PREFIX + path.name, text)


def autosave(scene) -> None:
    global _autosaved_at
    _write(AUTOSAVE, snapshot(scene))
    _autosaved_at = time.monotonic()


def recently_autosaved() -> bool:
    return time.monotonic() - _autosaved_at < NOTICE_TIME


def save(scene, over: SaveInfo | None = None) -> str:
    """A manual save: over an existing one, or a new one. Returns its name."""
    number = over.number if over else max((s.number for s in list_saves()), default=0) + 1
    _write(SAVE_DIR / f"save_{number}.json", snapshot(scene))
    return f"Save {number}"


def delete(info: SaveInfo) -> None:
    info.path.unlink(missing_ok=True)
    if WEB:
        _web_storage().removeItem(WEB_PREFIX + info.path.name)


def load_prefs() -> dict:
    """The player's settings ({} if none are saved or the file is damaged)."""
    try:
        prefs = json.loads(PREFS.read_text())
        return prefs if isinstance(prefs, dict) else {}
    except (OSError, ValueError):
        return {}


def save_prefs(prefs: dict) -> None:
    _write(PREFS, prefs)


def list_saves() -> list[SaveInfo]:
    """The autosave first, then the manual saves, newest first. Files that
    can't be read are left out."""
    saves = []
    for path in SAVE_DIR.glob("*.json"):
        if path != AUTOSAVE and not (path.stem.startswith("save_") and path.stem[5:].isdigit()):
            continue
        try:
            data = json.loads(path.read_text())
            summary = data["summary"]
            saves.append(SaveInfo(path, datetime.fromisoformat(data["saved_at"]), summary["where"],
                                  [tuple(p) for p in summary["party"]]))
        except (OSError, ValueError, KeyError, IndexError):
            continue
    return sorted(saves, key=lambda s: (not s.auto, -s.saved_at.timestamp()))


def latest() -> SaveInfo | None:
    saves = list_saves()
    return max(saves, key=lambda s: s.saved_at) if saves else None


def load(info: SaveInfo):
    """The map scene to continue on. Raises `LoadError` if the file is
    damaged or from an incompatible version."""
    # Imported here: the scenes import this module (for autosaves).
    from .world.instance import ROUTES, Instance
    from .scenes.overworld import OverworldScene
    from .scenes.town import TownScene
    from .world.towns import TOWNS

    try:
        data = json.loads(info.path.read_text())
        if data["version"] != VERSION:
            raise LoadError(f"{info.name} is from an older version of the game.")
        party = [_load_monster(m) for m in data["party"]]
        bag = Bag([_load_gear(g) for g in data["bag"]["gear"]], Counter(data["bag"]["medicine"]),
                  list(data["bag"].get("key_items", [])), data["bag"].get("money", 0),
                  Counter(data["bag"].get("materials", {})), Counter(data["bag"].get("gems", {})))
        game = Game(party, bag, data["town"], Counter(data["cleared"]), data.get("starter", "bulbasaur"),
                    dict(data.get("quests", {})), dict(data.get("quest_counts", {})),
                    set(data.get("trainers", [])), [_load_monster(m) for m in data.get("reserve", [])],
                    Counter(data.get("defeated", {})))
        if "seed" in data:  # (older saves: a new seed, fresh counters)
            game.seed = data["seed"]
        from .world.quests import QUESTS
        # (older saves, from before the Teamwork Ribbons: a place per ribbon quest done)
        game.slots = data.get("slots", 1 + sum(1 for k in ACTIVE_STEPS if k in game.quests
                                               and game.quests[k] >= len(QUESTS[k].steps)))
        if game.quests.get("snorlax_west", 0) >= len(QUESTS["snorlax_west"].steps):
            # (older saves: "The Sleeping Giant" was only ever done on the Celadon Snorlax)
            if not {"boss:snorlax_wakes", "boss:snorlax_wakes_east"} & game.trainers:
                game.trainers.add("boss:snorlax_wakes")
        game.tower_best = data.get("tower_best", 0)
        game.repel = data.get("repel", 0)
        game.away = {key: _load_monster(d) for key, d in data.get("away", {}).items()}
        game.visited = set(data.get("visited", []))  # (older saves: the Town Map works out the rest)
        game.kudos = {k: int(v) for k, v in data.get("kudos", {}).items()}
        game.hms = set(data.get("hms", []))
        from .world.hms import teach_all
        teach_all(game)  # (anyone that should know an HM move and doesn't yet)
        game.shop_visits = dict(data.get("shop_visits", {}))
        game.shop_bought = {town: list(bought) for town, bought in data.get("shop_bought", {}).items()}
        where = data["location"]
        _split_victory_road(game, where)
        if where["kind"] == "town":
            scene = TownScene(game, TOWNS[where["town"]])
        else:
            instance = Instance(ROUTES[where["route"]], where["destination"], seed=where["seed"], index=where["map"],
                                rooms=dict(where.get("rooms", {})))
            instance.came_from = where.get("came_from", "")
            scene = OverworldScene(instance, game)
        scene.restore(where)
        from .world.quests import catch_up  # (steps done before they were asked for complete now)
        event = catch_up(game)
        if event:
            scene.show_event(event)
        return scene
    except LoadError:
        raise
    except Exception as e:  # (what went wrong, shown and in the console: e.g. a KeyError: 'Mighty')
        import traceback
        traceback.print_exc()
        raise LoadError(f"{info.name} couldn't be loaded ({type(e).__name__}: {e}).") from e


def _split_victory_road(game, where: dict) -> None:
    """(Older saves, from when Victory Road was one route of nine rooms
    and one quest: its rooms 6F-9F are now the Summit (route
    "victory_summit", past Victory Camp) and its first five the Trials
    (quest "victory_trials", before "indigo_plateau").)"""
    if "victory_trials" in game.quests:
        return
    for room in ("6f", "7f", "8f", "9f"):
        if f"boss:victory_road/{room}" in game.trainers:
            game.trainers.discard(f"boss:victory_road/{room}")
            game.trainers.add(f"boss:victory_summit/{room}")
    if game.cleared.get("victory_road", 0) and not game.cleared.get("victory_summit", 0):
        game.cleared["victory_summit"] = game.cleared["victory_road"]  # (walked through to the Plateau)
    if "indigo_plateau" in game.quests:
        from .world.quests import QUESTS
        if game.quests["indigo_plateau"] >= len(QUESTS["indigo_plateau"].steps):
            game.quests["victory_trials"] = len(QUESTS["victory_trials"].steps)
        else:  # (climbing: the Trials take over, their beaten giants skipped by `catch_up`)
            del game.quests["indigo_plateau"]
            game.quests["victory_trials"] = 0
    if where.get("kind") != "town" and where.get("route") == "victory_road":
        up = where["destination"] == "indigo_plateau"  # (else on the way back down)
        if where["map"] >= 5:  # (up on the Summit already)
            where.update(route="victory_summit", map=where["map"] - 5,
                         destination="indigo_plateau" if up else "victory_camp",
                         came_from="victory_camp" if up else "indigo_plateau",
                         rooms={str(int(k) - 5): v for k, v in where.get("rooms", {}).items() if int(k) >= 5})
        else:
            where.update(destination="victory_camp" if up else "league_gate",
                         came_from="league_gate" if up else "victory_camp",
                         rooms={k: v for k, v in where.get("rooms", {}).items() if int(k) < 5})


class LoadError(Exception):
    pass


if WEB:
    _restore_web_saves()
