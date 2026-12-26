# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""bspwm window borders and gaps, kept in the bspwm mode profile and applied by `mode.sh windows`.

A border is a plain line, or a line plus an inner gap (painted by double-border.py):
BORDER is the total width, BORDER_LINE the part that is the line.
"""
import re
import subprocess

import bar

NUMBERS = {"line": ("Line width", 0, 20), "inner": ("Inner gap", 1, 40), "GAP": ("Window gap", 0, 60)}
COLORS = {"FOCUSED_COLOR": "Focused", "ACTIVE_COLOR": "Active", "NORMAL_COLOR": "Inactive",
          "BORDER_GAP_COLOR": "Inner gap", "PRESEL_COLOR": "Preselection"}
FALLBACK = {"BORDER": 1, "BORDER_LINE": 1, "DOUBLE_BORDER": 0, "GAP": 8, "FOCUSED_COLOR": "#808080",
            "ACTIVE_COLOR": "#55575e", "NORMAL_COLOR": "#55575e", "BORDER_GAP_COLOR": "#1b1d21",
            "PRESEL_COLOR": "#c9c6c0"}


def _read(text, key):
    m = re.search(rf'^{key}="?(#[0-9a-fA-F]{{6}}|-?\d+)\b', text, re.M)
    if not m:
        return FALLBACK[key]
    return m[1].lower() if m[1].startswith("#") else int(m[1])


def _write(text, key, value):
    """Replace the value and keep the comment behind it; a missing key is added at the end."""
    written = f'"{value}"' if isinstance(value, str) else str(value)
    text, n = re.subn(rf'^{key}=("[^"\n]*"|[^\s#]*)', lambda _m: f"{key}={written}", text, flags=re.M)
    return text if n else text.rstrip("\n") + f"\n{key}={written}\n"


def parse(text):
    raw = {key: _read(text, key) for key in FALLBACK}
    double = raw["DOUBLE_BORDER"] == 1
    line = min(raw["BORDER_LINE"], raw["BORDER"]) if double else raw["BORDER"]
    return {"double": double, "line": line, "inner": max(1, raw["BORDER"] - line) if double else 8,
            "GAP": raw["GAP"], **{key: raw[key] for key in COLORS}}


def styled(text, values):
    """The profile text with `values` (as returned by parse) written into it."""
    for key, (title, low, high) in NUMBERS.items():
        if not low <= values[key] <= high:
            raise ValueError(f"{title.lower()} must be between {low} and {high}")
    for key in COLORS:
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", values[key]):
            raise ValueError(f"not a #rrggbb colour: {values[key]}")
    before = parse(text)
    # bspwm adds the window gap below the bar as well: keep the windows where they are under it
    if values["GAP"] != before["GAP"] and re.search(r"^OUTER_GAP=", text, re.M):
        text = shift_top(text, before["GAP"] - values["GAP"])
    text = _write(text, "GAP", values["GAP"])
    text = _write(text, "BORDER", values["line"] + (values["inner"] if values["double"] else 0))
    text = _write(text, "DOUBLE_BORDER", int(values["double"]))
    if values["double"]:
        text = _write(text, "BORDER_LINE", values["line"])
    for key in COLORS:
        text = _write(text, key, values[key])
    return text


def shift_top(text, pixels):
    """Move the room kept for the bar (TOP_PAD) by `pixels`."""
    return re.sub(r"^TOP_PAD=(-?\d+)", lambda m: f"TOP_PAD={int(m[1]) + pixels}", text, flags=re.M)


def current():
    return parse(bar._profile().read_text())


def apply(values):
    """Write the profile and repaint the windows. Returns a message."""
    path = bar._profile()
    path.write_text(styled(path.read_text(), values))  # in place: symlinks stay
    if subprocess.run(["pgrep", "-x", "bspwm"], capture_output=True).returncode != 0:
        return "window borders saved; bspwm is not running"
    # waits for the end: a bar change that follows must not run at the same time
    done = subprocess.run([str(bar.CFG / "bspwm/scripts/mode.sh"), "windows"], start_new_session=True,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
    if done.returncode:
        raise RuntimeError(f"saved, but mode.sh windows failed (exit {done.returncode})")
    return "window borders applied"
