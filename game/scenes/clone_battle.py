"""Replicas in battle (mechanics/clones.py), mixed into `BattleScene`.

A replica counts down to its special (`Combatant.special_wait`); at the
end of the round it reaches 0 it starts charging in plain view
(`special_ready`: its glow flares, the hint line says what's coming), and
on its next turn it fires (an `Action` with `special` "fire"; asleep,
frozen, paralyzed or flinching, it holds the charge). A party member that
can use the special's HM answers it: the player picks one if several
can (menu "answer"), then plays its challenge (`self.challenge`,
scenes/clone_games.py) over the field. Answered, the replica is Broken:
hurt, exposed, and its next turn is lost (`broken`, special "reel").
"""

import pygame

from ..dev import DEV
from ..engine import ui
from ..mechanics import clones
from . import clone_games

CHARGE_TIME = 1.4      # the replica's charging message
WARN_TIME = 2.0        # ... and what it means
ANSWER_TIME = 0.9      # "<answerer> answers with Flash!"
OUTCOME_TIME = 1.6
TAG_COLOR = (255, 236, 140)


class CloneBattle:
    """The replica parts of `BattleScene` (which sets `challenge`,
    `answer_options` and `answer_index` up in its __init__)."""

    def _special_of(self, c):
        return clones.SPECIALS[c.monster.clone]

    def _clone_action(self, c):
        """A replica's turn this round, if not an ordinary one: the special
        it charged, or a lost turn while Broken."""
        from .battle import Action
        if not c.monster.clone:
            return None
        if c.broken:
            return Action(c, None, c, special="reel")
        if c.special_ready:
            return Action(c, None, c, special="fire")
        return None

    def _clone_intro(self) -> str:
        clone = next((c for c in self.enemies if c.monster.clone), None)
        if not clone or self.trainer:
            return ""
        return f"{clone.label} blocks the way! Its eyes glow with a cold light..."

    # ------------------------------------------------------------ scripts

    def _telegraph(self):
        """End of the round: replicas count down, and those at 0 start
        charging their special (it fires on their next turn)."""
        for c in self.enemies:
            if not (c.monster.clone and c.alive) or c.special_ready:
                continue
            c.special_wait -= 1
            if c.special_wait > 0 or c.broken:
                continue
            special = self._special_of(c)
            c.special_ready = True
            self.message = special.charge.format(user=c.label)
            yield CHARGE_TIME
            hm = clones.HM_NAMES[special.hm]
            self.message = f"{special.name} is coming! Answer it with {hm} ({clones.users_text(special.hm)})."
            yield WARN_TIME
            self.message = ""

    def _special(self, action):
        user = action.user
        if action.special == "reel":
            user.broken -= 1
            self.message = f"{user.label} is Broken and can't move!"
            self._popup(user, "BROKEN", TAG_COLOR)
            yield 1.2
            return
        if user.flinched:
            user.flinched = False
            self.message = f"{user.label} flinched! It holds its charge."
            yield 1.2
            return
        if not (yield from self._can_act(user)):
            return  # (still charged: it fires on its next turn)
        from .battle import ATTACK_STEP, STEP_BACK_TIME, WIND_UP_TIME
        special = self._special_of(user)
        user.special_ready = False
        user.special_wait = clones.SPECIAL_EVERY
        self.message = f"{user.label} unleashes {special.name}!"
        user.step_goal = ATTACK_STEP
        yield WIND_UP_TIME
        hm = clones.HM_NAMES[special.hm]
        able = [c for c in self.party if c.alive and clones.can_use(c.monster.species, special.hm)]
        answerer = None
        if len(able) == 1:
            answerer = able[0]
        elif able:
            self.answer_options, self.answer_index = able, 0
            self.menu = "answer"
            self.message = f"Who answers with {hm}?"
            while self.menu == "answer":
                yield 0.02
            answerer = self.answer_options[self.answer_index]
            self.answer_options = []
        success = False
        if answerer is None:
            self.message = f"No one in your team can use {hm} ({clones.users_text(special.hm)})!"
            yield OUTCOME_TIME
        else:
            from .battle import PANEL_Y
            answerer.step_goal = ATTACK_STEP
            self.message = f"{answerer.label} answers with {hm}!"
            yield ANSWER_TIME
            self.message = ""
            body = answerer.body_rect
            self.challenge = clone_games.Blackout(
                answerer.label, (round(answerer.draw_x), body.centery), clones.sequence_length(user.monster.level),
                clones.input_time(answerer.speed, user.speed), PANEL_Y)
            while not self.challenge.done:
                yield 0.02
            success = self.challenge.success
            self.challenge = None
            answerer.step_goal = 0.0
        standing = [c for c in [*self.party, user] if c.alive]
        if success:
            yield from self._broken(user)
        else:
            yield from self._unleashed(special)
        user.step_goal = 0.0
        yield STEP_BACK_TIME
        for c in standing:
            yield from self._berry(c)
            if not c.alive:
                yield from self._faint(c)

    def _broken(self, user):
        from .battle import HIT_TIME
        amount = min(user.monster.hp, max(1, round(user.monster.max_hp * clones.BREAK_DAMAGE)))
        user.monster.hp -= amount
        user.hit_time = HIT_TIME
        user.broken = 1
        user.exposed = clones.BREAK_ROUNDS + 1  # (counts down at this round's end too)
        user.expose_share = max(user.expose_share, clones.BREAK_EXPOSE)
        self._popup(user, str(amount), ui.WHITE)
        self._popup(user, "BROKEN", TAG_COLOR, offset=(0, -14), delay=0.3)
        self.message = f"The light breaks through! {user.label} is Broken!"
        yield OUTCOME_TIME

    def _unleashed(self, special):
        from .battle import HIT_TIME
        self.message = special.fail
        for c in self.party:
            if not c.alive or DEV.god_mode:
                continue
            amount = min(c.monster.hp, max(1, round(c.monster.max_hp * clones.FAIL_DAMAGE)))
            c.monster.hp -= amount
            c.hit_time = HIT_TIME
            self._popup(c, str(amount), (230, 90, 230))
        yield OUTCOME_TIME

    # ------------------------------------------------------------- input

    def _clone_key(self, event: pygame.event.Event) -> bool:
        """Keys for the challenge or the answer menu; whether it took them."""
        from .battle import CONFIRM_KEYS
        if self.challenge:
            if event.type == pygame.KEYDOWN:
                self.challenge.handle_key(event.key)
            return True
        if self.menu != "answer":
            return False
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_LEFT, pygame.K_DOWN, pygame.K_RIGHT):
                step = 1 if event.key in (pygame.K_DOWN, pygame.K_RIGHT) else -1
                self.answer_index = (self.answer_index + step) % len(self.answer_options)
            elif event.key in CONFIRM_KEYS:
                self.menu = "busy"
        return True

    def _clone_tap(self, pos) -> bool:
        if self.challenge:
            self.challenge.tap(pos)
            return True
        if self.menu != "answer":
            return False
        c = self._tapped(pos)
        if c in self.answer_options:
            if self.answer_options[self.answer_index] is c:
                self.menu = "busy"
            else:
                self.answer_index = self.answer_options.index(c)
        return True

    # ----------------------------------------------------------- drawing

    def _clone_hint(self) -> str:
        """The hint line while choosing, when a special fires this round."""
        ready = [c for c in self.enemies if c.alive and c.special_ready]
        if not ready:
            return ""
        special = self._special_of(ready[0])
        return (f"{ready[0].label} will unleash {special.name} this round: answer it with "
                f"{clones.HM_NAMES[special.hm]} ({clones.users_text(special.hm)})")

    def _draw_clone_tags(self, window: pygame.Surface) -> None:
        """A charged replica's special, over its head."""
        if self.challenge:
            return
        for c in self.enemies:
            if c.alive and c.special_ready:
                body = c.body_rect
                special = self._special_of(c)
                ui.text(window, f"{special.name.upper()}  ({clones.HM_NAMES[special.hm]})",
                        (body.centerx, body.top - 16), TAG_COLOR, size=20, align="center")
