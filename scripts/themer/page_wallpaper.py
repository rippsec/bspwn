# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Wallpaper tab: the pictures of the chosen folder. Click stages one, double-click sets it at once."""
from pathlib import Path

from gi.repository import GdkPixbuf, GLib, Gtk, Pango

import ui
import wallpaper


class WallpaperPage:
    def __init__(self, app):
        self.app = app
        self.chosen = None
        self.run = 0

        self.search = Gtk.SearchEntry(placeholder_text="Search pictures", width_chars=18)
        self.search.connect("search-changed", lambda *_: self.flow.invalidate_filter())
        self.folder = ui.label("", "readout", ellipsize=Pango.EllipsizeMode.MIDDLE)
        bar = ui.box(self.search)
        bar.pack_start(self.folder, True, True, 0)
        for text, action in (("Folder…", self.choose_folder), ("Default folders", lambda: self.set_folder(None)),
                             ("Choose file…", self.choose_file), ("Bundled", lambda: self.set_now(None))):
            bar.pack_start(ui.button(text, action), False, False, 0)

        self.flow = Gtk.FlowBox(valign=Gtk.Align.START, max_children_per_line=6, min_children_per_line=2,
                                homogeneous=True, activate_on_single_click=False)
        self.flow.set_filter_func(lambda c: self.search.get_text().lower() in c.path.name.lower())
        self.flow.connect("child-activated", lambda _f, c: self.set_now(c.path))
        self.flow.connect("selected-children-changed", self._selected)
        self.status = ui.label("", "note", ellipsize=Pango.EllipsizeMode.END)
        foot = ui.box()
        foot.pack_start(self.status, True, True, 0)
        foot.pack_end(ui.button("Set now", self.set_selected, "secondary"), False, False, 0)

        sheet = ui.panel("Contact sheet", "03·A", bar)
        sheet.body.pack_start(ui.scrolled(self.flow), True, True, 0)
        sheet.body.pack_start(foot, False, False, 0)

        card = ui.panel("Typeset your own", "03·B",
                        ui.label("Create custom text wallpaper", "heading", wrap=True, max_width_chars=16),
                        ui.label("One line, styled letter by letter, on a colour, a picture or nothing.",
                                 "note", wrap=True, max_width_chars=24),
                        ui.button("Open the Create tab →", lambda: app.goto("create"), "primary"))
        card.set_valign(Gtk.Align.START)
        card.set_size_request(250, -1)

        self.widget = ui.box(spacing=12)
        self.widget.pack_start(sheet, True, True, 0)
        self.widget.pack_start(card, False, False, 0)
        self.panels = [sheet, card]
        self.fill()

    def on_show(self):
        self._badges()

    def fill(self):
        self.run = run = self.run + 1
        for child in self.flow.get_children():
            child.destroy()
        chosen = wallpaper.folder()
        self.folder.set_text("Bundled and ~/Pictures/wallpapers" if chosen is None else str(chosen))
        try:
            paths = wallpaper.available()
        except OSError as e:
            self.status.set_text(f"Could not read the folder: {e}")
            return
        if chosen is not None and not chosen.is_dir():
            self.status.set_text("That folder no longer exists; choose another one.")
        elif not paths:
            self.status.set_text("No pictures in this folder.")
        else:
            self.status.set_text("Click to stage a picture; double-click to set it now.")
        queue = iter(paths)

        def step():  # one thumbnail per idle cycle: a large folder does not freeze the window
            path = next(queue, None) if run == self.run else None
            if path is None:
                return False
            self._add(path)
            return True

        GLib.idle_add(step, priority=GLib.PRIORITY_LOW)

    def _add(self, path):
        try:
            picture = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), 200, 113, False)
        except GLib.Error:
            return
        overlay = Gtk.Overlay()
        overlay.add(Gtk.Image.new_from_pixbuf(picture))
        badge = ui.label("CURRENT", "badge", "live", "on-picture", halign=Gtk.Align.START, valign=Gtk.Align.START,
                         margin=5, no_show_all=True)
        overlay.add_overlay(badge)
        name = ui.label(path.name, "readout", xalign=0.5, ellipsize=Pango.EllipsizeMode.END, max_width_chars=24)
        child = Gtk.FlowBoxChild()
        child.path, child.badge = path, badge
        child.add(ui.box(overlay, name, vertical=True, spacing=4))
        child.show_all()
        self.flow.add(child)
        self._badges()

    def _badges(self):
        current = wallpaper.current_source()
        for child in self.flow.get_children():
            child.badge.set_visible(current is not None and child.path.resolve() == current.resolve())

    def _selected(self, *_):
        picked = self.flow.get_selected_children()
        if not picked:
            return
        path = picked[0].path
        current = wallpaper.current_source()
        if current and path.resolve() == current.resolve():
            self.chosen = None
            self.app.staged.drop("wallpaper", owner="picture")
            return
        self.chosen = path
        self.app.staged.put("wallpaper", f"wallpaper {path.name}", self.commit, self.revert, owner="picture")

    def commit(self):
        message = wallpaper.apply(self.chosen)
        self.chosen = None
        self._badges()
        return message

    def revert(self):
        self.chosen = None
        self.flow.unselect_all()

    def set_now(self, path):
        try:
            self.app.say(wallpaper.apply(path))
        except Exception as e:  # reported in the window, never a crash
            self.app.say(f"Could not set it: {e}", error=True)
            return
        self.app.staged.drop("wallpaper", owner="picture")
        self._badges()

    def set_selected(self):
        picked = self.flow.get_selected_children()
        if picked:
            self.set_now(picked[0].path)
        else:
            self.app.say("Select a picture first.", error=True)

    def set_folder(self, path):
        try:
            wallpaper.set_folder(path)
        except OSError as e:
            self.app.say(f"Could not use that folder: {e}", error=True)
            return
        self.fill()

    def choose_folder(self):
        dialog = Gtk.FileChooserNative.new("Choose a wallpaper folder", self.app.window,
                                           Gtk.FileChooserAction.SELECT_FOLDER, "Show", None)
        start = wallpaper.folder() or Path("/usr/share/backgrounds")
        if start.is_dir():
            dialog.set_current_folder(str(start))
        if dialog.run() == Gtk.ResponseType.ACCEPT:
            self.set_folder(dialog.get_filename())
        dialog.destroy()

    def choose_file(self):
        dialog = Gtk.FileChooserNative.new("Choose a wallpaper", self.app.window, Gtk.FileChooserAction.OPEN,
                                           "Set", None)
        images = Gtk.FileFilter()
        images.set_name("Images")
        images.add_pixbuf_formats()
        dialog.add_filter(images)
        if dialog.run() == Gtk.ResponseType.ACCEPT:
            self.set_now(Path(dialog.get_filename()))
        dialog.destroy()
