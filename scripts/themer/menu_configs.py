# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""The Configs button of the bottom bar: save, load, export, import and delete. Nothing asks twice."""
from pathlib import Path

from gi.repository import Gtk, Pango

import configs
import ui

ERRORS = (OSError, ValueError, RuntimeError)


class ConfigsButton(Gtk.MenuButton):
    def __init__(self, app, themer):
        super().__init__(label="Configs", direction=Gtk.ArrowType.UP)
        self.app, self.themer = app, themer

        self.name = Gtk.Entry(placeholder_text="Name", width_chars=18)
        self.name.connect("activate", lambda *_: self.save())
        row = ui.box()
        row.pack_start(self.name, True, True, 0)
        row.pack_start(ui.button("Save current", self.save), False, False, 0)
        self.rows = ui.box(vertical=True, spacing=4)
        listing = ui.scrolled(self.rows, propagate_natural_height=True, max_content_height=260)
        content = ui.box(row, listing, ui.button("Import…", self.import_file), vertical=True, margin=10)

        pop = Gtk.Popover()
        pop.add(content)
        content.show_all()
        self.set_popover(pop)
        self.connect("toggled", lambda *_: self.get_active() and self.fill())

    def fill(self):
        for child in self.rows.get_children():
            child.destroy()
        for name in configs.names():
            row = ui.box(spacing=4)
            row.pack_start(ui.label(name, ellipsize=Pango.EllipsizeMode.END, width_chars=18, max_width_chars=24),
                           True, True, 0)
            for text, action in (("Load", self.load), ("Export", self.export), ("×", self.delete)):
                row.pack_start(ui.button(text, lambda a=action, n=name: a(n)), False, False, 0)
            self.rows.pack_start(row, False, False, 0)
        if not configs.names():
            self.rows.pack_start(ui.label("Nothing saved yet.", "note"), False, False, 0)
        self.rows.show_all()

    def _try(self, what, action):
        """Run it and show the outcome in the bottom bar."""
        try:
            self.app.say(action())
            return True
        except ERRORS as e:
            self.app.say(f"{what} failed: {e}", error=True)
            return False

    def save(self):
        name = self.name.get_text().strip()

        def action():
            configs.save(name, self.themer)
            left = " Staged changes are not in it." if self.app.staged.labels() else ""
            return f"Config “{name}” saved.{left}"

        if self._try("Save", action):
            self.name.set_text("")
            self.fill()

    def load(self, name):
        self.set_active(False)
        self.app.revert()  # what is staged would otherwise be written over the config later
        self._try("Load", lambda: configs.load(name, self.themer))
        self.app.reload()

    def delete(self, name):
        def action():
            configs.delete(name)
            return f"Config “{name}” deleted."

        self._try("Delete", action)
        self.fill()

    def _choose(self, title, action, accept, suggestion=None):
        dialog = Gtk.FileChooserNative.new(title, self.app.window, action, accept, None)
        if suggestion:
            dialog.set_do_overwrite_confirmation(True)
            dialog.set_current_name(suggestion)
        only = Gtk.FileFilter()
        only.set_name("Themer configs")
        only.add_pattern("*.json")
        dialog.add_filter(only)
        chosen = dialog.get_filename() if dialog.run() == Gtk.ResponseType.ACCEPT else None
        dialog.destroy()
        return chosen

    def export(self, name):
        self.set_active(False)
        path = self._choose("Export config", Gtk.FileChooserAction.SAVE, "Export", f"{name}.json")
        if not path:
            return
        path = path if path.lower().endswith(".json") else f"{path}.json"

        def action():
            configs.export(name, path)
            return f"Exported {Path(path).name}."

        self._try("Export", action)

    def import_file(self):
        self.set_active(False)
        path = self._choose("Import config", Gtk.FileChooserAction.OPEN, "Import")
        if path:
            self._try("Import", lambda: f"Imported “{configs.add(path)}”; load it from Configs.")
