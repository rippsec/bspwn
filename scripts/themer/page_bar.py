# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Bar tab: island geometry, spacing and colours of polybar, drawn to scale before anything is written."""
import math

from gi.repository import Gtk

import bar
import ui
import wallpaper

DEFAULT_COLORS = {"bg": "#111214", "fg": "#d8dee9", "fg-dim": "#8e9099", "accent": "#f2efe9",
                  "border": "#2a2b30", "border-color": "#000000"}


class BarPage:
    def __init__(self, app):
        self.app = app
        self.applied = {**bar.current(), **bar.style()}
        self.fields = {}
        self.wall = None

        geometry = ui.box(vertical=True, spacing=6)
        ranges = {"OUTER_GAP": ("Screen edge", 0, bar.MAX), "ISLAND_GAP": ("Island gap", 0, bar.MAX),
                  **{k: (v[1], v[2], v[3]) for k, v in bar.GEOMETRY.items()}}
        for key, (title, low, high) in ranges.items():
            if key in self.applied:
                self.fields[key] = ui.Numeric(low, high, self.applied[key], lambda _v: self.changed())
                geometry.pack_start(ui.field(title, self.fields[key]), False, False, 0)
        colors = ui.box(vertical=True, spacing=6)
        for key, (_section, title) in bar.COLORS.items():
            if key in self.applied:
                self.fields[key] = ui.ColorField(self.applied[key], lambda _v: self.changed(), alpha=key == "bg")
                colors.pack_start(ui.field(title.split(" + ")[0], self.fields[key]), False, False, 0)
        shape = ui.panel("Geometry · px", "05·A", geometry)
        inks = ui.panel("Colours", "05·B", colors)
        column = ui.box(shape, inks, vertical=True, spacing=10)
        left = ui.scrolled(column)
        left.set_size_request(400, -1)

        self.preview = Gtk.DrawingArea(hexpand=True, vexpand=True)
        self.preview.connect("draw", self._draw)
        stage = ui.panel("Elevation, to scale", "05·C",
                         ui.label("The three islands as they will sit at the top of the screen.", "note"))
        stage.body.pack_start(self.preview, True, True, 0)
        stage.body.pack_start(ui.label("Opacity of the background needs the compositor (picom).", "readout"),
                              False, False, 0)
        self.widget = ui.box(left, spacing=12)
        self.widget.pack_start(stage, True, True, 0)
        self.panels = [shape, inks, stage]

    def on_show(self):
        from gi.repository import GdkPixbuf, GLib
        try:
            self.wall = GdkPixbuf.Pixbuf.new_from_file(str(wallpaper.current()))
        except GLib.Error:
            self.wall = None

    def values(self):
        return {key: widget.get() for key, widget in self.fields.items()}

    def differences(self):
        return {k: v for k, v in self.values().items() if v != self.applied[k]}

    def changed(self):
        self.preview.queue_draw()
        found = self.differences()
        if found:
            self.app.staged.put("bar", f"bar ({len(found)} settings)", self.commit, self.revert)
        else:
            self.app.staged.drop("bar")

    def set(self, values):
        """Take over some values, as if they had been typed here."""
        for key, value in values.items():
            self.fields[key].set(value)
        self.changed()

    def commit(self):
        found = self.differences()
        gaps = {k: v for k, v in found.items() if k in bar.KEYS}
        look = {k: v for k, v in found.items() if k not in bar.KEYS}
        message = bar.apply(gaps, look)
        self.applied.update(found)
        return message

    def revert(self):
        for key, widget in self.fields.items():
            widget.set(self.applied[key])
        self.preview.queue_draw()

    def _draw(self, widget, cr):
        from gi.repository import Gdk, Pango, PangoCairo

        v = {**DEFAULT_COLORS, "OUTER_GAP": 8, "ISLAND_GAP": 4, "height": 24, "radius": 0, "border-size": 1,
             **self.values()}
        width, height = widget.get_allocated_width(), widget.get_allocated_height()
        screen = widget.get_screen().get_width()
        cr.rectangle(0, 0, width, height)
        cr.clip()
        if self.wall:
            scale = max(width / self.wall.get_width(), height / self.wall.get_height())
            cr.save()
            cr.scale(scale, scale)
            Gdk.cairo_set_source_pixbuf(cr, self.wall, 0, 0)
            cr.paint()
            cr.restore()
        else:
            cr.set_source_rgb(0.11, 0.11, 0.12)
            cr.paint()

        def draw_islands(zoom, top, span):
            edge, gap, bar_h = v["OUTER_GAP"], v["ISLAND_GAP"], v["height"] + 2 * v["border-size"]
            center = 200
            side = (span - 2 * edge - 2 * gap - center) / 2
            cr.save()
            cr.translate(0, top)
            cr.scale(zoom, zoom)
            x = edge
            for w, words, color in ((side, "四  1  2  3  4  5", v["fg"]), (center, "Fri 10:45", v["accent"]),
                                    (side, "vol 40%   wifi   bat 82%", v["fg-dim"])):
                radius = min(v["radius"], bar_h / 2)
                cr.new_sub_path()
                for cx, cy, a in ((x + w - radius, edge + radius, -90), (x + w - radius, edge + bar_h - radius, 0),
                                  (x + radius, edge + bar_h - radius, 90), (x + radius, edge + radius, 180)):
                    cr.arc(cx, cy, radius, math.radians(a), math.radians(a + 90))
                cr.close_path()
                cr.set_source_rgba(*ui.rgba_of(v["bg"]))
                cr.fill_preserve()
                if v["border-size"]:
                    cr.set_source_rgba(*ui.rgba_of(v["border-color"]))
                    cr.set_line_width(v["border-size"])
                    cr.stroke()
                else:
                    cr.new_path()
                cr.set_source_rgba(*ui.rgba_of(color))
                layout = PangoCairo.create_layout(cr)  # Pango, for the CJK launcher glyph
                desc = Pango.FontDescription("IBM Plex Mono")
                desc.set_absolute_size(12 * Pango.SCALE)
                layout.set_font_description(desc)
                layout.set_text(words, -1)
                cr.move_to(x + 10, edge + (bar_h - layout.get_pixel_size()[1]) / 2)
                PangoCairo.show_layout(cr, layout)
                cr.set_source_rgba(*ui.rgba_of(v["border"]))
                cr.rectangle(x + w - 14, edge + 5, 1, bar_h - 10)
                cr.fill()
                x += w + gap
            cr.restore()

        draw_islands(width / screen, 0, screen)         # the whole screen width
        draw_islands(2.0, height / 2 - 40, width / 2)   # detail at twice the size
        cr.set_source_rgba(0.88, 0.42, 0.46, 0.9)
        cr.select_font_face("IBM Plex Mono")
        cr.set_font_size(10)
        cr.move_to(8, height / 2 - 48)
        cr.show_text("DETAIL 2×")
