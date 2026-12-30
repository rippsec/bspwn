# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Wallpaper creator: one line of rich text on a flat, transparent or picture canvas, with an optional frame.

themer create [options]     draw, save the design and set it as the wallpaper (themer create -h)

The design is kept in ~/.local/share/bspwn/wallpaper-design.json. Options change only what they name,
and the file can be edited by hand: `themer create` with no options draws it again.
"""
import argparse
import copy
import json
import re
import shutil
import subprocess
from pathlib import Path

import spans as richtext
import wallpaper

SHARE = Path.home() / ".local/share/bspwn"
DESIGN_FILE = SHARE / "wallpaper-design.json"
BASE_IMAGE = SHARE / "wallpaper-base"       # copy of the picture used as canvas
MADE_STAMP = SHARE / "wallpaper-made"       # size and mtime of the last wallpaper drawn here
DEFAULTS = {
    "version": 2,
    "text": "RippSec*",
    "base_style": {"font": "Atkinson Hyperlegible Mono", "weight": "Regular", "size": 100, "color": "#d8dee9",
                   "italic": False, "tracking": 0},
    "spans": [{"start": 7, "end": 8, "color": "#e06c75"}],
    "canvas": {"mode": "solid", "color": "#111214", "image": ""},
    "frame": {"style": "none", "width": 2, "gap": 6, "margin": 40, "color": "#d8dee9"},
}
FRAMES = ("none", "single", "double")
CANVASES = ("solid", "transparent", "image")
WEIGHTS = tuple(richtext.WEIGHTS)
LIMITS = {"size": (8, 600), "tracking": (-40, 120), "width": (1, 200), "gap": (1, 200), "margin": (0, 400)}


def default():
    return copy.deepcopy(DEFAULTS)


def _whole(value, key):
    low, high = LIMITS[key]
    if not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high:
        raise ValueError(f"{key} must be a whole number from {low} to {high}")


def _color(value):
    if not isinstance(value, str) or not richtext.COLOR.fullmatch(value):
        raise ValueError(f"not a #rrggbb colour: {value}")


def check(design):
    """Return `design` if every value is usable, otherwise raise ValueError naming the bad one."""
    for part in ("base_style", "canvas", "frame"):
        if not isinstance(design.get(part), dict) or set(design[part]) != set(DEFAULTS[part]):
            raise ValueError(f"{part} must hold exactly: {', '.join(DEFAULTS[part])}")
    if set(design) != set(DEFAULTS):
        raise ValueError(f"the design must hold exactly: {', '.join(DEFAULTS)}")
    text = design["text"]
    if not isinstance(text, str) or "\n" in text:
        raise ValueError("text must be one line")
    base, canvas, frame = design["base_style"], design["canvas"], design["frame"]
    if base["weight"] not in WEIGHTS:
        raise ValueError(f"weight must be one of {', '.join(WEIGHTS)}")
    if not isinstance(base["italic"], bool) or not isinstance(base["font"], str):
        raise ValueError("font must be a name and italic true or false")
    _whole(base["size"], "size")
    _whole(base["tracking"], "tracking")
    if canvas["mode"] not in CANVASES:
        raise ValueError(f"canvas mode must be one of {', '.join(CANVASES)}")
    if frame["style"] not in FRAMES:
        raise ValueError(f"frame must be one of {', '.join(FRAMES)}")
    for key in ("width", "gap", "margin"):
        _whole(frame[key], key)
    for color in (base["color"], canvas["color"], frame["color"]):
        _color(color)
    richtext.expand(text, design["spans"])
    return design


def from_parts(parts, fallback):
    """(text, spans) from [["words", "#rrggbb"], ...]."""
    text, spans = "", []
    for words, color in parts:
        _color(color)
        if words and color.lower() != fallback.lower():
            spans.append({"start": len(text), "end": len(text) + len(words), "color": color})
        text += words
    return text, spans


def migrate(saved):
    """A design written by the first version (text parts) in today's form."""
    design = default()
    base, canvas, frame = design["base_style"], design["canvas"], design["frame"]
    for key in ("font", "weight", "size"):
        base[key] = saved.get(key, base[key])
    canvas["color"] = saved.get("background", canvas["color"])
    for new, old in (("style", "frame"), ("width", "width"), ("gap", "gap"), ("margin", "margin"),
                     ("color", "frame_color")):
        frame[new] = saved.get(old, frame[new])
    parts = saved.get("text", [["RippSec", "#d8dee9"], ["*", "#e06c75"]])
    if not isinstance(parts, list) or not all(isinstance(p, list) and len(p) == 2 for p in parts):
        raise ValueError('text must be a list of ["words", "#rrggbb"] pairs')
    if parts:
        base["color"] = parts[0][1]
    design["text"], design["spans"] = from_parts(parts, base["color"])
    return design


