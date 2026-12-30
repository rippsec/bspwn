#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Draw a window of real widgets in one GTK theme into a PNG: `GTK_THEME=Name specimen.py out.png`.

A separate process, so that the theme under preview never restyles the Themer window itself.
"""
import sys

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

WIDTH, HEIGHT = 470, 290


def build():
    window = Gtk.OffscreenWindow()
    window.get_style_context().add_class("background")
    window.set_size_request(WIDTH, HEIGHT)
    root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    header = Gtk.HeaderBar(title="Documents", subtitle="~/projects", show_close_button=False)
    header.pack_start(Gtk.Button.new_from_icon_name("go-previous-symbolic", Gtk.IconSize.BUTTON))
    header.pack_end(Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.BUTTON))
    root.pack_start(header, False, False, 0)

    body = Gtk.Box(spacing=10)
    menu = Gtk.MenuBar(pack_direction=Gtk.PackDirection.TTB)
    menu.get_style_context().add_class("menu")
    for text in ("Open", "Rename…", "Copy", "Move to Trash"):
        menu.append(Gtk.MenuItem(label=text))
    body.pack_start(menu, False, False, 0)

    column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=10)
    buttons = Gtk.Box(spacing=6)
    for text, style in (("Button", None), ("Suggested", "suggested-action"), ("Delete", "destructive-action")):
        button = Gtk.Button(label=text)
        if style:
            button.get_style_context().add_class(style)
        buttons.pack_start(button, False, False, 0)
    column.pack_start(buttons, False, False, 0)
    column.pack_start(Gtk.Entry(text="Text entry"), False, False, 0)
    toggles = Gtk.Box(spacing=12)
    for widget in (Gtk.CheckButton(label="Check", active=True), Gtk.RadioButton(label="Radio"),
                   Gtk.Switch(active=True, valign=Gtk.Align.CENTER)):
        toggles.pack_start(widget, False, False, 0)
    column.pack_start(toggles, False, False, 0)
    scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
    scale.set_draw_value(False)
    scale.set_value(40)
    column.pack_start(scale, False, False, 0)
    column.pack_start(Gtk.ProgressBar(fraction=0.6), False, False, 0)
    rows = Gtk.ListBox()
    for text in ("Selected row", "Normal row"):
        row = Gtk.ListBoxRow()
        row.add(Gtk.Label(label=text, xalign=0, margin=4))
        rows.add(row)
    rows.select_row(rows.get_row_at_index(0))
    column.pack_start(rows, False, False, 0)
    body.pack_start(column, True, True, 0)
    root.pack_start(body, True, True, 0)
    window.add(root)
    window.show_all()
    return window


def main():
    window = build()
    loop = GLib.MainLoop()
    GLib.timeout_add(350, loop.quit)  # let the theme's transitions settle
    loop.run()
    window.get_pixbuf().savev(sys.argv[1], "png", [], [])


if __name__ == "__main__":
    main()
