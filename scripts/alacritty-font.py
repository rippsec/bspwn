#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
# Copyright (C) 2026 rip/rippsec and contributors
"""Pick the Alacritty font in a terminal UI, with live preview.

The config file is rewritten while you move through the list and Alacritty
reloads it by itself, so this also works inside tmux (no IPC socket needed).
Enter keeps the choice; Esc, q, Ctrl+C or closing the pane restores the file.
"""

import argparse
import curses
import os
import re
import signal
import subprocess
import sys
import tomllib
from pathlib import Path

FACES = ("normal", "bold", "italic", "bold_italic")
NOT_TEXT = re.compile(r"symbols|emoji|mathjax|signwriting|gallant", re.I)
SAMPLE = (
    "abcdefghijklmnopqrstuvwxyz 0123456789",
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ  Il1| O0o",
    "{}[]()<>  != == => -> :: && ||  .,;:'\"`",
)


def font_list():
    """{family: set of styles} for every monospace (or dual width) font."""
    fonts = {}
    for spacing in ("mono", "dual"):
        out = subprocess.run(
            ["fc-list", f":spacing={spacing}", "-f", "%{family}\t%{style}\n"],
            capture_output=True, text=True, check=True,
        ).stdout
        for line in out.splitlines():
            families, _, styles = line.partition("\t")
            # The first name is the typographic family; later ones are per weight.
            family = families.split(",")[0].strip()
            if family and not NOT_TEXT.search(family):
                fonts.setdefault(family, set()).update(
                    s.strip() for s in styles.split(",") if s.strip())
    return fonts


def first_of(wanted, styles, default):
    return next((s for s in wanted if s in styles), default)


def styles_for(styles, preferred):
    """A style that exists in this family for each of the four faces."""
    normal = first_of((preferred, "Regular", "Book", "Medium"), styles,
                      min(styles, default="Regular"))
    bold = first_of(("Bold", "SemiBold"), styles, normal)
    italic = first_of(("Italic", "Oblique", "Regular Italic"), styles, normal)
    bold_italic = first_of(("Bold Italic", "Bold Oblique"), styles, italic)
    return dict(zip(FACES, (normal, bold, italic, bold_italic)))


def set_key(text, section, key, value):
    """Set `key = value` inside [section], keeping every other line as it is."""
    lines = text.splitlines(keepends=True)
    header = re.compile(rf"\s*\[{re.escape(section)}\]\s*(#.*)?$")
    start = next((i for i, l in enumerate(lines) if header.match(l.rstrip("\n"))), None)
    if start is None:
        gap = "" if not text or text.endswith("\n") else "\n"
        return f"{text}{gap}\n[{section}]\n{key} = {value}\n"
    for i in range(start + 1, len(lines)):
        if lines[i].lstrip().startswith("["):
            break
        if re.match(rf"\s*{key}\s*=", lines[i]):
            lines[i] = f"{key} = {value}\n"
            return "".join(lines)
    if not lines[start].endswith("\n"):
        lines[start] += "\n"
    lines.insert(start + 1, f"{key} = {value}\n")
    return "".join(lines)


def toml_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


class Config:
    def __init__(self, path):
        self.path = path.resolve()
        self.original = self.path.read_text()
        self.current = self.original
        font = tomllib.loads(self.original).get("font", {})
        self.family = font.get("normal", {}).get("family", "monospace")
        self.style = font.get("normal", {}).get("style", "Regular")
        self.size = float(font.get("size", 11.25))

    def render(self, family, size, fonts):
        """Always built from the original, so going back leaves no trace."""
        text = self.original
        if size != self.size:
            text = set_key(text, "font", "size", f"{size:g}")
        if family != self.family:
            for face, style in styles_for(fonts[family], self.style).items():
                text = set_key(text, f"font.{face}", "family", toml_str(family))
                text = set_key(text, f"font.{face}", "style", toml_str(style))
        return text

    def write(self, text):
        if text == self.current:
            return
        tomllib.loads(text)  # never hand Alacritty a broken file
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(text)
        tmp.chmod(self.path.stat().st_mode)
        tmp.replace(self.path)
        self.current = text


def put(win, y, x, text, attr=0):
    height, width = win.getmaxyx()
    if 0 <= y < height and x < width - 1:
        win.addnstr(y, x, text, width - 1 - x, attr)


