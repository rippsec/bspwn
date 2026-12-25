#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""themer - live GTK / icon theme switcher for the bspwn rice.

GUI:  themer.py                      pick a theme: the window previews it live, Apply commits it
CLI:  themer.py --gtk NAME --icons NAME   apply without a window
      themer.py --list | --current
      themer.py --outer-gap N --island-gap N  gap around the screen / between bar islands
      themer.py --wallpaper IMAGE|default
      themer.py create [--text WORDS:#rrggbb] [--frame single|double] ...   (themer create -h)
      themer.py --wallpaper-folder DIR|default | --list-wallpapers
      themer.py --font "FAMILY" [--weight Regular|Medium|Bold] [--size N] [--for polybar,rofi,dunst,kitty,alacritty]

Apply writes every place a theme name lives and reloads it live (no relogin):
  xsettingsd + gsettings            running GTK2/3/4 apps (live)
  gtk-3.0 / gtk-4.0 settings.ini    GTK apps started later
  ~/.gtkrc-2.0                      GTK2 apps
  qt5ct / qt6ct icon_theme          Qt apps (icons apply to apps started afterwards)
  rofi launch/launchpad .rasi       rofi menus (read at every launch)
  bspwm modes/<mode>.conf           so scripts/mode.sh / `bspc wm -r` keep the choice
"""
import argparse
import configparser
import os
import re
import subprocess
import sys
from pathlib import Path

import bar
import creator
import fonts
import wallpaper

HOME = Path.home()
CFG = HOME / ".config"
GTK_DIRS = [HOME / ".themes", HOME / ".local/share/themes", Path("/usr/share/themes")]
ICON_DIRS = [HOME / ".icons", HOME / ".local/share/icons", Path("/usr/share/icons")]
REPO_GTKRC = Path(__file__).resolve().parents[2] / "dot/.gtkrc-2.0"  # tracked copy of ~/.gtkrc-2.0
HIDDEN_ICON_THEMES = {"hicolor", "default", "locolor"}


# ---------------------------------------------------------------- discovery
def discover_gtk():
    found = {}
    for d in GTK_DIRS:
        if not d.is_dir():
            continue
        for p in sorted(d.iterdir()):
            if p.name not in found and (p / "gtk-3.0").is_dir():
                found[p.name] = p
    return sorted(found, key=str.lower)


def discover_icons():
    found = {}
    for d in ICON_DIRS:
        if not d.is_dir():
            continue
        for p in sorted(d.iterdir()):
            idx = p / "index.theme"
            if p.name in found or p.name in HIDDEN_ICON_THEMES or not idx.is_file():
                continue
            cp = configparser.ConfigParser(strict=False, interpolation=None)
            try:
                cp.read(idx, encoding="utf-8")
                sect = cp["Icon Theme"]
            except (configparser.Error, KeyError, UnicodeDecodeError):
                continue
            # skip cursor-only themes and hidden ones: a real icon theme lists Directories
            if sect.get("Hidden", "false").lower() == "true" or not sect.get("Directories", "").strip():
                continue
            found[p.name] = p
    return sorted(found, key=str.lower)


def current():
    """What is live right now: xsettingsd first, gsettings as a fallback."""
    gtk = icons = None
    xs = CFG / "xsettingsd/xsettingsd.conf"
    if xs.is_file():
        t = xs.read_text()
        m = re.search(r'^Net/ThemeName\s+"([^"]*)"', t, re.M)
        gtk = m.group(1) if m else None
        m = re.search(r'^Net/IconThemeName\s+"([^"]*)"', t, re.M)
        icons = m.group(1) if m else None
    if not gtk:
        gtk = _gsettings_get("gtk-theme")
    if not icons:
        icons = _gsettings_get("icon-theme")
    return gtk, icons


def _gsettings_get(key):
    try:
        out = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", key],
                             capture_output=True, text=True, timeout=5).stdout.strip()
        return out.strip("'") or None
    except (OSError, subprocess.SubprocessError):
        return None


# ---------------------------------------------------------------- applying
def _rewrite(path, pattern, repl, append=None):
    """Regex-replace in a file (written in place, so symlinks keep working).
    Returns True when the file changed. `append` is added if the pattern is absent."""
    path = Path(path)
    if not path.is_file():
        return False
    text = path.read_text()
    new, n = re.subn(pattern, repl, text, flags=re.M)
    if n == 0 and append is not None:
        new = text + ("" if text.endswith("\n") or not text else "\n") + append + "\n"
    if new == text:
        return False
    path.write_text(new)
    return True


def _current_mode():
    try:
        mode = (HOME / ".cache/bspwn-mode").read_text().strip()
    except OSError:
        mode = ""
    conf = CFG / f"bspwm/modes/{mode}.conf"
    return conf if mode and conf.is_file() else CFG / "bspwm/modes/cockpit.conf"


def _gtkrc_files():
    files = [HOME / ".gtkrc-2.0"]
    if REPO_GTKRC.is_file() and not (files[0].exists() and files[0].samefile(REPO_GTKRC)):
        files.append(REPO_GTKRC)
    return files


def apply(gtk=None, icons=None):
    """Apply a GTK theme and/or icon theme everywhere. Returns a list of what changed."""
    log = []

    def note(changed, what):
        log.append(("updated " if changed else "unchanged ") + what)

    if gtk:
        note(_rewrite(CFG / "xsettingsd/xsettingsd.conf", r'^Net/ThemeName\s.*$',
                      f'Net/ThemeName "{gtk}"', f'Net/ThemeName "{gtk}"'), "xsettingsd (GTK theme)")
        for v in ("3", "4"):
            note(_rewrite(CFG / f"gtk-{v}.0/settings.ini", r'^gtk-theme-name\s*=.*$',
                          f"gtk-theme-name={gtk}"), f"gtk-{v}.0 settings.ini (GTK theme)")
        for rc in _gtkrc_files():
            note(_rewrite(rc, r'^gtk-theme-name\s*=.*$', f'gtk-theme-name="{gtk}"',
                          f'gtk-theme-name="{gtk}"'), f"{rc.name} (GTK theme)")
        note(_rewrite(_current_mode(), r'^GTK_THEME_NAME=.*$', f'GTK_THEME_NAME="{gtk}"'),
             "bspwm mode profile (GTK theme)")
    if icons:
        note(_rewrite(CFG / "xsettingsd/xsettingsd.conf", r'^Net/IconThemeName\s.*$',
                      f'Net/IconThemeName "{icons}"', f'Net/IconThemeName "{icons}"'), "xsettingsd (icons)")
        for v in ("3", "4"):
            note(_rewrite(CFG / f"gtk-{v}.0/settings.ini", r'^gtk-icon-theme-name\s*=.*$',
                          f"gtk-icon-theme-name={icons}"), f"gtk-{v}.0 settings.ini (icons)")
        for rc in _gtkrc_files():
            note(_rewrite(rc, r'^gtk-icon-theme-name\s*=.*$', f'gtk-icon-theme-name="{icons}"',
                          f'gtk-icon-theme-name="{icons}"'), f"{rc.name} (icons)")
        for q in ("qt5ct", "qt6ct"):
            note(_rewrite(CFG / f"{q}/{q}.conf", r'^icon_theme=.*$', f"icon_theme={icons}"), f"{q} (icons)")
        for rasi in ("launch.rasi", "launchpad.rasi"):
            note(_rewrite(CFG / f"rofi/{rasi}", r'^(\s*)icon-theme:(\s*).*$',
                          lambda m: f'{m[1]}icon-theme:{m[2]}"{icons}";'), f"rofi {rasi} (icons)")
        note(_rewrite(_current_mode(), r'^ICON_THEME=.*$', f'ICON_THEME="{icons}"'),
             "bspwm mode profile (icons)")

    # reload: xsettingsd re-reads on SIGHUP and pushes the change to every running GTK app
    if subprocess.run(["pgrep", "-x", "xsettingsd"], capture_output=True).returncode == 0:
        subprocess.run(["pkill", "-HUP", "-x", "xsettingsd"])
    else:
        subprocess.Popen(["xsettingsd"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    for key, val in (("gtk-theme", gtk), ("icon-theme", icons)):  # GTK4 / libadwaita via dconf
        if val:
            try:
                subprocess.run(["gsettings", "set", "org.gnome.desktop.interface", key, val],
                               capture_output=True, timeout=5)
            except (OSError, subprocess.SubprocessError):
                log.append(f"gsettings {key} failed")
    return log


# ---------------------------------------------------------------- GUI
def run_gui():
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf, GLib, Gtk, Pango

    ICON_SAMPLES = [
        "folder", "user-home", "user-trash", "text-x-generic", "image-x-generic", "audio-x-generic",
        "video-x-generic", "application-x-executable", "utilities-terminal", "web-browser",
        "preferences-system", "system-file-manager", "accessories-calculator", "drive-harddisk",
        "network-wired", "camera-photo", "audio-volume-high", "mail-unread", "system-search",
        "document-open", "edit-copy", "list-add", "media-playback-start", "dialog-warning",
    ]

    class Themer(Gtk.Window):
        def __init__(self):
            super().__init__(title="Themer")
            self.set_default_size(1000, 640)
            self.set_icon_name("preferences-desktop-theme")
            self.settings = Gtk.Settings.get_default()
            self.gtk_names, self.icon_names = discover_gtk(), discover_icons()
            self.applied_gtk, self.applied_icons = current()
            self.sel_gtk, self.sel_icons = self.applied_gtk, self.applied_icons
            self.rows = {"gtk": {}, "icons": {}}
            self._building = True

            hb = Gtk.HeaderBar(show_close_button=True, title="Themer",
                               subtitle="GTK + icon themes, live")
            self.set_titlebar(hb)
            self.apply_btn = Gtk.Button(label="Apply")
            self.apply_btn.get_style_context().add_class("suggested-action")
            self.apply_btn.connect("clicked", lambda *_: self.on_apply())
            self.revert_btn = Gtk.Button(label="Revert preview")
            self.revert_btn.connect("clicked", lambda *_: self.on_revert())
            hb.pack_end(self.apply_btn)
            hb.pack_end(self.revert_btn)

            root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12,
                           margin=12)
            self.stack = Gtk.Stack()
            self.stack.add_titled(root, "themes", "Themes")
            self.stack.add_titled(self._fonts_page(), "fonts", "Fonts")
            self.stack.add_titled(self._wallpaper_page(), "wallpaper", "Wallpaper")
            self.stack.add_titled(creator.gui_page(self, fonts.families(False)), "create", "Create")
            self.stack.add_titled(self._bar_page(), "bar", "Bar")
            self.stack.connect("notify::visible-child-name", self._on_page)
            hb.set_custom_title(Gtk.StackSwitcher(stack=self.stack))
            self.add(self.stack)

            lists = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            lists.set_size_request(280, -1)
            lists.set_hexpand(False)  # keep the spare width for the preview
            lists.pack_start(self._list("GTK theme", self.gtk_names, "gtk", self.applied_gtk), True, True, 0)
            lists.pack_start(self._list("Icon theme", self.icon_names, "icons", self.applied_icons), True, True, 0)
            root.pack_start(lists, False, False, 0)
            root.pack_start(self._preview(), True, True, 0)

            self.status = Gtk.Label(xalign=0, wrap=True, selectable=True)
            self.status.get_style_context().add_class("dim-label")
            self.connect("key-press-event", self._on_key)
            self._building = False
            self._select_initial()
            self._set_status("Select a theme to preview it here. Apply makes it live system-wide "
                             "(Ctrl+Enter).")
            self.status_box.pack_start(self.status, True, True, 0)

        # -- fonts page
        def _on_page(self, *_):
            themes = self.stack.get_visible_child_name() == "themes"
            self.apply_btn.set_visible(themes)
            self.revert_btn.set_visible(themes)

        def _font_combo(self, names, active):
            combo = Gtk.ComboBoxText(hexpand=True)
            if active and active not in names:
                names = sorted(names + [active], key=str.lower)
            for n in names:
                combo.append(n, n)
            if active:
                combo.set_active_id(active)
            return combo

        def _weight_combo(self, active):
            combo = Gtk.ComboBoxText()
            combo.append("", "Keep weight")
            for w in fonts.WEIGHTS:
                combo.append(w, w)
            combo.set_active_id(active if active in fonts.WEIGHTS else "")
            return combo

        def _fonts_page(self):
            page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=16)
            self.all_fonts = Gtk.CheckButton(label="Show proportional fonts too (not for terminals)")
            self.all_fonts.connect("toggled", lambda *_: self._fill_fonts())
            self.font_grid = Gtk.Grid(column_spacing=12, row_spacing=8)
            self.font_sample = Gtk.Label(label="CPU 12%  10:45  https://example.org  0O 1lI |  oit", xalign=0)
            self.font_status = Gtk.Label(xalign=0, wrap=True)
            page.pack_start(self.font_grid, False, False, 0)
            page.pack_start(self.all_fonts, False, False, 0)
            page.pack_start(self.font_sample, False, False, 8)
            page.pack_start(self.font_status, False, False, 0)
            self._fill_fonts()
            return page

        def _preview_font(self, combo):
            name = combo.get_active_id()
            if name:
                attrs = Pango.AttrList()
                desc = Pango.FontDescription()
                desc.set_family(name)
                desc.set_absolute_size(16 * Pango.SCALE)
                attrs.insert(Pango.attr_font_desc_new(desc))
                self.font_sample.set_attributes(attrs)

        def _fill_fonts(self):
            for child in self.font_grid.get_children():
                child.destroy()
            mono = fonts.families(True)
            any_font = fonts.families(False) if self.all_fonts.get_active() else mono
            self.font_rows = {}
            self.all_combo = self._font_combo(any_font, None)
            self.all_combo.connect("changed", self._preview_font)
            all_weight = self._weight_combo(None)
            btn = Gtk.Button(label="Apply to all")
            btn.connect("clicked", lambda *_: self.on_fonts(list(fonts.TARGETS), self.all_combo, weight=all_weight))
            self.weight_rows = {}
            self.font_grid.attach(Gtk.Label(label="<b>All of them</b>", use_markup=True, xalign=0), 0, 0, 1, 1)
            self.font_grid.attach(self.all_combo, 1, 0, 1, 1)
            self.font_grid.attach(all_weight, 2, 0, 1, 1)
            self.font_grid.attach(btn, 4, 0, 1, 1)
            for i, (key, title) in enumerate(fonts.TARGETS.items(), start=1):
                family, size = fonts.current(key)
                combo = self._font_combo(mono if key in fonts.TERMINALS else any_font, family)
                combo.connect("changed", self._preview_font)
                spin = None
                if key in fonts.HAS_SIZE and size:
                    spin = Gtk.SpinButton.new_with_range(7, 24, 1)
                    spin.set_value(float(size))
                one = Gtk.Button(label="Apply")
                heavy = self._weight_combo(fonts.weight(key))
                self.weight_rows[key] = heavy
                one.connect("clicked",
                            lambda _b, k=key, c=combo, s=spin, w=heavy: self.on_fonts([k], c, s, w))
                self.font_grid.attach(heavy, 2, i, 1, 1)
                self.font_grid.attach(Gtk.Label(label=title, xalign=0), 0, i, 1, 1)
                self.font_grid.attach(combo, 1, i, 1, 1)
                if spin:
                    self.font_grid.attach(spin, 3, i, 1, 1)
                self.font_grid.attach(one, 4, i, 1, 1)
                self.font_rows[key] = combo
            self.font_grid.show_all()

        def on_fonts(self, targets, combo, spin=None, weight=None):
            family = combo.get_active_id()
            wanted = (weight.get_active_id() if weight else None) or None
            if not family and not wanted:
                self.font_status.set_text("Pick a font or a weight first.")
                return
            if family and family not in fonts.families(True):
                targets = [t for t in targets if t not in fonts.TERMINALS]
            size = f"{spin.get_value():g}" if spin else None
            try:
                log = fonts.apply({t: (family, size, wanted) for t in targets})
            except Exception as e:  # surface, never crash the GUI
                self.font_status.set_text(f"Apply failed: {e}")
                return
            for t in targets:
                if family:
                    self.font_rows[t].set_active_id(family)
                if wanted:
                    self.weight_rows[t].set_active_id(wanted)
            what = " ".join(x for x in (family, wanted) if x)
            self.font_status.set_text(f"{what}: " + ", ".join(log) + ". Rofi uses it at its next launch.")

        # -- bar page
        def _bar_page(self):
            page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=16)
            grid = Gtk.Grid(column_spacing=12, row_spacing=8)
            values = bar.current()
            spins = {}
            for i, (key, title) in enumerate(bar.KEYS.items()):
                if key not in values:
                    continue
                spins[key] = Gtk.SpinButton.new_with_range(0, bar.MAX, 1)
                spins[key].set_value(values[key])
                grid.attach(Gtk.Label(label=f"{title} (px)", xalign=0), 0, i, 1, 1)
                grid.attach(spins[key], 1, i, 1, 1)
            status = Gtk.Label(xalign=0, wrap=True)

            def on_apply(_button):
                try:
                    status.set_text(bar.apply({k: s.get_value_as_int() for k, s in spins.items()}))
                except Exception as e:  # surface, never crash the GUI
                    status.set_text(f"Apply failed: {e}")

            btn = Gtk.Button(label="Apply", halign=Gtk.Align.START, sensitive=bool(spins))
            btn.connect("clicked", on_apply)
            if not spins:
                status.set_text("No spacing variables found.")
            for w in (grid, btn, status):
                page.pack_start(w, False, False, 0)
            return page

        # -- wallpaper page
        def _wallpaper_page(self):
            page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=12)
            self.wall_flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.SINGLE, valign=Gtk.Align.START,
                                         min_children_per_line=2, max_children_per_line=6,
                                         activate_on_single_click=False)
            self.wall_flow.connect("child-activated", lambda _f, c: self.on_wallpaper(c.path))
            top = Gtk.Box(spacing=8)
            self.folder_label = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE)
            top.pack_start(self.folder_label, True, True, 0)
            for text, action in (("Folder\u2026", self.on_choose_folder),
                                 ("Default folders", lambda: self.on_folder(None))):
                b = Gtk.Button(label=text)
                b.connect("clicked", lambda _b, a=action: a())
                top.pack_start(b, False, False, 0)
            page.pack_start(top, False, False, 0)
            sw = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
            sw.add(self.wall_flow)
            page.pack_start(sw, True, True, 0)
            bar = Gtk.Box(spacing=8)
            self.wall_status = Gtk.Label(label="Double-click a picture, or select it and press Set.",
                                         xalign=0, ellipsize=Pango.EllipsizeMode.END)
            bar.pack_start(self.wall_status, True, True, 0)
            for text, action in (("Choose file\u2026", self.on_choose_wallpaper),
                                 ("Default", lambda: self.on_wallpaper(None)),
                                 ("Set", self.on_set_selected)):
                b = Gtk.Button(label=text)
                b.connect("clicked", lambda _b, a=action: a())
                bar.pack_start(b, False, False, 0)
            page.pack_start(bar, False, False, 0)
            self._fill_wallpapers()
            return page

        def _fill_wallpapers(self):
            for child in self.wall_flow.get_children():
                child.destroy()
            chosen = wallpaper.folder()
            self.folder_label.set_text("Bundled and ~/Pictures/wallpapers" if chosen is None else str(chosen))
            try:
                paths = wallpaper.available()
            except OSError as e:
                self.wall_status.set_text(f"Could not read the folder: {e}")
                return
            self._load_thumbs(paths)
            if chosen is not None and not chosen.is_dir():
                self.wall_status.set_text("That folder no longer exists; choose another one.")
            elif not paths:
                self.wall_status.set_text("No pictures in this folder.")
            else:
                self.wall_status.set_text("Double-click a picture, or select it and press Set.")

        def on_choose_folder(self):
            dlg = Gtk.FileChooserNative.new("Choose a wallpaper folder", self,
                                            Gtk.FileChooserAction.SELECT_FOLDER, "Show", None)
            start = wallpaper.folder() or Path("/usr/share/backgrounds")
            if start.is_dir():
                dlg.set_current_folder(str(start))
            if dlg.run() == Gtk.ResponseType.ACCEPT:
                self.on_folder(dlg.get_filename())
            dlg.destroy()

        def on_folder(self, path):
            try:
                wallpaper.set_folder(path)
            except OSError as e:
                self.wall_status.set_text(f"Could not use that folder: {e}")
                return
            self._fill_wallpapers()

        def _load_thumbs(self, paths):
            """Add thumbnails one per idle cycle, so that a large folder does not freeze the window."""
            self._thumb_run = run = getattr(self, "_thumb_run", 0) + 1
            queue = iter(paths)

            def step():
                path = next(queue, None) if run == self._thumb_run else None  # a newer folder stops this run
                if path is None:
                    return False
                self._add_thumb(path)
                return True

            GLib.idle_add(step, priority=GLib.PRIORITY_LOW)

        def _add_thumb(self, path):
            try:
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), 200, 113, True)
            except GLib.Error:
                return
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, margin=4)
            box.pack_start(Gtk.Image.new_from_pixbuf(pb), False, False, 0)
            box.pack_start(Gtk.Label(label=path.name, ellipsize=Pango.EllipsizeMode.END, max_width_chars=24),
                           False, False, 0)
            child = Gtk.FlowBoxChild()
            child.path = path
            child.add(box)
            child.show_all()
            self.wall_flow.add(child)

        def on_set_selected(self):
            chosen = self.wall_flow.get_selected_children()
            if chosen:
                self.on_wallpaper(chosen[0].path)
            else:
                self.wall_status.set_text("Select a picture first.")

        def on_choose_wallpaper(self):
            dlg = Gtk.FileChooserNative.new("Choose a wallpaper", self, Gtk.FileChooserAction.OPEN, "Set", None)
            images = Gtk.FileFilter()
            images.set_name("Images")
            images.add_pixbuf_formats()
            dlg.add_filter(images)
            if dlg.run() == Gtk.ResponseType.ACCEPT:
                self.on_wallpaper(dlg.get_filename())
            dlg.destroy()

        def on_wallpaper(self, path):
            try:
                self.wall_status.set_text(wallpaper.apply(path))
            except Exception as e:  # surface, never crash the GUI
                self.wall_status.set_text(f"Could not set it: {e}")

        # -- widgets
        def _list(self, title, names, kind, active):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            lbl = Gtk.Label(xalign=0, use_markup=True)
            lbl.set_markup(f"<b>{GLib.markup_escape_text(title)}</b>  <small>({len(names)})</small>")
            box.pack_start(lbl, False, False, 0)
            sw = Gtk.ScrolledWindow(hexpand=True, vexpand=True, shadow_type=Gtk.ShadowType.IN)
            lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
            for n in names:
                row = Gtk.ListBoxRow()
                row.name = n
                h = Gtk.Box(spacing=6, margin=6)
                lab = Gtk.Label(label=n, xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END)
                mark = Gtk.Label(label="")
                h.pack_start(lab, True, True, 0)
                h.pack_end(mark, False, False, 0)
                row.add(h)
                row.mark = mark
                lb.add(row)
                self.rows[kind][n] = row
            lb.connect("row-selected", self._on_row, kind)
            sw.add(lb)
            box.pack_start(sw, True, True, 0)
            setattr(self, f"lb_{kind}", lb)
            self._mark(kind, active)
            return box

        def _preview(self):
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            self.name_lbl = Gtk.Label(xalign=0, use_markup=True)
            col.pack_start(self.name_lbl, False, False, 0)

            frame = Gtk.Frame(label=" Icons ")
            self.icon_store = Gtk.ListStore(GdkPixbuf.Pixbuf, str)
            iv = Gtk.IconView(model=self.icon_store, item_width=84, columns=-1,
                              margin=6, selection_mode=Gtk.SelectionMode.NONE)
            iv.set_pixbuf_column(0)
            iv.set_text_column(1)
            iv.set_item_orientation(Gtk.Orientation.VERTICAL)
            sw = Gtk.ScrolledWindow(min_content_height=250, hexpand=True,
                                    hscrollbar_policy=Gtk.PolicyType.NEVER)
            sw.add(iv)
            frame.add(sw)
            col.pack_start(frame, True, True, 0)

            frame2 = Gtk.Frame(label=" Widgets ")
            g = Gtk.Grid(column_spacing=12, row_spacing=8, margin=10)
            btn = Gtk.Button(label="Button")
            sug = Gtk.Button(label="Suggested")
            sug.get_style_context().add_class("suggested-action")
            des = Gtk.Button(label="Destructive")
            des.get_style_context().add_class("destructive-action")
            ib = Gtk.Button.new_from_icon_name("document-open", Gtk.IconSize.BUTTON)
            bar = Gtk.Box(spacing=6)
            for w in (btn, sug, des, ib):
                bar.pack_start(w, False, False, 0)
            g.attach(bar, 0, 0, 2, 1)
            ent = Gtk.Entry(text="Text entry", hexpand=True)
            g.attach(ent, 0, 1, 1, 1)
            combo = Gtk.ComboBoxText()
            for t in ("Combo box", "Second", "Third"):
                combo.append_text(t)
            combo.set_active(0)
            g.attach(combo, 1, 1, 1, 1)
            chk = Gtk.CheckButton(label="Check", active=True)
            rad = Gtk.RadioButton(label="Radio")
            sw_ = Gtk.Switch(active=True, halign=Gtk.Align.START)
            row = Gtk.Box(spacing=14)
            for w in (chk, rad, sw_):
                row.pack_start(w, False, False, 0)
            g.attach(row, 0, 2, 2, 1)
            prog = Gtk.ProgressBar(fraction=0.6, hexpand=True)
            scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
            scale.set_value(40)
            scale.set_draw_value(False)
            g.attach(prog, 0, 3, 1, 1)
            g.attach(scale, 1, 3, 1, 1)
            ls = Gtk.ListStore(str, str)
            for a, b in (("Selected row (highlight colour)", "Folder"), ("Normal row", "Document"),
                         ("Another row", "Folder")):
                ls.append([a, b])
            tv = Gtk.TreeView(model=ls, hexpand=True, headers_visible=True)
            for i, t in enumerate(("Name", "Type")):
                tv.append_column(Gtk.TreeViewColumn(t, Gtk.CellRendererText(), text=i))
            tv.get_selection().select_path(Gtk.TreePath.new_first())
            g.attach(tv, 0, 4, 2, 1)
            frame2.add(g)
            col.pack_start(frame2, False, False, 0)

            self.status_box = Gtk.Box()
            col.pack_start(self.status_box, False, False, 0)
            return col

        # -- state
        def _mark(self, kind, name):
            for n, row in self.rows[kind].items():
                row.mark.set_text("✓ applied" if n == name else "")

        def _select_initial(self):
            for kind, name in (("gtk", self.applied_gtk), ("icons", self.applied_icons)):
                row = self.rows[kind].get(name)
                lb = getattr(self, f"lb_{kind}")
                if row is not None:
                    lb.select_row(row)
                    row.grab_focus()
            self._refresh_preview()

        def _on_row(self, lb, row, kind):
            if self._building or row is None:
                return
            if kind == "gtk":
                self.sel_gtk = row.name
            else:
                self.sel_icons = row.name
            self._refresh_preview()

        def _refresh_preview(self):
            # the window itself takes the theme: this is the live preview
            if self.sel_gtk:
                self.settings.set_property("gtk-theme-name", self.sel_gtk)
            if self.sel_icons:
                self.settings.set_property("gtk-icon-theme-name", self.sel_icons)
                self._load_icons(self.sel_icons)
            esc = GLib.markup_escape_text
            self.name_lbl.set_markup(f"Previewing  <b>{esc(self.sel_gtk or '?')}</b>  +  "
                                     f"<b>{esc(self.sel_icons or '?')}</b>")
            dirty = (self.sel_gtk, self.sel_icons) != (self.applied_gtk, self.applied_icons)
            self.apply_btn.set_sensitive(dirty)
            self.revert_btn.set_sensitive(dirty)

        def _load_icons(self, name):
            self.icon_store.clear()
            theme = Gtk.IconTheme()
            theme.set_custom_theme(name)
            for n in ICON_SAMPLES:
                try:
                    pb = theme.load_icon(n, 48, Gtk.IconLookupFlags.FORCE_SIZE)
                except GLib.Error:
                    continue
                self.icon_store.append([pb, n])

        def _set_status(self, text):
            self.status.set_text(text)

        def on_apply(self):
            try:
                log = apply(self.sel_gtk, self.sel_icons)
            except Exception as e:  # surface, never crash the GUI
                self._set_status(f"Apply failed: {e}")
                return
            self.applied_gtk, self.applied_icons = self.sel_gtk, self.sel_icons
            self._mark("gtk", self.applied_gtk)
            self._mark("icons", self.applied_icons)
            n = sum(1 for x in log if x.startswith("updated"))
            self._set_status(f"Applied {self.applied_gtk} + {self.applied_icons} live ({n} configs updated). "
                             "Running GTK apps update now; Qt apps pick up icons when restarted.")
            self._refresh_preview()

        def on_revert(self):
            self._building = True
            for kind, name in (("gtk", self.applied_gtk), ("icons", self.applied_icons)):
                row = self.rows[kind].get(name)
                if row is not None:
                    getattr(self, f"lb_{kind}").select_row(row)
            self._building = False
            self.sel_gtk, self.sel_icons = self.applied_gtk, self.applied_icons
            self._refresh_preview()
            self._set_status("Preview reverted to the applied themes.")

        def _on_key(self, _w, ev):
            from gi.repository import Gdk
            ctrl = ev.state & Gdk.ModifierType.CONTROL_MASK
            if ctrl and ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
                if self.apply_btn.get_sensitive():
                    self.on_apply()
                return True
            if ev.keyval == Gdk.KEY_Escape:
                self.close()
                return True
            return False

    win = Themer()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    win._on_page()
    Gtk.main()


# ---------------------------------------------------------------- entry
def main():
    if sys.argv[1:2] == ["create"]:
        return creator.cli(sys.argv[2:])
    ap = argparse.ArgumentParser(description="Live GTK / icon theme switcher",
                                 epilog="themer create -h: make a wallpaper from text and frames")
    ap.add_argument("--gtk", help="GTK theme name to apply")
    ap.add_argument("--icons", help="icon theme name to apply")
    ap.add_argument("--list", action="store_true", help="list installed GTK and icon themes")
    ap.add_argument("--current", action="store_true", help="print the live GTK and icon theme")
    ap.add_argument("--font", help="text font family for the bar, menus, notifications and terminals")
    ap.add_argument("--weight", choices=fonts.WEIGHTS, help="weight of the normal text")
    ap.add_argument("--size", help="font size, only together with --for")
    ap.add_argument("--for", dest="targets", help="comma separated: " + ",".join(fonts.TARGETS))
    ap.add_argument("--wallpaper", help="image to use as the desktop background, or 'default'")
    ap.add_argument("--wallpaper-folder", help="folder the Wallpaper tab lists, or 'default'")
    ap.add_argument("--list-wallpapers", action="store_true", help="list the pictures of the wallpaper folder")
    ap.add_argument("--outer-gap", type=int, help="px between the screen edge and the bar and windows")
    ap.add_argument("--island-gap", type=int, help="px between two bar islands")
    a = ap.parse_args()

    gaps = {k: v for k, v in (("OUTER_GAP", a.outer_gap), ("ISLAND_GAP", a.island_gap)) if v is not None}
    if gaps:
        try:
            print(bar.apply(gaps))
        except (OSError, ValueError) as e:
            sys.exit(f"themer: {e}")
        return 0

    if a.wallpaper_folder or a.list_wallpapers:
        try:
            if a.wallpaper_folder:
                wallpaper.set_folder(None if a.wallpaper_folder == "default" else a.wallpaper_folder)
            if a.list_wallpapers:
                chosen = wallpaper.folder()
                if chosen is not None and not chosen.is_dir():
                    sys.exit(f"themer: no such folder: {chosen}")
                print("\n".join(map(str, wallpaper.available())))
        except OSError as e:
            sys.exit(f"themer: {e}")
        if not a.wallpaper:
            return 0

    if a.wallpaper:
        if a.wallpaper != "default" and not Path(a.wallpaper).is_file():
            sys.exit(f"themer: no such file: {a.wallpaper}")
        print(wallpaper.apply(None if a.wallpaper == "default" else a.wallpaper))
        return 0

    if a.font or a.size or a.weight:
        targets = a.targets.split(",") if a.targets else list(fonts.TARGETS)
        if set(targets) - set(fonts.TARGETS):
            sys.exit("themer: unknown target in --for")
        if a.size and (not a.targets or not re.fullmatch(r"\d+(\.\d+)?", a.size)):
            sys.exit("themer: --size needs a number and --for")
        if a.font and a.font not in fonts.families(False):
            sys.exit(f"themer: unknown font: {a.font}")
        if a.font and a.font not in fonts.families(True) and set(targets) & set(fonts.TERMINALS):
            sys.exit("themer: terminals need a monospace font")
        print("\n".join(fonts.apply({t: (a.font, a.size, a.weight) for t in targets})))
        return 0

    if a.list:
        print("GTK themes:\n  " + "\n  ".join(discover_gtk()))
        print("Icon themes:\n  " + "\n  ".join(discover_icons()))
        return 0
    if a.current:
        g, i = current()
        print(f"gtk={g}\nicons={i}")
        for t in fonts.TARGETS:
            print("font.{}={} {}".format(t, *fonts.current(t)))
        for k, v in bar.current().items():
            print(f"bar.{k.lower()}={v}")
        return 0
    if a.gtk or a.icons:
        if a.gtk and a.gtk not in discover_gtk():
            sys.exit(f"themer: unknown GTK theme: {a.gtk}")
        if a.icons and a.icons not in discover_icons():
            sys.exit(f"themer: unknown icon theme: {a.icons}")
        print("\n".join(apply(a.gtk, a.icons)))
        return 0
    if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        sys.exit("themer: no display; use --gtk/--icons for headless use")
    run_gui()
    return 0


if __name__ == "__main__":
    sys.exit(main())
