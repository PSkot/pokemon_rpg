"""Victory Road's look (world/victory_road.py): Mewtwo's power felt from
deep in the mountain. Every so often a psychic pulse ripples through the
cave from further in (the right): rings of pale violet light sweeping
over the screen, and over the dark."""

import math

import pygame

from .. import settings

PULSE_EVERY = 8.0     # seconds from one pulse to the next ...
PULSE_TIME = 2.8      # ... which takes this long to sweep past
SOURCE = (settings.LOGICAL_SIZE[0] + 160, 70)  # where it comes from: off the screen, further in
REACH = 900           # px the rings grow to
RING = (206, 160, 255)
RINGS = ((0.0, 3, 80), (0.18, 2, 46), (0.34, 1, 30))  # (delay as a share of PULSE_TIME, width, alpha)
WASH = (90, 40, 140)  # the screen's brief tint as the first ring passes the middle
WASH_ALPHA = 26


class PsychicAura:
    def __init__(self, offset: float = 2.5):
        self.offset = offset  # (the first pulse comes this long after arriving)

    def peak(self) -> float:
        """Seconds into a pulse when its first ring crosses the screen's middle."""
        w, h = settings.LOGICAL_SIZE
        return math.hypot(SOURCE[0] - w / 2, SOURCE[1] - h / 2) / REACH * PULSE_TIME

    def crossed(self, t0: float, t1: float) -> bool:
        """Whether a pulse crossed the screen's middle between `t0` and `t1`
        (the moment it shakes the cave)."""
        k0 = math.floor((t0 - self.offset - self.peak()) / PULSE_EVERY)
        k1 = math.floor((t1 - self.offset - self.peak()) / PULSE_EVERY)
        return k1 > k0 and t1 - self.offset - self.peak() >= 0

    def draw(self, canvas: pygame.Surface, t: float) -> None:
        phase = (t - self.offset) % PULSE_EVERY if t >= self.offset else PULSE_EVERY
        p = phase / PULSE_TIME
        if p >= 1 + RINGS[-1][0]:
            return
        w, h = settings.LOGICAL_SIZE
        over = pygame.Surface((w, h), pygame.SRCALPHA)
        # The wash: strongest as the first ring crosses the screen's middle.
        mid = math.hypot(SOURCE[0] - w / 2, SOURCE[1] - h / 2) / REACH
        wash = max(0.0, 1 - abs(p - mid) / 0.25)
        if wash:
            over.fill(WASH + (round(WASH_ALPHA * wash),))
        for delay, width, alpha in RINGS:
            q = p - delay
            if 0 < q < 1:
                radius = round(REACH * (1 - (1 - q) ** 2))  # (fast, then slowing)
                fade = (1 - q) ** 1.5
                pygame.draw.circle(over, RING + (round(alpha * fade),), SOURCE, radius, width)
                pygame.draw.circle(over, RING + (round(alpha * fade * 0.35),), SOURCE, radius + width + 2, 2)
        canvas.blit(over, (0, 0))


def has_aura(route_key: str) -> bool:
    return route_key in ("victory_road", "victory_summit")
