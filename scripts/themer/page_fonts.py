# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Fonts tab: one set of global defaults, and per component rows that inherit it or keep their own."""
from gi.repository import GLib, Gtk, Pango

import fonts
import store
import ui

UNITS = {"polybar": "px", "dunst": "pt", "kitty": "pt", "alacritty": "pt"}


class Row:
    """Family, weight and size pickers for one target (or for the global card)."""

    def __init__(self, mono, everything, values, on_change, mono_only=False, has_size=True):
        self.on_change = on_change
        self.picker = ui.FontPicker(mono, everything, values["family"], lambda _n: on_change(), mono_only)
        self.weight = Gtk.ComboBoxText()
        for key, title in (("", "Keep weight"), *((w, w) for w in fonts.WEIGHTS)):
            self.weight.append(key, title)
        self.size = ui.Numeric(7, 24, values["size"] or 12, lambda _v: on_change(), step=0.5, digits=1) \
            if has_size else None
        self.quiet = False
        self.weight.connect("changed", lambda *_: self.quiet or on_change())
        self.weight.connect("scroll-event", lambda *_: True)
        self.set(values)

    def get(self):
        return {"family": self.picker.get(), "weight": self.weight.get_active_id() or None,
                "size": self.size.get() if self.size else None}

    def set(self, values):
        self.quiet = True
        self.picker.set(values["family"])
        self.weight.set_active_id(values["weight"] if values["weight"] in fonts.WEIGHTS else "")
        if self.size and values["size"]:
            self.size.set(values["size"])
        self.quiet = False


