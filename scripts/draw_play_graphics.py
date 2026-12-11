#!/usr/bin/env -S uv run --script
# SPDX-FileCopyrightText: 2026 Abraham Menéndez
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow==13.0.0"]
# ///
"""Writes the Play icon and feature graphic: the mark, and beside it the name and the tagline.

usage: draw_play_graphics.py
"""

import textwrap
from math import hypot
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
GRAPHICS = ROOT / "app/src/main/play/listings/en-US/graphics"
ICON = GRAPHICS / "icon/icon.png"
FEATURE_GRAPHIC = GRAPHICS / "feature-graphic/feature-graphic.png"
INTER = ROOT / "app/src/main/res/font/inter_variable.ttf"
IBM_PLEX_MONO = ROOT / "app/src/main/res/font/ibm_plex_mono_regular.ttf"

SUPERSAMPLING = 4
BACKGROUND = (18, 18, 17)
INK = (250, 249, 245)

# The blob ic_mark.xml draws, on its 54-unit viewport: a start point and four cubic segments.
BLOB_START = (27, 0)
BLOB_CURVES = [
    ((42, -1), (54, 10), (54, 25)),
    ((54, 40), (45, 54), (29, 54)),
    ((13, 54), (0, 45), (0, 30)),
    ((0, 15), (12, 1), (27, 0)),
]
BLOB_UNITS = 54
CHROME_FROM, CHROME_TO = (0, 0), (45, 54)
CHROME_STOPS = [
    (0, (255, 255, 255)),
    (0.34, (201, 200, 194)),
    (0.47, (138, 136, 130)),
    (0.55, (161, 158, 151)),
    (0.8, (233, 230, 221)),
    (1, (142, 139, 131)),
]
HIGHLIGHT_CENTRE, HIGHLIGHT_RADIUS = (18, 4), 15
# White at these alphas, out from the centre.
HIGHLIGHT_STOPS = [(0, (255,)), (0.35, (204,)), (1, (0,))]

# Play masks the square itself, so the blob keeps the share of it that it has of a launcher's
# visible 72dp: 54dp.
ICON_SIZE = 512
ICON_MARK = ICON_SIZE * 54 // 72

WIDTH, HEIGHT = 1024, 500
MARK_LEFT, MARK_SIZE = 96, 210
TEXT_LEFT = 380
TITLE = "Espeyu"
TITLE_SIZE, TITLE_OPTICAL_SIZE, TITLE_WEIGHT, TITLE_BASELINE = 85, 14, 650, 234
TAGLINE = "A modern, privacy-first, feature-rich mirror for your phone."
TAGLINE_SIZE, TAGLINE_BASELINE, TAGLINE_LEADING = 24, 291, 34
# The right margin matches the mark's left one.
TAGLINE_RIGHT = WIDTH - MARK_LEFT


def blob_outline(unit: float, steps: int = 64) -> list[tuple[float, float]]:
    points = []
    start = BLOB_START
    for c1, c2, end in BLOB_CURVES:
        for step in range(steps):
            t = step / steps
            u = 1 - t
            points.append(
                tuple(
                    unit * (u**3 * p0 + 3 * u**2 * t * p1 + 3 * u * t**2 * p2 + t**3 * p3)
                    for p0, p1, p2, p3 in zip(start, c1, c2, end)
                )
            )
        start = end
    return points


def interpolate(stops: list[tuple[float, tuple[int, ...]]], t: float) -> tuple[int, ...]:
    for (low, low_value), (high, high_value) in zip(stops, stops[1:]):
        if t <= high:
            share = max(0.0, (t - low) / (high - low))
            return tuple(round(a + (b - a) * share) for a, b in zip(low_value, high_value))
    return stops[-1][1]


def draw_mark(size: int) -> Image.Image:
    """The blob at size x size, transparent around it, drawn the way ic_mark.xml is."""
    s = size * SUPERSAMPLING
    unit = s / BLOB_UNITS

    shape = Image.new("L", (s, s))
    ImageDraw.Draw(shape).polygon(blob_outline(unit), fill=255)

    # A one-pixel strip of the gradient, stretched along its axis. The strip runs past t = 1 so
    # that the far corner, which the axis does not reach, takes the last stop as the vector does.
    dx, dy = CHROME_TO[0] - CHROME_FROM[0], CHROME_TO[1] - CHROME_FROM[1]
    reach = (BLOB_UNITS * (dx + dy)) / (dx * dx + dy * dy)
    strip = Image.new("RGB", (1, 1024))
    strip.putdata([interpolate(CHROME_STOPS, row / 1023 * reach) for row in range(1024)])
    scale = 1023 / (reach * unit * (dx * dx + dy * dy))
    chrome = strip.transform(
        (s, s), Image.Transform.AFFINE, (0, 0, 0, dx * scale, dy * scale, 0), Image.Resampling.BILINEAR
    )

    radius = HIGHLIGHT_RADIUS * unit
    falloff = Image.new("L", (256, 256))
    falloff.putdata([min(255, round(hypot(x - 127.5, y - 127.5) * 2)) for y in range(256) for x in range(256)])
    falloff = falloff.resize((round(2 * radius),) * 2, Image.Resampling.BILINEAR)
    distance = Image.new("L", (s, s), 255)
    cx, cy = (c * unit for c in HIGHLIGHT_CENTRE)
    distance.paste(falloff, (round(cx - radius), round(cy - radius)))
    glow = distance.point(lambda v: interpolate(HIGHLIGHT_STOPS, v / 255)[0])
    chrome.paste((255, 255, 255), mask=glow)

    mark = Image.new("RGBA", (s, s))
    mark.paste(chrome, mask=shape)
    return mark.resize((size, size), Image.Resampling.LANCZOS)


def draw_icon() -> None:
    icon = Image.new("RGB", (ICON_SIZE, ICON_SIZE), BACKGROUND)
    offset = (ICON_SIZE - ICON_MARK) // 2
    mark = draw_mark(ICON_MARK)
    icon.paste(mark, (offset, offset), mark)
    icon.save(ICON, optimize=True)
    print(ICON.relative_to(ROOT))


def draw_feature_graphic() -> None:
    s = SUPERSAMPLING
    image = Image.new("RGB", (WIDTH * s, HEIGHT * s), BACKGROUND)
    draw = ImageDraw.Draw(image)

    title = ImageFont.truetype(str(INTER), TITLE_SIZE * s)
    title.set_variation_by_axes([TITLE_OPTICAL_SIZE, TITLE_WEIGHT])
    draw.text((TEXT_LEFT * s, TITLE_BASELINE * s), TITLE, font=title, fill=INK, anchor="ls")

    tagline = ImageFont.truetype(str(IBM_PLEX_MONO), TAGLINE_SIZE * s)
    columns = int((TAGLINE_RIGHT - TEXT_LEFT) * s // tagline.getlength("M"))
    for number, line in enumerate(textwrap.wrap(TAGLINE, columns)):
        baseline = TAGLINE_BASELINE + number * TAGLINE_LEADING
        draw.text((TEXT_LEFT * s, baseline * s), line, font=tagline, fill=INK, anchor="ls")

    image = image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    mark = draw_mark(MARK_SIZE)
    image.paste(mark, (MARK_LEFT, (HEIGHT - MARK_SIZE) // 2), mark)
    image.save(FEATURE_GRAPHIC, optimize=True)
    print(FEATURE_GRAPHIC.relative_to(ROOT))


if __name__ == "__main__":
    draw_icon()
    draw_feature_graphic()
