#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Desktop and window overview with previews (super+Tab, alt+Tab).

Hold the modifier and press Tab to step through windows (most recently used first), release it to
switch; a quick tap goes back to the previous window. Arrows move between desktops, 1-9/0 jump to
one, Enter selects, Escape cancels, left click switches, middle click closes a window.

Without a compositor only visible windows have pixels, so the daemon keeps a small copy of each
window while it is on screen (in memory only, never written to disk; covered windows are skipped,
so nothing is taken of the lock screen). A window not seen yet shows its icon and name.

Usage: overview.py daemon                              start (replaces a running one)
       overview.py show [super|alt] [next|prev] [--stay]   open; --stay ignores the modifier
"""
import json
import math
import os
import socket
import subprocess
import sys
import time

RUNTIME = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
SOCK = os.path.join(RUNTIME, "bspwn-overview.sock")

CAPTURE_EVERY = 2       # seconds between preview refreshes of the windows on screen
THUMB_WIDTH = 640       # stored preview width in pixels
MODIFIERS = {"super": 1 << 6, "alt": 1 << 3}     # X masks Mod4, Mod1

BG = (0.067, 0.071, 0.078)
CARD = (0.102, 0.106, 0.118)
TILE = (0.149, 0.153, 0.169)
LINE = (0.333, 0.341, 0.369)
FG = (0.902, 0.890, 0.867)
DIM = (0.60, 0.59, 0.57)


def send(message):
    try:
        with socket.socket(socket.AF_UNIX) as s:
            s.connect(SOCK)
            s.sendall(message.encode())
        return True
    except OSError:
        return False


def start_daemon():
    subprocess.Popen([os.path.abspath(__file__), "daemon"], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def client(args):
    message = " ".join(["show"] + args)
    if send(message):
        return
    start_daemon()
    for _ in range(40):
        time.sleep(0.05)
        if send(message):
            return
    sys.exit("overview: the daemon did not start")


def bspc(*args):
    return subprocess.run(("bspc",) + args, capture_output=True, text=True).stdout.strip()


def daemon():
    import cairo
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo
    from Xlib import X, display, error

    GLib.set_prgname("bspwn-overview")
    dpy = display.Display()
    xroot = dpy.screen().root
    net_name = dpy.intern_atom("_NET_WM_NAME")

    thumbs = {}         # window id -> pixbuf
    mru = []            # window ids, most recently focused first

    def remember(win):
        if win in mru:
            mru.remove(win)
        mru.insert(0, win)

    def state():
        try:
            return json.loads(bspc("wm", "-d"))
        except ValueError:
            return None

    def leaves(node):
        if not node:
            return
        if node.get("client"):
            yield node
        yield from leaves(node.get("firstChild"))
        yield from leaves(node.get("secondChild"))

    def title(win):
        try:
            w = dpy.create_resource_object("window", win)
            prop = w.get_full_property(net_name, 0)
            name = prop.value if prop else w.get_wm_name()
            return name.decode("utf-8", "replace") if isinstance(name, bytes) else (name or "")
        except error.XError:
            return ""

    # ── previews ────────────────────────────────────────────

    def on_screen():
        """[(window id, x, y, w, h)] bottom to top: every mapped, drawable top-level window."""
        found = []
        for w in xroot.query_tree().children:
            try:
                a = w.get_attributes()
                if a.map_state != X.IsViewable or a.win_class == X.InputOnly:
                    continue
                g = w.get_geometry()
                found.append((w.id, g.x, g.y, g.width + 2 * g.border_width, g.height + 2 * g.border_width))
            except error.XError:
                continue
        return found

    def capture():
        data = state()
        if not data or view.get_visible():
            return True
        clients = set()
        for m in data["monitors"]:
            for d in m["desktops"]:
                clients.update(n["id"] for n in leaves(d.get("root")))
        for gone in set(thumbs) - clients:
            del thumbs[gone]
        stack = on_screen()
        screen = Gdk.get_default_root_window()
        sw, sh = screen.get_width(), screen.get_height()
        shot = None
        for i, (win, x, y, w, h) in enumerate(stack):
            if win not in clients:
                continue
            x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, sw), min(y + h, sh)
            if x1 - x0 < 32 or y1 - y0 < 32:
                continue
            # skip a window something else covers (a small notification is tolerated)
            covered = sum(max(0, min(x1, ox + ow) - max(x0, ox)) * max(0, min(y1, oy + oh) - max(y0, oy))
                          for _, ox, oy, ow, oh in stack[i + 1:])
            if covered > 0.08 * (x1 - x0) * (y1 - y0):
                continue
            shot = shot or Gdk.pixbuf_get_from_window(screen, 0, 0, sw, sh)
            if not shot:
                break
            part = shot.new_subpixbuf(x0, y0, x1 - x0, y1 - y0)
            tw = min(THUMB_WIDTH, x1 - x0)
            thumbs[win] = part.scale_simple(tw, max(1, (y1 - y0) * tw // (x1 - x0)), 2)  # bilinear
        return True

    # ── the overlay ─────────────────────────────────────────

    icons = {}

    def icon(cls, size):
        if (cls, size) not in icons:
            theme = Gtk.IconTheme.get_default()
            pix = None
            for name in (cls, cls.lower(), cls.lower().split("-")[0], "application-x-executable"):
                try:
                    pix = theme.load_icon(name, size, Gtk.IconLookupFlags.FORCE_SIZE)
                except GLib.Error:
                    continue
                if pix:
                    break
            icons[cls, size] = pix
        return icons[cls, size]

    class View(Gtk.Window):
        def __init__(self):
            super().__init__(type=Gtk.WindowType.POPUP)
            self.set_app_paintable(True)
            self.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_PRESS_MASK
                            | Gdk.EventMask.KEY_PRESS_MASK)
            self.connect("draw", self.draw)
            self.connect("key-press-event", self.key)
            self.connect("motion-notify-event", self.motion)
            self.connect("button-press-event", self.click)
            self.cards = []         # one per shown desktop
            self.order = []         # selectable (desktop id, window id or None), Tab order
            self.sel = 0
            self.hit = []           # (x, y, w, h, item) filled by draw()
            self.watch = 0

        def load(self):
            data = state()
            if not data:
                return False
            self.data = data
            focused_mon = data["focusedMonitorId"]
            self.cards, self.names = [], {}
            for m in data["monitors"]:
                if m["id"] == focused_mon:
                    self.geo = m["rectangle"]
                for d in m["desktops"]:
                    self.names[d["name"]] = d["id"]
                    nodes = list(leaves(d.get("root")))
                    current = m["id"] == focused_mon and d["id"] == m["focusedDesktopId"]
                    if current:
                        self.current = (d["id"], d.get("focusedNodeId") if nodes else None)
                    if not nodes and not current:
                        continue
                    wins = []
                    for n in nodes:
                        c = n["client"]
                        if c["state"] == "floating":
                            r = c["floatingRectangle"]
                        elif c["state"] == "fullscreen":
                            r = m["rectangle"]
                        else:
                            r = c["tiledRectangle"]
                        wins.append({"id": n["id"], "cls": c["className"], "title": title(n["id"]),
                                     "rect": r, "float": c["state"] in ("floating", "fullscreen"),
                                     "hidden": n.get("hidden", False)})
                    wins.sort(key=lambda w: w["float"])
                    if d["layout"] == "monocle" and len(wins) > 1:     # stacked: show side by side
                        cols = math.ceil(math.sqrt(len(wins)))
                        rows = math.ceil(len(wins) / cols)
                        area = m["rectangle"]
                        for i, w in enumerate(wins):
                            w["rect"] = {"x": area["x"] + area["width"] * (i % cols) // cols,
                                         "y": area["y"] + area["height"] * (i // cols) // rows,
                                         "width": area["width"] // cols, "height": area["height"] // rows}
                    self.cards.append({"id": d["id"], "name": d["name"], "area": m["rectangle"], "wins": wins,
                                       "current": current})
            items = [(c["id"], w["id"]) for c in self.cards for w in c["wins"]]
            rank = {win: i for i, win in enumerate(mru)}
            items.sort(key=lambda it: (it != self.current, rank.get(it[1], len(rank))))
            if self.current[1] is None:
                items.insert(0, self.current)
            self.order = items
            return True

        def open(self, modifier, step, stay):
            if self.get_visible():
                self.step(step)
                return
            capture()
            if not self.load() or not self.order:
                return
            self.mask = MODIFIERS.get(modifier, MODIFIERS["super"])
            self.stay = stay
            self.sel = step % len(self.order)
            if not stay and not self.held():     # tapped and already released
                self.activate(self.order[self.sel])
                return
            g = self.geo
            self.move(g["x"], g["y"])
            self.resize(g["width"], g["height"])
            self.show_all()
            self.grab(50)
            self.watch = GLib.timeout_add(30, self.check_release)

        def held(self):
            return bool(xroot.query_pointer().mask & self.mask)

        def grab(self, tries):
            # sxhkd holds the keyboard until Tab is released, so retry for a moment
            if not self.get_visible():
                return False
            seat = Gdk.Display.get_default().get_default_seat()
            status = seat.grab(self.get_window(), Gdk.SeatCapabilities.ALL, True, None, None, None)
            if status != Gdk.GrabStatus.SUCCESS:
                if tries:
                    GLib.timeout_add(20, self.grab, tries - 1)
                else:
                    self.close_view()
            return False

        def check_release(self):
            if not self.stay and not self.held():
                self.watch = 0
                self.activate(self.order[self.sel])
                return False
            return True

        def close_view(self):
            if self.watch:
                GLib.source_remove(self.watch)
                self.watch = 0
            Gdk.Display.get_default().get_default_seat().ungrab()
            self.hide()
            Gdk.Display.get_default().flush()

        def activate(self, item):
            self.close_view()
            desktop, win = item
            if win is None:
                bspc("desktop", "-f", str(desktop))
            else:
                bspc("node", str(win), "-g", "hidden=off")
                bspc("node", str(win), "-f")
                remember(win)

        def step(self, by):
            if self.order:
                self.sel = (self.sel + by) % len(self.order)
                self.queue_draw()

        def move_desktop(self, by):
            here = next((i for i, c in enumerate(self.cards) if c["id"] == self.order[self.sel][0]), 0)
            card = self.cards[(here + by) % len(self.cards)]
            for i, (desktop, _) in enumerate(self.order):     # its most recently used window
                if desktop == card["id"]:
                    self.sel = i
                    self.queue_draw()
                    break

        def key(self, _, ev):
            name = Gdk.keyval_name(ev.keyval) or ""
            if name == "Escape":
                self.close_view()
            elif name in ("Return", "KP_Enter", "space"):
                self.activate(self.order[self.sel])
            elif name in ("Tab", "ISO_Left_Tab"):
                self.step(-1 if name == "ISO_Left_Tab" or ev.state & Gdk.ModifierType.SHIFT_MASK else 1)
            elif name in ("Right", "l"):
                self.move_desktop(1)
            elif name in ("Left", "h"):
                self.move_desktop(-1)
            elif name in ("Down", "j"):
                self.move_desktop(self.cols)
            elif name in ("Up", "k"):
                self.move_desktop(-self.cols)
            else:
                # the digit keys by position, so that Shift and the layout do not matter
                digit = ev.hardware_keycode - 9
                if 1 <= digit <= 10:
                    want = str(digit % 10)
                    if want in self.names:
                        card = next((c for c in self.cards if c["name"] == want), None)
                        last = next((i for i in self.order if card and i[0] == card["id"]), None)
                        self.activate(last or (self.names[want], None))
            return True

        def item_at(self, x, y):
            for hx, hy, hw, hh, item in reversed(self.hit):
                if hx <= x < hx + hw and hy <= y < hy + hh:
                    return item
            return None

        def motion(self, _, ev):
            item = self.item_at(ev.x, ev.y)
            if item in self.order and self.order.index(item) != self.sel:
                self.sel = self.order.index(item)
                self.queue_draw()

        def click(self, _, ev):
            item = self.item_at(ev.x, ev.y)
            if ev.button == 1:
                if item:
                    self.activate(item)
                else:
                    self.close_view()
            elif ev.button == 2 and item and item[1] is not None:
                bspc("node", str(item[1]), "-c")
                GLib.timeout_add(250, self.reload)

        def reload(self):
            if self.get_visible() and self.load():
                self.sel = min(self.sel, len(self.order) - 1)
                self.queue_draw()
            return False

        def text(self, cr, string, x, y, width, size, colour, bold=False):
            layout = PangoCairo.create_layout(cr)
            font = Pango.FontDescription("Sans")
            font.set_absolute_size(size * Pango.SCALE)
            font.set_weight(Pango.Weight.BOLD if bold else Pango.Weight.NORMAL)
            layout.set_font_description(font)
            layout.set_width(int(width) * Pango.SCALE)
            layout.set_ellipsize(Pango.EllipsizeMode.END)
            layout.set_alignment(Pango.Alignment.CENTER)
            layout.set_text(string.replace("\n", " "), -1)
            cr.set_source_rgb(*colour)
            cr.move_to(x, y)
            PangoCairo.show_layout(cr, layout)

        def draw(self, _, cr):
            W, H = self.geo["width"], self.geo["height"]
            cr.set_source_rgb(*BG)
            cr.paint()
            self.hit = []
            n = len(self.cards)
            self.cols = n if n <= 3 else math.ceil(math.sqrt(n))
            rows = math.ceil(n / self.cols)
            gap, label, footer = 28, 26, 70
            aspect = W / H
            cw = min((W - gap * (self.cols + 1)) / self.cols,
                     ((H - footer - gap * (rows + 1)) / rows - label) * aspect)
            ch = cw / aspect
            top = (H - footer - rows * (ch + label) - (rows - 1) * gap) / 2
            selected = self.order[self.sel]
            caption = ""
            for i, card in enumerate(self.cards):
                row = i // self.cols
                in_row = min(self.cols, n - row * self.cols)
                x = (W - in_row * cw - (in_row - 1) * gap) / 2 + (i % self.cols) * (cw + gap)
                y = top + row * (ch + label + gap)
                chosen = card["id"] == selected[0]
                self.text(cr, "Desktop " + card["name"], x, y, cw, 15, FG if chosen else DIM, chosen)
                y += label
                cr.set_source_rgb(*CARD)
                cr.rectangle(x, y, cw, ch)
                cr.fill_preserve()
                cr.set_source_rgb(*(FG if chosen else LINE))
                cr.set_line_width(2 if chosen else 1)
                cr.stroke()
                self.hit.append((x, y - label, cw, ch + label, next(
                    (it for it in self.order if it[0] == card["id"]), (card["id"], None))))
                if not card["wins"]:
                    self.text(cr, "empty", x, y + ch / 2 - 9, cw, 13, DIM)
                    caption = caption or ("Empty desktop" if chosen else "")
                area = card["area"]
                scale = cw / area["width"]
                for w in card["wins"]:
                    r = w["rect"]
                    wx = x + max(0, r["x"] - area["x"]) * scale + 3
                    wy = y + max(0, r["y"] - area["y"]) * scale + 3
                    ww = max(8, min(r["width"] * scale, x + cw - wx + 3) - 6)
                    wh = max(8, min(r["height"] * scale, y + ch - wy + 3) - 6)
                    item = (card["id"], w["id"])
                    self.hit.append((wx, wy, ww, wh, item))
                    pix = thumbs.get(w["id"])
                    cr.save()
                    cr.rectangle(wx, wy, ww, wh)
                    cr.clip()
                    cr.set_source_rgb(*TILE)
                    cr.paint()
                    if pix:
                        cr.translate(wx, wy)
                        cr.scale(ww / pix.get_width(), wh / pix.get_height())
                        Gdk.cairo_set_source_pixbuf(cr, pix, 0, 0)
                        cr.get_source().set_filter(cairo.FILTER_GOOD)
                        cr.paint()
                    cr.restore()
                    size = int(min(48 if not pix else 24, ww / 2, wh / 2))
                    badge = icon(w["cls"], size) if size >= 8 else None
                    if badge:
                        bx = wx + (ww - size) / 2 if not pix else wx + 4
                        by = wy + (wh - size) / 2 - 8 if not pix else wy + wh - size - 4
                        Gdk.cairo_set_source_pixbuf(cr, badge, bx, max(wy, by))
                        cr.paint()
                    if not pix and wh > size + 30:
                        self.text(cr, w["cls"], wx + 4, wy + (wh + size) / 2 - 4, ww - 8, 12, FG)
                    on = item == selected
                    cr.rectangle(wx, wy, ww, wh)
                    cr.set_source_rgb(*(FG if on else LINE))
                    cr.set_line_width(4 if on else 1)
                    cr.stroke()
                    if on:
                        caption = w["title"] or w["cls"]
            self.text(cr, caption, W * 0.1, H - footer + 8, W * 0.8, 17, FG, True)
            self.text(cr, "Tab windows · arrows desktops · 1-9 jump · Enter switch · middle click close · Esc cancel",
                      0, H - 28, W, 12, DIM)
            return True

    view = View()

    # ── socket, events, main loop ───────────────────────────

    send("quit")                    # replace a running daemon
    time.sleep(0.1)
    try:
        os.remove(SOCK)
    except OSError:
        pass
    server = socket.socket(socket.AF_UNIX)
    server.bind(SOCK)
    server.listen(4)

    def on_request(*_):
        conn, _addr = server.accept()
        with conn:
            conn.settimeout(0.5)
            try:
                words = conn.recv(256).decode().split()
            except (OSError, UnicodeError):
                return True
        if words[:1] == ["quit"]:
            Gtk.main_quit()
        elif words[:1] == ["show"]:
            modifier = "alt" if "alt" in words else "super"
            view.open(modifier, -1 if "prev" in words else 1, "--stay" in words)
        return True

    events = subprocess.Popen(["bspc", "subscribe", "node_focus"], stdout=subprocess.PIPE)

    def on_focus(*_):
        data = os.read(events.stdout.fileno(), 4096)
        if not data:                # bspwm is gone; `bspwm/start` launches a new daemon after a restart
            Gtk.main_quit()
            return False
        for line in data.decode().splitlines():
            parts = line.split()
            if len(parts) == 4:
                remember(int(parts[3], 16))
        GLib.timeout_add(400, lambda: capture() and False)
        return True

    GLib.io_add_watch(server.fileno(), GLib.IO_IN, on_request)
    GLib.io_add_watch(events.stdout.fileno(), GLib.IO_IN | GLib.IO_HUP, on_focus)
    GLib.timeout_add_seconds(CAPTURE_EVERY, capture)
    capture()
    try:
        Gtk.main()
    finally:
        events.terminate()


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else "show"
    if action == "daemon":
        daemon()
    elif action == "show":
        client(sys.argv[2:])
    else:
        sys.exit("usage: overview.py daemon | show [super|alt] [next|prev] [--stay]")


if __name__ == "__main__":
    main()
