# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""System tab: one colour for several places. Ticked places follow the role; the others keep their own colour.

Bar, window and terminal colours are handed to their own tabs, so each setting is staged and written in one place only.
"""
from gi.repository import Gtk

import colors
import sketch
import ui

# role -> (title, note, places); the first place gives the role its starting value
ROLES = {
    "line": ("Lines", "Menus, calendar, tray and notifications copy the bar's frame.",
             ("bar.border-color", "windows.FOCUSED_COLOR", "terminal.tmux.line", "terminal.kitty.line")),
    "quiet": ("Quiet lines", "Whatever has no focus.",
              ("windows.NORMAL_COLOR", "windows.ACTIVE_COLOR", "terminal.tmux.quiet", "terminal.kitty.quiet")),
    "background": ("Background", "", ("bar.bg", "windows.BORDER_GAP_COLOR", "terminal.alacritty.background",
                                      "terminal.kitty.background", "dunst.bg", "rofi.bg")),
    "text": ("Text", "", ("bar.fg", "terminal.alacritty.foreground", "terminal.kitty.foreground", "dunst.fg",
                          "rofi.fg")),
    "accent": ("Accent", "", ("bar.accent", "windows.PRESEL_COLOR", "dunst.accent", "rofi.accent")),
}
WIDTHS = ("bar.border-size", "windows.line")
TITLES = {"bar.border-color": "Bar frame", "bar.bg": "Bar", "bar.fg": "Bar", "bar.accent": "Bar",
          "bar.border-size": "Bar frame", "windows.FOCUSED_COLOR": "Focused window",
          "windows.NORMAL_COLOR": "Inactive windows", "windows.ACTIVE_COLOR": "Active, other screen",
          "windows.BORDER_GAP_COLOR": "Window inner gap", "windows.PRESEL_COLOR": "Preselection",
          "windows.line": "Windows", "terminal.tmux.line": "tmux active pane",
          "terminal.tmux.quiet": "tmux panes", "terminal.kitty.line": "kitty active split",
          "terminal.kitty.quiet": "kitty splits", "terminal.kitty.background": "kitty",
          "terminal.kitty.foreground": "kitty", "terminal.alacritty.background": "Alacritty",
          "terminal.alacritty.foreground": "Alacritty"}


class SystemPage:
    def __init__(self, app):
        self.app = app
        self.applied = colors.current()
        self.apps = dict(self.applied)
        self.quiet = False
        self.inputs, self.ticks, self.linked = {}, {}, {}

        sheet = ui.box(vertical=True, spacing=0)
        for role, (title, note, places) in ROLES.items():
            places = [p for p in places if self.get(p) is not None]
            if places:
                field = ui.ColorField(self.get(places[0])[:7], lambda _v, r=role: self._role_changed(r))
                sheet.pack_start(self._row(role, title, note, field, places), False, False, 0)
        places = [p for p in WIDTHS if self.get(p) is not None]
        if places:
            field = ui.Numeric(0, 4, self.get(places[0]), lambda _v: self._role_changed("width"))
            sheet.pack_start(self._row("width", "Line width", "Pixels.", field, places), False, False, 0)
        roles = ui.panel("Roles", "07·A")
        roles.body.pack_start(ui.scrolled(sheet), True, True, 0)
        roles.set_size_request(600, -1)

        self.sketch = sketch.Sketch(app.desktop)
        stage = ui.panel("The whole desktop", "07·B",
                         ui.label("Tick a place to make it follow the role. Untick it to give its own colour back.",
                                  "note", wrap=True, max_width_chars=50))
        stage.body.pack_start(self.sketch, True, True, 0)
        self.widget = ui.box(roles, spacing=12)
        self.widget.pack_start(stage, True, True, 0)
        self.panels = [roles, stage]
        self._relink()

    def _row(self, role, title, note, field, places):
        head = ui.box(ui.label(title, "heading", width_chars=10))
        head.pack_start(field, isinstance(field, ui.Numeric), isinstance(field, ui.Numeric), 0)
        head.pack_end(ui.button("Use everywhere", lambda: self._everywhere(role)), False, False, 0)
        grid = Gtk.Grid(column_spacing=14, row_spacing=2, column_homogeneous=True)
        self.inputs[role], self.ticks[role], self.linked[role] = field, {}, set()
        for i, place in enumerate(places):
            tick = Gtk.CheckButton()
            words = ui.box(spacing=6)
            tick.chip = None
            if role != "width":
                tick.chip = ui._chip(self.get(place)[:7], 14, 14)
                tick.chip.set_valign(Gtk.Align.CENTER)
                words.pack_start(tick.chip, False, False, 0)
            words.pack_start(ui.label(TITLES.get(place) or colors.PLACES[place][0]), False, False, 0)
            tick.add(words)
            tick.connect("toggled", lambda w, r=role, p=place: self._ticked(r, p, w.get_active()))
            self.ticks[role][place] = tick
            grid.attach(tick, i % 3, i // 3, 1, 1)
        block = ui.box(head, vertical=True, spacing=6, margin_bottom=6)
        if note:
            block.pack_start(ui.label(note, "note"), False, False, 0)
        block.pack_start(grid, False, False, 0)
        return ui.add_class(block, "strip")

    # ---- places
    def _split(self, place):
        owner, key = place.split(".", 1)
        return (self.app.page(owner), key) if owner in ("bar", "windows", "terminal") else (None, place)

    def get(self, place):
        page, key = self._split(place)
        return page.values().get(key) if page else self.apps.get(key)

    def _was(self, place):
        page, key = self._split(place)
        return page.applied[key] if page else self.applied[key]

    def _put(self, wanted):
        """Hand {place: value} to the tabs that own them and keep the rest here."""
        owners = {}
        for place, value in wanted.items():
            page, key = self._split(place)
            if page is None:
                self.apps[key] = value
                continue
            if key == "bg":  # the role has no opacity: keep the bar's own
                value += self.get(place)[7:]
            owners.setdefault(page, {})[key] = value
        for page, values in owners.items():
            page.set(values)
        self._stage()
        self._refresh()

    # ---- roles
    def _role_changed(self, role):
        self._put({place: self.inputs[role].get() for place in self.linked[role]})

    def _ticked(self, role, place, active):
        if self.quiet:
            return
        if active:
            self.linked[role].add(place)
            self._put({place: self.inputs[role].get()})
        else:
            self.linked[role].discard(place)
            was = self._was(place)
            self._put({place: was[:7] if place == "bar.bg" else was})

    def _everywhere(self, role):
        self.linked[role] = set(self.ticks[role])
        self._role_changed(role)

    def _same(self, role, place):
        value = self.get(place)
        return (value if role == "width" else value[:7]) == self.inputs[role].get()

    def _relink(self):
        """Start from what is set now: a place follows its role when it already has its value."""
        for role, ticks in self.ticks.items():
            value = self.get(next(iter(ticks)))
            self.inputs[role].set(value if role == "width" else value[:7])
            self.linked[role] = {place for place in ticks if self._same(role, place)}
        self._refresh()

    def _refresh(self):
        self.quiet = True
        for role, ticks in self.ticks.items():
            for place, tick in ticks.items():
                tick.set_active(place in self.linked[role])
                if tick.chip:
                    tick.chip.color = self.get(place)[:7]
                    tick.chip.queue_draw()
        self.quiet = False
        self.sketch.queue_draw()

    def on_show(self):
        """A place edited in its own tab since then no longer follows its role."""
        for role, places in self.linked.items():
            self.linked[role] = {place for place in places if self._same(role, place)}
        self._refresh()

    # ---- staging of the apps without a tab
    def differences(self):
        return {place: value for place, value in self.apps.items() if value != self.applied[place]}

    def _stage(self):
        found = self.differences()
        if found:
            names = sorted({place.split(".")[0] for place in found})
            self.app.staged.put("colors", f"colours ({', '.join(names)})", self.commit, self.revert)
        else:
            self.app.staged.drop("colors")

    def commit(self):
        message = colors.apply(self.differences())
        self.applied = dict(self.apps)
        return message

    def revert(self):
        self.apps = dict(self.applied)

    def reverted(self):
        """Every tab is back to what is applied: read the roles again."""
        self._relink()
