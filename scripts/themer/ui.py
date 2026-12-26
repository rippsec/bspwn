# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Widget kit of the Themer window: fonts, colour modes, panels, pickers and numeric fields."""
import colorsys
import ctypes
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402

import spans as richtext  # noqa: E402
import store  # noqa: E402

HERE = Path(__file__).resolve().parent
MODES = {
    "dark": {"bg": "#17181b", "surface": "#1f2125", "ink": "#e4dfd3", "muted": "#a19d93", "rule": "#43464e",
             "grid": "#3a414d", "shade": "#000000", "accent_primary": "#e06c75", "accent_secondary": "#1f4fa3"},
    "paper": {"bg": "#ece7da", "surface": "#f5f1e6", "ink": "#1d2430", "muted": "#545c69", "rule": "#b3ae9f",
              "grid": "#8fa3c4", "shade": "#8a7f66", "accent_primary": "#b23a48", "accent_secondary": "#1f4fa3"},
}


def register_fonts():
    """Make the bundled fonts visible to this process only (call before any text is laid out)."""
    fontconfig = ctypes.CDLL("libfontconfig.so.1")
    fontconfig.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    for path in sorted((HERE / "typefaces").glob("*.ttf")):
        if not fontconfig.FcConfigAppFontAddFile(None, str(path).encode()):
            raise RuntimeError(f"fontconfig cannot load {path}")


_provider = None


def set_mode(mode):
    global _provider
    colors = "".join(f"@define-color {name} {value};\n" for name, value in MODES[mode].items())
    provider = Gtk.CssProvider()
    provider.load_from_data((colors + (HERE / "studio.css").read_text()).encode())
    screen = Gdk.Screen.get_default()
    if _provider:
        Gtk.StyleContext.remove_provider_for_screen(screen, _provider)
    Gtk.StyleContext.add_provider_for_screen(screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    _provider = provider


def add_class(widget, *names):
    for name in names:
        widget.get_style_context().add_class(name)
    return widget


def label(text, *classes, **props):
    props.setdefault("xalign", 0)
    return add_class(Gtk.Label(label=text, **props), *classes)


def box(*children, vertical=False, spacing=8, **props):
    orientation = Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL
    widget = Gtk.Box(orientation=orientation, spacing=spacing, **props)
    for child in children:
        widget.pack_start(child, False, False, 0)
    return widget


def button(text, action, *classes, **props):
    widget = add_class(Gtk.Button(label=text, **props), *classes)
    widget.connect("clicked", lambda *_: action())
    return widget


def scrolled(child, **props):
    widget = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, **props)
    widget.add(child)
    return widget


def panel(title, code, *children, expand=False):
    """A ruled sheet: metadata strip with title and a reference code, then the body."""
    strip = add_class(box(), "strip")
    strip.pack_start(label(title.upper(), "eyebrow"), True, True, 0)
    strip.pack_end(label(code, "readout", xalign=1), False, False, 0)
    body = add_class(box(vertical=True, spacing=7), "body")
    for child in children:
        body.pack_start(child, expand, expand, 0)
    sheet = add_class(box(strip, vertical=True, spacing=0), "panel")
    sheet.pack_start(body, True, True, 0)
    sheet.body = body
    return sheet


def field(title, widget):
    """One form row: caption on the left, control filling the rest."""
    row = box(spacing=10)
    row.pack_start(label(title, width_chars=11), False, False, 0)
    row.pack_start(widget, True, True, 0)
    return row


def hex_of(rgb, alpha=1.0):
    text = "#" + "".join(f"{round(v * 255):02x}" for v in rgb)
    return text if alpha >= 0.998 else text + f"{round(alpha * 255):02x}"


def rgba_of(color):
    values = [int(color[i:i + 2], 16) / 255 for i in range(1, len(color), 2)]
    return (*values, 1.0) if len(values) == 3 else tuple(values)


class Numeric(Gtk.Box):
    """Slider and spinbox sharing one value."""

    def __init__(self, low, high, value, on_change=None, step=1, digits=0):
        super().__init__(spacing=8)
        self.on_change = on_change
        self.quiet = False
        self.adjustment = Gtk.Adjustment(value=value, lower=low, upper=high, step_increment=step,
                                         page_increment=step * 10)
        scale = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=self.adjustment,
                          draw_value=False, digits=digits)
        spin = Gtk.SpinButton(adjustment=self.adjustment, digits=digits, width_chars=4)
        for widget in (scale, spin):
            widget.connect("scroll-event", _pass_scroll)
        self.pack_start(scale, True, True, 0)
        self.pack_start(spin, False, False, 0)
        self.digits = digits
        self.adjustment.connect("value-changed", self._changed)

    def _changed(self, *_):
        if self.on_change and not self.quiet:
            self.on_change(self.get())

    def get(self):
        value = round(self.adjustment.get_value(), self.digits)
        return int(value) if not self.digits else value

    def set(self, value):
        self.quiet = True
        self.adjustment.set_value(value)
        self.quiet = False


