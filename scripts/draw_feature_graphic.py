#!/usr/bin/env -S uv run --script
# SPDX-FileCopyrightText: 2026 Abraham Menéndez
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow==13.0.0"]
# ///
"""Writes the Play feature graphic: the mark, the name, and the tagline, in the app's fonts.

usage: draw_feature_graphic.py
"""

import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "app/src/main/play/listings/en-US/graphics/feature-graphic/feature-graphic.png"
INTER = ROOT / "app/src/main/res/font/inter_variable.ttf"
IBM_PLEX_MONO = ROOT / "app/src/main/res/font/ibm_plex_mono_regular.ttf"

WIDTH, HEIGHT = 1024, 500
SUPERSAMPLING = 4
BACKGROUND = (37, 37, 35)
INK = (250, 249, 245)

# Lucide's mirror-round on its 24-unit grid, the glyph ic_mark.xml draws. Its ink spans 3 to 21
# across and 1 to 23 down, and MARK_LEFT and MARK_TOP place that corner.
MARK_LEFT, MARK_TOP, MARK_UNIT = 96, 130, 10.85
MARK_STROKE = 2
MARK_CIRCLE = (12, 10, 8)
MARK_LINES = [((12, 18), (12, 22)), ((7, 22), (17, 22)), ((10, 6.6), (8.6, 8)), ((15, 7.5), (9.5, 13))]

TEXT_LEFT = 380
TITLE = "Espeyu"
TITLE_SIZE, TITLE_OPTICAL_SIZE, TITLE_WEIGHT, TITLE_BASELINE = 85, 14, 650, 234
TAGLINE = "A modern, privacy-first, feature-rich mirror for your phone."
TAGLINE_SIZE, TAGLINE_BASELINE, TAGLINE_LEADING = 24, 291, 34
# The right margin matches the mark's left one.
TAGLINE_RIGHT = WIDTH - MARK_LEFT


def draw_mark(draw: ImageDraw.ImageDraw) -> None:
    s = SUPERSAMPLING
    unit = MARK_UNIT * s

    def point(x: float, y: float) -> tuple[float, float]:
        return (MARK_LEFT * s + (x - 3) * unit, MARK_TOP * s + (y - 1) * unit)

    stroke = MARK_STROKE * unit
    cx, cy, r = MARK_CIRCLE
    left, top = point(cx - r - MARK_STROKE / 2, cy - r - MARK_STROKE / 2)
    right, bottom = point(cx + r + MARK_STROKE / 2, cy + r + MARK_STROKE / 2)
    draw.ellipse((left, top, right, bottom), outline=INK, width=round(stroke))
    for start, end in MARK_LINES:
        ends = [point(*start), point(*end)]
        draw.line(ends, fill=INK, width=round(stroke))
        for x, y in ends:
            draw.ellipse((x - stroke / 2, y - stroke / 2, x + stroke / 2, y + stroke / 2), fill=INK)


def main() -> None:
    s = SUPERSAMPLING
    image = Image.new("RGB", (WIDTH * s, HEIGHT * s), BACKGROUND)
    draw = ImageDraw.Draw(image)
    draw_mark(draw)

    title = ImageFont.truetype(str(INTER), TITLE_SIZE * s)
    title.set_variation_by_axes([TITLE_OPTICAL_SIZE, TITLE_WEIGHT])
    draw.text((TEXT_LEFT * s, TITLE_BASELINE * s), TITLE, font=title, fill=INK, anchor="ls")

    tagline = ImageFont.truetype(str(IBM_PLEX_MONO), TAGLINE_SIZE * s)
    columns = int((TAGLINE_RIGHT - TEXT_LEFT) * s // tagline.getlength("M"))
    for number, line in enumerate(textwrap.wrap(TAGLINE, columns)):
        baseline = TAGLINE_BASELINE + number * TAGLINE_LEADING
        draw.text((TEXT_LEFT * s, baseline * s), line, font=tagline, fill=INK, anchor="ls")

    image.resize((WIDTH, HEIGHT), Image.LANCZOS).save(TARGET, optimize=True)
    print(TARGET.relative_to(ROOT))


if __name__ == "__main__":
    main()
