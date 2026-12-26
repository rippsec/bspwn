# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Saved configs: everything Themer sets, as one JSON file each (the wallpaper picture is inside it).

Loading writes only what differs from the desktop. A file may come from somewhere else, so only settings this
desktop has are read, each must have the type the current one has, and the writers check the values.
"""
import base64
import json
import re
from pathlib import Path

import bar
import colors
import fonts
import terminal
import wallpaper
import windows

DIR = Path.home() / ".local/share/bspwn/themer-configs"
FORMAT = "themer-config"
SECTIONS = ("theme", "fonts", "colors", "terminal", "windows", "gaps", "bar")


def snapshot(themer):
    """What is applied now."""
    gtk, icons = themer.current()
    picture = wallpaper.TARGET
    return {
        "format": FORMAT,
        "theme": {"gtk": gtk, "icons": icons},
        "fonts": {t: [*fonts.current(t), fonts.weight(t)] for t in fonts.TARGETS},
        "wallpaper": base64.b64encode(picture.read_bytes()).decode() if picture.is_file() else None,
        "colors": colors.current(),
        "terminal": terminal.current(),
        "windows": windows.current(),
        "gaps": bar.current(),
        "bar": bar.style(),
    }


# ---------------------------------------------------------------- the files
def _path(name):
    if not name or name.startswith(".") or "/" in name or len(name) > 60:
        raise ValueError("a name has 1 to 60 characters, no “/” and no leading dot")
    return DIR / f"{name}.json"


def names():
    return sorted((p.stem for p in DIR.glob("*.json")), key=str.lower)


def read(path):
    try:
        data = json.loads(Path(path).read_text())
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ValueError(f"{Path(path).name} is not a Themer config: {e}") from e
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError(f"{Path(path).name} is not a Themer config")
    if not all(isinstance(data.get(key, {}), dict) for key in SECTIONS):
        raise ValueError(f"{Path(path).name} is damaged")
    return data


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


def save(name, themer):
    _write(_path(name), snapshot(themer))


def delete(name):
    _path(name).unlink()


def export(name, target):
    _write(Path(target), read(_path(name)))


def add(source):
    """Import a file. A name already taken gets a number. Returns the name."""
    data = read(source)
    stem = Path(source).stem.lstrip(".")[:56] or "imported"
    name, number = stem, 2
    while _path(name).exists():
        name, number = f"{stem} {number}", number + 1
    _write(_path(name), data)
    return name


# ---------------------------------------------------------------- loading
def _changed(data, now, section):
    """The settings of `section` that this desktop has and that differ."""
    found = {}
    for key, value in data.get(section, {}).items():
        have = now[section].get(key)
        if have is None or value == have:
            continue
        if type(value) is not type(have):
            raise ValueError(f"{section}: {key} has the wrong type")
        found[key] = value
    return found


def _themes(data, now, themer, skipped):
    wanted = _changed(data, now, "theme")
    if not wanted:
        return
    for kind, installed in (("gtk", themer.discover_gtk), ("icons", themer.discover_icons)):
        if kind in wanted and wanted[kind] not in installed():
            skipped.append(f"{wanted.pop(kind)} is not installed")
    if wanted:
        themer.apply(wanted.get("gtk"), wanted.get("icons"))


def _fonts(data, now, skipped):
    changes = {}
    for target, value in data.get("fonts", {}).items():
        have = now["fonts"].get(target)
        if have is None or value == have:
            continue
        family, size, weight = (new if new != old else None for new, old in zip(value, have, strict=True))
        if size is not None and not re.fullmatch(r"\d+(\.\d+)?", str(size)):
            raise ValueError(f"not a font size: {size}")
        if family and family not in fonts.families(target in fonts.TERMINALS):
            skipped.append(f"font {family} is not installed")
            family = None
        changes[target] = (family, size, weight if weight in fonts.WEIGHTS else None)
    if changes:
        fonts.apply(changes)


def _wallpaper(data, now):
    picture = data.get("wallpaper", now["wallpaper"])
    if picture == now["wallpaper"]:
        return
    if picture is None:
        wallpaper.apply(None)
        return
    raw = base64.b64decode(picture, validate=True)
    if not raw.startswith(b"\xff\xd8\xff"):
        raise ValueError("the picture inside is not a JPEG")
    wallpaper.TARGET.parent.mkdir(parents=True, exist_ok=True)
    wallpaper.TARGET.write_bytes(raw)  # not through apply(): that would compress it again
    wallpaper.forget_source()
    wallpaper.show()


def load(name, themer):
    """Apply a saved config. Returns a message; raises RuntimeError naming the parts that failed."""
    data, now = read(_path(name)), snapshot(themer)
    skipped, errors = [], []

    def colours():
        wanted = _changed(data, now, "colors")
        if wanted:
            colors.apply(wanted)

    def terminals():
        wanted = _changed(data, now, "terminal")
        if wanted:
            terminal.apply(wanted)

    def borders():
        wanted = _changed(data, now, "windows")
        if wanted:
            windows.apply({**now["windows"], **wanted})

    def panel():
        gaps, look = _changed(data, now, "gaps"), _changed(data, now, "bar")
        if gaps or look:
            bar.apply(gaps, look)

    # the order of staged.ORDER: themes first (they write the mode profile), the bar last
    for part, step in (("themes", lambda: _themes(data, now, themer, skipped)),
                       ("fonts", lambda: _fonts(data, now, skipped)), ("wallpaper", lambda: _wallpaper(data, now)),
                       ("colours", colours), ("terminal", terminals), ("windows", borders), ("bar", panel)):
        try:
            step()
        except Exception as e:  # the other parts are still loaded
            errors.append(f"{part}: {e}")
    if errors:
        raise RuntimeError("; ".join(errors + skipped))
    return f"Config “{name}” loaded" + "".join(f"; {s}" for s in skipped) + "."
