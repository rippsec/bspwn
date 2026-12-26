# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Terminal tab: colours of kitty, Alacritty, xterm, GNOME Terminal and tmux. `themer tui` edits the same values."""
from gi.repository import Gtk, Pango, PangoCairo

import terminal
import ui


class Session(Gtk.DrawingArea):
    """The made-up session of terminal.sample(), drawn cell by cell."""

    def __init__(self, content):
        super().__init__(hexpand=True, vexpand=True)
        self.set_size_request(420, 300)
        self.content = content
        self.connect("draw", self._draw)

    def _draw(self, widget, cr):
        width, height = widget.get_allocated_width(), widget.get_allocated_height()
        back, lines = self.content()
        cr.set_source_rgba(*ui.rgba_of(back))
        cr.paint()
        layout = PangoCairo.create_layout(cr)
        desc = Pango.FontDescription("IBM Plex Mono")
        size = max(9, min(15, (height - 24) / len(lines) / 1.5))
        desc.set_absolute_size(size * Pango.SCALE)
        layout.set_font_description(desc)
        layout.set_text("0" * 100, -1)
        cell, row = layout.get_pixel_size()[0] / 100, size * 1.5
        for i, line in enumerate(lines):
            x, y = 12.0, 12 + i * row
            for text, color, behind in line:
                text = text[:max(0, int((width - 12 - x) / cell) + 1)]
                if behind:
                    cr.set_source_rgba(*ui.rgba_of(behind))
                    cr.rectangle(x, y, min(len(text) * cell, width - 12 - x), row)
                    cr.fill()
                cr.save()
                cr.rectangle(0, y, width - 12, row)
                cr.clip()
                layout.set_text(text, -1)
                cr.set_source_rgba(*ui.rgba_of(color))
                cr.move_to(x, y + (row - layout.get_pixel_size()[1]) / 2)
                PangoCairo.show_layout(cr, layout)
                cr.restore()
                x += len(text) * cell


