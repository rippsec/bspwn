# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Font switching for the bar, launcher, notifications and terminals.

Only the text font family, weight and size (where safe) are replaced: icon fonts and every
other setting stay as they are. rofi sizes are never changed (the bar menu must fit the bar).
"""
import re
import subprocess
from pathlib import Path

CFG = Path.home() / ".config"
TARGETS = {"polybar": "Polybar", "rofi": "Rofi menus", "dunst": "Notifications (dunst)",
           "kitty": "Kitty", "alacritty": "Alacritty"}
TERMINALS = ("kitty", "alacritty")
WEIGHTS = ("Regular", "Medium", "Bold")
HAS_SIZE = ("polybar", "dunst", "kitty", "alacritty")

_WEIGHTS = r"(?:Thin|ExtraLight|Light|Regular|Medium|SemiBold|Semibold|Bold|ExtraBold|Black|Italic)"
_NUM = r"\d+(?:\.\d+)?"
_POLYBAR = re.compile(r'^(font-[01]\s*=\s*")(?!Symbols )([^":]+)([^"]*")', re.M)  # never the icon font
_PANGO = re.compile(rf"^(.*?)((?:\s+{_WEIGHTS})*)\s+({_NUM})$")
_ROFI = re.compile(r'^([^\n]*?\bfont:\s*")([^"]+)(")', re.M)
_DUNST = re.compile(r"^(\s*font\s*=\s*)(.+?)\s*$", re.M)
_KITTY_FAMILY = re.compile(r"^((?:font_family|bold_font)\s+family=')([^']*)(')", re.M)
_KITTY_SIZE = re.compile(rf"^(font_size\s+)({_NUM})", re.M)
_ALA_FAMILY = re.compile(r'^(family\s*=\s*")([^"]*)(")', re.M)
_ALA_SIZE = re.compile(rf"^(size\s*=\s*)({_NUM})", re.M)


def families(monospace_only=True):
    """Installed font families, without icon-only fonts."""
    query = [":spacing=mono", ":spacing=dual"] if monospace_only else [":"]
    found = set()
    for q in query:
        out = subprocess.run(["fc-list", q, "--format", "%{family[0]}\n"],
                             capture_output=True, text=True, timeout=20).stdout
        found.update(line.strip() for line in out.splitlines() if line.strip())
    return sorted((f for f in found if not f.startswith(("Symbols ", "Noto Color"))), key=str.lower)


def _files(target, cfg):
    if target == "rofi":  # start-menu.rasi belongs to the undercover look and keeps its own font
        return sorted(p for p in (cfg / "rofi").rglob("*.rasi") if p.name != "start-menu.rasi")
    return [cfg / {"polybar": "polybar/config.ini", "dunst": "dunst/dunstrc",
                   "kitty": "kitty/kitty.conf", "alacritty": "alacritty/alacritty.toml"}[target]]


def _split_pango(desc):
    m = _PANGO.match(desc.strip())
    return (m[1], m[2], m[3]) if m else (desc.strip(), "", None)


def current(target, cfg=CFG):
    """(family, size) as configured now; either can be None."""
    for path in _files(target, cfg):
        if not path.is_file():
            continue
        text = path.read_text()
        if target == "polybar":
            m = _POLYBAR.search(text)
            if m:
                size = re.search(rf"pixelsize=({_NUM})", m[3])
                return m[2], size[1] if size else None
        elif target in ("rofi", "dunst"):
            for m in (_ROFI if target == "rofi" else _DUNST).finditer(text):
                if "Symbols " not in m[2]:
                    family, _, size = _split_pango(m[2])
                    return family, size
        else:
            fam = (_KITTY_FAMILY if target == "kitty" else _ALA_FAMILY).search(text)
            size = (_KITTY_SIZE if target == "kitty" else _ALA_SIZE).search(text)
            return fam[2] if fam else None, size[2] if size else None
    return None, None


def weight(target, cfg=CFG):
    """Weight of the normal (not bold) text as configured now, or None."""
    for path in _files(target, cfg):
        if not path.is_file():
            continue
        text = path.read_text()
        if target == "polybar":
            m = _POLYBAR.search(text)
            if m:
                style = re.search(r"style=([A-Za-z]+)", m[3])
                return style[1] if style else None
        elif target in ("rofi", "dunst"):
            for m in (_ROFI if target == "rofi" else _DUNST).finditer(text):
                if "Symbols " not in m[2]:
                    return _split_pango(m[2])[1].strip() or None
        else:
            pattern = (r"^font_family\s.*style=([A-Za-z]+)" if target == "kitty"
                       else r'^\[font\.normal\][^\[]*?^style\s*=\s*"([^"]*)"')
            m = re.search(pattern, text, re.M)
            return m[1] if m else None
    return None


def _edit(target, text, family, size, wanted=None):
    def swap_family(m):
        return m[1] + (family or m[2]) + m[3]

    def swap_pango(m):
        if "Symbols " in m[2]:
            return m[0]
        old_family, old_weight, old_size = _split_pango(m[2])
        new_size = (size if target in HAS_SIZE else None) or old_size
        desc = f"{family or old_family}{' ' + wanted if wanted else old_weight}" + (f" {new_size}" if new_size else "")
        return m[1] + desc + (m[3] if target == "rofi" else "")

    if target == "polybar":
        def bar(m):
            tail = re.sub(rf"pixelsize={_NUM}", f"pixelsize={size}", m[3]) if size else m[3]
            if wanted:
                tail, found = re.subn(r"style=[A-Za-z]+", f"style={wanted}", tail)
                if not found:
                    tail = f":style={wanted}" + tail
            return m[1] + (family or m[2]) + tail
        return _POLYBAR.sub(bar, text)
    if target == "rofi":
        return _ROFI.sub(swap_pango, text)
    if target == "dunst":
        return _DUNST.sub(swap_pango, text)
    fam_re, size_re = ((_KITTY_FAMILY, _KITTY_SIZE) if target == "kitty" else (_ALA_FAMILY, _ALA_SIZE))
    text = fam_re.sub(swap_family, text)
    if wanted and target == "kitty":
        text = re.sub(r"^(font_family\s.*style=)[A-Za-z]+", lambda m: m[1] + wanted, text, flags=re.M)
        bold = "Bold" if wanted == "Bold" else "SemiBold"  # bold text stays heavier than normal text
        text = re.sub(r"^(bold_font\s.*style=)[A-Za-z]+", lambda m: m[1] + bold, text, flags=re.M)
    elif wanted:
        text = re.sub(r'^(\[font\.normal\][^\[]*?^style\s*=\s*")[^"]*', lambda m: m[1] + wanted, text, flags=re.M)
    return size_re.sub(lambda m: m[1] + str(size), text) if size else text


def apply(changes, cfg=CFG, reload=True):
    """changes = {target: (family, size[, weight])}, None keeps a value. Returns a list of what changed."""
    log, touched = [], []
    for target, (family, size, *rest) in changes.items():
        wanted = rest[0] if rest else None
        if wanted and wanted not in WEIGHTS:
            raise ValueError(f"unknown weight: {wanted!r}")
        if family and re.search(r"""["':;\n\\]""", family):
            raise ValueError(f"unsupported character in font name: {family!r}")
        changed = False
        for path in _files(target, cfg):
            if not path.is_file():
                continue
            text = path.read_text()
            new = _edit(target, text, family, size, wanted)
            if new != text:
                path.write_text(new)  # in place, so symlinks keep working
                changed = True
        log.append(("updated " if changed else "unchanged ") + target)
        if changed:
            touched.append(target)
    if reload:
        _reload(touched, cfg)
    return log


def _reload(targets, cfg):
    quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if "polybar" in targets and subprocess.run(["pgrep", "-x", "polybar"], **quiet).returncode == 0:
        subprocess.Popen([str(cfg / "polybar/launch.sh")], start_new_session=True, **quiet)
    if "dunst" in targets:
        subprocess.run(["dunstctl", "reload"], **quiet)
    if "kitty" in targets:
        subprocess.run(["pkill", "-USR1", "-x", "kitty"], **quiet)
    # alacritty watches its file; rofi reads its theme at every launch
