"""The Pokémon Mansion's puzzle (`Room.puzzle` "statues"), after Red/Blue's
secret switches: iron gates in two sets, red and blue, bar its floors. The
red ones start open and the blue ones shut; every statue in the house is a
switch that swaps them all at once (red shut, blue open, or back). The way
to the Secret Key, at the east end of B1F, needs the right switches thrown
on the right floors: the basement stairs by the front door land behind a
shut gate, and the real way down is through the floors above.

Which gates are open is the trip's (`Instance.rooms["statues"]`): each
trip starts with the red ones open. `solve` walks the whole house to check
that the key can always be reached, and the front door always got back to.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

RED, BLUE = "red", "blue"
STATE_KEY = "statues"  # Instance.rooms[STATE_KEY]: {"blue": True} while the blue gates are the open ones


@dataclass(frozen=True)
class Layout:
    """A floor's gates (how far along the room, as `Stair.at`; RED or BLUE),
    statues and journal pages (how far along, and what the page says)."""
    gates: tuple[tuple[float, str], ...] = ()
    statues: tuple[float, ...] = ()
    journals: tuple[tuple[float, tuple[str, ...]], ...] = ()

    def spots(self) -> tuple[float, ...]:
        """Where the room needs flat ground kept clear of Pokémon and chests
        (its gates, statues and journals)."""
        return tuple(at for at, _ in self.gates) + self.statues + tuple(at for at, _ in self.journals)


# The journal: the Mansion's scientists' diary (Red/Blue's, in our words).
LAYOUTS: dict[str, Layout] = {
    "1f": Layout(gates=((0.45, BLUE),), statues=(0.15,), journals=((0.22, (
        "A diary, its cover scorched. The first page reads:",
        "\"July 5. Deep in the jungles of Guyana, we found a new Pokémon. Small, pink, and full of mischief. "
        "It floated around our camp all night.\"",
    )),)),
    "2f": Layout(gates=((0.25, BLUE), (0.72, RED)), statues=(0.40,), journals=((0.86, (
        "A page torn from a diary:",
        "\"July 10. We named the new Pokémon Mew. It seems to know every move there is. We brought it home to "
        "the Mansion.\"",
    )),)),
    "3f": Layout(gates=((0.32, RED), (0.74, BLUE)), statues=(0.18,), journals=((0.88, (
        "A charred diary page:",
        "\"February 6. Mew gave birth. We named the newborn Mewtwo. It was made, not born... but we don't "
        "write that down.\"",
    )),)),
    "b1f": Layout(gates=((0.20, RED), (0.55, BLUE)), statues=(0.30,), journals=((0.75, (
        "The last page of the diary, barely readable:",
        "\"September 1. Mewtwo is far too powerful. We failed to curb its violent tendencies. It broke out and "
        "burned the lab. If anyone finds this: the gym's key is down here. Blaine, I'm sorry.\"",
    )),)),
}


def layout(room) -> Layout | None:
    """A Mansion room's gates and statues (`Room.puzzle` "statues"), if it has them."""
    return LAYOUTS.get(room.key) if room is not None and room.puzzle == "statues" else None


def is_open(color: str, blue: bool) -> bool:
    """Whether a gate of `color` is open while the blue ones are (`blue`) or the red ones."""
    return (color == BLUE) == blue


def _points(room) -> list[tuple[float, str]]:
    """A room's places, as (how far along, what): its stairs ("stair:i") and statues."""
    lay = layout(room) or Layout()
    return [(st.at, f"stair:{i}") for i, st in enumerate(room.stairs)] + [(at, "statue") for at in lay.statues]


def _between_open(room, a: float, b: float, blue: bool) -> bool:
    lay = layout(room) or Layout()
    lo, hi = min(a, b), max(a, b)
    return all(is_open(color, blue) for at, color in lay.gates if lo < at < hi)


def solve(route, start: str, goal: tuple[str, int]) -> tuple[int | None, bool]:
    """Walk the house (`route`'s rooms) from the doorway to town `start`:
    (the fewest statues thrown to reach the stair `goal` (room key, stair
    index), or None if it can't be; whether from everywhere reachable the
    way back out to `start` can still be found, i.e. no trap)."""
    rooms = {r.key: r for r in route.rooms}
    first = next(r for r in route.rooms if any(s.kind == "out" and s.to == start for s in r.stairs))
    door = next(i for i, s in enumerate(first.stairs) if s.kind == "out" and s.to == start)

    def moves(state):
        room_key, at, blue = state
        room = rooms[room_key]
        for to_at, what in _points(room):
            if to_at != at and _between_open(room, at, to_at, blue):
                yield (room_key, to_at, blue), 0
        if any(a == at and w == "statue" for a, w in _points(room)):
            yield (room_key, at, not blue), 1
        for st in room.stairs:  # up or down a ladder, at that room's stair back here
            if st.at == at and st.kind != "out":
                back = next(s for s in rooms[st.to].stairs if s.to == room_key)
                yield (st.to, back.at, blue), 0

    start_state = (first.key, first.stairs[door].at, False)
    goal_at = rooms[goal[0]].stairs[goal[1]].at
    best, flips = {start_state: 0}, None
    queue = deque([start_state])
    while queue:  # 0-1 BFS: throwing a statue costs 1
        state = queue.popleft()
        for nxt, cost in moves(state):
            d = best[state] + cost
            if d < best.get(nxt, 1 << 30):
                best[nxt] = d
                (queue.append if cost else queue.appendleft)(nxt)
    for (room_key, at, _), d in best.items():
        if room_key == goal[0] and at == goal_at:
            flips = d if flips is None else min(flips, d)
    # No trap: from every state reached, the front door (or the goal: it's a way out too) is reachable.
    exits = {(first.key, first.stairs[door].at), (goal[0], goal_at)}
    safe = True
    for state in best:
        seen, todo = {state}, [state]
        while todo:
            s = todo.pop()
            for nxt, _ in moves(s):
                if nxt not in seen:
                    seen.add(nxt)
                    todo.append(nxt)
        if not any((r, a) in exits for r, a, _ in seen):
            safe = False
    return flips, safe
