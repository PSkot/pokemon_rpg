"""The Cinnabar Gym's quiz machines (`Route.puzzle` "quiz", questions in
world/quiz.py), after Blaine's quiz in Red/Blue: one machine on the walk
before each of the gym's waves. Up at one asks its question; every wave
is fought, but a right answer sends its wave in one Pokémon short
(`wave_team`), a wrong one leaves it whole.
Each machine is asked once a trip (`Instance.rooms["quiz"]`: the answers
so far, None for unasked).
"""

from __future__ import annotations

import math

import pygame

from .. import settings
from ..engine import ui
from ..world import tileset
from ..world.level import TILE, Level
from ..world.quiz import MACHINES, pick

STATE_KEY = "quiz"
REACH = 14
FIRST = 10 * TILE     # the first machine's distance from the entrance ...
ARENA_GAP = 20 * TILE  # ... and the last one's from the arena's band
RIGHT, WRONG = (120, 230, 120), (240, 90, 80)
W, H = settings.LOGICAL_SIZE


class QuizHall:
    def __init__(self, level: Level, seed: int, answers: list | None):
        self.level = level
        boss_x = level.boss.x if level.boss else level.width - 8 * TILE
        first, last = FIRST, boss_x - ARENA_GAP
        self.machines = [round((first + (last - first) * i / (MACHINES - 1)) / TILE) * TILE + TILE / 2
                         for i in range(MACHINES)]
        self.questions = pick(seed)
        # Per machine: None (not asked yet), True (right) or False (wrong).
        self.answers: list = list(answers) if answers else [None] * MACHINES

    def machine_at(self, x: float) -> int | None:
        return next((i for i, mx in enumerate(self.machines) if abs(x - mx) < REACH), None)

    def wave_team(self, wave: int, team) -> list:
        """Wave `wave`'s team (its machine's index): answered right, its last
        Pokémon stays out of the fight (never its only one)."""
        team = list(team)
        if wave < len(self.answers) and self.answers[wave] is True and len(team) > 1:
            team = team[:-1]
        return team

    def draw(self, layer: pygame.Surface, t: float) -> None:
        for i, x in enumerate(self.machines):
            ground = round(self.level.ground_y(x))
            box = tileset.draw_prop(layer, "quiz_machine", round(x), ground)
            answer = self.answers[i]
            if answer is None:  # a "?" over it, bobbing
                y = box.top - 8 + round(2 * math.sin(t * 4 + i))
                color = (255, 220, 90)
            else:  # a lamp: green (its wave one short) or red (to be fought)
                y = box.top - 6
                color = RIGHT if answer else WRONG
            glow = pygame.Surface((14, 14), pygame.SRCALPHA)
            pygame.draw.circle(glow, (*color, 90), (7, 7), 7)
            layer.blit(glow, (round(x) - 7, y - 7))
            pygame.draw.circle(layer, color, (round(x), y), 3)


class QuizPanel:
    """A machine's question: Up/Down picks an answer, Enter answers it (no
    backing out once asked). `on_answer(right)` runs when it's closed."""

    RECT = pygame.Rect(0, 0, 440, 124)
    RECT.center = (W // 2, H // 2 - 20)

    def __init__(self, number: int, question: tuple[str, tuple[str, str, str], int], on_answer):
        self.number = number
        self.text, self.options, self.right = question
        self.on_answer = on_answer
        self.choice = 0
        self.picked: int | None = None

    def handle_key(self, key: int) -> bool:
        if self.picked is not None:  # the verdict shown: any key closes it
            if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_x, pygame.K_ESCAPE):
                self.on_answer(self.picked == self.right)
                return True
            return False
        if key == pygame.K_UP:
            self.choice = (self.choice - 1) % len(self.options)
        elif key == pygame.K_DOWN:
            self.choice = (self.choice + 1) % len(self.options)
        elif key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z):
            self.picked = self.choice
        return False

    def draw(self, canvas: pygame.Surface) -> None:
        ui.window_box(canvas, self.RECT)

    def draw_overlay(self, window: pygame.Surface) -> None:
        x, y = self.RECT.x + 16, self.RECT.y + 10
        ui.text(window, f"Quiz machine {self.number}", (x, y), ui.YELLOW)
        y += 20
        for line in ui.wrap(self.text, 24, self.RECT.w - 32)[:2]:
            ui.text(window, line, (x, y), ui.WHITE, size=24)
            y += 16
        y += 6
        for i, option in enumerate(self.options):
            color = ui.WHITE
            if self.picked is not None:
                color = RIGHT if i == self.right else WRONG if i == self.picked else ui.GREY
            mark = ">" if i == (self.picked if self.picked is not None else self.choice) else " "
            ui.text(window, f"{mark} {'ABC'[i]}. {option}", (x + 6, y), color, size=24)
            y += 18
        if self.picked is None:
            hint = "Up/Down: choose   Enter: answer"
        elif self.picked == self.right:
            hint = "Correct! Its wave fights one short. (Enter)"
        else:
            hint = "Wrong! Its wave fights at full strength. (Enter)"
        ui.text(window, hint, (self.RECT.right - 12, self.RECT.bottom - 18), ui.GREY, size=20, align="right")
