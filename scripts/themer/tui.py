# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""`themer tui`: edit the colours of the terminals and tmux inside a terminal. Needs no display and no extra package."""
import colorsys
import os
import re
import select
import shutil
import signal
import sys
import termios
import tty

import terminal

CHANNELS = (("h", "Hue", 360), ("s", "Saturation", 100), ("b", "Brightness", 100))
HELP = "↑↓ colour  h s b slider  ←→ adjust (Shift ×10)  # hex  Tab terminal"
HELP2 = "y copy  p paste  u undo  m match all  r revert  w apply  q quit"
MIN_W, MIN_H, LIST_W, SIDE = 74, 20, 36, 39
TOKEN = re.compile(r"\x1b\[<(\d+);(\d+);(\d+)([Mm])|\x1b\[[\d;]*[A-Za-z~]|\x1bO[A-Z]|.", re.S)
NAMES = {"\x1b[A": "up", "\x1b[B": "down", "\x1b[C": "right", "\x1b[D": "left", "\x1bOA": "up", "\x1bOB": "down",
         "\x1bOC": "right", "\x1bOD": "left", "\x1b[1;2C": "RIGHT", "\x1b[1;2D": "LEFT", "\x1b[5~": "pgup",
         "\x1b[6~": "pgdn", "\x1b[H": "home", "\x1b[F": "end", "\x1b[1~": "home", "\x1b[4~": "end", "\t": "tab",
         "\x1b[Z": "backtab", "\r": "enter", "\n": "enter", "\x1b": "esc", "\x7f": "erase", "\b": "erase",
         "\x03": "ctrl-c"}


def rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def to_hsb(color):
    h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb(color)))
    return [h * 360, s * 100, v * 100]


def from_hsb(hsb):
    r, g, b = colorsys.hsv_to_rgb(hsb[0] % 360 / 360, hsb[1] / 100, hsb[2] / 100)
    return "#{:02x}{:02x}{:02x}".format(round(r * 255), round(g * 255), round(b * 255))


class Canvas:
    """A grid of characters with colours, written out in one go."""

    def __init__(self, width, height):
        self.width, self.height = width, height
        self.cells = [[(" ", None, None, "")] * width for _ in range(height)]

    def put(self, x, y, text, fg=None, bg=None, style="", limit=None):
        """style: any of b(old) d(im) r(everse). Returns the column after the text."""
        end = self.width if limit is None else min(limit, self.width)
        for char in text:
            if x >= end:
                break
            if 0 <= y < self.height and x >= 0:
                self.cells[y][x] = (char, fg, bg, style)
            x += 1
        return x

    def text(self):
        rows = []
        for y, row in enumerate(self.cells):
            out, last = [f"\x1b[{y + 1};1H"], None
            for char, fg, bg, style in row:
                if (fg, bg, style) != last:
                    last = (fg, bg, style)
                    codes = ["0"] + [{"b": "1", "d": "2", "r": "7"}[s] for s in style]
                    codes += ["38;2;{};{};{}".format(*rgb(fg))] if fg else []
                    codes += ["48;2;{};{};{}".format(*rgb(bg))] if bg else []
                    out.append(f"\x1b[{';'.join(codes)}m")
                out.append(char)
            rows.append("".join(out))
        return "".join(rows) + "\x1b[0m"