class FontsPage:
    def __init__(self, app):
        self.app = app
        self.mono, self.everything = fonts.families(True), fonts.families(False)
        self.applied = {key: self._read(key) for key in fonts.TARGETS}
        saved = store.load()
        self.applied_inherit = {key: bool(saved["inherit"].get(key)) for key in fonts.TARGETS}
        self.applied_global = saved["global_font"] or dict(self.applied["alacritty"])
        self.own = {key: dict(value) for key, value in self.applied.items()}

        self.globals = Row(self.mono, self.everything, self.applied_global, self.changed)
        inherit_all = ui.button("Inherit everywhere", lambda: self._set_all(True))
        keep_all = ui.button("Own fonts everywhere", lambda: self._set_all(False))
        self.sample = ui.label("", wrap=True, max_width_chars=30)
        card = ui.panel("Global defaults", "02·A",
                        ui.label("One voice for the whole desktop.", "heading"),
                        ui.field("Family", self.globals.picker), ui.field("Weight", self.globals.weight),
                        ui.field("Size", self.globals.size), ui.box(inherit_all, keep_all), self.sample,
                        ui.label("Terminals take monospace fonts only. Sizes are px in the bar, pt elsewhere; "
                                 "rofi keeps its sizes.", "note", wrap=True, max_width_chars=36))
        card.set_size_request(380, -1)

        self.rows, self.switches, self.states = {}, {}, {}
        sheet = ui.box(vertical=True, spacing=0)
        for key, title in fonts.TARGETS.items():
            row = Row(self.mono, self.everything, self.applied[key], lambda k=key: self._edited(k),
                      mono_only=key in fonts.TERMINALS, has_size=bool(key in fonts.HAS_SIZE and
                                                                      self.applied[key]["size"]))
            switch = Gtk.Switch(active=self.applied_inherit[key], valign=Gtk.Align.CENTER)
            switch.connect("notify::active", lambda *_a, k=key: self._toggled(k))
            state = ui.label("", "readout", ellipsize=Pango.EllipsizeMode.END, max_width_chars=30)
            head = ui.box(ui.label(title, "heading"))
            head.pack_end(switch, False, False, 0)
            head.pack_end(ui.label("Inherit global", "eyebrow"), False, False, 0)
            controls = ui.box(row.picker, row.weight)
            if row.size:
                controls.pack_start(row.size, True, True, 0)
                controls.pack_start(ui.label(UNITS[key], "readout"), False, False, 0)
            block = ui.add_class(ui.box(head, controls, state, vertical=True, spacing=4, margin_bottom=6), "strip")
            sheet.pack_start(block, False, False, 0)
            self.rows[key], self.switches[key], self.states[key] = row, switch, state
        components = ui.panel("Components", "02·B")
        components.body.pack_start(ui.scrolled(sheet), True, True, 0)

        self.widget = ui.box(card, spacing=12)
        self.widget.pack_start(components, True, True, 0)
        self.panels = [card, components]
        self.quiet = False
        self.refresh()

    def _read(self, key):
        family, size = fonts.current(key)
        return {"family": family, "weight": fonts.weight(key), "size": float(size) if size else None}

    def on_show(self):
        pass

    def effective(self, key):
        """What the target gets when the staged changes are applied."""
        own = dict(self.own[key])
        if not self.switches[key].get_active():
            return own
        shared = self.globals.get()
        if key not in fonts.TERMINALS or shared["family"] in self.mono:
            own["family"] = shared["family"] or own["family"]
        own["weight"] = shared["weight"] or own["weight"]
        if self.rows[key].size:
            own["size"] = shared["size"]
        return own

    def _edited(self, key):
        self.own[key] = self.rows[key].get()
        self.changed()

    def _toggled(self, key):
        if not self.quiet:
            self.changed()

    def _set_all(self, value):
        for switch in self.switches.values():
            switch.set_active(value)

    def differences(self):
        found = {}
        for key in fonts.TARGETS:
            new, old = self.effective(key), self.applied[key]
            if any(new[f] is not None and new[f] != old[f] for f in ("family", "weight", "size")):
                found[key] = new
        return found

    def refresh(self):
        shared = self.globals.get()
        family = GLib.markup_escape_text(shared["family"] or "monospace")
        self.sample.set_markup(f'<span font_family="{family}" size="17000">RippSec* — 10:45\n0O 1lI |{{}}&lt;&gt;'
                               f'</span>')
        for key, row in self.rows.items():
            inherit = self.switches[key].get_active()
            for widget in (row.picker, row.weight, row.size):
                if widget:
                    widget.set_sensitive(not inherit)
            row.set(self.effective(key))
            state = "staged" if key in self.differences() else "as configured"
            if inherit and key in fonts.TERMINALS and shared["family"] not in self.mono:
                state += " · keeps its own family: the global one is proportional"
            self.states[key].set_text(state)

    def changed(self):
        self.refresh()
        inherit = {k: s.get_active() for k, s in self.switches.items()}
        count = len(self.differences())
        if count or inherit != self.applied_inherit:
            self.app.staged.put("fonts", f"fonts ({count} components)", self.commit, self.revert)
        else:
            self.app.staged.drop("fonts")

    def commit(self):
        changes = {key: (v["family"], f"{v['size']:g}" if v["size"] and key in fonts.HAS_SIZE else None, v["weight"])
                   for key, v in self.differences().items()}
        log = fonts.apply(changes, reload=False)
        touched = [line.split()[1] for line in log if line.startswith("updated")]
        if "bar" in self.app.staged.changes:  # the bar change restarts polybar itself
            touched = [t for t in touched if t != "polybar"]
        fonts._reload(touched, fonts.CFG)
        self.applied = {key: self._read(key) for key in fonts.TARGETS}
        self.own = {key: dict(value) for key, value in self.applied.items()}
        self.applied_inherit = {k: s.get_active() for k, s in self.switches.items()}
        self.applied_global = self.globals.get()
        store.update(inherit=self.applied_inherit, global_font=self.applied_global)
        self.refresh()
        return f"fonts applied ({len(touched)} components)"

    def revert(self):
        self.quiet = True
        self.own = {key: dict(value) for key, value in self.applied.items()}
        self.globals.set(self.applied_global)
        for key, switch in self.switches.items():
            switch.set_active(self.applied_inherit[key])
        self.quiet = False
        self.refresh()
