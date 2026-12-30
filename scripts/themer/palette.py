# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Colours the pickers offer and the previews draw with, read from the live configs."""
import re
from pathlib import Path

CFG = Path.home() / ".config"
ACCENTS = ["#e06c75", "#1f4fa3"]  # coral and cobalt


def _pairs(path, pattern):
    try:
        text = path.read_text()
    except OSError:
        return {}
    return {m[1]: m[2] for m in re.finditer(pattern, text, re.M)}


def terminal():
    """{"background": "#..", "color1": ..} from the kitty palette."""
    return _pairs(CFG / "kitty/cockpit.conf", r"^(\w+)\s+(#[0-9a-fA-F]{6})\s*$")


def polybar():
    """[colors] of the bar as #rrggbb or #rrggbbaa (polybar itself writes #aarrggbb)."""
    found = {}
    for key, value in _pairs(CFG / "polybar/config.ini", r"^([\w-]+)\s*=\s*(#[0-9a-fA-F]{6,8})\s*$").items():
        found[key] = f"#{value[3:]}{value[1:3]}" if len(value) == 9 else value
    return found


def quick():
    """A short palette taken from the current terminal and bar colours."""
    term, bar = terminal(), polybar()
    names = [bar.get("bg-solid"), bar.get("fg"), bar.get("fg-dim"), term.get("background"), term.get("foreground"),
             *(term.get(f"color{i}") for i in range(1, 7))]
    return list(dict.fromkeys([c.lower() for c in [*names, *ACCENTS] if c]))


def extracted(path, count=6):
    """The dominant colours of a picture."""
    from PIL import Image

    with Image.open(path) as image:
        small = image.convert("RGB").resize((160, 90)).quantize(count)
    table = small.getpalette()
    used = sorted(small.getcolors(), reverse=True)
    return ["#{:02x}{:02x}{:02x}".format(*table[i * 3:i * 3 + 3]) for _, i in used]
