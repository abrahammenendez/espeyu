#!/usr/bin/env -S uv run --script
# SPDX-FileCopyrightText: 2026 Abraham Menéndez
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow==13.0.0"]
# ///
"""Writes Play screenshots 1 to 4 for every listing, with its translated caption.

The portrait and transparent controls in assets/play-screenshots are the source.

Arabic, Hindi, and Thai need Pillow's complex text layout, which needs FriBiDi installed
(brew install fribidi), and the fonts for scripts Inter lacks are the ones macOS ships.

usage: caption_screenshots.py [--font LANGUAGE=PATH[:INDEX] ...] [LOCALE ...]
"""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps, features

ROOT = Path(__file__).resolve().parent.parent
LISTINGS = ROOT / "app/src/main/play/listings"
INTER = ROOT / "app/src/main/res/font/inter_variable.ttf"
ASSETS = Path(__file__).resolve().parent / "assets/play-screenshots"

# One caption per screenshot, in the order of 1.jpg, 2.jpg, 3.jpg, and 4.jpg.
CAPTIONS = {
    "en-US": ["True mirror view", "Brightness control", "Ring light", "Pinch to zoom"],
    "ar": ["مرآة حقيقية", "التحكم في السطوع", "ضوء حلقي", "باعد بين إصبعيك للتكبير"],
    "de-DE": [
        "Seitenrichtiger Spiegel",
        "Helligkeitsregelung",
        "Ringlicht",
        "Mit zwei Fingern zoomen",
    ],
    "es-419": ["Espejo real", "Control de brillo", "Aro de luz", "Pellizca para hacer zoom"],
    "es-ES": ["Espejo real", "Control de brillo", "Aro de luz", "Pellizca para hacer zoom"],
    "fr-FR": ["Vrai miroir", "Réglage de la luminosité", "Anneau lumineux", "Pincez pour zoomer"],
    "hi-IN": ["असली आईना", "चमक कंट्रोल", "रिंग लाइट", "दो उंगलियों से ज़ूम"],
    "id": ["Cermin asli", "Kontrol kecerahan", "Ring light", "Cubit untuk zoom"],
    "it-IT": ["Specchio reale", "Controllo luminosità", "Luce ad anello", "Pizzica per lo zoom"],
    "ja-JP": ["左右反転しない鏡", "明るさの調整", "リングライト", "ピンチでズーム"],
    "ko-KR": ["좌우 반전 없는 거울", "밝기 조절", "링 라이트", "두 손가락으로 확대"],
    "pl-PL": [
        "Prawdziwe lustro",
        "Regulacja jasności",
        "Lampa pierścieniowa",
        "Powiększanie dwoma palcami",
    ],
    "pt-BR": ["Espelho real", "Controle de brilho", "Ring light", "Zoom com dois dedos"],
    "ru-RU": ["Настоящее зеркало", "Регулировка яркости", "Кольцевая лампа", "Зум двумя пальцами"],
    "th": ["กระจกไม่กลับด้าน", "ปรับความสว่าง", "ไฟวงแหวน", "ใช้สองนิ้วถ่างเพื่อซูม"],
    "tr-TR": ["Gerçek ayna", "Parlaklık kontrolü", "Halka ışık", "İki parmakla yakınlaştır"],
    "vi": ["Gương thật", "Điều chỉnh độ sáng", "Đèn vòng", "Thu phóng bằng hai ngón"],
    "zh-TW": ["不左右反轉的鏡子", "螢幕亮度調整", "環形燈", "雙指縮放"],
}

# The semibold, or the nearest weight, of each macOS system font, at the size that matches
# Inter's visual weight.
SYSTEM_FONTS = {
    "ar": ("/System/Library/Fonts/GeezaPro.ttc", 1, 70),
    "hi": ("/System/Library/Fonts/Kohinoor.ttc", 2, 72),
    "ja": ("/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc", 0, 66),
    "ko": ("/System/Library/Fonts/AppleSDGothicNeo.ttc", 4, 70),
    "th": ("/System/Library/Fonts/Supplemental/SukhumvitSet.ttc", 4, 72),
    "zh": ("/System/Library/Fonts/STHeiti Medium.ttc", 0, 66),
}
COMPLEX_SCRIPTS = {"ar", "hi", "th"}

# Measured from the en-US screenshots, so a new caption sits exactly where the old ones do.
PILL_COLOUR = (31, 32, 36)
TEXT_COLOUR = (227, 226, 231)
CENTRE_X = 610
INK_BOTTOM = 1499
PAD_X, PAD_TOP, PAD_BOTTOM = 48, 30, 31
INTER_SIZE, INTER_OPTICAL_SIZE, INTER_WEIGHT = 76, 32, 600

SUPERSAMPLING = 4


