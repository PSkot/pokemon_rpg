"""How a replica (mechanics/clones.py) looks in battle: the real Pokémon
in a cold violet cast, a sheen of light sweeping over it now and then, and
a soft glow around its outline that flares while it charges a special."""

import math

import pygame

TINT = (196, 172, 255)      # the sprite in grey × this ...
LIFT = (30, 8, 60)          # ... plus this (a cold lavender) ...
TRUE_COLOR = 80             # ... under its own colours at this alpha (of 255)
GLOW = (200, 140, 255)      # the outline's glow
CHARGE_GLOW = (255, 236, 140)  # ... while it charges Blackout
SHEEN_EVERY = 2.6           # seconds from one sweep of the sheen to the next ...
SHEEN_TIME = 0.6            # ... which takes this long
SHEEN_W = 7                 # px, the sheen band's width

_tinted: dict = {}
_masks: dict = {}
_glows: dict = {}


def _tint(frame: pygame.Surface) -> pygame.Surface:
    if frame not in _tinted:
        out = pygame.transform.grayscale(frame)
        out.fill(TINT + (255,), special_flags=pygame.BLEND_RGBA_MULT)
        out.fill(LIFT + (0,), special_flags=pygame.BLEND_RGBA_ADD)
        own = frame.copy()
        own.set_alpha(TRUE_COLOR)
        out.blit(own, (0, 0))
        _tinted[frame] = out
    return _tinted[frame]


def _mask(frame: pygame.Surface) -> pygame.Surface:
    """White where `frame` is, with its alpha (to cut the sheen to shape)."""
    if frame not in _masks:
        _masks[frame] = pygame.mask.from_surface(frame).to_surface(setcolor=(255, 255, 255, 255),
                                                                   unsetcolor=(255, 255, 255, 0))
    return _masks[frame]


def _glow(frame: pygame.Surface, color) -> pygame.Surface:
    """`frame`'s outline grown by 2 px, in `color` (drawn behind it, offset -2)."""
    key = (frame, color)
    if key not in _glows:
        w, h = frame.get_size()
        mask = pygame.mask.from_surface(frame)
        out = pygame.Surface((w + 4, h + 4), pygame.SRCALPHA)
        solid = mask.to_surface(setcolor=color + (255,), unsetcolor=(0, 0, 0, 0))
        for dx, dy, a in ((-2, 0, 90), (2, 0, 90), (0, -2, 90), (0, 2, 90),
                          (-1, -1, 160), (1, -1, 160), (-1, 1, 160), (1, 1, 160),
                          (-1, 0, 255), (1, 0, 255), (0, -1, 255), (0, 1, 255)):
            layer = solid.copy()
            layer.set_alpha(a)
            out.blit(layer, (2 + dx, 2 + dy))
        _glows[key] = out
    return _glows[key]


def draw(surface: pygame.Surface, frame: pygame.Surface, box: pygame.Rect, t: float, opacity: float,
         charging: bool) -> None:
    """A replica's frame at `box`: glow, tinted body, sheen. `t`: seconds
    (the battle's clock); `charging`: a special is coming (the glow flares)."""
    pulse = 0.5 + 0.5 * math.sin(t * (9 if charging else 3))
    glow = _glow(frame, CHARGE_GLOW if charging else GLOW).copy()
    glow.set_alpha(round((120 + 135 * pulse if charging else 90 + 80 * pulse) * opacity))
    surface.blit(glow, (box.x - 2, box.y - 2))
    body = _tint(frame)
    sweep = (t % SHEEN_EVERY) / SHEEN_TIME
    if sweep < 1:
        body = body.copy()
        w, h = frame.get_size()
        band = pygame.Surface((w, h), pygame.SRCALPHA)
        x = -h + sweep * (w + h * 2)
        pygame.draw.polygon(band, (255, 255, 255, 120),
                            [(x, h), (x + SHEEN_W, h), (x + SHEEN_W + h, 0), (x + h, 0)])
        band.blit(_mask(frame), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        body.blit(band, (0, 0))
    if opacity < 1:
        body = body.copy()
        body.set_alpha(round(255 * opacity))
    surface.blit(body, box)


_rims: dict = {}


def _rim(frame: pygame.Surface) -> pygame.Surface:
    """`_glow`'s outline with the inside hollowed out, but for a faint fill:
    a replica's shape traced in light (offset -2, as `_glow`)."""
    if frame not in _rims:
        rim = _glow(frame, GLOW).copy()
        inside = pygame.mask.from_surface(frame).to_surface(setcolor=(0, 0, 0, 200), unsetcolor=(0, 0, 0, 0))
        rim.blit(inside, (2, 2), special_flags=pygame.BLEND_RGBA_SUB)
        _rims[frame] = rim
    return _rims[frame]


def draw_glow(surface: pygame.Surface, frame: pygame.Surface, box: pygame.Rect, t: float) -> None:
    """Only a replica's glowing outline (seen through the dark on a map)."""
    pulse = 0.5 + 0.5 * math.sin(t * 2.2)
    rim = _rim(frame).copy()
    rim.set_alpha(round(120 + 100 * pulse))
    surface.blit(rim, (box.x - 2, box.y - 2))
