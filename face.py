"""Draws ProjectTrack face: a dark card with a ring of twelve five-minute segments
(one lap of the ring is an hour) and three round buttons.  The numbers and symbols are
added on top by the window; this file only draws the shapes, smoothly, with Pillow.

All sizes are for a 100% display; `k` is the display scale (2.0 on a 200% screen).
"""

from __future__ import annotations

import math
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter

W, H = 240, 300  # the card
DIAL_X, DIAL_Y, RING_R, RING_W = 120, 128, 88, 9  # ring centre, mid-line radius, thickness
DISC_R = 74  # the darker disc the time sits on
GAP_DEG = 4  # visible gap between segments
BUTTONS = {"minus": (56, 256, 17), "toggle": (120, 256, 23), "plus": (184, 256, 17)}  # x, y, radius
PULSE_STEPS = 6  # brightness levels of the segment being filled

CARD, DISC, UNLIT, EDGE, ACCENT = "#101216", "#161A20", "#272B34", "#343A45", "#FFA630"
TEXT, DIM, RED = "#ECE8E1", "#6B7280", "#FF5A4F"

SUPERSAMPLE = 3  # drawn this much larger, then shrunk, so curves come out smooth


def blend(a: str, b: str, t: float) -> str:
    """The colour a fraction `t` of the way from `a` to `b`."""
    pa, pb = (tuple(int(c[i : i + 2], 16) for i in (1, 3, 5)) for c in (a, b))
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(pa, pb, strict=True))


def _circle(draw: ImageDraw.ImageDraw, x: float, y: float, r: float, **style) -> None:
    draw.ellipse([x - r, y - r, x + r, y + r], **style)


def _segment(draw: ImageDraw.ImageDraw, x: float, y: float, r: float, w: float, index: int, colour: str) -> None:
    """Segment `index` of twelve, clockwise from the top, with rounded ends."""
    inset = GAP_DEG / 2 + math.degrees(w / 2 / r)  # the round ends take up some of the gap
    start, end = -90 + index * 30 + inset, -90 + (index + 1) * 30 - inset
    outer = r + w / 2
    draw.arc([x - outer, y - outer, x + outer, y + outer], start, end, fill=colour, width=round(w))
    for angle in (math.radians(start), math.radians(end)):
        _circle(draw, x + r * math.cos(angle), y + r * math.sin(angle), w / 2, fill=colour)


@lru_cache(maxsize=2)
def _glow(size: tuple[int, int], s: float, lit: int) -> Image.Image:
    """A soft light around the lit segments, added to the card while the clock runs."""
    glow = Image.new("RGB", size, "black")
    draw = ImageDraw.Draw(glow)
    for index in range(lit):
        _segment(draw, DIAL_X * s, DIAL_Y * s, RING_R * s, RING_W * s, index, ACCENT)
    return glow.filter(ImageFilter.GaussianBlur(7 * s)).point(lambda value: value * 0.5)


def render(k: float, lit: int, running: bool, pulse: int) -> Image.Image:
    """The card.  `lit` is the number of finished five-minute segments in this hour (0-11);
    `pulse` (0 to PULSE_STEPS) is how bright the segment being filled is while running."""
    s = k * SUPERSAMPLE
    size = (round(W * s), round(H * s))
    image = Image.new("RGB", size, CARD)
    _circle(ImageDraw.Draw(image), DIAL_X * s, DIAL_Y * s, DISC_R * s, fill=DISC)
    if running:
        image = ImageChops.add(image, _glow(size, s, lit))
    draw = ImageDraw.Draw(image)
    done = ACCENT if running else blend(UNLIT, ACCENT, 0.45)
    current = blend(UNLIT, ACCENT, 0.1 + 0.6 * pulse / PULSE_STEPS) if running else UNLIT
    for index in range(12):
        colour = done if index < lit else current if index == lit else UNLIT
        _segment(draw, DIAL_X * s, DIAL_Y * s, RING_R * s, RING_W * s, index, colour)
    for name, (x, y, r) in BUTTONS.items():
        if name == "toggle":
            _circle(draw, x * s, y * s, r * s, fill=ACCENT)
        else:
            _circle(draw, x * s, y * s, r * s, outline=EDGE, width=round(1.5 * s))
    return image.resize((round(W * k), round(H * k)), Image.LANCZOS)


def button_ring(k: float, r: float = 9) -> Image.Image:
    """The outline of a small round button, see-through inside: it goes round the add and
    remove symbols so they read as buttons, like the ring round the five-minute buttons."""
    s, side = k * SUPERSAMPLE, 2 * r + 4
    image = Image.new("RGBA", (round(side * s), round(side * s)), (0, 0, 0, 0))
    _circle(ImageDraw.Draw(image), side * s / 2, side * s / 2, r * s, outline=EDGE, width=round(1.5 * s))
    return image.resize((round(side * k), round(side * k)), Image.LANCZOS)


def icon(px: int = 256) -> Image.Image:
    """The ring on its own, part lit, for the taskbar and the desktop shortcut."""
    s = SUPERSAMPLE
    image = Image.new("RGBA", (px * s, px * s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    mid = px * s / 2
    _circle(draw, mid, mid, mid, fill=CARD)
    for index in range(12):
        _segment(draw, mid, mid, mid * 0.68, mid * 0.17, index, ACCENT if index < 8 else UNLIT)
    return image.resize((px, px), Image.LANCZOS)