class Editor:
    def __init__(self, values, apply=terminal.apply, reread=terminal.current, theme=False):
        self.applied, self.now = dict(values), dict(values)
        self.write, self.reread, self.theme = apply, reread, theme
        self.targets = terminal.available(values)
        self.target, self.row, self.top, self.channel = self.targets[0], 0, 0, 0
        self.history, self.last_edit = [], None
        self.typing, self.leaving, self.done, self.clip = None, False, False, None
        self.status = ""
        self.spots = {}  # screen areas for the mouse, filled while drawing
        self.dragging = None
        self._load()

    # ---- state
    def roles(self):
        return [r for r in terminal.roles(self.target) if terminal.keys(self.now, self.target, r)]

    def role(self):
        return self.roles()[self.row]

    def color(self, role=None):
        return terminal.shown(self.now, terminal.keys(self.now, self.target, role or self.role())[0])

    def changes(self):
        return {key: color for key, color in self.now.items() if color != self.applied[key]}

    def _load(self):
        """Take the sliders from the colour, but keep a hue that a grey cannot hold."""
        self.row = min(self.row, len(self.roles()) - 1)
        self.hsb = to_hsb(self.color())
        self.last_edit = None

    def _remember(self, what):
        """One undo step per colour and slider, however many key presses it took."""
        if what is None or what != self.last_edit:
            self.history.append(dict(self.now))
        self.last_edit = what

    def set(self, color, what=None):
        self._remember(what)
        for key in terminal.keys(self.now, self.target, self.role()):
            self.now[key] = color.lower()

    def slide(self, channel, value):
        most = CHANNELS[channel][2]
        self.channel = channel
        self.hsb[channel] = value % 360 if channel == 0 and not 0 <= value <= 360 else max(0, min(most, value))
        self.set(from_hsb(self.hsb), (self.target, self.role(), channel))

    def go(self, row):
        self.row = max(0, min(len(self.roles()) - 1, row))
        self._load()

    def switch(self, target):
        role = self.role()
        self.target = target
        self.row = self.roles().index(role) if role in self.roles() else 0
        self._load()

    # ---- keys
    def key(self, key):
        self.status = ""
        if key == "ctrl-c":
            self.done = True
        elif self.leaving:
            self.leaving = False
            if key in ("w", "enter"):
                self.done = self.apply()
            elif key == "q":
                self.done = True
        elif self.typing is not None:
            self._type(key)
        elif key in ("up", "k"):
            self.go(self.row - 1)
        elif key in ("down", "j"):
            self.go(self.row + 1)
        elif key in ("pgup", "pgdn"):
            self.go(self.row + (10 if key == "pgdn" else -10))
        elif key in ("home", "end"):
            self.go(0 if key == "home" else 999)
        elif key in ("left", "right", "LEFT", "RIGHT"):
            step = (10 if key.isupper() else 1) * (-1 if key.lower() == "left" else 1)
            self.slide(self.channel, round(self.hsb[self.channel]) + step)
        elif key in ("h", "s", "b"):
            self.channel = "hsb".index(key)
        elif key in ("tab", "backtab"):
            step = 1 if key == "tab" else -1
            self.switch(self.targets[(self.targets.index(self.target) + step) % len(self.targets)])
        elif key in ("#", "enter"):
            self.typing = ""
        elif key == "y":
            self.clip = self.color()
            self.status = f"{self.clip} copied, p puts it on another colour"
        elif key == "p" and self.clip:
            self.set(self.clip)
            self._load()
        elif key == "u":
            self.undo()
        elif key == "m":
            self.match()
        elif key == "r":
            self._remember(None)
            self.now = dict(self.applied)
            self._load()
            self.status = "back to what is applied"
        elif key == "w":
            self.apply()
        elif key == "q":
            self.leaving = bool(self.changes())
            self.done = not self.leaving

    def _type(self, key):
        if key == "esc":
            self.typing = None
        elif key == "erase":
            self.typing = self.typing[:-1]
        elif key == "enter":
            digits, self.typing = self.typing, None
            if len(digits) == 3:
                digits = "".join(d * 2 for d in digits)
            if len(digits) == 6:
                self.set("#" + digits)
                self._load()
            elif digits:
                self.status = "a colour has 3 or 6 hex digits"
        elif re.fullmatch(r"[0-9a-fA-F]", key) and len(self.typing) < 6:
            self.typing += key.lower()

    def undo(self):
        if self.history:
            self.now = self.history.pop()
            self._load()
            self.status = "undone"
        else:
            self.status = "nothing to undo"

    def match(self):
        if self.target == "tmux":
            self.status = "tmux has its own colours: pick a terminal first"
            return
        source = self.target if self.target != "all" else self.targets[1]
        self._remember(None)
        self.now = terminal.match(self.now, source)
        self._load()
        self.status = f"every terminal now has the colours of {terminal.TARGETS[source]}"

    def apply(self):
        changes = self.changes()
        if not changes:
            self.status = "nothing to apply"
            return True
        try:
            self.status = self.write(changes)
        except (OSError, ValueError) as e:
            self.status = f"not applied: {e}"
            return False
        self.applied = self.reread()
        self.now = dict(self.applied)
        self.history, self.theme = [], False
        self._load()
        return True

    # ---- mouse
    def mouse(self, button, x, y, down):
        if self.typing is not None or self.leaving:
            return
        if button in (64, 65):
            self.go(self.row + (1 if button == 65 else -1))
            return
        if not down:
            self.dragging = None
            return
        if button == 32 and self.dragging is None or button not in (0, 32):
            return
        for (left, top, right), (kind, what) in self.spots.items():
            inside = top == y and left <= x < right
            if kind == "bar" and (self.dragging == what or button == 0 and inside):
                self.dragging = what
                self.slide(what, CHANNELS[what][2] * max(0, min(1, (x - left) / (right - left - 1))))
                return
            if button == 0 and inside:
                self.go(what) if kind == "row" else self.switch(what)
                return

    # ---- drawing
    def draw(self, width, height):
        c = Canvas(width, height)
        self.spots = {}
        if width < MIN_W or height < MIN_H:
            c.put(0, 0, f"Themer needs {MIN_W}×{MIN_H} characters, this is {width}×{height}. q quits.")
            return c
        count = len(self.changes())
        c.put(1, 0, "Themer*", style="b")
        c.put(10, 0, "terminal colours", style="d")
        words = f"{count} not applied" if count else "all applied"
        c.put(width - len(words) - 1, 0, words, style="b" if count else "d")
        x = 1
        for target in self.targets:
            title = f" {terminal.TARGETS.get(target, 'All terminals')} "
            self.spots[(x, 1, x + len(title))] = ("target", target)
            x = c.put(x, 1, title, style="r" if target == self.target else "") + 1
        c.put(0, 2, "─" * width, style="d")
        self._list(c, 3, height - 6)
        self._sliders(c, 3)
        self._preview(c, 11, height - 3)
        c.put(0, height - 3, "─" * width, style="d")
        if self.leaving:
            c.put(1, height - 2, f"{count} colours are not applied.", style="b")
            c.put(1, height - 1, "w apply and quit   q quit without them   Esc stay")
        elif self.status:
            c.put(1, height - 2, self.status, style="b")
            c.put(1, height - 1, HELP2, style="d")
        else:
            c.put(1, height - 2, HELP, style="d")
            c.put(1, height - 1, HELP2, style="d")
        return c

    def _hidden(self, color):
        """The colour can hardly be told from the background of a terminal."""
        return any(terminal.contrast(color, c) < 1.25 for k, c in self.applied.items() if k.endswith(".background"))

    def _list(self, c, y, rows):
        roles = self.roles()
        self.top = max(min(self.top, self.row), self.row - rows + 1, 0)
        self.top = min(self.top, max(0, len(roles) - rows))
        titles = terminal.roles(self.target)
        for i, role in enumerate(roles[self.top:self.top + rows], start=self.top):
            here, line = i == self.row, y + i - self.top
            found = terminal.keys(self.now, self.target, role)
            color = self.color(role)
            c.put(0, line, "▌" if here else " ")
            c.put(2, line, "[ ]" if self._hidden(color) else "   ", bg=color)  # visible on a like background
            c.put(6, line, titles[role], style="b" if here else "", limit=27)
            c.put(27, line, color, style="b" if here else "d")
            if any(self.now[k] != self.applied[k] for k in found):
                c.put(35, line, "•", style="b")
            elif len({self.now[k] for k in found}) > 1:
                c.put(35, line, "≠", style="d")
            self.spots[(0, line, LIST_W)] = ("row", i)
        for line in range(y, y + rows):
            c.put(LIST_W + 1, line, "│", style="d")
        if self.top + rows < len(roles):
            c.put(LIST_W, y + rows - 1, "↓", style="d")
        if self.top:
            c.put(LIST_W, y, "↑", style="d")

    def _sliders(self, c, y):
        role, color = self.role(), self.color()
        name = terminal.roles(self.target)[role]
        c.put(SIDE, y, name, style="b")
        c.put(SIDE, y + 1, "[      ]" if self._hidden(color) else "        ", bg=color)
        if self.typing is None:
            x = c.put(SIDE + 10, y + 1, color)
        else:
            x = c.put(SIDE + 10, y + 1, "#" + self.typing + "_" * (6 - len(self.typing)), style="r")
            c.put(x + 2, y + 1, "Enter sets it, Esc cancels", style="d")
        other = terminal.against(self.now, self.target, role)
        if other and self.typing is None:
            ratio = terminal.contrast(color, other)
            c.put(x + 2, y + 1, f"contrast {ratio:.1f}:1" + ("  hard to read" if ratio < 4.5 else ""),
                  style="b" if ratio < 4.5 else "d")
        size = min(50, c.width - SIDE - 20)
        for i, (key, title, most) in enumerate(CHANNELS):
            line, left = y + 3 + i, SIDE + 13
            c.put(SIDE, line, f"{key} {title}", style="b" if i == self.channel else "d")
            at = round(self.hsb[i] / most * (size - 1))
            for n in range(size):
                part = list(self.hsb)
                part[i] = most * n / (size - 1)
                back = from_hsb(part if i else [min(part[0], 359.9), 100, 100])
                mark = "#000000" if terminal.contrast(back, "#000000") > 5 else "#ffffff"
                c.put(left + n, line, "┃" if n == at else " ", fg=mark, bg=back, style="b" if n == at else "")
            c.put(left + size + 1, line, f"{self.hsb[i]:.0f}" + ("°" if i == 0 else "%"))
            self.spots[(left, line, left + size)] = ("bar", i)
        note = ""
        if self.target == "gnome" and self.theme:
            note = "GNOME follows the desktop theme until you apply one."
        elif self.target == "all" and terminal.differing(self.now):
            note = f"≠ {len(terminal.differing(self.now))} differ between terminals, m matches"
        c.put(SIDE, y + 6, note, style="d")

    def _preview(self, c, y, end):
        lines = terminal.sample(self.now, self.target)
        term = self.target if self.target not in ("all", "tmux") else self.targets[1] if len(self.targets) > 1 else ""
        back = terminal.shown(self.now, f"{term}.background") if f"{term}.background" in self.now else "#000000"
        if len(lines) > end - y:  # a short window: the tmux bars matter most to tmux, the text to a terminal
            lines = lines[-(end - y):] if self.target == "tmux" else lines[:end - y]
        for i in range(end - y):
            x = c.put(SIDE, y + i, " ", bg=back)
            for text, fg, bg in lines[i] if i < len(lines) else []:
                x = c.put(x, y + i, text, fg=fg, bg=bg or back)
            c.put(x, y + i, " " * c.width, bg=back)


