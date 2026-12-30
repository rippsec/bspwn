# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Polybar layout: spacing around the screen and between the islands, island geometry and colours.

OUTER_GAP lives in the bspwm mode profile (bar and windows), ISLAND_GAP in polybar/launch.sh.
"""
import re
import subprocess
from pathlib import Path

CFG = Path.home() / ".config"
LAUNCH = CFG / "polybar/launch.sh"
KEYS = {"OUTER_GAP": "Screen edge to the bar and windows", "ISLAND_GAP": "Between two bar islands"}
MAX = 100


def _profile():
    """The active mode profile if it has OUTER_GAP, else the cockpit one (the polybar mode)."""
    try:
        mode = (Path.home() / ".cache/bspwn-mode").read_text().strip()
    except OSError:
        mode = ""
    active = CFG / f"bspwm/modes/{mode}.conf"
    if mode and active.is_file() and re.search(r"^OUTER_GAP=", active.read_text(), re.M):
        return active
    return CFG / "bspwm/modes/cockpit.conf"


def _files():
    return {"OUTER_GAP": _profile(), "ISLAND_GAP": LAUNCH}


def current():
    """{"OUTER_GAP": px, "ISLAND_GAP": px}; a variable missing from its file is left out."""
    found = {}
    for key, path in _files().items():
        try:
            m = re.search(rf"^{key}=(\d+)", path.read_text(), re.M)
        except OSError:
            continue
        if m:
            found[key] = int(m[1])
    return found


# look of the bar itself: name -> (section, caption, low, high); colours have no range
GEOMETRY = {"height": ("bar/base", "Bar height", 16, 48), "radius": ("bar/base", "Corner radius", 0, 24),
            "border-size": ("bar/base", "Frame width", 0, 4)}
COLORS = {"bg": ("colors", "Background + opacity"), "fg": ("colors", "Text"), "fg-dim": ("colors", "Dim text"),
          "accent": ("colors", "Accent"), "border": ("colors", "Separators"),
          "border-color": ("bar/base", "Frame colour")}
_HEX = re.compile(r"#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?")


def _config():
    return CFG / "polybar/config.ini"


def _key(section, name):
    """Matches `name = value` inside [section] only."""
    return re.compile(rf"(^\[{re.escape(section)}\][^\n]*\n(?:(?!\[).*\n)*?{re.escape(name)}[ \t]*=[ \t]*)([^\n]*)", re.M)


def _to_ui(value):
    """polybar writes #aarrggbb, the window uses #rrggbbaa."""
    if len(value) != 9:
        return value.lower()
    return f"#{value[3:]}{value[1:3]}".lower() if value[1:3].lower() != "ff" else f"#{value[3:]}".lower()


def style():
    """Geometry and colours found in the polybar config."""
    try:
        text = _config().read_text()
    except OSError:
        return {}
    found = {}
    for name, (section, *_rest) in {**GEOMETRY, **COLORS}.items():
        m = _key(section, name).search(text)
        if not m:
            continue
        value = m[2].strip()
        if name in GEOMETRY and value.isdigit():
            found[name] = int(value)
        elif name in COLORS and _HEX.fullmatch(value):
            found[name] = _to_ui(value)
    return found


def _styled(text, values):
    for name, value in values.items():
        if name in GEOMETRY:
            section, _caption, low, high = GEOMETRY[name]
            if not low <= value <= high:
                raise ValueError(f"{name} must be between {low} and {high}")
            writes = [(section, name, str(value))]
        else:
            section = COLORS[name][0]
            if not _HEX.fullmatch(value):
                raise ValueError(f"not a colour: {value}")
            rgb, alpha = value[:7], value[7:] or "ff"
            if name == "bg":
                writes = [(section, "bg", f"#{alpha.upper()}{rgb[1:]}"), (section, "bg-solid", rgb)]
            else:
                writes = [(section, name, rgb if alpha.lower() == "ff" else f"#{alpha}{rgb[1:]}")]
        for where, key, written in writes:
            text, n = _key(where, key).subn(lambda m: m[1] + written, text, count=1)
            if n != 1:
                raise ValueError(f"{key} not found in [{where}] of {_config()}")
    return text


def apply(values, look=None):
    """Write the gaps (and the bar's `look`) and apply them live. Returns a message."""
    changes = []
    for key, val in values.items():
        if not 0 <= val <= MAX:
            raise ValueError(f"{key} must be between 0 and {MAX}")
        path = _files()[key]
        text, n = re.subn(rf"^({key}=)\d+", rf"\g<1>{val}", path.read_text(), flags=re.M)
        if n != 1:
            raise ValueError(f"{key}= not found in {path}")
        changes.append((path, text))
    if look:
        changes.append((_config(), _styled(_config().read_text(), look)))
    # a taller or shorter bar moves the windows below it
    before, look = style(), look or {}
    taller = sum((look[k] - before[k]) * n for k, n in (("height", 1), ("border-size", 2)) if k in look)
    if taller:
        profile = _profile()
        text = next((t for p, t in changes if p == profile), None) or profile.read_text()
        changes = [c for c in changes if c[0] != profile]
        changes.append((profile, re.sub(r"^TOP_PAD=(-?\d+)", lambda m: f"TOP_PAD={int(m[1]) + taller}", text,
                                        flags=re.M)))
    for path, text in changes:
        path.write_text(text)  # in place: symlinks and the executable bit stay
    done = " ".join(f"{k}={v}" for k, v in {**values, **(look or {})}.items())
    if subprocess.run(["pgrep", "-x", "polybar"], capture_output=True).returncode != 0:
        return f"{done} saved; polybar is not running."
    # the windows move too: re-apply the mode (it restarts the bar); else only the bar changed
    cmd = [str(CFG / "bspwm/scripts/mode.sh"), "apply"] if "OUTER_GAP" in values or taller else [str(LAUNCH)]
    subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return f"{done} applied."
