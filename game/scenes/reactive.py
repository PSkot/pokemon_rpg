"""Reactive battles (the Pokémon League; later raids, maybe a New Game+),
mixed into `BattleScene` and switched on by its `reactive`.

The menus and turns stay; every attack is played:

- An enemy's attack on the party is telegraphed: a ring shrinks onto whoever
  it's aimed at and closes on the beat the hit lands. Up parries (a tight
  window; contact moves only: physical, single-target), Down dodges (a wider
  window; a near miss grazes, for half). Nothing pressed, or too far off:
  the full hit. One press per attack.
- A party member's attack: a ring on its target; a press on the beat is a
  clean hit (more damage). Missing it costs nothing.
- The answerer's Speed over the attacker's (`clones.speed_factor`, as the
  replicas' challenges) widens or narrows every window.
- Perfect parries and dodges (and clean hits, a little) fill the party's
  Focus. A perfect parry also counters at once with the parrier's basic
  attack. Full, F (or a tap on the Focus bar) arms a Resonance strike: the
  next party attack hits harder and can't miss, and Focus empties.

See `docs/mechanics.md`, *Reactive battles*.
"""

from __future__ import annotations

import math
from dataclasses import replace

import pygame

from ..engine import ui
from ..mechanics import clones
from ..mechanics.combat import is_special
from . import battle_fx

# Windows, in s either side of the beat (× the speed factor). A late press
# counts only up to LATE after the beat (reacting after the hit is too late).
PARRY = 0.07
DODGE = 0.12           # a perfect dodge ...
GRAZE = 0.24           # ... and a graze
STRIKE = 0.09
LATE = 0.12
TELEGRAPH = 0.6        # s an enemy's attack is telegraphed before it steps forward
GRAZE_SHARE = 0.5
CLEAN_SHARE = 1.25
RESONANCE_SHARE = 1.5
COUNTER_SHARE = 0.5
FOCUS_MAX = 100
FOCUS = {"parry": 35, "dodge": 20, "clean": 10}
RING_GAP = 46          # px: how far outside its mark the closing ring starts
RESULT_TIME = 0.5      # the outcome's word stays up

PARRY_KEYS = (pygame.K_UP, pygame.K_w)
DODGE_KEYS = (pygame.K_DOWN, pygame.K_s)
STRIKE_KEYS = (pygame.K_UP, pygame.K_DOWN, pygame.K_w, pygame.K_s, pygame.K_SPACE, pygame.K_RETURN, pygame.K_z)
FOCUS_KEYS = (pygame.K_f,)

GOLD, BLUE, WHITE = (255, 214, 90), (120, 180, 255), (240, 240, 250)
WORDS = {"parry": ("PARRY!", GOLD), "dodge": ("DODGED!", BLUE), "graze": ("GRAZED", (180, 190, 210)),
         "clean": ("CLEAN HIT!", GOLD), "counter": ("COUNTER!", GOLD), "resonance": ("RESONANCE!", (220, 150, 255))}


def parryable(move) -> bool:
    """A contact move: physical (Gen 1's types) and aimed at one."""
    return move.damaging and not move.spread and not is_special(move)


class Reaction:
    """One attack being answered: "defend" (an enemy's, on the party) or
    "strike" (a party member's)."""

    def __init__(self, kind: str, user, targets: list, beat: float, factor: float, parry: bool):
        self.kind = kind
        self.user, self.targets = user, targets
        self.beat = beat          # s from now the hit lands
        self.factor = factor      # the speed factor: × every window
        self.parry = parry        # (defend) whether it can be parried
        self.t = 0.0
        self.pressed: tuple[str, float] | None = None  # (what, s off the beat: - early, + late)

    def press(self, what: str) -> None:
        if self.pressed is None and self.t <= self.beat + LATE * self.factor:
            self.pressed = (what, self.t - self.beat)

    @property
    def settled(self) -> bool:
        """Its outcome can't change any more."""
        return self.pressed is not None or self.t > self.beat + LATE * self.factor

    @property
    def outcome(self) -> str:
        """defend: "parry", "dodge", "graze" or "hit"; strike: "clean" or "plain"."""
        if self.pressed is None:
            return "hit" if self.kind == "defend" else "plain"
        what, off = self.pressed
        off = abs(off) / self.factor
        if self.kind == "strike":
            return "clean" if off <= STRIKE else "plain"
        if what == "parry":
            return "parry" if self.parry and off <= PARRY else "hit"
        return "dodge" if off <= DODGE else "graze" if off <= GRAZE else "hit"

    @property
    def share(self) -> float:
        return {"parry": 0.0, "dodge": 0.0, "graze": GRAZE_SHARE, "clean": CLEAN_SHARE}.get(self.outcome, 1.0)


