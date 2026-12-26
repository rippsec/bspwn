# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Colours of the apps that have no tab of their own: notifications and rofi.

A place is one colour in one app: its caption and the spots (file, pattern) that hold it. The pattern's first group
is what stands before the six hex digits; anything behind them (an alpha pair, a quote, a comment) is kept.
"""
import re
import subprocess
from pathlib import Path

HOME = Path.home()
HEX = r"#[0-9a-fA-F]{6}"


def _dunst(key):
    return rf'(^\s+{key}\s*=\s*")'


def _rasi(key):
    return rf"(^\s*{key}:\s*)"


DUNST = ".config/dunst/dunstrc"


def _rofi(shared, own):
    """The shared palette, and the two menus that define their own colours."""
    return [(".config/rofi/colors/cockpit.rasi", _rasi(shared)),
            *((f".config/rofi/{name}.rasi", _rasi(own)) for name in ("inline", "launchpad"))]


PLACES = {
    "dunst.bg": ("Notifications", [(DUNST, _dunst("background"))]),
    "dunst.fg": ("Notifications", [(DUNST, r'(^\[urgency_normal\]\n(?:(?!\[).*\n)*?\s+foreground\s*=\s*")')]),
    "dunst.accent": ("Notifications", [(DUNST, r'(^\[urgency_normal\]\n(?:(?!\[).*\n)*?\s+highlight\s*=\s*")')]),
    "rofi.bg": ("Rofi menus", _rofi("background", "bg")),
    "rofi.fg": ("Rofi menus", _rofi("foreground", "fg")),
    "rofi.accent": ("Rofi menus", _rofi("selected", "accent")),
}


def current(home=HOME):
    """{place: "#rrggbb"}; a place whose file or line is missing is left out."""
    found = {}
    for place, (_title, spots) in PLACES.items():
        for name, pattern in spots:
            path = home / name
            m = re.search(rf"{pattern}({HEX})", path.read_text(), re.M) if path.is_file() else None
            if m:
                found[place] = m[2].lower()
                break
    return found


def write(values, home=HOME):
    """Write {place: colour}. Everything is checked before the first file changes. Returns the apps touched."""
    texts = {}
    for place, color in values.items():
        if not re.fullmatch(HEX, color):
            raise ValueError(f"not a #rrggbb colour: {color}")
        hits = 0
        for name, pattern in PLACES[place][1]:
            path = home / name
            if not path.is_file():
                continue
            text, n = re.subn(rf"{pattern}{HEX}", lambda m: m[1] + color, texts.get(path) or path.read_text(),
                              flags=re.M)
            texts[path], hits = text, hits + n
        if not hits:
            raise ValueError(f"no colour found for {place}")
    for path, text in texts.items():
        path.write_text(text)  # in place: symlinks stay
    return {place.split(".")[0] for place in values}


def apply(values):
    """Write the colours and reload the apps that need it. Returns a message."""
    apps = write(values)
    quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if "dunst" in apps:
        subprocess.run(["dunstctl", "reload"], **quiet)
    # rofi reads its theme at every launch
    return f"colours applied ({', '.join(sorted(apps))})"