def _pass_scroll(widget, event):
    """Let the wheel scroll the page instead of silently changing a value."""
    parent = widget.get_ancestor(Gtk.ScrolledWindow)
    if parent:
        parent.propagate_scroll_event = True
        adjustment = parent.get_vadjustment()
        step = {Gdk.ScrollDirection.UP: -40, Gdk.ScrollDirection.DOWN: 40}.get(event.direction, event.delta_y * 40)
        adjustment.set_value(adjustment.get_value() + step)
    return True


class Segmented(Gtk.Box):
    """One choice out of a few, as linked buttons."""

    def __init__(self, options, active, on_change=None, vertical=False):
        super().__init__(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL, spacing=2)
        self.on_change, self.quiet, self.buttons = on_change, False, {}
        first = None
        for key, title in options:
            item = Gtk.RadioButton.new_with_label_from_widget(first, title)
            item.set_mode(False)
            first = first or item
            item.connect("toggled", self._toggled, key)
            self.buttons[key] = item
            self.pack_start(item, not vertical, not vertical, 0)
        self.set(active)

    def _toggled(self, item, key):
        if item.get_active() and not self.quiet and self.on_change:
            self.on_change(key)

    def get(self):
        return next(k for k, b in self.buttons.items() if b.get_active())

    def set(self, key):
        self.quiet = True
        self.buttons[key].set_active(True)
        self.quiet = False


def _chip(color, width=22, height=18):
    area = Gtk.DrawingArea()
    area.set_size_request(width, height)
    area.color = color

    def draw(widget, cr):
        for x in range(0, width, 6):  # checkerboard under transparency
            for y in range(0, height, 6):
                cr.set_source_rgb(*[0.62 if (x + y) % 12 else 0.4] * 3)
                cr.rectangle(x, y, min(6, width - x), min(6, height - y))
                cr.fill()
        cr.set_source_rgba(*rgba_of(widget.color))
        cr.rectangle(0, 0, width, height)
        cr.fill()
        cr.set_source_rgba(0.5, 0.5, 0.5, 0.7)  # outline: a swatch as dark as the panel stays visible
        cr.set_line_width(1)
        cr.rectangle(0.5, 0.5, width - 1, height - 1)
        cr.stroke()

    area.connect("draw", draw)
    return area


