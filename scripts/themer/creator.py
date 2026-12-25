# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Wallpaper creator: coloured text on a flat background, with an optional frame around the screen.

themer create [options]     draw, save the design and set it as the wallpaper (themer create -h)

The design is kept in ~/.local/share/bspwn/wallpaper-design.json. Options change only what they name,
and the file can be edited by hand: `themer create` with no options draws it again.
"""
import argparse
import json
import re
import subprocess
from pathlib import Path

import wallpaper

DESIGN_FILE = Path.home() / ".local/share/bspwn/wallpaper-design.json"
DEFAULTS = {
    "text": [["RippSec", "#d8dee9"], ["*", "#e06c75"]],
    "font": "Atkinson Hyperlegible Mono",
    "weight": "Regular",
    "size": 100,
    "background": "#111214",
    "frame": "none",
    "width": 2,
    "gap": 6,
    "margin": 40,
    "frame_color": "#d8dee9",
}
FRAMES = ("none", "single", "double")
WEIGHTS = ("Regular", "Medium", "Bold")
LIMITS = {"size": (8, 600), "width": (1, 200), "gap": (1, 200), "margin": (0, 400)}
COLOR = re.compile(r"#[0-9a-fA-F]{6}")


def check(design):
    """Return `design` if every value is usable, otherwise raise ValueError naming the bad one."""
    unknown = set(design) - set(DEFAULTS)
    if unknown:
        raise ValueError(f"unknown setting: {', '.join(sorted(unknown))}")
    if design["frame"] not in FRAMES:
        raise ValueError(f"frame must be one of {', '.join(FRAMES)}")
    if design["weight"] not in WEIGHTS:
        raise ValueError(f"weight must be one of {', '.join(WEIGHTS)}")
    for key, (low, high) in LIMITS.items():
        if not isinstance(design[key], int) or not low <= design[key] <= high:
            raise ValueError(f"{key} must be a whole number from {low} to {high}")
    parts = design["text"]
    if not isinstance(parts, list) or not all(isinstance(p, list) and len(p) == 2 for p in parts):
        raise ValueError('text must be a list of ["words", "#rrggbb"] pairs')
    for color in [design["background"], design["frame_color"]] + [p[1] for p in parts]:
        if not isinstance(color, str) or not COLOR.fullmatch(color):
            raise ValueError(f"not a #rrggbb colour: {color}")
    return design


def load():
    """The saved design on top of the defaults."""
    try:
        saved = json.loads(DESIGN_FILE.read_text())
    except FileNotFoundError:
        saved = {}
    except json.JSONDecodeError as e:
        raise ValueError(f"{DESIGN_FILE} is not valid JSON: {e}") from e
    if not isinstance(saved, dict):
        raise ValueError(f"{DESIGN_FILE} must hold a JSON object")
    return check({**DEFAULTS, **saved})


def font_file(family, weight):
    """(path, face index) of exactly this family and weight; fontconfig substitutes are refused."""
    out = subprocess.run(["fc-list", f":family={family}", "--format", "%{file}\t%{index}\t%{style}\n"],
                         capture_output=True, text=True, check=True).stdout
    faces = {}
    for line in sorted(out.splitlines()):
        path, index, styles = line.split("\t")
        faces[styles.split(",")[0]] = (path, int(index or 0))
    if not faces:
        raise ValueError(f"font not installed: {family}")
    if weight not in faces:
        raise ValueError(f"{family} has no {weight} style (it has: {', '.join(sorted(faces))})")
    return faces[weight]


def screen_size():
    out = subprocess.run(["xrandr", "--current"], capture_output=True, text=True, check=True).stdout
    found = re.search(r" connected primary (\d+)x(\d+)\+", out) or re.search(r" connected (\d+)x(\d+)\+", out)
    if not found:
        raise ValueError("could not read the screen size; give --resolution WxH")
    return int(found[1]), int(found[2])


def render(design, size):
    """The design as a Pillow image of `size` pixels."""
    from PIL import Image, ImageDraw, ImageFont

    check(design)
    width, height = size
    image = Image.new("RGB", size, design["background"])
    draw = ImageDraw.Draw(image)

    if design["frame"] != "none":
        line, margin = design["width"], design["margin"]
        insets = [margin] if design["frame"] == "single" else [margin, margin + line + design["gap"]]
        if 2 * (insets[-1] + line) >= min(size):
            raise ValueError("the frame does not fit the screen: lower margin, width or gap")
        for inset in insets:
            draw.rectangle((inset, inset, width - 1 - inset, height - 1 - inset),
                           outline=design["frame_color"], width=line)

    parts = [(words, color) for words, color in design["text"] if words]
    if parts:
        path, index = font_file(design["font"], design["weight"])
        font = ImageFont.truetype(path, design["size"], index=index)
        # one baseline for all parts, centred on the ink of the whole line
        _, top, _, bottom = draw.textbbox((0, 0), "".join(w for w, _ in parts), font=font, anchor="ls")
        x = (width - sum(font.getlength(w) for w, _ in parts)) / 2
        y = height / 2 - (top + bottom) / 2
        for words, color in parts:
            draw.text((x, y), words, font=font, fill=color, anchor="ls")
            x += font.getlength(words)
    return image


def apply(design, size=None):
    """Draw the design, make it the wallpaper and remember it. Returns a message."""
    image = render(design, size or screen_size())
    wallpaper.TARGET.parent.mkdir(parents=True, exist_ok=True)
    tmp = wallpaper.TARGET.with_name("wallpaper.new")
    image.save(tmp, "JPEG", quality=95, subsampling=0)  # no chroma subsampling: thin coloured lines stay sharp
    tmp.replace(wallpaper.TARGET)
    DESIGN_FILE.write_text(json.dumps(design, indent=2) + "\n")
    return wallpaper.show()


# ---------------------------------------------------------------- command line
def _part(value):
    """'words' or 'words:#rrggbb'."""
    found = re.fullmatch(r"(.*):(#[0-9a-fA-F]{6})", value, re.S)
    return [found[1], found[2]] if found else [value, DEFAULTS["text"][0][1]]


def _resolution(value):
    found = re.fullmatch(r"(\d+)x(\d+)", value)
    if not found:
        raise argparse.ArgumentTypeError("use WIDTHxHEIGHT, such as 1920x1080")
    return int(found[1]), int(found[2])


def cli(argv):
    ap = argparse.ArgumentParser(
        prog="themer create", description="Draw a wallpaper from text and frames, and set it.",
        epilog='example: themer create --text "RippSec:#d8dee9" --text "*:#e06c75" --frame double --width 3')
    ap.add_argument("--text", action="append", type=_part, metavar="WORDS[:#rrggbb]",
                    help="text part with its colour; repeat for several parts on one line ('' for no text)")
    ap.add_argument("--font", help="font family")
    ap.add_argument("--weight", choices=WEIGHTS)
    ap.add_argument("--size", type=int, help="text size in px")
    ap.add_argument("--bg", dest="background", metavar="#rrggbb", help="background colour")
    ap.add_argument("--frame", choices=FRAMES, help="frame around the screen")
    ap.add_argument("--width", type=int, help="line width in px (large values give a solid block border)")
    ap.add_argument("--gap", type=int, help="px between the two lines of a double frame")
    ap.add_argument("--margin", type=int, help="px between the screen edge and the frame")
    ap.add_argument("--frame-color", metavar="#rrggbb")
    ap.add_argument("--resolution", type=_resolution, metavar="WxH", help="default: the screen")
    ap.add_argument("--out", metavar="FILE", help="only write this image: nothing is set or saved")
    ap.add_argument("--show", action="store_true", help="print the design and do nothing else")
    ap.add_argument("--reset", action="store_true", help="start from the default design")
    a = ap.parse_args(argv)

    try:
        design = dict(DEFAULTS) if a.reset else load()
        design.update({k: v for k, v in vars(a).items() if k in DEFAULTS and v is not None})
        check(design)
        if a.show:
            print(f"# {DESIGN_FILE}")
            print(json.dumps(design, indent=2))
        elif a.out:
            render(design, a.resolution or screen_size()).save(a.out)
            print(a.out)
        else:
            print(apply(design, a.resolution))
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        ap.exit(1, f"themer: {e}\n")
    return 0


# ---------------------------------------------------------------- GUI tab
def gui_page(window, families):
    """The "Create" tab of the Themer window."""
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

    page = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16, margin=12)
    try:
        saved = load()
        screen = screen_size()
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        page.pack_start(Gtk.Label(label=f"Wallpaper creator unavailable: {e}", wrap=True), True, True, 0)
        return page

    form = Gtk.Grid(column_spacing=10, row_spacing=6, valign=Gtk.Align.START)
    preview = Gtk.Image()
    status = Gtk.Label(xalign=0, wrap=True, max_width_chars=50)
    rows = []  # (entry, colour button)
    pending = [0]

    def color_button(value):
        rgba = Gdk.RGBA()
        rgba.parse(value)
        return Gtk.ColorButton(rgba=rgba)

    def hex_of(button):
        c = button.get_rgba()
        return "#{:02x}{:02x}{:02x}".format(*(round(v * 255) for v in (c.red, c.green, c.blue)))

    def spin(key):
        widget = Gtk.SpinButton.new_with_range(*LIMITS[key], 1)
        widget.set_value(saved[key])
        return widget

    def combo(names, active):
        widget = Gtk.ComboBoxText()
        for name in names if active in names else sorted([*names, active], key=str.lower):
            widget.append(name, name)
        widget.set_active_id(active)
        return widget

    def design():
        return {"text": [[e.get_text(), hex_of(c)] for e, c in rows if e.get_text()],
                "font": font.get_active_id(), "weight": weight.get_active_id(),
                "size": size.get_value_as_int(), "background": hex_of(background),
                "frame": frame.get_active_id(), "width": line.get_value_as_int(),
                "gap": gap.get_value_as_int(), "margin": margin.get_value_as_int(),
                "frame_color": hex_of(frame_color)}

    def redraw():
        pending[0] = 0
        try:
            image = render(design(), screen)
        except (OSError, ValueError, subprocess.CalledProcessError) as e:
            status.set_text(str(e))
            return False
        data = GLib.Bytes.new(image.tobytes())
        full = GdkPixbuf.Pixbuf.new_from_bytes(data, GdkPixbuf.Colorspace.RGB, False, 8,
                                               image.width, image.height, image.width * 3)
        preview.set_from_pixbuf(full.scale_simple(520, round(520 * image.height / image.width),
                                                  GdkPixbuf.InterpType.BILINEAR))
        status.set_text("")
        return False

    def changed(*_):
        if not pending[0]:
            pending[0] = GLib.timeout_add(120, redraw)

    text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)

    def add_text(words, color):
        entry = Gtk.Entry(text=words, width_chars=18)
        button = color_button(color)
        entry.connect("changed", changed)
        button.connect("color-set", changed)
        box = Gtk.Box(spacing=6)
        box.pack_start(entry, True, True, 0)
        box.pack_start(button, False, False, 0)
        text_box.pack_start(box, False, False, 0)
        box.show_all()
        rows.append((entry, button))

    for words, color in saved["text"]:
        add_text(words, color)
    while len(rows) < 2:
        add_text("", DEFAULTS["text"][0][1])
    more = Gtk.Button(label="Add text part")
    more.connect("clicked", lambda *_: add_text("", DEFAULTS["text"][0][1]))

    font = combo(families, saved["font"])
    weight = combo(list(WEIGHTS), saved["weight"])
    size = spin("size")
    background = color_button(saved["background"])
    frame = combo(list(FRAMES), saved["frame"])
    line, gap, margin = spin("width"), spin("gap"), spin("margin")
    frame_color = color_button(saved["frame_color"])
    for widget, signal in ((font, "changed"), (weight, "changed"), (frame, "changed"), (size, "value-changed"),
                           (line, "value-changed"), (gap, "value-changed"), (margin, "value-changed"),
                           (background, "color-set"), (frame_color, "color-set")):
        widget.connect(signal, changed)

    fields = (("Text", text_box), ("", more), ("Font", font), ("Weight", weight), ("Text size (px)", size),
              ("Background", background), ("Frame", frame), ("Line width (px)", line),
              ("Double line gap (px)", gap), ("Frame margin (px)", margin), ("Frame colour", frame_color))
    for row, (label, widget) in enumerate(fields):
        form.attach(Gtk.Label(label=label, xalign=0), 0, row, 1, 1)
        form.attach(widget, 1, row, 1, 1)

    def on_apply(_button):
        try:
            status.set_text(apply(design(), screen))
        except (OSError, ValueError, subprocess.CalledProcessError) as e:
            status.set_text(f"Could not set it: {e}")

    button = Gtk.Button(label="Set as wallpaper", halign=Gtk.Align.START)
    button.get_style_context().add_class("suggested-action")
    button.connect("clicked", on_apply)

    scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_width=True)
    scroll.add(form)
    right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    for widget in (preview, button, status):
        right.pack_start(widget, False, False, 0)
    page.pack_start(scroll, False, False, 0)
    page.pack_start(right, True, True, 0)
    redraw()
    return page