class ReactiveBattle:
    """The reactive parts of `BattleScene` (which sets `reactive`,
    `reaction`, `focus` and `resonance` up in its __init__)."""

    # ------------------------------------------------------------ starting

    def _react_begin(self, user, move, targets: list, anim, charging: bool) -> Reaction | None:
        """The reaction `move` gets (None: not a reactive battle, or nothing
        to answer: a charging turn, a move on the user's own side)."""
        if not self.reactive or charging or move.target != "enemy":
            return None
        foes = [t for t in targets if t.enemy != user.enemy and not t.up_high]
        if not foes:
            return None
        impact = max(0, len(anim.frames) - 2) / anim.fps
        if user.enemy:
            from .battle import WIND_UP_TIME
            beat = TELEGRAPH + WIND_UP_TIME + impact + self._travel(user, move, foes)
            factor = clones.speed_factor(min(t.speed for t in foes), user.speed)
            return Reaction("defend", user, foes, beat, factor, parryable(move))
        if not move.damaging:
            return None
        from .battle import WIND_UP_TIME
        beat = WIND_UP_TIME + impact + self._travel(user, move, foes)
        return Reaction("strike", user, foes, beat, clones.speed_factor(user.speed, foes[0].speed), False)

    def _travel(self, user, move, targets: list) -> float:
        """How long `move`'s effect takes to reach `targets` once launched
        (a dry run on a spare effects layer, the user stepped forward)."""
        from .battle import ATTACK_STEP
        ctx = self._fx_ctx(user, move, targets)
        step = ATTACK_STEP * ctx.dir
        ctx.user = ctx.user.move(step, 0)
        ctx.mouth = (ctx.mouth[0] + step, ctx.mouth[1])
        try:
            return battle_fx.Fx().launch(move, ctx)
        except Exception:  # (an effect that needs the real scene: no travel)
            return 0.0

    def _react_settle(self):
        """Waits (a frame at a time) until the reaction's outcome is final."""
        while self.reaction and not self.reaction.settled:
            yield 0.001  # (> 0: on to the next frame)

    # ------------------------------------------------------------ landing

    def _react_factor(self, user, move, target) -> float:
        """× the damage `target` takes from `move` (0: it's avoided)."""
        r = self.reaction
        if not r or user is not r.user or target not in r.targets:
            return 1.0
        share = r.share
        if r.kind == "strike" and self.resonance:
            share *= RESONANCE_SHARE
        return share

    def _react_avoided(self, target) -> str:
        """The message note for an attack `target` avoided."""
        return f"{target.label} {'parried' if self.reaction.outcome == 'parry' else 'dodged'} it!"

    def _react_end(self, missed: bool):
        """After the attack lands: the outcome's word, Focus, a counter."""
        r, self.reaction = self.reaction, None
        if not r:
            return
        outcome = r.outcome
        if r.kind == "strike" and self.resonance:
            self.resonance = False
            self._react_word(r.targets[0], "resonance")
        elif outcome in WORDS and not missed:
            for t in r.targets:
                self._react_word(t, outcome)
        if missed:
            return
        self.focus = min(FOCUS_MAX, self.focus + FOCUS.get(outcome, 0) * (len(r.targets) if r.kind == "defend" else 1))
        if outcome == "parry" and r.user.alive:
            parrier = r.targets[0]
            if parrier.alive:
                yield 0.25
                basic = parrier.monster.basic_attack
                plain = replace(basic, reach=0.0, spill=(), triggers=(), spread=False, charge="", recharge=False)
                self._react_word(r.user, "counter")
                notes = self._hit(parrier, plain, r.user, COUNTER_SHARE)
                self.message = " ".join([f"{parrier.label} counters!"] + notes)
                yield 0.5

    def _react_word(self, c, outcome: str) -> None:
        text, color = WORDS[outcome]
        self._popup(c, text, color, offset=(0, -34))

    def _react_resonant(self, user) -> bool:
        """The party member's attack is a Resonance strike (it can't miss)."""
        return bool(self.reaction and self.reaction.kind == "strike" and self.resonance and user is self.reaction.user)

    # ------------------------------------------------------------ input

    def _react_key(self, event) -> bool:
        """Keys for the reaction (or arming Resonance); whether it took them."""
        if not self.reactive or event.type != pygame.KEYDOWN:
            return False
        r = self.reaction
        if r:
            if r.kind == "defend" and event.key in PARRY_KEYS:
                r.press("parry")
            elif r.kind == "defend" and event.key in DODGE_KEYS:
                r.press("dodge")
            elif r.kind == "strike" and event.key in STRIKE_KEYS:
                r.press("strike")
            else:
                return False
            return True
        if event.key in FOCUS_KEYS and self.choosing:
            self._arm()
            return True
        return False

    def _react_tap(self, pos) -> bool:
        """A tap: during an enemy's attack, above the field's middle parries,
        below it dodges; during the party's, anywhere strikes. The Focus bar
        arms Resonance."""
        if not self.reactive:
            return False
        r = self.reaction
        if r:
            if r.kind == "strike":
                r.press("strike")
            else:
                from .battle import PANEL_Y
                r.press("parry" if pos[1] < PANEL_Y / 2 else "dodge")
            return True
        if self.choosing and self._focus_rect().inflate(10, 10).collidepoint(pos):
            self._arm()
            return True
        return False

    def _arm(self) -> None:
        if self.resonance:
            self.resonance = False
            self.message = "Resonance held back."
        elif self.focus >= FOCUS_MAX:
            self.resonance = True
            self.message = "Resonance! The next attack strikes with all your focus."
        else:
            self.message = f"Focus {self.focus}/{FOCUS_MAX}: parry and dodge perfectly to fill it."

    def _react_update(self, dt: float) -> None:
        if self.reaction:
            self.reaction.t += dt

    # ------------------------------------------------------------ drawing

    @staticmethod
    def _focus_rect() -> pygame.Rect:
        from .battle import PARTY_WINDOW
        return pygame.Rect(PARTY_WINDOW.x + 8, PARTY_WINDOW.y - 9, 120, 5)

    def _react_draw(self, canvas: pygame.Surface) -> None:
        if not self.reactive:
            return
        r = self.reaction
        if r:
            left = r.beat - r.t
            f = max(0.0, min(1.0, left / max(r.beat, 0.01)))
            color = (GOLD if r.parry else BLUE) if r.kind == "defend" else WHITE
            glass = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
            for t in r.targets:
                body = t.body_rect
                center = (round(t.draw_x), body.centery)
                mark = round(max(body.w, body.h) / 2 + 4)  # (the beat: the closing ring meets this one)
                radius = round(mark + RING_GAP * f)
                alpha = 255 if left > -0.1 else max(0, round(255 * (1 + (left + 0.1) / 0.2)))
                pygame.draw.circle(glass, color + (min(alpha, 120),), center, mark, 1)
                pygame.draw.circle(glass, color + (alpha,), center, radius, 2)
                if r.pressed:  # (the press, as a flash on the mark)
                    pygame.draw.circle(glass, WHITE + (min(alpha, 200),), center, mark, 3)
                if r.kind == "defend":  # (whose turn it is to answer: marked under them)
                    pygame.draw.ellipse(glass, color + (90,), (center[0] - 18, body.bottom - 4, 36, 8), 2)
            canvas.blit(glass, (0, 0))
        bar = self._focus_rect()
        pygame.draw.rect(canvas, (30, 24, 50), bar.inflate(2, 2))
        full = self.focus >= FOCUS_MAX
        fill = (220, 150, 255) if full else (150, 110, 220)
        pygame.draw.rect(canvas, fill, (bar.x, bar.y, round(bar.w * self.focus / FOCUS_MAX), bar.h))
        if self.resonance:
            glow = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() / 120)
            pygame.draw.rect(canvas, (255, 220, 255), bar.inflate(4, 4), 1 + round(glow))

    def _react_overlay(self, window: pygame.Surface) -> None:
        if not self.reactive:
            return
        bar = self._focus_rect()
        label = "RESONANCE" if self.resonance else "FOCUS  (F)" if self.focus >= FOCUS_MAX else "FOCUS"
        ui.text(window, label, (bar.right + 6, bar.y - 4), (220, 150, 255), size=16)
        r = self.reaction
        if r and r.kind == "defend" and r.t < r.beat:
            text = "Up: Parry    Down: Dodge" if r.parry else "Down: Dodge!  (it can't be parried)"
            ui.text(window, text, (320, 200), GOLD if r.parry else BLUE, size=26, align="center")
