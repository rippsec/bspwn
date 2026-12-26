#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Default wallpaper: flat #151515 with a word in #f0f0f0 and a red asterisk (#e06c75) in the centre.

usage: gen_rippsec.py [out.png|out.jpg] [--text WORD | --user] [--size WxH]
  --user   write the current user name instead (install.sh -wallpaper)

The font is BigBlueTermPlus Nerd Font Mono when it is installed (it is not bundled; the picture in
assets/wallpaper is drawn with it), otherwise the bundled Atkinson Hyperlegible Mono.
"""
import argparse
import getpass
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
BG, FG, MARK, FRAME = "#151515", "#f0f0f0", "#e06c75", "#000000"
FAMILY = "BigBlueTermPlus Nerd Font Mono"
FALLBACK = ROOT / "assets/fonts/AtkinsonHyperlegibleMono/AtkinsonHyperlegibleMono-Bold.ttf"


def font_file():
    try:
        found = subprocess.run(["fc-match", "-f", "%{family}|%{file}", FAMILY], capture_output=True, text=True).stdout
    except OSError:
        return FALLBACK
    family, _, path = found.partition("|")
    return path if FAMILY in family.split(",") else FALLBACK  # fontconfig always offers some substitute


ap = argparse.ArgumentParser(description="flat wallpaper with a centred word and an asterisk")
ap.add_argument("out", nargs="?", default=str(ROOT / "assets/wallpaper/rippsec.png"))
word = ap.add_mutually_exclusive_group()
word.add_argument("--text", default="RippSec")
word.add_argument("--user", action="store_true")
ap.add_argument("--size", default="1920x1080")
a = ap.parse_args()

width, height = (int(v) for v in a.size.lower().split("x"))
text = getpass.getuser() if a.user else a.text
font = ImageFont.truetype(str(font_file()), round(height * 100 / 768))
image = Image.new("RGB", (width, height), BG)
draw = ImageDraw.Draw(image)
draw.rectangle((1, 1, width - 2, height - 2), outline=FRAME)
left, top, right, bottom = draw.textbbox((0, 0), text + "*", font=font)
x, y = round((width - left - right) / 2), round((height - top - bottom) / 2)
draw.text((x, y), text, font=font, fill=FG)
draw.text((x + font.getlength(text), y), "*", font=font, fill=MARK)
image.save(a.out, quality=95)
print(a.out)