class TerminalPage:
    def __init__(self, app):
        self.app = app
        self.written = terminal.current()
        self.now = dict(self.written)
        self.theme = terminal.follows_theme()
        self.targets = terminal.available(self.now)
        if not self.targets:
            raise ValueError("no terminal or tmux colours found")
        self.target = self.targets[0]
        self.fields = {}

        titles = {"all": "All", **terminal.TARGETS}
        self.choice = ui.Segmented([(t, titles[t]) for t in self.targets], self.target, self.choose)
        self.sheets = Gtk.Stack(vhomogeneous=False)
        shared = ui.box(vertical=True, spacing=6)
        for role, title in terminal.BASE.items():
            shared.pack_start(self._row("terminal", role, title), False, False, 0)
        grid = Gtk.Grid(column_spacing=6, row_spacing=4)
        for column, words in ((1, "NORMAL"), (2, "BRIGHT")):
            grid.attach(ui.label(words, "eyebrow"), column, 0, 1, 1)
        for i, name in enumerate(terminal.HUES):
            grid.attach(ui.label(name, width_chars=9), 0, i + 1, 1, 1)
            for column in (0, 1):
                field = self._field("terminal", f"color{i + 8 * column}")
                field.set_hexpand(True)
                grid.attach(field, column + 1, i + 1, 1, 1)
        shared.pack_start(grid, False, False, 4)
        self.kitty = ui.box(vertical=True, spacing=6)
        for role, title in terminal.KITTY.items():
            self.kitty.pack_start(self._row("terminal", role, title), False, False, 0)
        self.kitty.show_all()
        self.kitty.set_no_show_all(True)
        shared.pack_start(self.kitty, False, False, 0)
        self.sheets.add_named(shared, "terminal")
        tmux = ui.box(vertical=True, spacing=6)
        for role, title in terminal.TMUX.items():
            tmux.pack_start(self._row("tmux", role, title), False, False, 0)
        self.sheets.add_named(tmux, "tmux")
        for sheet in (shared, tmux):
            sheet.show_all()

        colors = ui.panel("Colours", "08·A", self.choice)
        colors.body.pack_start(ui.scrolled(self.sheets), True, True, 0)
        colors.set_size_request(430, -1)
        colors.set_hexpand(False)  # the palette grid would claim a share of the free width
        self.session = Session(self._content)
        self.note = ui.label("", "note", wrap=True, max_width_chars=60)
        self.matching = ui.button("Match all terminals", self.match)
        foot = ui.box(self.note)
        foot.pack_end(self.matching, False, False, 0)
        stage = ui.panel("Session", "08·B")
        stage.body.pack_start(self.session, True, True, 0)
        stage.body.pack_start(foot, False, False, 0)
        self.widget = ui.box(colors, spacing=12)
        self.widget.pack_start(stage, True, True, 0)
        self.panels = [colors, stage]
        self._refresh()

    def _row(self, sheet, role, title):
        row = ui.box(ui.label(title, width_chars=20))
        row.pack_start(self._field(sheet, role), True, True, 0)
        return row

    def _field(self, sheet, role):
        self.fields[sheet, role] = ui.ColorField("#808080", lambda value: self._edit(role, value))
        return self.fields[sheet, role]

    def _content(self):
        term = self.target if self.target not in ("all", "tmux") else self.targets[min(1, len(self.targets) - 1)]
        values = self.values()
        return values.get(f"{term}.background", "#000000"), terminal.sample(self.now, self.target)

    # ---- values, for the other tabs always as #rrggbb
    def values(self):
        return {key: terminal.shown(self.now, key) for key in self.now}

    @property
    def applied(self):
        return {key: terminal.shown(self.written, key) for key in self.written}

    def set(self, values):
        """Take over some values, as if they had been picked here."""
        was = self.applied
        for key, color in values.items():
            if color == was[key]:
                self.now[key] = self.written[key]  # tmux gets the name back that it had
            elif color != terminal.shown(self.now, key):
                self.now[key] = color
        self._changed()

    def _edit(self, role, color):
        self.set({key: color for key in terminal.keys(self.now, self.target, role)})

    def choose(self, target):
        self.target = target
        self._refresh()

    def match(self):
        source = self.target if self.target != "all" else self.targets[1]
        self.now = terminal.match(self.now, source)
        self._changed()

    # ---- window
    def on_show(self):
        self._refresh()

    def _refresh(self):
        sheet = "tmux" if self.target == "tmux" else "terminal"
        self.sheets.set_visible_child_name(sheet)
        self.kitty.set_visible(self.target == "kitty")
        for (owner, role), field in self.fields.items():
            found = terminal.keys(self.now, self.target, role) if owner == sheet else []
            field.set_sensitive(bool(found))
            if found:
                color = terminal.shown(self.now, found[0])
                if color != field.get():
                    field.set(color)
        many = [t for t in self.targets if t not in ("all", "tmux")]
        differ = len(terminal.differing(self.now))
        self.matching.set_visible(self.target != "tmux" and len(many) > 1)
        self.matching.set_sensitive(bool(differ))
        source = terminal.TARGETS[self.target if self.target != "all" else self.targets[1]]
        self.matching.set_tooltip_text(f"Every terminal takes over the colours of {source}")
        if self.target == "gnome" and self.theme:
            note = "GNOME Terminal follows the desktop theme until a colour is applied here."
        elif self.target == "tmux":
            note = "Last bars: prefix pressed, then a message."
        elif self.target == "all" and differ:
            note = f"{differ} colours differ between the terminals. {source}'s are shown; a change goes to all."
        else:
            note = "xterm shows new colours in new windows." if self.target == "xterm" else ""
        self.note.set_text(note)
        self.session.queue_draw()

    def differences(self):
        return {key: color for key, color in self.now.items() if color != self.written[key]}

    def _changed(self):
        self._refresh()
        found = self.differences()
        if found:
            names = [title for t, title in terminal.TARGETS.items() if any(key.startswith(f"{t}.") for key in found)]
            self.app.staged.put("terminal", f"terminal colours ({', '.join(names)})", self.commit, self.revert)
        else:
            self.app.staged.drop("terminal")

    def commit(self):
        message = terminal.apply(self.differences())
        self.written = terminal.current()
        self.now, self.theme = dict(self.written), terminal.follows_theme()
        self._refresh()
        return message

    def revert(self):
        self.now = dict(self.written)
        self._refresh()
