# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Desktop wallpaper switching.

The chosen picture is stored as ~/.local/share/bspwn/wallpaper.jpg, which bspwm/start and the cockpit mode
profile already prefer over the bundled one. Removing it restores the default. The undercover look keeps its own.
A folder chosen by the user replaces the listed ones; its path is kept in ~/.local/share/bspwn/wallpaper-folder.
"""
import os
import subprocess
from pathlib import Path

HOME = Path.home()
TARGET = HOME / ".local/share/bspwn/wallpaper.jpg"
DEFAULT = Path(__file__).resolve().parents[2] / "assets/wallpaper/rippsec.png"
DIRS = [DEFAULT.parent, HOME / "Pictures/wallpapers"]
FOLDER_FILE = HOME / ".local/share/bspwn/wallpaper-folder"
SOURCE_FILE = HOME / ".local/share/bspwn/wallpaper-source"  # which picture was chosen, for the "Current" badge
SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def folder():
    """The folder chosen by the user, or None for the default ones."""
    try:
        return Path(FOLDER_FILE.read_text().rstrip("\n"))
    except FileNotFoundError:
        return None


def set_folder(path):
    """List the pictures of `path` from now on, or of the default folders when path is None."""
    if path is None:
        FOLDER_FILE.unlink(missing_ok=True)
        return
    path = Path(path).expanduser().resolve()
    if not path.is_dir():
        raise NotADirectoryError(f"no such folder: {path}")
    FOLDER_FILE.parent.mkdir(parents=True, exist_ok=True)
    FOLDER_FILE.write_text(f"{path}\n")


def available():
    chosen = folder()
    dirs = DIRS if chosen is None else [chosen]
    return sorted((p for d in dirs if d.is_dir() for p in d.iterdir() if p.suffix.lower() in SUFFIXES),
                  key=lambda p: (str(p.parent), p.name.lower()))


def current():
    return TARGET if TARGET.is_file() else DEFAULT


def current_source():
    """The listed picture now in use, or None when the wallpaper was made or set some other way."""
    if not TARGET.is_file():
        return DEFAULT
    try:
        return Path(SOURCE_FILE.read_text().rstrip("\n"))
    except FileNotFoundError:
        return None


def forget_source():
    SOURCE_FILE.unlink(missing_ok=True)


def _undercover():
    try:
        return (HOME / ".cache/bspwn-mode").read_text().strip() == "undercover"
    except OSError:
        return False


def apply(source):
    """Use `source` as the wallpaper, or the bundled one when source is None. Returns a message."""
    if source is None or Path(source).resolve() == DEFAULT:
        TARGET.unlink(missing_ok=True)
        forget_source()
    else:
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf
        image = GdkPixbuf.Pixbuf.new_from_file(str(source))  # raises on anything that is not an image
        if image.get_has_alpha():  # JPEG has no alpha, and saving an RGBA pixbuf as JPEG can come out grayscale
            width, height = image.get_width(), image.get_height()
            flat = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, width, height)
            flat.fill(0x000000FF)
            image.composite(flat, 0, 0, width, height, 0, 0, 1, 1, GdkPixbuf.InterpType.NEAREST, 255)
            image = flat
        TARGET.parent.mkdir(parents=True, exist_ok=True)
        tmp = TARGET.with_name("wallpaper.new")
        image.savev(str(tmp), "jpeg", ["quality"], ["95"])
        os.replace(tmp, TARGET)
        SOURCE_FILE.write_text(f"{Path(source).resolve()}\n")
    return show()


def show():
    """Draw the current wallpaper on the desktop. Returns a message."""
    if _undercover():
        return "saved; it shows when you switch back to the cockpit look"
    done = subprocess.run(["feh", "--no-fehbg", "--bg-fill", str(current())], capture_output=True)
    return "wallpaper applied" if done.returncode == 0 else "saved, but feh could not draw it"
