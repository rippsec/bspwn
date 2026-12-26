# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Create tab: type one line, select letters to style them, watch the Pango rendering, set or export it."""
import copy
import subprocess
from pathlib import Path

import cairo
from gi.repository import Gdk, GLib, Gtk, Pango

import bar
import creator
import fonts
import palette
import spans as richtext
import ui
import wallpaper

ERRORS = (OSError, ValueError, subprocess.CalledProcessError)


def _weights(on_change):
    combo = Gtk.ComboBoxText()
    for name in creator.WEIGHTS:
        combo.append(name, name)
    combo.connect("changed", lambda *_: on_change(combo.get_active_id()))
    combo.connect("scroll-event", lambda *_: True)
    return combo


class CreatePage:
    def __init__(self, app):
        self.app = app
        self.applied = creator.load()
        self.design = copy.deepcopy(self.applied)
        self.chars = richtext.expand(self.design["text"], self.design["spans"])
        self.screen = creator.screen_size()
        self.size = self.screen
        self.surface = self.previous = None
        self.fade = 1.0
        self.pending = 0
        self.flash = 0
        self.loading = True

        # ---- text and selection inspector
        self.editor = Gtk.TextView(accepts_tab=False, wrap_mode=Gtk.WrapMode.NONE, left_margin=4, right_margin=4)
        ui.add_class(self.editor, "editor")
        self.editor_css = Gtk.CssProvider()
        self.editor.get_style_context().add_provider(self.editor_css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 2)
        self.buffer = self.editor.get_buffer()
        # X11 has one primary selection: a number box that selects its digits would clear the letters chosen here.
        # GTK registers the text view when it is realized and expects to find that again when it goes away.
        primary = Gtk.Clipboard.get(Gdk.SELECTION_PRIMARY)
        self.editor.connect_after("realize", lambda *_: self.buffer.remove_selection_clipboard(primary))
        self.editor.connect("unrealize", lambda *_: self.buffer.add_selection_clipboard(primary))
        self.buffer.set_text(self.design["text"])
        self.flash_tag = self.buffer.create_tag("flash")
        self.style_tags = []
        self.buffer.connect("insert-text", self._inserting)
        self.buffer.connect("delete-range", self._deleting)
        self.buffer.connect("changed", lambda *_: self.changed())
        self.buffer.connect("mark-set", self._marked)
        scroller = Gtk.ScrolledWindow(vscrollbar_policy=Gtk.PolicyType.NEVER)
        scroller.add(self.editor)

        self.range_label = ui.label("", "readout")
        self.s_color = ui.ColorField("#d8dee9", lambda v: self._override("color", v), alpha=True)
        self.s_weight = _weights(lambda v: self._override("weight", v))
        self.s_italic = Gtk.CheckButton(label="Italic")
        self.s_italic.connect("toggled", lambda w: self._override("italic", w.get_active()))
        self.s_scale = ui.Numeric(0.2, 4, 1, lambda v: self._override("size_scale", v), step=0.05, digits=2)
        self.s_rise = ui.Numeric(-150, 150, 0, lambda v: self._override("dy", -v))
        self.s_track = ui.Numeric(-40, 120, 0, lambda v: self._override("tracking", v))
        weight_row = ui.box(self.s_weight, self.s_italic)
        self.inspector = ui.box(ui.field("Colour", self.s_color), ui.field("Weight", weight_row),
                                ui.field("Size ×", self.s_scale), ui.field("Rise px", self.s_rise),
                                ui.field("Tracking", self.s_track),
                                ui.button("Reset selection", self.reset_selection), vertical=True, spacing=5)
        text_panel = ui.panel("Text + selection", "04·A", scroller, self.range_label, self.inspector)

        # ---- default style
        mono, everything = fonts.families(True), fonts.families(False)
        base = self.design["base_style"]
        self.font = ui.FontPicker(mono, everything, base["font"], lambda v: self._base("font", v))
        self.weight = _weights(lambda v: self._base("weight", v))
        self.text_size = ui.Numeric(*creator.LIMITS["size"], base["size"], lambda v: self._base("size", v))
        self.color = ui.ColorField(base["color"], lambda v: self._base("color", v), alpha=True)
        self.italic = Gtk.CheckButton(label="Italic")
        self.italic.connect("toggled", lambda w: self._base("italic", w.get_active()))
        self.tracking = ui.Numeric(*creator.LIMITS["tracking"], base["tracking"], lambda v: self._base("tracking", v))
        style_panel = ui.panel("Default style", "04·B", ui.field("Font", self.font),
                               ui.field("Weight", ui.box(self.weight, self.italic)),
                               ui.field("Size px", self.text_size), ui.field("Colour", self.color),
                               ui.field("Tracking", self.tracking))

        # ---- canvas
        canvas = self.design["canvas"]
        self.mode = ui.Segmented((("solid", "Solid"), ("transparent", "Transparent"), ("image", "Wallpaper")),
                                 canvas["mode"], self._mode)
        self.canvas_color = ui.ColorField(canvas["color"], lambda v: self._set("canvas", "color", v))
        self.chips = ui.box(spacing=3)
        canvas_panel = ui.panel("Canvas", "04·C", self.mode, ui.field("Colour", self.canvas_color),
                                ui.field("Extracted", self.chips))

        # ---- frame
        frame = self.design["frame"]
        self.frame = ui.Segmented((("none", "None"), ("single", "Single"), ("double", "Double")),
                                  frame["style"], lambda v: self._set("frame", "style", v))
        self.width = ui.Numeric(*creator.LIMITS["width"], frame["width"], lambda v: self._set("frame", "width", v))
        self.gap = ui.Numeric(*creator.LIMITS["gap"], frame["gap"], lambda v: self._set("frame", "gap", v))
        self.margin = ui.Numeric(*creator.LIMITS["margin"], frame["margin"],
                                 lambda v: self._set("frame", "margin", v))
        self.frame_color = ui.ColorField(frame["color"], lambda v: self._set("frame", "color", v), alpha=True)
        self.gap_row = ui.field("Gap", self.gap)
        details = ui.box(ui.field("Width", self.width), self.gap_row, ui.field("Margin", self.margin),
                         ui.field("Colour", self.frame_color), vertical=True, spacing=5)
        self.frame_reveal = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.frame_reveal.add(details)
        frame_panel = ui.panel("Frame", "04·D", self.frame, self.frame_reveal)

        column = ui.box(text_panel, style_panel, canvas_panel, frame_panel, vertical=True, spacing=10)
        left = ui.scrolled(column)
        left.set_size_request(410, -1)

        # ---- preview
        self.preview = Gtk.DrawingArea(hexpand=True, vexpand=True)
        self.preview.set_size_request(440, 248)
        self.preview.connect("draw", self._draw)
        self.resolution = ui.Segmented((("screen", f"Screen {self.screen[0]}×{self.screen[1]}"),
                                        ("1366", "1366×768"), ("custom", "Custom")), "screen", self._resolution)
        self.custom_w = Gtk.SpinButton.new_with_range(320, 7680, 1)
        self.custom_h = Gtk.SpinButton.new_with_range(240, 4320, 1)
        for spin, value in ((self.custom_w, 1920), (self.custom_h, 1080)):
            spin.set_value(value)
            spin.connect("value-changed", lambda *_: self._resolution("custom"))
        self.custom = ui.box(self.custom_w, ui.label("×"), self.custom_h, no_show_all=True)
        self.safe = Gtk.CheckButton(label="Safe area")
        self.safe.connect("toggled", lambda *_: self.preview.queue_draw())
        options = ui.box(self.resolution, self.safe)
        self.status = ui.label("", "readout", ellipsize=Pango.EllipsizeMode.END)
        actions = ui.box()
        actions.pack_start(self.status, True, True, 0)
        actions.pack_start(ui.button("Export PNG…", self.export), False, False, 0)
        actions.pack_start(ui.button("Set as wallpaper", self.set_now, "primary"), False, False, 0)
        stage = ui.panel("Proof", "04·E", options, self.custom)
        stage.body.pack_start(self.preview, True, True, 0)
        stage.body.pack_start(actions, False, False, 0)

        self.widget = ui.box(left, spacing=12)
        self.widget.pack_start(stage, True, True, 0)
        self.panels = [text_panel, style_panel, canvas_panel, stage]
        self.stage_panel = stage
        self._load_widgets()
        self.loading = False
        self._paint_editor()
        self._inspect()
        self.redraw()

    # ---- model <-> widgets
    def _load_widgets(self):
        base, canvas, frame = self.design["base_style"], self.design["canvas"], self.design["frame"]
        self.font.set(base["font"])
        self.weight.set_active_id(base["weight"])
        self.text_size.set(base["size"])
        self.color.set(base["color"])
        self.italic.set_active(base["italic"])
        self.tracking.set(base["tracking"])
        self.mode.set(canvas["mode"])
        self.canvas_color.set(canvas["color"])
        self.frame.set(frame["style"])
        self.width.set(frame["width"])
        self.gap.set(frame["gap"])
        self.margin.set(frame["margin"])
        self.frame_color.set(frame["color"])
        self._frame_fields()

    def _frame_fields(self):
        style = self.design["frame"]["style"]
        self.frame_reveal.set_reveal_child(style != "none")
        if style != "none":  # while closing, keep what is shown
            self.gap_row.set_no_show_all(style != "double")
            self.gap_row.set_visible(style == "double")

    def on_show(self):
        for child in self.chips.get_children():
            child.destroy()
        for color in ui.ColorField.extracted:
            item = ui.add_class(Gtk.Button(tooltip_text=f"{color} as canvas colour"), "swatch")
            item.add(ui._chip(color, 20, 18))
            item.connect("clicked", lambda _b, c=color: self._use_color(c))
            self.chips.pack_start(item, False, False, 0)
        self.chips.show_all()
        self._frame_fields()
        self.redraw()

    def _use_color(self, color):
        self.canvas_color.set(color)
        self.design["canvas"]["color"] = color
        self.mode.set("solid")
        self._mode("solid")

    def _base(self, key, value):
        if not self.loading:
            self.design["base_style"][key] = value
            self._paint_editor()
            self._inspect()
            self.changed()

    def _set(self, part, key, value):
        if not self.loading:
            self.design[part][key] = value
            if part == "frame":
                self._frame_fields()
            else:
                self._paint_editor()
            self.changed()

    def _mode(self, mode):
        if mode == "image":
            try:
                self.design["canvas"]["image"] = creator.snapshot_current()
            except OSError as e:
                self.app.say(f"Cannot use the current wallpaper: {e}", error=True)
        self._set("canvas", "mode", mode)

    # ---- the editor
    def _inserting(self, buffer, where, text, _length):
        if "\n" in text or "\r" in text:  # one line only
            buffer.stop_emission_by_name("insert-text")
            clean = text.replace("\r", "").replace("\n", " ")
            if clean.strip():
                buffer.insert(where, clean)
            return
        richtext.splice(self.chars, where.get_offset(), 0, len(text))

    def _deleting(self, _buffer, start, end):
        richtext.splice(self.chars, start.get_offset(), end.get_offset() - start.get_offset(), 0)

    def _selection(self):
        bounds = self.buffer.get_selection_bounds()
        return (bounds[0].get_offset(), bounds[1].get_offset()) if bounds else None

    def _marked(self, _buffer, _where, mark):
        if mark.get_name() in ("insert", "selection_bound"):
            GLib.idle_add(self._inspect)

    def _inspect(self):
        """Show the style of the selection; highlight it once when it is new."""
        selection = self._selection()
        self.inspector.set_sensitive(bool(selection))
        if not selection:
            self.range_label.set_text("Select letters to style them on their own.")
            self.last = None
            return False
        start, end = selection
        text = self.buffer.get_text(*self.buffer.get_bounds(), False)
        self.range_label.set_text(f"SELECTION {start}–{end}  “{text[start:end]}”")
        base, over = self.design["base_style"], self.chars[start]
        was, self.loading = self.loading, True
        self.s_color.set(over.get("color", base["color"]))
        self.s_weight.set_active_id(over.get("weight", base["weight"]))
        self.s_italic.set_active(over.get("italic", base["italic"]))
        self.s_scale.set(over.get("size_scale", 1.0))
        self.s_rise.set(-over.get("dy", 0))
        self.s_track.set(over.get("tracking", base["tracking"]))
        self.loading = was
        if selection != getattr(self, "last", None):
            self.last = selection
            self._highlight(*selection)
        return False

    def _highlight(self, start, end):
        """A coral flash over newly selected letters that settles away."""
        self.flash += 1
        run, step = self.flash, [8]
        a, b = self.buffer.get_iter_at_offset(start), self.buffer.get_iter_at_offset(end)
        self.buffer.remove_tag(self.flash_tag, *self.buffer.get_bounds())
        self.buffer.apply_tag(self.flash_tag, a, b)

        def fade():
            if run != self.flash:
                return False
            step[0] -= 1
            self.flash_tag.props.background_rgba = Gdk.RGBA(0.88, 0.42, 0.46, step[0] / 10)
            return step[0] > 0

        fade()
        GLib.timeout_add(45, fade)

    def _override(self, key, value):
        selection = self._selection()
        if self.loading or not selection:
            return
        for i in range(*selection):
            if value == richtext.NEUTRAL.get(key):
                self.chars[i].pop(key, None)
            else:
                self.chars[i][key] = value
        self._paint_editor()
        self.changed()

    def reset_selection(self):
        selection = self._selection()
        if not selection:
            return
        for i in range(*selection):
            self.chars[i].clear()
        self._paint_editor()
        self._inspect()
        self.changed()

    def _paint_editor(self):
        """The editor shows colour, weight and slant on the canvas colour; size and rise are in the proof."""
        table = self.buffer.get_tag_table()
        for tag in self.style_tags:
            table.remove(tag)
        self.style_tags = []
        base, canvas = self.design["base_style"], self.design["canvas"]
        for i, over in enumerate(self.chars):
            color = Gdk.RGBA(*ui.rgba_of(over.get("color", base["color"])))
            italic = over.get("italic", base["italic"])
            tag = self.buffer.create_tag(None, foreground_rgba=color,
                                         weight=richtext.WEIGHTS[over.get("weight", base["weight"])],
                                         style=Pango.Style.ITALIC if italic else Pango.Style.NORMAL)
            self.buffer.apply_tag(tag, self.buffer.get_iter_at_offset(i), self.buffer.get_iter_at_offset(i + 1))
            self.style_tags.append(tag)
        self.flash_tag.set_priority(table.get_size() - 1)
        back = canvas["color"] if canvas["mode"] == "solid" else "#17181b"
        family = base["font"].replace('"', "")
        self.editor_css.load_from_data(
            f'textview, textview text {{ background-color: {back}; font-family: "{family}"; }}'.encode())

    # ---- changes, preview, output
    def current_design(self):
        design = copy.deepcopy(self.design)
        design["text"] = self.buffer.get_text(*self.buffer.get_bounds(), False)
        design["spans"] = richtext.compress(self.chars)
        return design

    def changed(self):
        if self.loading:
            return
        if not self.pending:
            self.pending = GLib.timeout_add(60, self.redraw)
        if self.current_design() != self.applied:
            self.app.staged.put("wallpaper", "text wallpaper", self.commit, self.revert, owner="design")
        else:
            self.app.staged.drop("wallpaper", owner="design")

    def redraw(self):
        self.pending = 0
        try:
            surface = creator.render(self.current_design(), self.size)
        except ERRORS as e:
            self.status.set_text(str(e))
            return False
        self.previous, self.surface, self.fade = self.surface, surface, 0.0
        self.status.set_text(f"{self.size[0]}×{self.size[1]} · {len(self.chars)} characters")

        def step():
            self.fade = min(1.0, self.fade + 0.25)
            self.preview.queue_draw()
            return self.fade < 1.0

        GLib.timeout_add(20, step)
        return False

    def _resolution(self, choice):
        self.custom.set_visible(choice == "custom")
        if choice == "custom":
            self.custom_w.show()
            self.custom_h.show()
            for child in self.custom.get_children():
                child.show()
        self.size = {"screen": self.screen, "1366": (1366, 768),
                     "custom": (self.custom_w.get_value_as_int(), self.custom_h.get_value_as_int())}[choice]
        self.previous = None
        self.redraw()

    def _draw(self, widget, cr):
        if not self.surface:
            return
        width, height = self.surface.get_width(), self.surface.get_height()
        area_w, area_h = widget.get_allocated_width(), widget.get_allocated_height()
        scale = min(area_w / width, area_h / height)
        cr.translate((area_w - width * scale) / 2, (area_h - height * scale) / 2)
        cr.scale(scale, scale)
        cr.rectangle(0, 0, width, height)
        cr.clip()
        cell = 24
        for y in range(0, height, cell):  # shows through a transparent canvas
            for x in range(0, width, cell):
                cr.set_source_rgb(*[0.30 if (x + y) // cell % 2 else 0.22] * 3)
                cr.rectangle(x, y, cell, cell)
                cr.fill()
        frames = [(self.surface, 1.0)]
        # crossfade from the last proof; never on a transparent canvas, where the old letters would show through
        if (self.fade < 1.0 and self.previous and self.design["canvas"]["mode"] != "transparent"
                and (self.previous.get_width(), self.previous.get_height()) == (width, height)):
            frames = [(self.previous, 1.0), (self.surface, self.fade)]
        for surface, alpha in frames:
            cr.set_source_surface(surface, 0, 0)
            cr.get_source().set_filter(cairo.FILTER_GOOD)
            cr.paint_with_alpha(alpha)
        if self.safe.get_active():
            self._draw_safe(cr, width, height, scale)

    def _draw_safe(self, cr, width, height, scale):
        """The strip the bar covers, and a 5 % margin."""
        gap = bar.current().get("OUTER_GAP", 8)
        top = gap + bar.style().get("height", 24) + 2
        cr.set_source_rgba(0.88, 0.42, 0.46, 0.22)
        cr.rectangle(gap, gap, width - 2 * gap, top - gap)
        cr.fill()
        cr.set_source_rgba(0.88, 0.42, 0.46, 0.9)
        cr.set_line_width(1 / scale)
        cr.set_dash([6 / scale, 4 / scale])
        cr.rectangle(width * 0.05, height * 0.05, width * 0.9, height * 0.9)
        cr.stroke()

    def commit(self):
        design = self.current_design()
        message = creator.apply(design, self.screen)
        self.applied = design
        return message

    def set_now(self):
        try:
            self.app.say(self.commit())
        except ERRORS as e:
            self.app.say(f"Could not set it: {e}", error=True)
            return
        self.app.staged.drop("wallpaper", owner="design")

    def revert(self):
        self.loading = True
        self.design = copy.deepcopy(self.applied)
        self.buffer.set_text(self.design["text"])
        self.chars[:] = richtext.expand(self.design["text"], self.design["spans"])
        self._load_widgets()
        self.loading = False
        self._paint_editor()
        self._inspect()
        self.redraw()

    def export(self):
        dialog = Gtk.FileChooserNative.new("Export PNG", self.app.window, Gtk.FileChooserAction.SAVE,
                                           "Export", None)
        dialog.set_do_overwrite_confirmation(True)
        dialog.set_current_name("wallpaper.png")
        pictures = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
        if pictures:
            dialog.set_current_folder(pictures)
        if dialog.run() == Gtk.ResponseType.ACCEPT:
            path = Path(dialog.get_filename())
            path = path if path.suffix.lower() == ".png" else path.with_name(path.name + ".png")
            try:
                creator.export(self.current_design(), path, self.size)
                self.app.say(f"Exported {path.name}")
            except ERRORS as e:
                self.app.say(f"Export failed: {e}", error=True)
        dialog.destroy()
