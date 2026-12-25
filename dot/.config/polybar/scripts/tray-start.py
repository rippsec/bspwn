#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""(Re)start the systray drawer: stalonetray under the bar, growing left and then into new rows.

Run by polybar/launch.sh as: tray-start.py EDGE TOP FRAME '#frame-colour' '#background' SCREEN_WIDTH
The drawer starts hidden (scripts/traytoggle.sh shows it). stalonetray has no border of its own, so the
bar's frame is set as the X border of its window (bspwm leaves the window alone: rule manage=off).
With a border stalonetray drifts on every resize, so this script stays and puts the window back.
"""
import subprocess
import sys
import time

from Xlib import X, display, error

ICON, SLOT, COLUMNS = 22, 30, 8     # icon size, space per icon, icons per row


def find(dpy):
    for w in dpy.screen().root.query_tree().children:
        try:
            if "stalonetray" in (w.get_wm_class() or ()) and w.get_geometry().width >= SLOT:
                return w
        except (error.XError, UnicodeError, TypeError):
            continue
    return None


def pin(dpy, win, right, top, frame):
    """Keep the outer top-right corner at (right, top) until the window goes away."""
    win.change_attributes(event_mask=X.StructureNotifyMask)
    while True:
        try:
            geo = win.get_geometry()
            x = right - geo.width - 2 * frame
            if (geo.x, geo.y) != (x, top):
                win.configure(x=x, y=top)
            if dpy.next_event().type == X.DestroyNotify:
                return
        except error.XError:
            return


def main():
    edge, top, frame = (int(v) for v in sys.argv[1:4])
    colour, background = sys.argv[4:6]
    screen_width = int(sys.argv[6])
    subprocess.run(["killall", "-q", "-w", "stalonetray"])
    subprocess.run(["bspc", "rule", "-r", "stalonetray"], stderr=subprocess.DEVNULL)
    subprocess.run(["bspc", "rule", "-a", "stalonetray", "manage=off"])
    subprocess.Popen(
        ["stalonetray", "--config", "/dev/null", "--background", background,
         "--icon-size", str(ICON), "--slot-size", str(SLOT), "--kludges", "force_icons_size",
         "--geometry", f"1x1-{edge + 2 * frame}+{top}", "--max-geometry", f"{COLUMNS}x0",
         "--grow-gravity", "NE", "--icon-gravity", "NE",
         "--window-type", "utility", "--window-layer", "top", "--window-strut", "none",
         "--skip-taskbar", "--sticky"],
        start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    dpy = display.Display()
    for _ in range(50):
        time.sleep(0.1)
        win = find(dpy)
        if win:
            break
    else:
        sys.exit("tray-start: no stalonetray window after 5 s")
    if frame:
        win.change_attributes(border_pixel=int(colour[1:], 16))
        win.configure(border_width=frame)
    win.unmap()
    pin(dpy, win, screen_width - edge, top, frame)


if __name__ == "__main__":
    main()
