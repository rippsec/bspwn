# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""A drawing of the desktop's lines: bar, two tiled windows, terminal panes, a menu and a notification."""
from gi.repository import Gtk, Pango, PangoCairo

import ui


class Sketch(Gtk.DrawingArea):
    """`values()` returns {"bar": .., "windows": .., "apps": ..} as the tabs hold them now."""

    W, H = 640, 380

    def __init__(self, values):
        super().__init__(hexpand=True, vexpand=True)
        self.set_size_request(400, 240)
        self.values = values
        self.connect("draw", self._draw)

    def _box(self, cr, x, y, w, h, fill, line=None, width=0):
        cr.set_source_rgba(*ui.rgba_of(line or fill))
        cr.rectangle(x, y, w, h)
        cr.fill()
        cr.set_source_rgba(*ui.rgba_of(fill))
        cr.rectangle(x + width, y + width, max(0, w - 2 * width), max(0, h - 2 * width))
        cr.fill()

    def _text(self, cr, x, y, words, color, size=10):
        layout = PangoCairo.create_layout(cr)
        desc = Pango.FontDescription("IBM Plex Mono")
        desc.set_absolute_size(size * Pango.SCALE)
        layout.set_font_description(desc)
        layout.set_text(words, -1)
        cr.set_source_rgba(*ui.rgba_of(color))
        cr.move_to(x, y)
        PangoCairo.show_layout(cr, layout)

    def _window(self, cr, x, y, w, h, line, win, fill):
        """A bspwm window: the line, then the inner gap when there is one, then the content."""
        self._box(cr, x, y, w, h, win["BORDER_GAP_COLOR"] if win["double"] else fill, line, win["line"])
        inset = win["line"] + (win["inner"] if win["double"] else 0)
        self._box(cr, x + inset, y + inset, w - 2 * inset, h - 2 * inset, fill)
        return x + inset, y + inset, w - 2 * inset, h - 2 * inset

    def _draw(self, widget, cr):
        width, height = widget.get_allocated_width(), widget.get_allocated_height()
        scale = min(width / self.W, height / self.H)
        cr.translate((width - self.W * scale) / 2, (height - self.H * scale) / 2)
        cr.scale(scale, scale)
        cr.rectangle(0, 0, self.W, self.H)
        cr.clip()
        now = self.values()
        bar, win, apps = now["bar"], now["windows"], now["apps"]
        self._box(cr, 0, 0, self.W, self.H, "#5b6270")  # neutral backdrop: dark and light lines both show

        edge, thick = min(bar.get("OUTER_GAP", 8), 40), bar.get("border-size", 1)
        bar_h = bar.get("height", 24) + 2 * thick
        frame, bar_bg, fg = bar.get("border-color", "#000000"), bar.get("bg", "#111214"), bar.get("fg", "#e6e3dd")
        gap = bar.get("ISLAND_GAP", 4)
        side = (self.W - 2 * edge - 2 * gap - 110) / 2
        x = edge
        for w, words, color in ((side, "1 2 3 4 5", fg), (110, "10:45", bar.get("accent", fg)),
                                (side, "vol 40%  bat 82%", bar.get("fg-dim", fg))):
            self._box(cr, x, edge, w, bar_h, bar_bg[:7], frame[:7], thick)
            self._text(cr, x + 10, edge + bar_h / 2 - 7, words, color)
            x += w + gap

        top = edge + bar_h + 2
        half = (self.W - 2 * edge - win["GAP"]) / 2
        tall = self.H - top - edge
        term_bg, term_fg = apps.get("alacritty.background", "#111111"), apps.get("alacritty.foreground", "#d0cdc6")
        ix, iy, iw, ih = self._window(cr, edge, top, half, tall, win["FOCUSED_COLOR"], win, term_bg)
        self._text(cr, ix + 6, iy + 6, "focused", term_fg)
        self._text(cr, ix + 6, iy + 24, "~ $ tmux", term_fg)
        cr.set_source_rgba(*ui.rgba_of(apps.get("tmux.line", "#808080")))
        cr.rectangle(ix, iy + ih / 2, iw, 1)
        cr.fill()
        self._text(cr, ix + 6, iy + ih / 2 + 6, "pane", term_fg)
        ix, iy, iw, ih = self._window(cr, edge + half + win["GAP"], top, half, tall, win["NORMAL_COLOR"], win,
                                      apps.get("kitty.background", "#1b1d21"))
        self._text(cr, ix + 6, iy + ih - 20, "inactive", apps.get("kitty.foreground", term_fg))
        self._box(cr, ix + iw * 0.5, iy + ih * 0.62, iw * 0.5, ih * 0.2, win["PRESEL_COLOR"])
        self._text(cr, ix + iw * 0.5 + 6, iy + ih * 0.62 - 16, "preselection", apps.get("kitty.foreground", term_fg))
        # notifications and menus take the bar's frame (polybar/launch.sh)
        self._box(cr, self.W - edge - 190, top + 18, 180, 44, apps.get("dunst.bg", "#111214"), frame[:7], thick)
        self._text(cr, self.W - edge - 180, top + 24, "Notification", apps.get("dunst.fg", fg))
        self._text(cr, self.W - edge - 180, top + 40, "60 %", apps.get("dunst.accent", fg))
        self._box(cr, self.W - edge - 190, top + 72, 180, 62, apps.get("rofi.bg", "#111214"), frame[:7], thick)
        for i, (words, color) in enumerate((("Menu", apps.get("rofi.accent", fg)), ("Files", apps.get("rofi.fg", fg)),
                                            ("Terminal", apps.get("rofi.fg", fg)))):
            self._text(cr, self.W - edge - 180, top + 78 + i * 17, words, color)
