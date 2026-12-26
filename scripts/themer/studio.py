# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""The Themer window: masthead and index tabs, the pages, and the one bar that applies or reverts."""
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402

import palette  # noqa: E402
import store  # noqa: E402
import ui  # noqa: E402
import wallpaper  # noqa: E402
from staged import Staged  # noqa: E402

PAGES = (("themes", "Themes"), ("fonts", "Fonts"), ("wallpaper", "Wallpaper"), ("create", "Create"),
         ("bar", "Bar"), ("windows", "Windows"), ("system", "System"), ("terminal", "Terminal"))


class Studio:
    def __init__(self, themer, page="themes"):
        settings = Gtk.Settings.get_default()
        # a fixed base under our own stylesheet: the theme being chosen is shown in the proof sheet instead
        settings.set_property("gtk-theme-name", "Adwaita")
        self.mode = store.load()["mode"]
        settings.set_property("gtk-application-prefer-dark-theme", self.mode == "dark")
        ui.set_mode(self.mode)
        ui.ColorField.quick = palette.quick()
        self._extract()

        self.staged = Staged()
        self.staged.listeners.append(self._staged_changed)
        self.window = Gtk.Window(title="Themer")
        ui.add_class(self.window, "studio")
        self.window.set_icon_name("preferences-desktop-theme")
        self.window.set_default_size(1240, 690)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.SLIDE_LEFT_RIGHT, transition_duration=260)
        self.pages, self.builders = {}, self._builders(themer)
        self.shown = set()
        for key, _title in PAGES:
            holder = ui.box(spacing=0, margin=12)
            self.stack.add_named(holder, key)
        backdrop = ui.add_class(Gtk.EventBox(), "backdrop")
        backdrop.add(self.stack)

        root = ui.box(vertical=True, spacing=0)
        root.pack_start(self._masthead(), False, False, 0)
        root.pack_start(backdrop, True, True, 0)
        root.pack_start(self._stagebar(), False, False, 0)
        self.window.add(root)
        self.window.connect("key-press-event", self._key)
        self.window.show_all()
        self._staged_changed()
        self.goto(page)

    def _builders(self, themer):
        from page_bar import BarPage
        from page_create import CreatePage
        from page_fonts import FontsPage
        from page_system import SystemPage
        from page_terminal import TerminalPage
        from page_themes import ThemesPage
        from page_wallpaper import WallpaperPage
        from page_windows import WindowsPage

        return {"themes": lambda: ThemesPage(self, themer), "fonts": lambda: FontsPage(self),
                "wallpaper": lambda: WallpaperPage(self), "create": lambda: CreatePage(self),
                "bar": lambda: BarPage(self), "windows": lambda: WindowsPage(self),
                "system": lambda: SystemPage(self), "terminal": lambda: TerminalPage(self)}

    def _extract(self):
        try:
            ui.ColorField.extracted = palette.extracted(wallpaper.current())
        except (OSError, ValueError):
            ui.ColorField.extracted = []

    def _masthead(self):
        mark = ui.box(ui.label("Themer", "wordmark"), ui.label("*", "wordmark-dot"), spacing=1)
        nav = ui.box(spacing=2, valign=Gtk.Align.END)
        self.nav = {}
        first = None
        for number, (key, title) in enumerate(PAGES, start=1):
            item = Gtk.RadioButton.new_from_widget(first)
            item.set_mode(False)
            first = first or item
            item.add(ui.box(ui.label(f"{number:02}", "nav-number", yalign=0), ui.label(title), spacing=5))
            ui.add_class(item, "nav")
            item.connect("toggled", lambda w, k=key: w.get_active() and self.goto(k))
            self.nav[key] = item
            nav.pack_start(item, False, False, 0)
        screen = Gdk.Screen.get_default()
        stamp = ui.label(f"BSPWN · {screen.get_width()}×{screen.get_height()}", "stamp", valign=Gtk.Align.CENTER)
        modes = ui.Segmented((("dark", "Ink"), ("paper", "Paper")), self.mode, self._set_mode)
        modes.set_valign(Gtk.Align.CENTER)
        head = ui.add_class(ui.box(mark, spacing=20), "masthead")
        head.pack_start(nav, False, False, 0)
        head.pack_end(modes, False, False, 0)
        head.pack_end(stamp, False, False, 0)
        return head

    def _set_mode(self, mode):
        self.mode = mode
        Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", mode == "dark")
        ui.set_mode(mode)
        store.update(mode=mode)

    def _stagebar(self):
        self.lamp = ui.label("●", "lamp")
        self.summary = ui.label("", "readout", ellipsize=Pango.EllipsizeMode.END)
        self.message = ui.label("", "note", ellipsize=Pango.EllipsizeMode.END)
        self.revert_button = ui.button("Revert Preview", self.revert)
        self.apply_button = ui.button("Apply Changes", self.apply, "primary")
        text = ui.box(self.summary, self.message, vertical=True, spacing=0)
        self.bar = ui.add_class(ui.box(self.lamp, spacing=10), "stagebar")
        self.bar.pack_start(text, True, True, 0)
        self.bar.pack_end(self.apply_button, False, False, 0)
        self.bar.pack_end(self.revert_button, False, False, 0)
        return self.bar

    def page(self, key):
        """The page `key`, built when first needed (another tab may need it before it is shown)."""
        if key not in self.pages:
            page = self.pages[key] = self.builders[key]()
            holder = self.stack.get_child_by_name(key)
            holder.pack_start(page.widget, True, True, 0)
            holder.show_all()
        return self.pages[key]

    def desktop(self):
        """What bar, windows and apps look like with everything that is staged."""
        import colors
        system = self.pages.get("system")
        return {"bar": self.page("bar").values(), "windows": self.page("windows").values(),
                "apps": {**(system.apps if system else colors.current()), **self.page("terminal").values()}}

    def goto(self, key):
        if key not in self.shown:
            self.shown.add(key)
            holder = self.stack.get_child_by_name(key)
            try:
                self._reveal(self.page(key).panels)
            except Exception as e:  # one broken page must not take the window down
                holder.pack_start(ui.label(f"This page is unavailable: {e}", "error", wrap=True), True, True, 0)
                holder.show_all()
        self.stack.set_visible_child_name(key)
        if key in self.pages:
            self.pages[key].on_show()
        self.nav[key].set_active(True)

    def _reveal(self, panels):
        """Staggered entrance: each panel fades in and rises into place."""
        for index, panel in enumerate(panels):
            panel.set_opacity(0)

            def start(widget=panel):
                began = []

                def tick(w, clock):
                    if not began:
                        began.append(clock.get_frame_time())
                    t = min(1.0, (clock.get_frame_time() - began[0]) / 320000)
                    eased = 1 - (1 - t) ** 3
                    w.set_opacity(eased)
                    w.set_margin_top(round(18 * (1 - eased)))
                    return t < 1.0

                widget.add_tick_callback(tick)
                return False

            GLib.timeout_add(60 + 90 * index, start)

    def say(self, text, error=False):
        self.message.set_text(text)
        context = self.message.get_style_context()
        context.add_class("error") if error else context.remove_class("error")

    def _staged_changed(self):
        labels = self.staged.labels()
        context = self.bar.get_style_context()
        context.add_class("dirty") if labels else context.remove_class("dirty")
        self.summary.set_text(f"{len(labels)} STAGED · " + " · ".join(labels) if labels
                              else "NOTHING STAGED · the desktop matches this window")
        self.apply_button.set_sensitive(bool(labels))
        self.revert_button.set_sensitive(bool(labels))

    def apply(self):
        messages, errors = self.staged.apply()
        self._extract()
        ui.ColorField.quick = palette.quick()
        if errors:
            self.say("Not applied — " + "; ".join(errors), error=True)
        elif messages:
            self.say("; ".join(messages))

    def revert(self):
        self.staged.revert()
        if "system" in self.pages:
            self.pages["system"].reverted()
        self.say("Preview reverted to what is applied.")

    def _key(self, _window, event):
        ctrl = event.state & Gdk.ModifierType.CONTROL_MASK
        if ctrl and event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            if self.apply_button.get_sensitive():
                self.apply()
            return True
        if ctrl and Gdk.KEY_1 <= event.keyval < Gdk.KEY_1 + len(PAGES):
            self.goto(PAGES[event.keyval - Gdk.KEY_1][0])
            return True
        if event.keyval == Gdk.KEY_Escape:
            self.window.close()
            return True
        return False


def run(themer, page="themes"):
    ui.register_fonts()
    studio = Studio(themer, page)
    studio.window.connect("destroy", Gtk.main_quit)
    Gtk.main()