def load():
    """The saved design on top of the defaults."""
    try:
        saved = json.loads(DESIGN_FILE.read_text())
    except FileNotFoundError:
        return default()
    except json.JSONDecodeError as e:
        raise ValueError(f"{DESIGN_FILE} is not valid JSON: {e}") from e
    if not isinstance(saved, dict):
        raise ValueError(f"{DESIGN_FILE} must hold a JSON object")
    if "version" not in saved:
        return check(migrate(saved))
    design = default()
    for key, value in saved.items():
        if isinstance(design.get(key), dict) and isinstance(value, dict):
            design[key].update(value)
        else:
            design[key] = value
    return check(design)


def save(design):
    DESIGN_FILE.parent.mkdir(parents=True, exist_ok=True)
    DESIGN_FILE.write_text(json.dumps(design, indent=2) + "\n")


def check_font(family, weight):
    """Refuse fontconfig substitutes: the family must be installed and have roughly this weight."""
    out = subprocess.run(["fc-list", f":family={family}", "--format", "%{style}\n"],
                         capture_output=True, text=True, check=True).stdout
    styles = {line.split(",")[0].replace(" ", "").lower() for line in out.splitlines() if line}
    if not styles:
        raise ValueError(f"font not installed: {family}")
    if weight == "Bold" and not any("bold" in s for s in styles):
        raise ValueError(f"{family} has no Bold style (it has: {', '.join(sorted(styles))})")


def screen_size():
    out = subprocess.run(["xrandr", "--current"], capture_output=True, text=True, check=True).stdout
    found = re.search(r" connected primary (\d+)x(\d+)\+", out) or re.search(r" connected (\d+)x(\d+)\+", out)
    if not found:
        raise ValueError("could not read the screen size; give --resolution WxH")
    return int(found[1]), int(found[2])


def rgba(color):
    values = [int(color[i:i + 2], 16) / 255 for i in range(1, len(color), 2)]
    return (*values, 1.0) if len(values) == 3 else tuple(values)


def _pango():
    import gi
    gi.require_version("Pango", "1.0")
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import Pango, PangoCairo

    return Pango, PangoCairo


def _layout(cr, design, markup):
    Pango, PangoCairo = _pango()
    layout = PangoCairo.create_layout(cr)
    PangoCairo.context_set_resolution(layout.get_context(), 72)  # 1 pt = 1 px
    layout.context_changed()
    desc = Pango.FontDescription()
    desc.set_family(design["base_style"]["font"])
    desc.set_absolute_size(design["base_style"]["size"] * Pango.SCALE)
    layout.set_font_description(desc)
    layout.set_markup(markup, -1)
    return layout


def draw_text(cr, design, size):
    """The text, centred. Baseline shifts do not move the rest of the line."""
    _, PangoCairo = _pango()
    base, text = design["base_style"], design["text"]
    if not text:
        return
    flat = [{k: v for k, v in span.items() if k != "dy"} for span in design["spans"]]
    reference = _layout(cr, design, richtext.markup(text, base, flat))
    ink, logical = reference.get_pixel_extents()
    real = _layout(cr, design, richtext.markup(text, base, design["spans"]))
    x = (size[0] - logical.width) / 2 - logical.x
    baseline = size[1] / 2 - (ink.y + ink.height / 2) + reference.get_baseline() / 1024
    cr.move_to(x, baseline - real.get_baseline() / 1024)
    PangoCairo.show_layout(cr, real)


def draw_frame(cr, frame, size):
    if frame["style"] == "none":
        return
    width, height = size
    line, margin = frame["width"], frame["margin"]
    insets = [margin] if frame["style"] == "single" else [margin, margin + line + frame["gap"]]
    if 2 * (insets[-1] + line) >= min(size):
        raise ValueError("the frame does not fit the screen: lower margin, width or gap")
    cr.set_source_rgba(*rgba(frame["color"]))
    cr.set_line_width(line)
    for inset in insets:
        cr.rectangle(inset + line / 2, inset + line / 2, width - 2 * inset - line, height - 2 * inset - line)
        cr.stroke()


def _draw_picture(cr, path, size):
    """Cover the canvas with the picture, as feh --bg-fill does."""
    import cairo
    import gi
    gi.require_version("Gdk", "3.0")
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import Gdk, GdkPixbuf, GLib

    try:
        pixbuf = GdkPixbuf.Pixbuf.new_from_file(str(path))
    except GLib.Error as e:
        raise ValueError(f"cannot read the canvas picture {path}: {e.message}") from e
    scale = max(size[0] / pixbuf.get_width(), size[1] / pixbuf.get_height())
    cr.save()
    cr.translate((size[0] - pixbuf.get_width() * scale) / 2, (size[1] - pixbuf.get_height() * scale) / 2)
    cr.scale(scale, scale)
    Gdk.cairo_set_source_pixbuf(cr, pixbuf, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_GOOD)
    cr.paint()
    cr.restore()