def feed(editor, text):
    """Hand raw terminal input to the editor."""
    for m in TOKEN.finditer(text):
        if m[1]:
            editor.mouse(int(m[1]), int(m[2]) - 1, int(m[3]) - 1, m[4] == "M")
        elif m[0] in NAMES or m[0].isprintable():
            editor.key(NAMES.get(m[0], m[0]))
        if editor.done:
            return


def run():
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.exit("themer: tui needs a terminal")
    values = terminal.current()
    if not values:
        sys.exit("themer: no terminal or tmux colours found")
    editor = Editor(values, theme=terminal.follows_theme())
    fd = sys.stdin.fileno()
    before = termios.tcgetattr(fd)

    def leave(*_):
        raise SystemExit(1)

    for name in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(name, leave)

    def out(text):
        sys.stdout.write(text)
        sys.stdout.flush()

    try:
        tty.setraw(fd)
        out("\x1b[?1049h\x1b[?25l\x1b[?1002h\x1b[?1006h")  # own screen, no cursor, mouse with drag
        size = None
        while not editor.done:
            size = shutil.get_terminal_size()
            out("\x1b[?2026h" + editor.draw(*size).text() + "\x1b[?2026l")
            while not select.select([fd], [], [], 0.4)[0]:
                if shutil.get_terminal_size() != size:
                    break
            else:
                data = os.read(fd, 4096)
                if not data:
                    break
                feed(editor, data.decode(errors="ignore"))
    finally:
        out("\x1b[?1006l\x1b[?1002l\x1b[?25h\x1b[?1049l")
        termios.tcsetattr(fd, termios.TCSADRAIN, before)
    if editor.status:
        print(f"themer: {editor.status}")
    return 0
