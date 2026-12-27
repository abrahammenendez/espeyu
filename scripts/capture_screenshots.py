#!/usr/bin/env -S uv run --script
# SPDX-FileCopyrightText: 2026 Abraham Menéndez
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow==13.0.0"]
# ///
"""Writes Play screenshot 5, the camera prompt, for every listing from a running emulator.

With --walkthrough, it also saves the denied prompt and the about dialog, with the text on each
screen, for checking a translation on a real screen. The controls are left out: they show icons
only, and lint already fails the build on a label missing from any language.

Install the app first with ./gradlew installDebug, and have exactly one device attached.

usage: capture_screenshots.py [--walkthrough DIR] [LOCALE ...]
"""

import argparse
import io
import os
import re
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
LISTINGS = ROOT / "app/src/main/play/listings"
PACKAGE = "com.abrahammenendez.espeyu"

# The en-US screenshots are 1220x2169 at 3 px per dp, so every capture matches them.
SCREEN_SIZE, SCREEN_DENSITY = "1220x2169", "480"


def find_adb() -> str:
    on_path = shutil.which("adb")
    if on_path:
        return on_path
    sdk = os.environ.get("ANDROID_HOME") or os.path.expanduser("~/Library/Android/sdk")
    return str(Path(sdk) / "platform-tools/adb")


ADB = find_adb()


def shell(command: str) -> str:
    return subprocess.run(
        [ADB, "shell", command], check=True, capture_output=True, text=True
    ).stdout


def screenshot() -> Image.Image:
    png = subprocess.run([ADB, "exec-out", "screencap", "-p"], check=True, capture_output=True)
    return Image.open(io.BytesIO(png.stdout)).convert("RGB")


def ui_nodes() -> list[ET.Element]:
    # uiautomator now and then finds no window to read, and says so with exit status 0.
    for _ in range(5):
        if "dumped to" in shell("uiautomator dump /sdcard/espeyu-ui.xml"):
            return list(ET.fromstring(shell("cat /sdcard/espeyu-ui.xml")).iter("node"))
        time.sleep(1)
    raise SystemExit("uiautomator could not read the screen")


def centre(node: ET.Element) -> tuple[int, int]:
    left, top, right, bottom = map(int, re.findall(r"\d+", node.get("bounds", "")))
    return (left + right) // 2, (top + bottom) // 2


def tap(node: ET.Element) -> None:
    x, y = centre(node)
    shell(f"input tap {x} {y}")


def tap_first(matches, what: str) -> None:
    for _ in range(10):
        for node in ui_nodes():
            if matches(node):
                tap(node)
                return
        time.sleep(0.5)
    raise SystemExit(f"could not find {what} on screen")


def launch(locale: str, *, fresh: bool) -> None:
    shell(f"am force-stop {PACKAGE}")
    if fresh:
        shell(f"pm clear {PACKAGE}")
    shell(f"cmd locale set-app-locales {PACKAGE} --locales {locale}")
    shell(f"am start -W -n {PACKAGE}/.MainActivity")
    time.sleep(2.5)


def walkthrough(locale: str, folder: Path) -> None:
    """Continues from the camera prompt, which is on screen when this starts."""
    folder.mkdir(parents=True, exist_ok=True)
    labels: list[str] = []

    def record(screen: str) -> None:
        screenshot().save(folder / f"{screen}.png")
        texts = []
        for node in ui_nodes():
            for key in ("text", "content-desc"):
                value = node.get(key)
                if value and value not in texts:
                    texts.append(value)
        labels.append(f"[{screen}]\n" + "\n".join(texts))

    record("1-prompt")
    tap_first(lambda n: n.get("class") == "android.widget.Button", "the grant button")
    time.sleep(1.5)
    tap_first(
        lambda n: n.get("resource-id", "").endswith("permission_deny_button"),
        "the system dialog's deny button",
    )
    time.sleep(1.5)
    record("2-denied")

    shell(f"pm grant {PACKAGE} android.permission.CAMERA")
    launch(locale, fresh=False)
    tap_first(lambda n: "Espeyu" in (n.get("content-desc") or ""), "the about button")
    time.sleep(1.2)
    record("3-about")
    (folder / "labels.txt").write_text("\n\n".join(labels) + "\n", encoding="utf-8")


def main() -> None:
    listed = sorted(path.name for path in LISTINGS.iterdir() if path.is_dir())
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("locales", nargs="*", help=f"default: all of {', '.join(listed)}")
    parser.add_argument(
        "--walkthrough", type=Path, metavar="DIR", help="save the other screens here"
    )
    args = parser.parse_args()
    unknown = set(args.locales) - set(listed)
    if unknown:
        parser.error(f"no listing for {', '.join(sorted(unknown))}")

    shell(f"wm size {SCREEN_SIZE}")
    shell(f"wm density {SCREEN_DENSITY}")
    try:
        for locale in args.locales or listed:
            launch(locale, fresh=True)
            target = LISTINGS / locale / "graphics/phone-screenshots/5.jpg"
            target.parent.mkdir(parents=True, exist_ok=True)
            screenshot().save(target, quality=90, subsampling=0)
            print(f"{locale}/5.jpg")
            if args.walkthrough:
                walkthrough(locale, args.walkthrough / locale)
    finally:
        shell("wm size reset")
        shell("wm density reset")
        shell(f'cmd locale set-app-locales {PACKAGE} --locales ""')


if __name__ == "__main__":
    main()