class ColorField(Gtk.MenuButton):
    """Swatch + hex. The popover has hex entry, HSL (and alpha) sliders, the theme palette and recent colours."""

    quick = []       # filled by the window: colours taken from the live configs
    extracted = []   # colours of the current wallpaper

    def __init__(self, value, on_change=None, alpha=False):
        super().__init__()
        self.on_change, self.alpha, self.value, self.quiet = on_change, alpha, value.lower(), False
        self.chip = _chip(self.value)
        self.text = label(self.value, "mono", width_chars=9)
        self.add(box(self.chip, self.text))
        add_class(self, "swatch")
        self.pop = Gtk.Popover()
        self.set_popover(self.pop)
        self.pop.connect("closed", lambda *_: store.remember_color(self.value))
        self.connect("toggled", self._open)

    def get(self):
        return self.value

    def set(self, value):
        self.value = value.lower()
        self.chip.color = self.value
        self.chip.queue_draw()
        self.text.set_text(self.value)

    def _pick(self, value, sync=True):
        self.set(value if self.alpha else value[:7])
        if sync and self.pop.get_child():  # the sliders exist once the popover has been opened
            self._sync()
        if self.on_change:
            self.on_change(self.value)

    def _sync(self):
        self.quiet = True
        r, g, b, a = rgba_of(self.value)
        h, l, s = colorsys.rgb_to_hls(r, g, b)
        for slider, v in zip(self.sliders, (h * 360, s * 100, l * 100, a * 100)):
            slider.set(v)
        self.entry.set_text(self.value)
        self.quiet = False

    def _from_sliders(self, _value):
        if self.quiet:
            return
        h, s, l = (self.sliders[i].get() for i in range(3))
        alpha = self.sliders[3].get() / 100 if self.alpha else 1.0
        self._pick(hex_of(colorsys.hls_to_rgb(h / 360, l / 100, s / 100), alpha), sync=False)
        self.quiet = True
        self.entry.set_text(self.value)
        self.quiet = False

    def _typed(self, entry):
        value = entry.get_text().strip()
        value = value if value.startswith("#") else "#" + value
        if not self.quiet and richtext.COLOR.fullmatch(value) and value.lower() != self.value:
            self._pick(value)

    def _open(self, *_):
        if not self.get_active():
            return
        old = self.pop.get_child()
        if old:
            old.destroy()
        self.entry = Gtk.Entry(width_chars=10)
        self.entry.connect("activate", self._typed)
        self.entry.connect("changed", self._typed)
        content = box(self.entry, vertical=True, spacing=6)
        content.set_size_request(250, -1)
        self.sliders = []
        for name, high in (("Hue", 360), ("Sat", 100), ("Light", 100), ("Alpha", 100)):
            slider = Numeric(0, high, 0, self._from_sliders)
            self.sliders.append(slider)
            if name != "Alpha" or self.alpha:
                row = box(label(name, "readout", width_chars=5))
                row.pack_start(slider, True, True, 0)
                content.pack_start(row, False, False, 0)
        groups = [("THEME", self.quick), ("WALLPAPER", self.extracted), ("RECENT", store.load()["recent"])]
        for title, colors in groups:
            if not colors:
                continue
            flow = Gtk.Grid(column_spacing=3, row_spacing=3)
            for i, color in enumerate(colors[:16]):
                item = add_class(Gtk.Button(tooltip_text=color), "swatch")
                item.add(_chip(color, 18, 16))
                item.connect("clicked", lambda _b, c=color: self._pick(c))
                flow.attach(item, i % 8, i // 8, 1, 1)
            content.pack_start(label(title, "eyebrow"), False, False, 0)
            content.pack_start(flow, False, False, 0)
        if self.alpha:
            content.pack_start(button("Transparent", lambda: self._pick("#00000000")), False, False, 0)
        self.pop.add(content)
        self._sync()
        content.show_all()


class FontPicker(Gtk.MenuButton):
    """A searchable font list with a monospace filter; pointing at a name previews it."""

    SAMPLE = "RippSec* 0O 1lI  10:45  CPU 12%"

    def __init__(self, mono, everything, active, on_change=None, mono_only=False):
        super().__init__()
        self.mono, self.everything, self.on_change = mono, everything, on_change
        self.locked, self.value = mono_only, active
        self.text = label(active or "choose a font", ellipsize=Pango.EllipsizeMode.END, width_chars=18,
                          max_width_chars=22)
        self.add(self.text)
        self.pop = Gtk.Popover()
        self.set_popover(self.pop)
        self.connect("toggled", self._open)

    def get(self):
        return self.value

    def set(self, value):
        self.value = value
        self.text.set_text(value or "choose a font")

    def _preview(self, name):
        family = GLib.markup_escape_text(name)
        self.sample.set_markup(f'<span font_family="{family}" size="15000">{GLib.markup_escape_text(self.SAMPLE)}'
                               f'</span>')

    def _open(self, *_):
        if not self.get_active():
            return
        old = self.pop.get_child()
        if old:
            old.destroy()
        search = Gtk.SearchEntry(placeholder_text="Search fonts")
        only_mono = Gtk.CheckButton(label="Monospace only", active=True, sensitive=not self.locked)
        self.sample = label("", ellipsize=Pango.EllipsizeMode.END, max_width_chars=30)
        rows = Gtk.ListBox()
        content = box(search, only_mono, vertical=True, spacing=6)
        content.pack_start(scrolled(rows, min_content_height=230, min_content_width=320), True, True, 0)
        content.pack_start(self.sample, False, False, 0)

        def fill(*_args):
            for child in rows.get_children():
                child.destroy()
            names = self.mono if only_mono.get_active() else self.everything
            wanted = search.get_text().lower()
            for name in names:
                if wanted not in name.lower():
                    continue
                target = Gtk.EventBox(above_child=False)
                target.add(label(name, margin=4))
                target.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK)
                target.connect("enter-notify-event", lambda _w, _e, n=name: self._preview(n))
                row = Gtk.ListBoxRow()
                row.name = name
                row.add(target)
                rows.add(row)
            rows.show_all()

        def chosen(_list, row):
            self.set(row.name)
            self.pop.popdown()
            if self.on_change:
                self.on_change(row.name)

        search.connect("search-changed", fill)
        only_mono.connect("toggled", fill)
        rows.connect("row-activated", chosen)
        fill()
        if self.value:
            self._preview(self.value)
        self.pop.add(content)
        content.show_all()
        search.grab_focus()