def caption_font(locale: str, fonts: dict[str, tuple[str, int, int]]) -> ImageFont.FreeTypeFont:
    language = locale.split("-")[0]
    if language in fonts:
        path, index, size = fonts[language]
        return ImageFont.truetype(path, size * SUPERSAMPLING, index=index)
    font = ImageFont.truetype(str(INTER), INTER_SIZE * SUPERSAMPLING)
    font.set_variation_by_axes([INTER_OPTICAL_SIZE, INTER_WEIGHT])
    return font


def screenshot_bases() -> list[Image.Image]:
    portrait = ImageOps.exif_transpose(Image.open(ASSETS / "portrait.jpg")).convert("RGB")
    size = (1220, 2169)
    pane = ImageOps.fit(portrait, (605, size[1]), Image.Resampling.LANCZOS, centering=(0.52, 0.5))
    mirrored = ImageOps.mirror(pane)
    images = []
    controls_by_number = ["controls", "brightness-controls", "ring-light-controls", "controls"]
    for number, controls in enumerate(controls_by_number):
        image = Image.new("RGB", size, "white")
        dimmed = number in (1, 2)
        left = ImageEnhance.Brightness(mirrored).enhance(0.7) if dimmed else mirrored
        image.paste(left, (0, 0))
        if number == 2:
            ring_colour = (255, 167, 87)
            image.paste(ring_colour, (615, 0, *size))
            reflection = ImageOps.fit(
                portrait, (932, 1881), Image.Resampling.LANCZOS, centering=(0.52, 0.5)
            )
            # Each comparison pane keeps a whole face, including inside the smaller light frame.
            right = ImageOps.fit(reflection, (461, 1881), Image.Resampling.LANCZOS)
            lit = Image.blend(
                ImageEnhance.Brightness(right).enhance(1.16),
                Image.new("RGB", right.size, (255, 193, 111)),
                0.22,
            )
            # The screen lights the face and hands more than the room behind them.
            falloff = Image.new("L", right.size)
            ImageDraw.Draw(falloff).ellipse((-150, 220, 650, 1900), fill=255)
            falloff = falloff.filter(ImageFilter.GaussianBlur(130))
            right = Image.composite(lit, right, falloff)
            mask = Image.new("L", (932 * SUPERSAMPLING, 1881 * SUPERSAMPLING))
            ImageDraw.Draw(mask).rounded_rectangle(
                (0, 0, mask.width - 1, mask.height - 1), radius=84 * SUPERSAMPLING, fill=255
            )
            mask = mask.resize((932, 1881), Image.Resampling.LANCZOS).crop((471, 0, 932, 1881))
            image.paste(right, (615, 144), mask)
        elif number == 3:
            # The crop is centred low enough that the whole face stays above the caption.
            zoom = 2.2
            shown_width = portrait.height * pane.width / pane.height
            crop_width, crop_height = shown_width / zoom, portrait.height / zoom
            crop_left = (portrait.width - shown_width) * 0.52 + shown_width * 0.62 - crop_width / 2
            crop_top = portrait.height * 0.45 - crop_height / 2
            box = (crop_left, crop_top, crop_left + crop_width, crop_top + crop_height)
            image.paste(portrait.resize(pane.size, Image.Resampling.LANCZOS, box=box), (615, 0))
        else:
            right = pane if number == 0 else ImageEnhance.Brightness(pane).enhance(1.1)
            image.paste(right, (615, 0))
        toolbar = Image.open(ASSETS / f"{controls}.png").convert("RGBA")
        image.paste(toolbar, (202, 2121 - toolbar.height), toolbar)
        images.append(image)
    return images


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
    parser.add_argument(
        "--font",
        action="append",
        default=[],
        metavar="LANGUAGE=PATH[:INDEX]",
        help="a font for one language, in place of the macOS one",
    )
    args = parser.parse_args()
    unknown = set(args.locales) - CAPTIONS.keys()
    if unknown:
        parser.error(f"no captions for {', '.join(sorted(unknown))}")

    fonts = dict(SYSTEM_FONTS)
    for option in args.font:
        language, _, path = option.partition("=")
        stem, _, index = path.rpartition(":")
        path, index = (stem, int(index)) if index.isdigit() else (path, 0)
        fonts[language] = (path, index, SYSTEM_FONTS.get(language, ("", 0, 70))[2])

    locales = args.locales or list(CAPTIONS)
    needs_layout = {locale for locale in locales if locale.split("-")[0] in COMPLEX_SCRIPTS}
    if needs_layout and not features.check("raqm"):
        parser.error(f"{', '.join(sorted(needs_layout))} need FriBiDi: brew install fribidi")

    bases = screenshot_bases()
    for locale in locales:
        font = caption_font(locale, fonts)
        target = LISTINGS / locale / "graphics/phone-screenshots"
        target.mkdir(parents=True, exist_ok=True)
        for number, text in enumerate(CAPTIONS[locale], start=1):
            image = draw_caption(bases[number - 1], text, font)
            image.save(target / f"{number}.jpg", quality=90, subsampling=0)
            print(f"{locale}/{number}.jpg: {text}")


if __name__ == "__main__":
    main()