def render(design, size):
    """The design as a cairo ARGB32 surface of `size` pixels."""
    import cairo

    check(design)
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, *size)
    cr = cairo.Context(surface)
    canvas = design["canvas"]
    if canvas["mode"] == "solid":
        cr.set_source_rgba(*rgba(canvas["color"]))
        cr.paint()
    elif canvas["mode"] == "image":
        if not canvas["image"]:
            raise ValueError("no canvas picture chosen")
        _draw_picture(cr, canvas["image"], size)
    draw_frame(cr, design["frame"], size)
    check_font(design["base_style"]["font"], design["base_style"]["weight"])
    draw_text(cr, design, size)
    surface.flush()
    return surface


def export(design, path, size):
    """Write the design to `path`: PNG keeps transparency, anything else is flattened."""
    surface = render(design, size)
    path = Path(path)
    if path.suffix.lower() == ".png":
        surface.write_to_png(str(path))
    else:
        _save_jpeg(surface, path, design["canvas"]["color"])


def _save_jpeg(surface, path, under):
    from PIL import Image

    size = surface.get_width(), surface.get_height()
    image = Image.frombuffer("RGBa", size, bytes(surface.get_data()), "raw", "BGRa",
                             surface.get_stride(), 1).convert("RGBA")
    flat = Image.new("RGB", size, under[:7])
    flat.paste(image, mask=image.getchannel("A"))
    flat.save(path, "JPEG", quality=95, subsampling=0)  # no chroma subsampling: thin coloured lines stay sharp


def _stamp(path):
    info = path.stat()
    return f"{info.st_size} {info.st_mtime_ns}"


def snapshot_current():
    """Copy the wallpaper in use, to draw on top of it. A wallpaper made here keeps the earlier copy."""
    source = wallpaper.current()
    try:
        made_here = source == wallpaper.TARGET and MADE_STAMP.read_text() == _stamp(source)
    except OSError:
        made_here = False
    if not (made_here and BASE_IMAGE.is_file()):
        BASE_IMAGE.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, BASE_IMAGE)
    return str(BASE_IMAGE)


def apply(design, size=None):
    """Draw the design, make it the wallpaper and remember it. Returns a message."""
    surface = render(design, size or screen_size())
    wallpaper.TARGET.parent.mkdir(parents=True, exist_ok=True)
    tmp = wallpaper.TARGET.with_name("wallpaper.new")
    _save_jpeg(surface, tmp, design["canvas"]["color"])
    tmp.replace(wallpaper.TARGET)
    MADE_STAMP.write_text(_stamp(wallpaper.TARGET))
    wallpaper.forget_source()
    save(design)
    return wallpaper.show()


# ---------------------------------------------------------------- command line
def _part(value):
    """'words' or 'words:#rrggbb'."""
    found = re.fullmatch(r"(.*):(#[0-9a-fA-F]{6})", value, re.S)
    return [found[1], found[2]] if found else [value, DEFAULTS["base_style"]["color"]]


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
    ap.add_argument("--bg", metavar="#rrggbb", help="solid background colour")
    ap.add_argument("--transparent", action="store_true", help="no background (for --out to a PNG)")
    ap.add_argument("--bg-image", metavar="FILE", help="draw on top of a picture")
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
        design = default() if a.reset else load()
        base, canvas, frame = design["base_style"], design["canvas"], design["frame"]
        for key in ("font", "weight", "size"):
            if getattr(a, key) is not None:
                base[key] = getattr(a, key)
        if a.text is not None:
            base["color"] = a.text[0][1]
            design["text"], design["spans"] = from_parts(a.text, base["color"])
        if a.bg:
            canvas.update(mode="solid", color=a.bg)
        if a.transparent:
            canvas["mode"] = "transparent"
        if a.bg_image:
            canvas.update(mode="image", image=str(Path(a.bg_image).expanduser().resolve()))
        for key, value in (("style", a.frame), ("width", a.width), ("gap", a.gap), ("margin", a.margin),
                           ("color", a.frame_color)):
            if value is not None:
                frame[key] = value
        check(design)
        if a.show:
            print(f"# {DESIGN_FILE}")
            print(json.dumps(design, indent=2))
        elif a.out:
            export(design, a.out, a.resolution or screen_size())
            print(a.out)
        else:
            print(apply(design, a.resolution))
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        ap.exit(1, f"themer: {e}\n")
    return 0