def tui(screen, config, fonts):
    """Returns True to keep the previewed font, False to restore."""
    try:
        curses.curs_set(0)
        curses.use_default_colors()
    except curses.error:
        pass
    screen.keypad(True)

    names = sorted(fonts, key=str.lower)
    size = config.size
    query, searching = "", False
    selected = config.family
    top = 0
    pending = False

    while True:
        shown = [n for n in names if query.lower() in n.lower()]
        if shown and selected not in shown:
            selected, pending = shown[0], True
        index = shown.index(selected) if shown else 0

        height, _ = screen.getmaxyx()
        rows = max(1, height - len(SAMPLE) - 6)
        top = min(max(top, index - rows + 1), index, max(0, len(shown) - rows))

        screen.erase()
        put(screen, 0, 0, f"Alacritty font   size {size:g}", curses.A_BOLD)
        put(screen, 1, 0, f"search: {query}{'_' if searching else ''}"
            if searching or query else f"{len(shown)} monospace fonts")
        for row, name in enumerate(shown[top:top + rows]):
            mark = "*" if name == config.family else " "
            attr = curses.A_REVERSE if name == selected else 0
            put(screen, 2 + row, 0, f" {mark} {name} ", attr)
        if not shown:
            put(screen, 2, 0, "   no match")
        base = 3 + rows
        for row, line in enumerate(SAMPLE):
            put(screen, base + row, 1, line)
        put(screen, base + len(SAMPLE), 1, "bold ", curses.A_BOLD)
        put(screen, base + len(SAMPLE), 6, "italic", getattr(curses, "A_ITALIC", 0))
        put(screen, height - 1, 0,
            "↑↓ font  ←→ size  / search  Enter keep  Esc/q cancel")
        screen.refresh()

        # Apply once the keys pause, so a held arrow does not reload every step.
        screen.timeout(120 if pending else -1)
        try:
            key = screen.get_wch()
        except curses.error:
            if pending:
                config.write(config.render(selected, size, fonts) if shown
                             else config.current)
                pending = False
            continue

        step = {curses.KEY_UP: -1, curses.KEY_DOWN: 1,
                curses.KEY_PPAGE: -rows, curses.KEY_NPAGE: rows,
                curses.KEY_HOME: -len(shown), curses.KEY_END: len(shown)}
        if not searching:
            step.update({"k": -1, "j": 1})
        resize = {curses.KEY_LEFT: -0.5, curses.KEY_RIGHT: 0.5}
        if not searching:
            resize.update({"-": -0.5, "+": 0.5, "=": 0.5, "h": -0.5, "l": 0.5})

        if key in step and shown:
            selected = shown[min(max(index + step[key], 0), len(shown) - 1)]
            pending = True
        elif key in resize:
            size = min(max(size + resize[key], 5.0), 40.0)
            pending = True
        elif key in ("\n", "\r", curses.KEY_ENTER):
            if searching:
                searching = False
            else:
                config.write(config.render(selected, size, fonts))
                return True
        elif key == "\x1b":
            if searching or query:
                query, searching = "", False
            else:
                return False
        elif searching:
            if key in ("\x7f", "\b", curses.KEY_BACKSPACE):
                query = query[:-1]
            elif isinstance(key, str) and key.isprintable():
                query += key
        elif key == "/":
            searching = True
        elif key == "q":
            return False


def main():
    default = Path(os.environ.get("XDG_CONFIG_HOME") or "~/.config",
                   "alacritty", "alacritty.toml")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-c", "--config", type=Path, default=default)
    args = parser.parse_args()

    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.exit("alacritty-font: needs a terminal")
    try:
        config = Config(args.config.expanduser())
        fonts = font_list()
    except (OSError, subprocess.CalledProcessError, tomllib.TOMLDecodeError) as err:
        sys.exit(f"alacritty-font: {err}")
    if not fonts:
        sys.exit("alacritty-font: no monospace fonts found")
    # A configured font outside the list stays selectable and unchanged.
    fonts.setdefault(config.family, {config.style})

    def stop(signum, _frame):
        raise KeyboardInterrupt

    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, stop)
    os.environ.setdefault("ESCDELAY", "25")

    keep = False
    try:
        keep = curses.wrapper(tui, config, fonts)
    except KeyboardInterrupt:
        pass
    finally:
        if not keep:
            config.write(config.original)
    print("saved: " + str(config.path) if keep else "cancelled, config restored")


if __name__ == "__main__":
    main()
