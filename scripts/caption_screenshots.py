#!/usr/bin/env -S uv run --script
# SPDX-FileCopyrightText: 2026 Abraham Menéndez
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy==2.5.5", "pillow==13.0.0"]
# ///
"""Writes Play screenshots 1 to 3 for other languages, with the caption translated.

The en-US screenshots are the only source, so each one has its English caption painted
over before the translated caption is drawn on top.

usage: caption_screenshots.py [--cjk-font PATH] [LOCALE ...]
"""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
LISTINGS = ROOT / "app/src/main/play/listings"
INTER = ROOT / "app/src/main/res/font/inter_variable.ttf"
MACOS_CJK_FONT = "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc"

# One caption per screenshot, in the order of 1.jpg, 2.jpg, and 3.jpg.
CAPTIONS = {
    "de-DE": ["Seitenrichtiger Spiegel", "Helligkeitsregelung", "Ringlicht"],
    "es-419": ["Espejo real", "Control de brillo", "Aro de luz"],
    "es-ES": ["Espejo real", "Control de brillo", "Aro de luz"],
    "fr-FR": ["Vrai miroir", "Réglage de la luminosité", "Anneau lumineux"],
    "ja-JP": ["左右反転しない鏡", "明るさの調整", "リングライト"],
    "pl-PL": ["Prawdziwe lustro", "Regulacja jasności", "Lampa pierścieniowa"],
    "pt-BR": ["Espelho real", "Controle de brilho", "Anel de luz"],
}

# Measured from the en-US screenshots, so a new caption sits exactly where the old ones do.
PILL_COLOUR = (31, 32, 36)
TEXT_COLOUR = (227, 226, 231)
CENTRE_X = 610
INK_BOTTOM = 1499
PAD_X, PAD_TOP, PAD_BOTTOM = 48, 30, 31
INTER_SIZE, INTER_OPTICAL_SIZE, INTER_WEIGHT = 76, 32, 600
CJK_SIZE = 66

SUPERSAMPLING = 4


def caption_font(locale: str, cjk_font: str) -> ImageFont.FreeTypeFont:
    if locale.startswith("ja"):
        return ImageFont.truetype(cjk_font, CJK_SIZE * SUPERSAMPLING)
    font = ImageFont.truetype(str(INTER), INTER_SIZE * SUPERSAMPLING)
    font.set_variation_by_axes([INTER_OPTICAL_SIZE, INTER_WEIGHT])
    return font


def pill_box(image: Image.Image) -> tuple[int, int, int, int]:
    """Finds the caption pill by its colour, on the rows between the cup and the controls."""
    pixels = np.asarray(image.convert("RGB")).astype(int)
    is_pill = np.abs(pixels - np.array(PILL_COLOUR)).sum(axis=2) < 14
    rows = [y for y in range(1370, 1545) if is_pill[y].sum() > 100]
    top, bottom = min(rows), max(rows)
    xs = np.nonzero(is_pill[(top + bottom) // 2])[0]
    # The caption's letters split its centre row into runs; the widest group of runs is the pill.
    spans, start, previous = [], xs[0], xs[0]
    for x in xs[1:]:
        if x - previous > 80:
            spans.append((start, previous))
            start = x
        previous = x
    spans.append((start, previous))
    left, right = max(spans, key=lambda span: span[1] - span[0])
    return left, top, right, bottom


def paint_over(image: Image.Image, box: tuple[int, int, int, int]) -> Image.Image:
    """Blends the rows above and below the box across it, with grain from the photo above."""
    margin = 6
    left, top, right, bottom = (
        box[0] - margin,
        box[1] - margin,
        box[2] + margin,
        box[3] + margin,
    )
    pixels = np.asarray(image.convert("RGB")).astype(float)
    blurred = np.asarray(image.convert("RGB").filter(ImageFilter.GaussianBlur(3))).astype(float)
    height = bottom - top + 1
    above = blurred[top - 4 : top].mean(axis=0)[left : right + 1]
    below = blurred[bottom + 1 : bottom + 5].mean(axis=0)[left : right + 1]
    weight = np.linspace(0, 1, height)[:, None, None]
    grain_rows = slice(top - height - 10, top - 10)
    grain = pixels[grain_rows, left : right + 1] - blurred[grain_rows, left : right + 1]
    pixels[top : bottom + 1, left : right + 1] = above * (1 - weight) + below * weight + grain
    return Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8))


def draw_caption(image: Image.Image, text: str, font: ImageFont.FreeTypeFont) -> Image.Image:
    s = SUPERSAMPLING
    ink_left, ink_top, ink_right, ink_bottom = ImageDraw.Draw(Image.new("L", (1, 1))).textbbox(
        (0, 0), text, font=font
    )
    ink_width, ink_height = (ink_right - ink_left) / s, (ink_bottom - ink_top) / s
    pill = (
        CENTRE_X - ink_width / 2 - PAD_X,
        INK_BOTTOM - ink_height - PAD_TOP,
        CENTRE_X + ink_width / 2 + PAD_X,
        INK_BOTTOM + PAD_BOTTOM,
    )
    width, height = image.size
    layer = Image.new("RGBA", (width * s, height * s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    draw.rounded_rectangle(
        (pill[0] * s, pill[1] * s, (pill[2] + 1) * s, (pill[3] + 1) * s),
        radius=(pill[3] - pill[1] + 1) * s / 2,
        fill=PILL_COLOUR + (255,),
    )
    draw.text(
        (CENTRE_X * s - (ink_left + ink_right) / 2, (INK_BOTTOM + 1) * s - ink_bottom),
        text,
        font=font,
        fill=TEXT_COLOUR + (255,),
    )
    result = image.convert("RGBA")
    result.alpha_composite(layer.resize((width, height), Image.LANCZOS))
    return result.convert("RGB")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("locales", nargs="*", help=f"default: all of {', '.join(CAPTIONS)}")
    parser.add_argument("--cjk-font", default=MACOS_CJK_FONT, help="a font with Japanese glyphs")
    args = parser.parse_args()
    unknown = set(args.locales) - CAPTIONS.keys()
    if unknown:
        parser.error(f"no captions for {', '.join(sorted(unknown))}")

    for locale in args.locales or CAPTIONS:
        font = caption_font(locale, args.cjk_font)
        target = LISTINGS / locale / "graphics/phone-screenshots"
        target.mkdir(parents=True, exist_ok=True)
        for number, text in enumerate(CAPTIONS[locale], start=1):
            source = Image.open(LISTINGS / "en-US/graphics/phone-screenshots" / f"{number}.jpg")
            image = draw_caption(paint_over(source, pill_box(source)), text, font)
            image.save(target / f"{number}.jpg", quality=90, subsampling=0)
            print(f"{locale}/{number}.jpg: {text}")


if __name__ == "__main__":
    main()
