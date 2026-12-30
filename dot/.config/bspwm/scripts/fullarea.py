#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Full-area mode (cockpit): windows stay tiled but use the whole screen.

While on: no top/bottom padding, no gaps, no borders, polybar hidden. Resting the pointer on the
top edge shows the bar above the windows; it hides again when the pointer leaves it.
On an empty desktop the bar stays shown.
While the screen is locked nothing is shown or raised, so the bar never covers the lock screen.

Usage: fullarea.py toggle    start / stop the mode (stopping restores the mode profile's geometry)
       fullarea.py pin       keep the bar shown / release it (only while the mode is on)
       fullarea.py status    print on | off
"""
import os
import re
import select
import signal
import subprocess
import sys
import time

RUNTIME = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
PIDFILE = os.path.join(RUNTIME, "bspwn-fullarea.pid")
MODE_FILE = os.path.expanduser("~/.cache/bspwn-mode")
PROFILES = os.path.expanduser("~/.config/bspwm/modes")
POPUPS = ("rofi", "jgmenu", "skippy-xd", "dunst")   # kept above the shown bar
BARS = ("left", "center", "right")   # the "tray" drawer stays under its button

TICK = 0.1          # pointer sampling while on
DWELL = 0.2         # pointer on the top row this long -> show
LINGER = 0.6        # pointer away from the bar this long -> hide
CHECK = 1.0         # re-assert geometry / hidden bars (survives `bspc wm -r`, polybar restarts)
BAR_ZONE = 32       # pointer at or above this y counts as "on the bar" (raised to fit OUTER_GAP)


def run(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()


def current_mode():
    try:
        with open(MODE_FILE) as f:
            return f.read().strip() or "cockpit"
    except OSError:
        return "cockpit"


def daemon_pid():
    try:
        with open(PIDFILE) as f:
            pid = int(f.read())
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return pid if b"fullarea.py" in f.read() else None
    except (OSError, ValueError):
        return None


def locked():
    return bool(run("pgrep", "-u", str(os.getuid()), "-x", "i3lock"))


def monitors():
    return run("bspc", "query", "-M").split()


def set_geometry(top, bottom, gap, border, side=0):
    for m in monitors():
        run("bspc", "config", "-m", m, "left_padding", str(side))
        run("bspc", "config", "-m", m, "right_padding", str(side))
        run("bspc", "config", "-m", m, "top_padding", str(top))
        run("bspc", "config", "-m", m, "bottom_padding", str(bottom))
    for d in run("bspc", "query", "-D").split():
        run("bspc", "config", "-d", d, "window_gap", str(gap))
    run("bspc", "config", "window_gap", str(gap))
    run("bspc", "config", "border_width", str(border))
    for n in run("bspc", "query", "-N", "-n", ".window").split():
        run("bspc", "config", "-n", n, "border_width", str(border))


def geometry_drifted():
    return (run("bspc", "config", "-m", "focused", "top_padding") != "0"
            or run("bspc", "config", "window_gap") != "0"
            or run("bspc", "config", "border_width") != "0")


def profile_geometry():
    values = {"TOP_PAD": 26, "BOTTOM_PAD": 0, "GAP": 8, "BORDER": 1}
    try:
        with open(os.path.join(PROFILES, current_mode() + ".conf")) as f:
            for line in f:
                m = re.match(r"(OUTER_GAP|TOP_PAD|BOTTOM_PAD|GAP|BORDER)=(-?\d+)", line)
                if m:
                    values[m.group(1)] = int(m.group(2))
    except OSError:
        pass
    top, bottom, side = values["TOP_PAD"], values["BOTTOM_PAD"], 0
    if "OUTER_GAP" in values:     # same sums as mode.sh
        side = values["OUTER_GAP"] - values["GAP"]
        top, bottom = top + values["OUTER_GAP"], bottom + side
    return top, bottom, values["GAP"], values["BORDER"], side


def desktop_empty():
    return not run("bspc", "query", "-N", "-d", "focused", "-n", ".window.!hidden")


class Events:
    """bspwm events that can change whether the focused desktop is empty (no polling)."""

    def __init__(self):
        self.proc = None

    def wait(self, timeout):
        """Sleep up to timeout; True if something happened meanwhile."""
        if self.proc is None or self.proc.poll() is not None:     # first call, or bspwm restarted
            self.proc = subprocess.Popen(
                ["bspc", "subscribe", "desktop_focus", "monitor_focus", "node_add", "node_remove",
                 "node_transfer", "node_swap", "node_flag"],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        if not select.select([self.proc.stdout], [], [], timeout)[0]:
            return False
        if not os.read(self.proc.stdout.fileno(), 65536):         # closed: don't spin
            time.sleep(timeout)
        return True

    def close(self):
        if self.proc:
            self.proc.terminate()


class Bars:
    def __init__(self):
        from Xlib import X, display, error
        self.X, self.error = X, error
        self.dpy = display.Display()
        self.root = self.dpy.screen().root

    def windows(self):
        """{bar name: [windows]} for every polybar window."""
        found = {}
        for w in self.root.query_tree().children:
            try:
                m = re.match(r"polybar-([a-z]+)_", w.get_wm_name() or "")
                if "stalonetray" in (w.get_wm_class() or ()):   # the systray drawer
                    found.setdefault("tray", []).append(w)
            except (self.error.XError, UnicodeError, TypeError):
                continue
            if m:
                found.setdefault(m.group(1), []).append(w)
        return found

    def mapped(self, win):
        try:
            return win.get_attributes().map_state == self.X.IsViewable
        except self.error.XError:
            return False

    def msg(self, name, action):
        for pid in run("pgrep", "-f", f"^polybar -q -r {name} ").split():
            run("polybar-msg", "-p", pid, "cmd", action)

    def show(self):
        """Show the bars above the windows; False (nothing done) while the screen is locked."""
        if locked():
            return False
        for name in BARS:
            self.msg(name, "show")
        time.sleep(0.05)
        self.raise_()
        return True

    def hide(self):
        for name in BARS:
            self.msg(name, "hide")
        run(os.path.expanduser("~/.config/polybar/scripts/traytoggle.sh"), "hide")

    def raise_(self):
        if locked():
            return
        found = self.windows()
        for name in BARS:
            for w in found.get(name, []):
                w.configure(stack_mode=self.X.Above)
        for w in self.popups():                 # rofi, menus, notifications stay above the bar
            w.configure(stack_mode=self.X.Above)
        self.dpy.sync()

    def popups(self):
        """Mapped launcher / menu / notification windows (POPUPS), bottom to top."""
        found = []
        for w in self.root.query_tree().children:
            try:
                cls = w.get_wm_class() or ()
            except (self.error.XError, UnicodeError, TypeError):
                continue
            if any(c.lower() in POPUPS for c in cls) and self.mapped(w):
                found.append(w)
        return found

    def hide_stray(self):
        found = self.windows()
        for name in BARS:
            if any(self.mapped(w) for w in found.get(name, [])):
                self.msg(name, "hide")

    def pointer(self):
        p = self.root.query_pointer()
        return p.root_x, p.root_y

    def over_tray(self, x, y):
        """True while the tray drawer is open and the pointer is on or next to it."""
        for w in self.windows().get("tray", []):
            if self.mapped(w):
                g = w.get_geometry()
                if g.x - 8 <= x <= g.x + g.width + 8 and y <= g.y + g.height + 8:
                    return True
        return False


def daemon():
    global BAR_ZONE
    BAR_ZONE = profile_geometry()[0] + 6
    bars = Bars()
    flags = {"stop": False, "pin": False}
    signal.signal(signal.SIGTERM, lambda *_: flags.update(stop=True))
    signal.signal(signal.SIGUSR1, lambda *_: flags.update(pin=not flags["pin"]))

    set_geometry(0, 0, 0, 0)
    bars.hide()
    shown, edge_since, away_since, checked = False, None, None, 0.0
    events, empty = Events(), desktop_empty()
    try:
        while not flags["stop"] and current_mode() == "cockpit":
            now = time.monotonic()
            x, y = bars.pointer()
            if flags["pin"] or empty:
                if not shown:
                    shown = bars.show()
                away_since = None
            elif not shown:
                if y <= 0 and not run("bspc", "query", "-N", "-n", "focused.fullscreen"):
                    edge_since = edge_since or now
                    if now - edge_since >= DWELL:
                        shown, edge_since = bars.show(), None
                else:
                    edge_since = None
            elif y <= BAR_ZONE or bars.over_tray(x, y):
                away_since = None
            else:
                away_since = away_since or now
                if now - away_since >= LINGER:
                    bars.hide()
                    shown, away_since = False, None

            if now - checked >= CHECK:
                checked = now
                empty = desktop_empty()
                if not run("bspc", "query", "-M"):
                    time.sleep(CHECK)           # bspwm restarting
                    continue
                if geometry_drifted():
                    set_geometry(0, 0, 0, 0)
                if shown:
                    bars.raise_()
                else:
                    bars.hide_stray()
            if events.wait(TICK):
                was_empty, empty = empty, desktop_empty()
                if was_empty and not empty and not flags["pin"] and y > BAR_ZONE:
                    bars.hide()                 # don't linger over a window that just appeared
                    shown, away_since = False, None
    finally:
        events.close()
        # in another mode, mode.sh has already set that mode's geometry and panel
        if current_mode() == "cockpit":
            set_geometry(*profile_geometry())
            for name in BARS:
                bars.msg(name, "show")
        try:
            os.remove(PIDFILE)
        except OSError:
            pass


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else "toggle"
    pid = daemon_pid()
    if action == "status":
        print("on" if pid else "off")
    elif action == "pin":
        if pid:
            os.kill(pid, signal.SIGUSR1)
    elif action == "toggle":
        if pid:
            os.kill(pid, signal.SIGTERM)
        elif current_mode() != "cockpit":
            run("notify-send", "-u", "low", "Full area is only available in cockpit mode")
        else:
            subprocess.Popen([os.path.abspath(__file__), "daemon"], start_new_session=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
    elif action == "daemon":
        if pid:
            return
        with open(PIDFILE, "w") as f:
            f.write(str(os.getpid()))
        daemon()
    else:
        sys.exit("usage: fullarea.py toggle|pin|status")


if __name__ == "__main__":
    main()
