#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""themer - live GTK / icon theme switcher for the bspwn rice.

GUI:  themer.py [--page NAME]        themes, fonts, wallpaper, bar, windows and system colours, staged until Apply
                                    (its Configs button saves, loads, exports, imports and deletes all of it)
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


# ---------------------------------------------------------------- entry
def main():
    if sys.argv[1:2] == ["create"]:
        return creator.cli(sys.argv[2:])
    if sys.argv[1:2] == ["tui"]:
        import tui
        return tui.run()
    ap = argparse.ArgumentParser(description="Themer: themes, fonts, wallpaper and bar",
                                 epilog="themer create -h: make a wallpaper from text and frames; "
                                        "themer tui: edit terminal and tmux colours in a terminal")
    ap.add_argument("--page", default="themes", help="tab the window opens on",
                    choices=("themes", "fonts", "wallpaper", "create", "bar", "windows", "system", "terminal"))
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
    import studio  # GTK is only needed for the window
    studio.run(sys.modules[__name__], a.page)
    return 0


if __name__ == "__main__":
    sys.exit(main())
