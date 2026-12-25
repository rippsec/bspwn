# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Themes tab: GTK themes, icon themes and saved pairs, previewed on a mock desktop."""
import hashlib
import os
import subprocess
import sys
from pathlib import Path

from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango

import palette
import store
import ui
import wallpaper

HERE = Path(__file__).resolve().parent
CACHE = Path.home() / ".cache/bspwn/themer"
ICONS = ("user-home", "folder", "text-x-generic", "image-x-generic", "utilities-terminal", "web-browser",
         "system-file-manager", "preferences-system", "user-trash")


class MockDesktop(Gtk.DrawingArea):
    """Wallpaper, bar, a window of the chosen GTK theme, a notification, a terminal and desktop icons."""

    W, H = 800, 480

    def __init__(self):
        super().__init__(hexpand=True, vexpand=True)
        self.set_size_request(440, 264)
        self.specimen = self.wall = None
        self.icons = []
        self.note = ""
        self.connect("draw", self._draw)

    def reload_wallpaper(self):
        try:
            self.wall = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(wallpaper.current()), self.W, -1, True)
        except GLib.Error:
            self.wall = None

    def set_icons(self, name):
        theme = Gtk.IconTheme()
        theme.set_custom_theme(name)
        self.icons = []
        for icon in ICONS:
            try:
                self.icons.append(theme.load_icon(icon, 40, Gtk.IconLookupFlags.FORCE_SIZE))
            except GLib.Error:
                continue
        self.queue_draw()

    def _text(self, cr, x, y, text, color, size=12, font="IBM Plex Mono"):
        from gi.repository import PangoCairo
        layout = PangoCairo.create_layout(cr)
        desc = Pango.FontDescription(font)
        desc.set_absolute_size(size * Pango.SCALE)
        layout.set_font_description(desc)
        layout.set_text(text, -1)
        cr.set_source_rgba(*ui.rgba_of(color))
        cr.move_to(x, y)
        PangoCairo.show_layout(cr, layout)

    def _block(self, cr, x, y, w, h, color, frame=None):
        cr.rectangle(x, y, w, h)
        cr.set_source_rgba(*ui.rgba_of(color))
        cr.fill()
        if frame:
            cr.rectangle(x + 0.5, y + 0.5, w - 1, h - 1)
            cr.set_source_rgba(*ui.rgba_of(frame))
            cr.set_line_width(1)
            cr.stroke()

    def _draw(self, widget, cr):
        width, height = widget.get_allocated_width(), widget.get_allocated_height()
        scale = min(width / self.W, height / self.H)
        cr.translate((width - self.W * scale) / 2, (height - self.H * scale) / 2)
        cr.scale(scale, scale)
        cr.rectangle(0, 0, self.W, self.H)
        cr.clip()
        bar, term = palette.polybar(), palette.terminal()
        bg, fg = bar.get("bg-solid", "#111214"), bar.get("fg", "#d8dee9")
        self._block(cr, 0, 0, self.W, self.H, "#1b1c1e")
        if self.wall:
            Gdk.cairo_set_source_pixbuf(cr, self.wall, 0, (self.H - self.wall.get_height()) / 2)
            cr.paint()
        for x, w in ((8, 290), (336, 128), (502, 290)):
            self._block(cr, x, 8, w, 22, bg, "#000000")
        self._text(cr, 18, 12, "四  1 2 3 4 5", fg, 11)
        self._text(cr, 372, 12, "10:45", fg, 11)
        self._text(cr, 640, 12, "vol 40%  bat 82%", bar.get("fg-dim", fg), 11)
        for i, icon in enumerate(self.icons[:6]):
            Gdk.cairo_set_source_pixbuf(cr, icon, 16, 46 + i * 52)
            cr.paint()
        if self.specimen:
            x, y = 78, 52
            self._block(cr, x - 2, y - 2, self.specimen.get_width() + 4, self.specimen.get_height() + 4,
                        "#e06c75")
            Gdk.cairo_set_source_pixbuf(cr, self.specimen, x, y)
            cr.paint()
        else:
            self._text(cr, 190, 180, self.note or "rendering widgets…", fg, 13)
        self._block(cr, 572, 44, 220, 68, "#222428", "#61afef")
        self._text(cr, 584, 52, "Notification", "#d8dee9", 12, "IBM Plex Mono Bold")
        self._text(cr, 584, 72, "Theme preview ready", "#9aa3b2", 11)
        self._text(cr, 584, 90, "themer · now", "#9aa3b2", 10)
        tbg = term.get("background", "#1b1d21")
        self._block(cr, 476, 326, 314, 146, tbg, "#808080")
        tfg = term.get("foreground", "#d0cdc6")
        self._text(cr, 488, 334, "~ $ ls", tfg)
        self._text(cr, 488, 354, "docs/  scripts/", term.get("color4", tfg))
        self._text(cr, 488, 372, "install.sh", term.get("color2", tfg))
        self._text(cr, 488, 390, "notes.md  LICENSE", tfg)
        for i in range(16):
            self._block(cr, 488 + (i % 8) * 24, 420 + (i // 8) * 22, 20, 18, term.get(f"color{i}", "#000000"))
        for i, icon in enumerate(self.icons[6:]):
            Gdk.cairo_set_source_pixbuf(cr, icon, 90 + i * 56, 380)
            cr.paint()


class ThemesPage:
    def __init__(self, app, themer):
        self.app, self.themer = app, themer
        self.paths = {"gtk": self._paths(themer.GTK_DIRS), "icons": self._paths(themer.ICON_DIRS)}
        self.names = {"gtk": themer.discover_gtk(), "icons": themer.discover_icons()}
        gtk, icons = themer.current()
        self.applied = {"gtk": gtk, "icons": icons}
        self.chosen = dict(self.applied)
        self.kind = "gtk"
        self.jobs = {}
        self.filling = False

        self.tabs = ui.Segmented((("gtk", "GTK"), ("icons", "Icons"), ("presets", "Presets")), "gtk",
                                 self._switch, vertical=True)
        self.tabs.set_valign(Gtk.Align.START)
        self.search = Gtk.SearchEntry(placeholder_text="Search themes")
        self.search.connect("search-changed", lambda *_: self.fill())
        self.filter = ui.Segmented((("all", "All"), ("dark", "Dark"), ("light", "Light"), ("mine", "Mine")),
                                   "all", lambda _k: self.fill())
        self.rows = Gtk.ListBox()
        self.rows.connect("row-selected", self._selected)
        self.count = ui.label("", "readout")
        self.preset_name = Gtk.Entry(placeholder_text="Preset name", width_chars=10)
        save = ui.button("Save pair", self.save_preset)
        preset_row = ui.box()
        preset_row.pack_start(self.preset_name, True, True, 0)
        preset_row.pack_start(save, False, False, 0)
        column = ui.box(self.search, self.filter, vertical=True, spacing=6)
        column.pack_start(ui.scrolled(self.rows), True, True, 0)
        column.pack_start(self.count, False, False, 0)
        column.pack_start(preset_row, False, False, 0)
        picker = ui.box(self.tabs, spacing=8)
        picker.pack_start(column, True, True, 0)
        catalogue = ui.panel("Catalogue", "01·A")
        catalogue.body.pack_start(picker, True, True, 0)
        catalogue.set_size_request(390, -1)

        self.mock = MockDesktop()
        self.title = ui.label("", "heading", ellipsize=Pango.EllipsizeMode.END)
        self.meta = ui.label("", "readout", ellipsize=Pango.EllipsizeMode.END)
        stage = ui.panel("Proof sheet", "01·B", self.title, self.meta)
        stage.body.pack_start(self.mock, True, True, 0)

        self.widget = ui.box(catalogue, spacing=12)
        self.widget.pack_start(stage, True, True, 0)
        self.panels = [catalogue, stage]
        self.mock.reload_wallpaper()
        self.fill()
        self.preview()

    @staticmethod
    def _paths(dirs):
        found = {}
        for d in dirs:
            if d.is_dir():
                for p in d.iterdir():
                    found.setdefault(p.name, p)
        return found

    def on_show(self):
        self.mock.reload_wallpaper()
        self.mock.queue_draw()

    def _matches(self, name):
        wanted = self.filter.get()
        dark = any(word in name.lower() for word in ("dark", "black", "night"))
        if self.search.get_text().lower() not in name.lower():
            return False
        if wanted == "mine":
            path = self.paths.get(self.kind, {}).get(name)
            return self.kind == "presets" or (path is not None and Path.home() in path.parents)
        return wanted == "all" or (dark if wanted == "dark" else not dark)

    def _switch(self, kind):
        self.kind = kind
        self.fill()

    def fill(self):
        self.filling = True
        for child in self.rows.get_children():
            child.destroy()
        presets = store.load()["presets"]
        names = sorted(presets, key=str.lower) if self.kind == "presets" else self.names[self.kind]
        shown = [n for n in names if self._matches(n)]
        for name in shown:
            line = ui.box(spacing=6, margin=5)
            text = ui.label(name, ellipsize=Pango.EllipsizeMode.END, max_width_chars=26)
            line.pack_start(text, True, True, 0)
            if self.kind == "presets":
                pair = presets[name]
                line.set_tooltip_text(f"{pair['gtk']} + {pair['icons']}")
                line.pack_end(ui.button("×", lambda n=name: self.delete_preset(n)), False, False, 0)
            elif name == self.applied[self.kind]:
                line.pack_end(ui.label("APPLIED", "badge", "live"), False, False, 0)
            elif name == self.chosen[self.kind]:
                line.pack_end(ui.label("STAGED", "badge", "staged"), False, False, 0)
            row = Gtk.ListBoxRow()
            row.name = name
            row.add(line)
            self.rows.add(row)
            if self.kind != "presets" and name == self.chosen[self.kind]:
                self.rows.select_row(row)
        self.rows.show_all()
        empty = " — save the current pair below" if self.kind == "presets" and not presets else ""
        self.count.set_text(f"{len(shown)} of {len(names)}{empty}")
        self.filling = False

    def _selected(self, _rows, row):
        if self.filling or row is None:
            return
        if self.kind == "presets":
            self.chosen = dict(store.load()["presets"][row.name])
        else:
            self.chosen[self.kind] = row.name
        self.stage()
        self.preview()
        if self.kind != "presets":
            GLib.idle_add(lambda: self.fill() and False)  # move the STAGED badge

    def stage(self):
        if self.chosen == self.applied:
            self.app.staged.drop("themes")
            return
        gtk, icons = self.chosen["gtk"], self.chosen["icons"]
        self.app.staged.put("themes", f"theme {gtk} + {icons}", self.commit, self.revert)

    def commit(self):
        log = self.themer.apply(self.chosen["gtk"], self.chosen["icons"])
        self.applied = dict(self.chosen)
        self.fill()
        self.preview()
        return f"themes applied ({sum(x.startswith('updated') for x in log)} configs)"

    def revert(self):
        self.chosen = dict(self.applied)
        self.fill()
        self.preview()

    def save_preset(self):
        name = self.preset_name.get_text().strip()
        if not name:
            self.app.say("Type a name for the preset first.", error=True)
            return
        store.update(presets={**store.load()["presets"], name: dict(self.chosen)})
        self.preset_name.set_text("")
        self.app.say(f"Preset “{name}” saved.")
        self.fill()

    def delete_preset(self, name):
        presets = store.load()["presets"]
        presets.pop(name, None)
        store.update(presets=presets)
        self.fill()

    def preview(self):
        gtk, icons = self.chosen["gtk"], self.chosen["icons"]
        self.title.set_text(gtk or "no GTK theme")
        self.meta.set_text(f"icons {icons}  ·  applied: {self.applied['gtk']}")
        if icons:
            self.mock.set_icons(icons)
        if gtk:
            self._specimen(gtk)

    def _specimen(self, theme):
        CACHE.mkdir(parents=True, exist_ok=True)
        stamp = (HERE / "specimen.py").stat().st_mtime_ns
        out = CACHE / f"{hashlib.sha1(f'{theme}{stamp}'.encode()).hexdigest()[:16]}.png"
        self.wanted = out
        if out.is_file():
            self._show(out)
            return
        self.mock.specimen, self.mock.note = None, ""
        self.mock.queue_draw()
        if out in self.jobs:
            return
        part = out.with_suffix(".part.png")
        job = subprocess.Popen([sys.executable, str(HERE / "specimen.py"), str(part)],
                               env={**os.environ, "GTK_THEME": theme, "NO_AT_BRIDGE": "1"},
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.jobs[out] = job

        def poll():
            if job.poll() is None:
                return True
            del self.jobs[out]
            if job.returncode == 0 and part.is_file():
                part.replace(out)
                if self.wanted == out:
                    self._show(out)
            elif self.wanted == out:
                self.mock.note = f"could not render {theme} (exit {job.returncode})"
                self.mock.queue_draw()
            return False

        GLib.timeout_add(80, poll)

    def _show(self, path):
        self.mock.specimen = GdkPixbuf.Pixbuf.new_from_file(str(path))
        self.mock.queue_draw()
