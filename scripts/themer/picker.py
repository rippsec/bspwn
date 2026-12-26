# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""The colour picker: saturation/brightness field, hue, opacity, saturation and brightness strips, eyedropper,
HEX/RGB/HSL and swatches."""
import colorsys
import math
import re

import cairo
from gi.repository import Gdk, GLib, Gtk

import ui

FORMATS = ("HEX", "RGB", "HSL")
KNOB = 7


def to_text(color, form):
    """The colour without its opacity, as the entry shows it."""
    r, g, b = ui.rgba_of(color)[:3]
    if form == "RGB":
        return ", ".join(str(round(v * 255)) for v in (r, g, b))
    if form == "HSL":
        h, l, s = colorsys.rgb_to_hls(r, g, b)
        return f"{round(h * 360) % 360}, {round(s * 100)}%, {round(l * 100)}%"
    return color[1:7].upper()


def from_text(text, form):
    """"#rrggbb" (HEX also takes #rrggbbaa), or None while the text is not a complete colour."""
    if form == "HEX":
        found = re.fullmatch(r"\s*#?([0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?)\s*", text)
        return f"#{found[1].lower()}" if found else None
    found = re.fullmatch(r"\s*(\d{1,3})%?[\s,]+(\d{1,3})%?[\s,]+(\d{1,3})%?\s*", text)
    if not found:
        return None
    a, b, c = (int(v) for v in found.groups())
    if form == "RGB":
        return ui.hex_of((a / 255, b / 255, c / 255)) if max(a, b, c) <= 255 else None
    if a > 360 or max(b, c) > 100:
        return None
    return ui.hex_of(colorsys.hls_to_rgb(a / 360, c / 100, b / 100))


def typed_text(text, form):
    """What typing or pasting `text` puts in the value box, or None when it has a character the format lacks.
    HEX takes 0-9 and A-F (upper-cased; a pasted leading "#" is dropped)."""
    if form == "HEX":
        text = text.strip().removeprefix("#")
        return text.upper() if re.fullmatch(r"[0-9a-fA-F]*", text) else None
    return text if re.fullmatch(r"[0-9, %]*" if form == "HSL" else r"[0-9, ]*", text) else None


def rounded(cr, x, y, w, h, radius):
    cr.new_sub_path()
    for cx, cy, start in ((x + w - radius, y + radius, -90), (x + w - radius, y + h - radius, 0),
                          (x + radius, y + h - radius, 90), (x + radius, y + radius, 180)):
        cr.arc(cx, cy, radius, math.radians(start), math.radians(start + 90))
    cr.close_path()


def checkers(cr, w, h, cell=5):
    for x in range(0, w, cell):
        for y in range(0, h, cell):
            cr.set_source_rgb(*[0.75 if (x // cell + y // cell) % 2 else 0.5] * 3)
            cr.rectangle(x, y, cell, cell)
            cr.fill()


class Surface(Gtk.DrawingArea):
    """An area with a round handle: drag it, or move it with the arrow keys. Position is x, y in 0..1."""

    def __init__(self, paint, moved, width, height, radius, flat):
        super().__init__(can_focus=True, hexpand=True)
        self.paint, self.moved, self.radius, self.flat = paint, moved, radius, flat
        self.x = self.y = 0.0
        self.color = (1, 1, 1)
        self.set_size_request(width, height)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK
                        | Gdk.EventMask.KEY_PRESS_MASK)
        self.connect("draw", self._draw)
        self.connect("button-press-event", self._press)
        self.connect("motion-notify-event", self._drag)
        self.connect("key-press-event", self._key)
        for signal in ("focus-in-event", "focus-out-event"):
            self.connect(signal, lambda *_: self.queue_draw() and False)

    def place(self, x, y, color):
        self.x, self.y, self.color = x, y, color
        self.queue_draw()

    def _area(self):
        """The coloured part: strips leave room so that the handle is never cut off."""
        w, h = self.get_allocated_width(), self.get_allocated_height()
        return (KNOB, 3, w - 2 * KNOB, h - 6) if self.flat else (0, 0, w, h)

    def _move(self, x, y):
        self.x, self.y = min(1.0, max(0.0, x)), 0.5 if self.flat else min(1.0, max(0.0, y))
        self.moved(self.x, self.y)

    def _press(self, _widget, event):
        if event.button == 1:
            self.grab_focus()
            self._drag(None, event)
        return True

    def _drag(self, _widget, event):
        left, top, w, h = self._area()
        self._move((event.x - left) / w, (event.y - top) / h)
        return True

    def _key(self, _widget, event):
        step = 0.1 if event.state & Gdk.ModifierType.SHIFT_MASK else 0.01
        dx, dy = {Gdk.KEY_Left: (-1, 0), Gdk.KEY_Right: (1, 0), Gdk.KEY_Up: (0, -1),
                  Gdk.KEY_Down: (0, 1)}.get(event.keyval, (0, 0))
        if not (dx or dy) or (self.flat and dy):
            return False
        self._move(self.x + dx * step, self.y + dy * step)
        return True

    def _draw(self, _widget, cr):
        left, top, w, h = self._area()
        cr.save()
        cr.translate(left, top)
        rounded(cr, 0, 0, w, h, min(self.radius, h / 2))
        cr.clip()
        self.paint(cr, w, h)
        cr.restore()
        total_w, total_h = self.get_allocated_width(), self.get_allocated_height()
        x = min(total_w - KNOB - 1, max(KNOB + 1, left + self.x * w))
        y = total_h / 2 if self.flat else min(total_h - KNOB - 1, max(KNOB + 1, self.y * h))
        for radius, color in ((KNOB + 1, (0, 0, 0, 0.45)), (KNOB, (1, 1, 1, 1)), (KNOB - 2, (*self.color, 1))):
            cr.arc(x, y, radius, 0, 2 * math.pi)
            cr.set_source_rgba(*color)
            cr.fill()
        if self.has_focus():
            cr.arc(x, y, KNOB - 0.5, 0, 2 * math.pi)
            cr.set_source_rgb(0.88, 0.42, 0.46)
            cr.set_line_width(1.5)
            cr.stroke()


class Picker(Gtk.Box):
    """`changed(color)` runs on every change; `eyedropper()` is asked to pick from the screen."""

    form = "HEX"  # shared: the next picker opens in the format used last

    def __init__(self, color, alpha, groups, changed, eyedropper, submit):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        self.alpha, self.changed, self.submit, self.quiet = alpha, changed, submit, False
        self.hue = self.sat = 0.0
        self.val, self.opacity = 1.0, 1.0

        self.field = Surface(self._paint_field, self._field_moved, 290, 132, 6, flat=False)
        self.hue_strip = Surface(self._paint_hue, self._hue_moved, 200, 17, 6, flat=True)
        self.alpha_strip = Surface(self._paint_alpha, self._alpha_moved, 200, 17, 6, flat=True)
        strips = ui.box(self.hue_strip, vertical=True, spacing=4, valign=Gtk.Align.CENTER)
        if alpha:
            strips.pack_start(self.alpha_strip, False, False, 0)
        row = ui.box(self._icon("color-select-symbolic", "Pick from the screen", eyedropper), spacing=6)
        row.pack_start(strips, True, True, 0)
        self.copy_button = self._icon("edit-copy-symbolic", "Copy", self._copy)
        row.pack_start(self.copy_button, False, False, 0)

        self.sat_strip = Surface(self._paint_sat, self._sat_moved, 200, 17, 6, flat=True)
        self.value_strip = Surface(self._paint_value, self._value_moved, 200, 17, 6, flat=True)
        sliders = Gtk.Grid(column_spacing=8, row_spacing=4)
        self.amounts = []  # percent readouts: saturation, brightness
        for i, strip in enumerate((self.sat_strip, self.value_strip)):
            self.amounts.append(Gtk.Label(width_chars=4, xalign=1))
            sliders.attach(strip, 0, i, 1, 1)
            sliders.attach(self.amounts[i], 1, i, 1, 1)

        self.formats = Gtk.ComboBoxText()
        for form in FORMATS:
            self.formats.append(form, form)
        self.formats.set_active_id(Picker.form)
        self.formats.connect("changed", self._format)
        self.entry = Gtk.Entry(width_chars=13, hexpand=True)
        self.entry.connect("changed", self._typed)
        self._limit(self.entry, lambda text: typed_text(text, Picker.form))
        self._limit_length()
        self.percent = Gtk.Entry(width_chars=5, xalign=1, tooltip_text="Opacity")
        self.percent.connect("changed", self._typed_percent)
        self._limit(self.percent, lambda text: text if re.fullmatch(r"[0-9%]*", text) else None)
        for entry in (self.entry, self.percent):
            entry.connect("activate", self._entered)
        values = ui.add_class(ui.box(self.formats, spacing=0), "values")
        values.pack_start(self.entry, True, True, 0)
        if alpha:
            values.pack_start(self.percent, False, False, 0)
        for child in (self.field, row, sliders, values):
            self.pack_start(child, False, False, 0)

        for title, colors in groups:
            if colors:
                self.pack_start(ui.label(title, "eyebrow"), False, False, 0)
                grid = Gtk.Grid(column_spacing=5, row_spacing=5)
                for i, swatch in enumerate(colors[:20]):
                    item = ui.add_class(Gtk.Button(tooltip_text=swatch), "dot")
                    item.add(ui._chip(swatch, 24, 22, 5))
                    item.connect("clicked", lambda _b, c=swatch: self.pick(c))
                    grid.attach(item, i % 10, i // 10, 1, 1)
                self.pack_start(grid, False, False, 0)
        self.show(color)

    def _icon(self, name, tip, action):
        button = ui.add_class(Gtk.Button(tooltip_text=tip, valign=Gtk.Align.CENTER), "tool")
        button.add(Gtk.Image.new_from_icon_name(name, Gtk.IconSize.BUTTON))
        button.connect("clicked", lambda *_: action())
        return button

    # ---- state
    def color(self):
        return ui.hex_of(colorsys.hsv_to_rgb(self.hue, self.sat, self.val), self.opacity if self.alpha else 1.0)

    def show(self, color):
        """Take a colour over without reporting it. Greys keep the hue, black keeps the saturation as well."""
        r, g, b, a = ui.rgba_of(color)
        h, s, v = colorsys.rgb_to_hsv(r, g, b)
        if s and v:
            self.hue = h
        if v:
            self.sat = s
        self.val, self.opacity = v, a
        self._refresh()

    def pick(self, color):
        self.show(color)
        self.changed(self.color())

    def _refresh(self, typing=None):
        """Redraw everything but the entry being typed in."""
        solid = colorsys.hsv_to_rgb(self.hue, self.sat, self.val)
        self.field.place(self.sat, 1 - self.val, solid)
        self.hue_strip.place(self.hue, 0.5, colorsys.hsv_to_rgb(self.hue, 1, 1))
        self.alpha_strip.place(self.opacity, 0.5, solid)
        self.sat_strip.place(self.sat, 0.5, solid)
        self.value_strip.place(self.val, 0.5, solid)
        for label, amount in zip(self.amounts, (self.sat, self.val)):
            label.set_text(f"{round(amount * 100)}%")
        self.quiet = True
        if typing is not self.entry:
            self.entry.set_text(to_text(self.color(), Picker.form))
        if typing is not self.percent:
            self.percent.set_text(f"{round(self.opacity * 100)}%")
        self.quiet = False

    def _moved(self):
        self._refresh()
        self.changed(self.color())

    def _field_moved(self, x, y):
        self.sat, self.val = x, 1 - y
        self._moved()

    def _hue_moved(self, x, _y):
        self.hue = x
        self._moved()

    def _alpha_moved(self, x, _y):
        self.opacity = x
        self._moved()

    def _sat_moved(self, x, _y):
        self.sat = x
        self._moved()

    def _value_moved(self, x, _y):
        self.val = x
        self._moved()

    # ---- painting
    def _paint_field(self, cr, w, h):
        cr.set_source_rgb(*colorsys.hsv_to_rgb(self.hue, 1, 1))
        cr.paint()
        for end, stops in (((w, 0), ((0, 1, 1, 1, 1), (1, 1, 1, 1, 0))), ((0, h), ((0, 0, 0, 0, 0), (1, 0, 0, 0, 1)))):
            shade = cairo.LinearGradient(0, 0, *end)
            for stop in stops:
                shade.add_color_stop_rgba(*stop)
            cr.set_source(shade)
            cr.paint()

    def _paint_hue(self, cr, w, _h):
        shade = cairo.LinearGradient(0, 0, w, 0)
        for i in range(7):
            shade.add_color_stop_rgb(i / 6, *colorsys.hsv_to_rgb(i / 6, 1, 1))
        cr.set_source(shade)
        cr.paint()

    def _paint_alpha(self, cr, w, h):
        checkers(cr, int(w) + 1, int(h) + 1)
        solid = colorsys.hsv_to_rgb(self.hue, self.sat, self.val)
        shade = cairo.LinearGradient(0, 0, w, 0)
        shade.add_color_stop_rgba(0, *solid, 0)
        shade.add_color_stop_rgba(1, *solid, 1)
        cr.set_source(shade)
        cr.paint()

    def _paint_sat(self, cr, w, _h):
        self._paint_ramp(cr, w, (self.hue, 0, self.val), (self.hue, 1, self.val))

    def _paint_value(self, cr, w, _h):
        self._paint_ramp(cr, w, (self.hue, self.sat, 0), (self.hue, self.sat, 1))

    def _paint_ramp(self, cr, w, start, end):
        shade = cairo.LinearGradient(0, 0, w, 0)
        for offset, hsv in ((0, start), (1, end)):
            shade.add_color_stop_rgb(offset, *colorsys.hsv_to_rgb(*hsv))
        cr.set_source(shade)
        cr.paint()

    # ---- text
    def _format(self, combo):
        Picker.form = combo.get_active_id()
        self._limit_length()
        self._refresh()

    def _limit_length(self):
        self.entry.set_max_length((8 if self.alpha else 6) if Picker.form == "HEX" else 0)

    def _limit(self, entry, clean):
        """Refuse characters as they are typed or pasted."""
        def insert(_entry, text, _length, _position):
            wanted = clean(text)
            if wanted == text:
                return
            entry.stop_emission_by_name("insert-text")
            if wanted:
                position = entry.get_position()
                entry.handler_block(handler)
                entry.insert_text(wanted, position)
                entry.handler_unblock(handler)
                GLib.idle_add(entry.set_position, position + len(wanted))

        handler = entry.connect("insert-text", insert)

    def _entered(self, entry):
        """Enter: save, unless the box holds an unfinished value (it is marked and stays open)."""
        if entry is self.entry:
            complete = from_text(entry.get_text(), Picker.form) is not None
        else:
            found = re.fullmatch(r"\s*(\d{1,3})\s*%?\s*", entry.get_text())
            complete = bool(found) and int(found[1]) <= 100
        if complete:
            self.submit()
        else:
            ui.add_class(entry, "error")

    def _typed(self, entry):
        entry.get_style_context().remove_class("error")
        color = None if self.quiet else from_text(entry.get_text(), Picker.form)
        if not color:
            return
        opacity = self.opacity
        self.quiet = True
        self.show(color)
        if len(color) == 7:
            self.opacity = opacity
        self._refresh(typing=entry)
        self.changed(self.color())

    def _typed_percent(self, entry):
        entry.get_style_context().remove_class("error")
        found = re.fullmatch(r"\s*(\d{1,3})\s*%?\s*", entry.get_text())
        if self.quiet or not found or int(found[1]) > 100:
            return
        self.opacity = int(found[1]) / 100
        self._refresh(typing=entry)
        self.changed(self.color())

    def _copy(self):
        text = self.color() if Picker.form == "HEX" else self.entry.get_text()
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        clipboard.set_text(text, -1)
        clipboard.store()  # stays available after the window closes
        self.copy_button.set_tooltip_text(f"Copied {text}")
        ui.add_class(self.copy_button, "done")
        GLib.timeout_add(900, lambda: self.copy_button.get_style_context().remove_class("done") and False)


def pixel_at(x, y):
    """The colour on the screen at root coordinates."""
    root = Gdk.get_default_root_window()
    pixbuf = Gdk.pixbuf_get_from_window(root, x, y, 1, 1)
    return ui.hex_of([v / 255 for v in pixbuf.get_pixels()[:3]])


def pick_from_screen(done):
    """Crosshair over the whole screen: a click calls done("#rrggbb"), Escape or another button done(None)."""
    catcher = Gtk.Invisible()
    catcher.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                       | Gdk.EventMask.KEY_PRESS_MASK)
    catcher.show()
    display = Gdk.Display.get_default()
    seat = display.get_default_seat()

    def finish(color):
        seat.ungrab()
        catcher.destroy()
        done(color)
        return True

    def pressed(_widget, event):
        catcher.color = pixel_at(int(event.x_root), int(event.y_root)) if event.button == 1 else None
        return True

    def key(_widget, event):
        return finish(None) if event.keyval == Gdk.KEY_Escape else True

    catcher.connect("button-press-event", pressed)
    # finish on release: the click must not reach the window below
    catcher.connect("button-release-event", lambda *_: finish(catcher.color) if hasattr(catcher, "color") else True)
    catcher.connect("key-press-event", key)
    status = seat.grab(catcher.get_window(), Gdk.SeatCapabilities.ALL, False,
                       Gdk.Cursor.new_from_name(display, "crosshair"), None, None, None)
    if status != Gdk.GrabStatus.SUCCESS:
        finish(None)
