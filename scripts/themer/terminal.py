# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Colours of the terminals and of tmux: read, change, write, reload. Used by the Terminal tab and by `themer tui`.

A value is keyed "target.role" ("kitty.color1", "tmux.bar-bg"). Only the colour itself is replaced in a config, so
comments, formats and options around it stay. tmux may name a colour ("red"): the name is kept until it is changed.
"""
import re
import subprocess
from pathlib import Path

HOME = Path.home()
HEX = r"#[0-9a-fA-F]{6}"
TARGETS = {"kitty": "kitty", "alacritty": "Alacritty", "xterm": "xterm", "gnome": "GNOME", "tmux": "tmux"}
FILES = {"kitty": ".config/kitty/cockpit.conf", "alacritty": ".config/alacritty/alacritty.toml",
         "xterm": ".Xresources", "tmux": ".tmux.conf"}

HUES = ("Black", "Red", "Green", "Yellow", "Blue", "Magenta", "Cyan", "White")
BASE = {"background": "Background", "foreground": "Text", "cursor": "Cursor", "cursor-text": "Text under cursor",
        "selection-bg": "Selection", "selection-fg": "Selected text"}
ANSI = {**{f"color{i}": name for i, name in enumerate(HUES)},
        **{f"color{i + 8}": f"Bright {name.lower()}" for i, name in enumerate(HUES)}}
KITTY = {"url": "Links", "line": "Active split", "quiet": "Other splits", "tab-bar": "Tab bar",
         "tab-active-bg": "Active tab", "tab-active-fg": "Active tab text", "tab-bg": "Other tabs",
         "tab-fg": "Other tabs text"}
TMUX = {"bar-bg": "Bar", "bar-fg": "Bar text", "current": "Current window", "windows": "Other windows",
        "activity": "Window with activity", "bell": "Window with a bell", "session-bg": "Session name",
        "session-fg": "Session name text", "size-bg": "Pane size", "clock-bg": "Clock",
        "right-fg": "Size and clock text",
        "prefix-bg": "Bar, prefix pressed", "prefix-fg": "Text, prefix pressed", "message-bg": "Messages",
        "message-fg": "Message text", "copy-bg": "Copy selection", "copy-fg": "Copied text", "line": "Active pane line",
        "quiet": "Other pane lines"}

_KITTY = {"cursor-text": "cursor_text_color", "selection-bg": "selection_background",
          "selection-fg": "selection_foreground", "url": "url_color", "line": "active_border_color",
          "quiet": "inactive_border_color", "tab-bar": "tab_bar_background", "tab-active-bg": "active_tab_background",
          "tab-active-fg": "active_tab_foreground", "tab-bg": "inactive_tab_background",
          "tab-fg": "inactive_tab_foreground"}
_ALACRITTY = {"background": ("primary", "background"), "foreground": ("primary", "foreground"),
              "cursor": ("cursor", "cursor"), "cursor-text": ("cursor", "text"),
              "selection-bg": ("selection", "background"), "selection-fg": ("selection", "text"),
              **{f"color{i}": ("bright" if i > 7 else "normal", HUES[i % 8].lower()) for i in range(16)}}
_XTERM = {"cursor": "cursorColor", "selection-bg": "highlightColor", "selection-fg": "highlightTextColor"}
_GNOME = {"background": "background-color", "foreground": "foreground-color", "cursor": "cursor-background-color",
          "cursor-text": "cursor-foreground-color", "selection-bg": "highlight-background-color",
          "selection-fg": "highlight-foreground-color"}
# role -> [(option, attribute, which)]: which = index of the match, or "prefix" for the half used while Ctrl+b waits
_TMUX = {"bar-bg": [("status-style", "bg", -1)], "bar-fg": [("status-style", "fg", -1)],
         "current": [("window-status-current-style", "fg", -1)], "windows": [("window-status-style", "fg", -1)],
         "activity": [("window-status-activity-style", "fg", -1)], "bell": [("window-status-bell-style", "fg", -1)],
         "session-bg": [("status-left", "bg", 0)], "session-fg": [("status-left", "fg", 0)],
         "size-bg": [("status-right", "bg", 0)], "clock-bg": [("status-right", "bg", 1)],
         "right-fg": [("status-right", "fg", 0)], "prefix-bg": [("status-style", "bg", "prefix")],
         "prefix-fg": [(f"{o}style", "fg", "prefix") for o in ("status-", "window-status-current-", "window-status-")],
         "message-bg": [(o, a, 0) for o in ("message-style", "message-command-style") for a in ("bg", "fill")]
         + [("message-format", "fill", 0)],
         "message-fg": [("message-style", "fg", 0), ("message-command-style", "fg", 0)],
         "copy-bg": [("mode-style", "bg", 0)], "copy-fg": [("mode-style", "fg", 0)],
         "line": [("pane-active-border-style", "fg", 0)], "quiet": [("pane-border-style", "fg", 0)]}


def roles(target):
    """{role: title} that the target can have; "all" means what every terminal shares."""
    if target == "tmux":
        return TMUX
    return {**BASE, **ANSI, **KITTY} if target == "kitty" else {**BASE, **ANSI}


# ---------------------------------------------------------------- where a colour is written
def _spans(target, role, text):
    """[(start, end)] of every copy of this colour in the config text."""
    if target == "tmux":
        found = []
        for option, attribute, which in _TMUX[role]:
            line = re.search(rf"^set(?: -\w+)* {option}[ \t]+(.+)$", text, re.M)
            if not line:
                continue
            hits = list(re.finditer(rf'(?<![\w-]){attribute}="?({HEX}|[a-z]+\d*)', line[1]))
            if which == "prefix":
                hits, which = (hits if "client_prefix" in line[1] and len(hits) > 1 else []), 0
            if -len(hits) <= which < len(hits):
                found.append(tuple(line.start(1) + n for n in hits[which].span(1)))
        return found
    if target == "kitty":
        pattern = rf"^{_KITTY.get(role, role)}[ \t]+({HEX})"
    elif target == "xterm":
        if role == "cursor-text":
            return []
        pattern = rf"^U?XTerm\*(?:vt100\.)?{_XTERM.get(role, role)}:[ \t]*({HEX})"
    else:
        if role not in _ALACRITTY:
            return []
        section, key = _ALACRITTY[role]
        pattern = rf'^\[colors\.{section}\]\n(?:(?!\[).*\n)*?{key}\s*=\s*"({HEX})"'
    return [m.span(1) for m in re.finditer(pattern, text, re.M)]


# ---------------------------------------------------------------- GNOME Terminal keeps its colours in gsettings
def _run(*command, **options):
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=5, **options)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def _gnome():
    """(schema:path, {key: raw value}) of the default profile, or (None, {})."""
    profile = (_run("gsettings", "get", "org.gnome.Terminal.ProfilesList", "default") or "").strip("'")
    if not re.fullmatch(r"[0-9a-f-]{36}", profile):
        return None, {}
    schema = f"org.gnome.Terminal.Legacy.Profile:/org/gnome/terminal/legacy/profiles:/:{profile}/"
    lines = (_run("gsettings", "list-recursively", schema) or "").splitlines()
    return schema, {p[1]: p[2] for p in (line.split(" ", 2) for line in lines) if len(p) == 3}


def _gnome_colors(raw):
    found = {}
    for part in re.findall(r"#[0-9a-fA-F]{6}(?![0-9a-fA-F])|#[0-9a-fA-F]{12}|rgb\([^)]*\)", raw):
        if part.startswith("rgb"):
            part = "#" + "".join(f"{int(n):02x}" for n in re.findall(r"\d+", part)[:3])
        elif len(part) == 13:
            part = "#" + part[1:3] + part[5:7] + part[9:11]
        found[len(found)] = part.lower()
    return found


def _read_gnome():
    schema, raw = _gnome()
    if not schema:
        return {}
    found = {f"gnome.{role}": _gnome_colors(raw.get(key, "")).get(0) for role, key in _GNOME.items()}
    found.update({f"gnome.color{i}": c for i, c in _gnome_colors(raw.get("palette", "")).items() if i < 16})
    return {key: color for key, color in found.items() if color}


def follows_theme():
    """GNOME Terminal takes text and background from the desktop theme until a colour is set for it."""
    return _gnome()[1].get("use-theme-colors") == "true"


def _write_gnome(changes, everything):
    schema, raw = _gnome()
    if not schema:
        raise ValueError("GNOME Terminal has no default profile")
    now = {key.split(".", 1)[1]: c for key, c in _read_gnome().items()}
    if raw.get("use-theme-colors") == "true":  # one colour alone could be unreadable on the theme's: set them all
        source = next((t for t in ("kitty", "alacritty") if f"{t}.background" in everything), "gnome")
        now.update({role: everything[f"{source}.{role}"] for role in (*BASE, *ANSI)
                    if f"{source}.{role}" in everything})
        changes = {**now, **changes}
    now.update(changes)
    wanted = {_GNOME[role]: f"'{color}'" for role, color in changes.items() if role in _GNOME}
    if any(role.startswith("color") for role in changes):
        wanted["palette"] = "[" + ", ".join(f"'{now[f'color{i}']}'" for i in range(16)) + "]"
    if {"cursor", "cursor-text"} & set(changes):
        wanted["cursor-colors-set"] = "true"
    if {"selection-bg", "selection-fg"} & set(changes):
        wanted["highlight-colors-set"] = "true"
    wanted["use-theme-colors"] = "false"
    for key, value in wanted.items():
        if _run("gsettings", "set", schema, key, value) is None:
            raise ValueError(f"GNOME Terminal refused {key}")


# ---------------------------------------------------------------- read and write
def current(home=HOME, gnome=True):
    """{"target.role": colour}; what a config does not set is left out."""
    found = {}
    for target, name in FILES.items():
        path = home / name
        text = path.read_text() if path.is_file() else ""
        for role in roles(target):
            spans = _spans(target, role, text)
            if spans:
                found[f"{target}.{role}"] = text[slice(*spans[0])].lower()
    return {**found, **(_read_gnome() if gnome else {})}


def write(changes, home=HOME):
    """Write {"target.role": "#rrggbb"} into the config files; all is checked before the first file changes.
    A tmux colour may also be a name. Returns {target: new text}."""
    texts = {}
    for key, color in changes.items():
        target, role = key.split(".", 1)
        if not re.fullmatch(HEX, color) and not (target == "tmux" and re.fullmatch(r"[a-z]+\d*", color)):
            raise ValueError(f"not a #rrggbb colour: {color}")
        if target == "gnome":
            continue
        text = texts.get(target) or (home / FILES[target]).read_text()
        spans = _spans(target, role, text)
        if not spans:
            raise ValueError(f"no colour found for {key}")
        for start, end in sorted(spans, reverse=True):
            # lower case: tmux reads #D, #S, #F ... in a format as its own variables
            text = text[:start] + color.lower() + text[end:]
        texts[target] = text
    for target, text in texts.items():
        (home / FILES[target]).write_text(text)  # in place: symlinks stay
    return texts


def tmux_lines(roles_changed, text):
    """The `set` lines of the config that hold these colours."""
    options = {option for role in roles_changed for option, _a, _w in _TMUX[role]}
    return [m[0] for m in re.finditer(r"^set(?: -\w+)* ([\w-]+)[ \t]+.+$", text, re.M) if m[1] in options]


def apply(changes):
    """Write the changes and reload what is running. Returns a message."""
    if not changes:
        return "nothing to change"
    changed = {}
    for key, color in changes.items():
        target, role = key.split(".", 1)
        changed.setdefault(target, {})[role] = color
    texts = write(changes)
    notes = []
    if "gnome" in changed:
        _write_gnome(changed["gnome"], current(gnome=False))
    if "kitty" in changed:
        _run("pkill", "-USR1", "-x", "kitty")
    if "xterm" in changed:
        names = "|".join(re.escape(_XTERM.get(role, role)) for role in changed["xterm"])
        lines = re.findall(rf"^U?XTerm\*(?:vt100\.)?(?:{names}):.*$", texts["xterm"], re.M)
        _run("xrdb", "-merge", "-", input="\n".join(lines) + "\n")
        notes.append("xterm: new windows only")
    if "tmux" in changed and _run("tmux", "list-sessions") is not None:
        # only the changed lines: sourcing the whole file would reset what was set by hand
        if _run("tmux", "source-file", "-", input="\n".join(tmux_lines(changed["tmux"], texts["tmux"])) + "\n") is None:
            notes.append("tmux shows them after its config is reloaded")
    # alacritty watches its file, GNOME Terminal its settings
    names = ", ".join(TARGETS[t] for t in TARGETS if t in changed)
    return f"terminal colours applied ({names})" + "".join(f"; {n}" for n in notes)


# ---------------------------------------------------------------- editing
def available(values):
    """Targets that have colours to edit, "all" first."""
    present = [t for t in TARGETS if any(key.startswith(f"{t}.") for key in values)]
    return (["all"] if any(t != "tmux" for t in present) else []) + present


def _terminals(values):
    return [t for t in available(values) if t not in ("all", "tmux")]


def keys(values, target, role):
    """The keys an edit of this role changes."""
    targets = _terminals(values) if target == "all" else [target]
    return [f"{t}.{role}" for t in targets if f"{t}.{role}" in values]


def match(values, source):
    """Every terminal takes over the colours of one of them."""
    result = dict(values)
    for role in (*BASE, *ANSI):
        if f"{source}.{role}" in values:
            result.update({key: values[f"{source}.{role}"] for key in keys(values, "all", role)})
    return result


def differing(values):
    """Roles that are not the same in every terminal."""
    return [role for role in (*BASE, *ANSI) if len({values[key] for key in keys(values, "all", role)}) > 1]


def shown(values, key):
    """The colour as #rrggbb, also when tmux names it: the first terminal's palette decides."""
    color = values[key]
    if color.startswith("#"):
        return color
    terminal = next(iter(_terminals(values)), "kitty")
    number = re.fullmatch(r"colou?r(\d+)", color)
    bright = color.startswith("bright")
    name = color.removeprefix("bright").capitalize()
    if color in ("default", "terminal"):
        role = "background" if key.endswith("-bg") else "foreground"
    elif name in HUES:
        role = f"color{HUES.index(name) + 8 * bright}"
    elif number and int(number[1]) < 16:
        role = f"color{number[1]}"
    elif number and int(number[1]) < 232:
        n = int(number[1]) - 16
        return "#" + "".join(f"{v and 55 + 40 * v:02x}" for v in (n // 36, n // 6 % 6, n % 6))
    elif number:
        return "#" + f"{min(8 + 10 * (int(number[1]) - 232), 255):02x}" * 3
    else:
        return {"gray": "#bebebe", "grey": "#bebebe", "orange": "#ffa500"}.get(color, "#808080")
    return values.get(f"{terminal}.{role}", "#808080")


def contrast(one, two):
    """WCAG contrast ratio of two #rrggbb colours."""
    def light(color):
        parts = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    low, high = sorted((light(one), light(two)))
    return (high + 0.05) / (low + 0.05)


def against(values, target, role):
    """The colour this one is read on (or, for a surface, the text on it), or None."""
    pairs = {"cursor": "cursor-text", "cursor-text": "cursor", "selection-bg": "selection-fg",
             "selection-fg": "selection-bg", "background": "foreground", "bar-bg": "bar-fg", "bar-fg": "bar-bg",
             "current": "bar-bg", "windows": "bar-bg", "activity": "bar-bg", "bell": "bar-bg", "size-bg": "right-fg",
             "clock-bg": "right-fg", "right-fg": "clock-bg", "tab-active-bg": "tab-active-fg",
             "tab-active-fg": "tab-active-bg", "tab-bg": "tab-fg", "tab-fg": "tab-bg"}
    if role in ("line", "quiet", "tab-bar", "color0"):
        return None  # a line or a surface, not text
    swap = {"bg": "fg", "fg": "bg"}
    head, _, tail = role.rpartition("-")
    other = pairs.get(role) or (f"{head}-{swap[tail]}" if target == "tmux" and tail in swap else "background")
    found = keys(values, target, other)
    return shown(values, found[0]) if found else None


def sample(values, target):
    """Lines of a made-up session, each a list of (text, colour, background or None), to preview the colours."""
    term = target if target not in ("all", "tmux") else next(iter(_terminals(values)), "kitty")

    def t(role, fallback="#808080"):
        return shown(values, f"{term}.{role}") if f"{term}.{role}" in values else fallback

    def m(role, fallback=None):
        return shown(values, f"tmux.{role}") if f"tmux.{role}" in values else fallback or t("foreground")

    fg = t("foreground")
    prompt = [("~/src ", t("color4"), None), ("main ", t("color5"), None), ("$ ", t("color2"), None)]
    lines = []
    if target == "kitty" and "kitty.tab-bar" in values:
        lines.append([(" 1 shell ", t("tab-active-fg"), t("tab-active-bg")), (" 2 notes ", t("tab-fg"), t("tab-bg")),
                      (" " * 200, fg, t("tab-bar"))])
    lines += [
        prompt + [("ls", fg, None)],
        [("docs/  ", t("color12"), None), ("run.sh  ", t("color10"), None), ("link ", t("color6"), None),
         ("-> notes.txt", t("color8"), None)],
        prompt + [("git diff", fg, None)],
        [("@@ -1,2 +1,2 @@", t("color14"), None)],
        [("- old line", t("color1"), None)],
        [("+ new line", t("color2"), None)],
        [("warning: ", t("color3"), None), ("2 files  ", fg, None), ("error: ", t("color9"), None),
         ("none", t("color13"), None)],
        [("selected words", t("selection-fg"), t("selection-bg")), ("  # a comment", t("color8"), None)],
        prompt + [("_", t("cursor-text", t("background")), t("cursor"))],
        [],
        [("   ", fg, t(f"color{i}")) for i in range(8)],
        [("   ", fg, t(f"color{i}")) for i in range(8, 16)],
    ]
    if "tmux.bar-bg" in values:
        def bar(back, text, current, others):
            return [("[work]", m("session-fg"), m("session-bg")), (" 1:zsh ", others, back),
                    ("[2:nvim]", current, back),
                    (" 3:log ", m("activity", text) if target == "tmux" and back == m("bar-bg") else others, back),
                    (" 40x120 ", m("right-fg"), m("size-bg")), (" 10:45 ", m("right-fg"), m("clock-bg")),
                    (" " * 200, text, back)]
        lines += [[], [("─" * 20, m("line"), None), ("─" * 200, m("quiet"), None)],
                  bar(m("bar-bg"), m("bar-fg"), m("current"), m("windows"))]
        if target == "tmux":
            if "tmux.prefix-bg" in values:
                lines.append(bar(m("prefix-bg"), *[m("prefix-fg")] * 3))
            lines += [[("(rename-window) nvim" + " " * 200, m("message-fg"), m("message-bg"))],
                      [("copied text", m("copy-fg"), m("copy-bg")), ("  3:log has activity, ", fg, None),
                       ("4:irc", m("bell"), m("bar-bg")), (" rang", fg, None)]]
    return lines
