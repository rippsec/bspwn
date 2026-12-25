#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Default wallpaper: flat #D8DEE9 (Nord snow) with a word in Nord grey (#4C566A) in the centre.

usage: gen_rippsec.py [out.png|out.jpg] [--text WORD | --user] [--size WxH]
  --user   write the current user name instead (install.sh -wallpaper)
"""
import argparse
import getpass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
BG, FG = (216, 222, 233), (76, 86, 106)
FONT = ROOT / "assets/fonts/AtkinsonHyperlegibleMono/AtkinsonHyperlegibleMono-Bold.ttf"

ap = argparse.ArgumentParser(description="flat wallpaper with a centred word")
ap.add_argument("out", nargs="?", default=str(ROOT / "assets/wallpaper/rippsec.png"))
word = ap.add_mutually_exclusive_group()
word.add_argument("--text", default="RippSec")
word.add_argument("--user", action="store_true")
ap.add_argument("--size", default="1920x1080")
a = ap.parse_args()

width, height = (int(v) for v in a.size.lower().split("x"))
image = Image.new("RGB", (width, height), BG)
ImageDraw.Draw(image).text((width / 2, height / 2), getpass.getuser() if a.user else a.text,
                           font=ImageFont.truetype(str(FONT), round(height / 10)), fill=FG, anchor="mm")
image.save(a.out, quality=95)
print(a.out)
