# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Rich text of the wallpaper creator: one string, a base style and spans over character ranges.

{"text": "RippSec*", "base_style": {...}, "spans": [{"start": 7, "end": 8, "color": "#e06c75", "dy": -10}]}

While editing, every character carries its own overrides, so typing and deleting cannot shift a span.
"""
import re
from xml.sax.saxutils import escape

WEIGHTS = {"Light": 300, "Regular": 400, "Medium": 500, "SemiBold": 600, "Bold": 700}
COLOR = re.compile(r"#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?")
# override name -> (low, high); dy is px (negative raises), tracking is px of letter spacing
RANGES = {"size_scale": (0.2, 4.0), "dy": (-300, 300), "tracking": (-40, 120)}
NEUTRAL = {"size_scale": 1.0, "dy": 0, "tracking": 0}
KEYS = ("color", "weight", "italic", *RANGES)


def check_override(key, value):
    if key == "color":
        ok = isinstance(value, str) and COLOR.fullmatch(value)
    elif key == "weight":
        ok = value in WEIGHTS
    elif key == "italic":
        ok = isinstance(value, bool)
    elif key in RANGES:
        low, high = RANGES[key]
        ok = isinstance(value, (int, float)) and not isinstance(value, bool) and low <= value <= high
    else:
        raise ValueError(f"unknown span setting: {key}")
    if not ok:
        raise ValueError(f"bad span value for {key}: {value!r}")


def expand(text, spans):
    """One override dict per character of `text`."""
    chars = [{} for _ in text]
    for span in spans:
        if not isinstance(span, dict):
            raise ValueError("every span must be an object")
        start, end = span.get("start"), span.get("end")
        if not (isinstance(start, int) and isinstance(end, int) and 0 <= start < end <= len(text)):
            raise ValueError(f"span range {start}..{end} does not fit the text")
        for key, value in span.items():
            if key in ("start", "end"):
                continue
            check_override(key, value)
            for i in range(start, end):
                chars[i][key] = value
    return chars


def compress(chars):
    """The shortest list of spans that says the same as the per character dicts."""
    spans, start = [], 0
    for i in range(1, len(chars) + 1):
        if i == len(chars) or chars[i] != chars[start]:
            if chars[start]:
                spans.append({"start": start, "end": i, **chars[start]})
            start = i
    return spans


def splice(chars, offset, removed, added):
    """Follow an edit of the text: new characters take the style of the one before them."""
    inherit = chars[offset - 1] if offset > 0 else (chars[removed] if removed < len(chars) else {})
    chars[offset:offset + removed] = [dict(inherit) for _ in range(added)]


def _runs(text, chars):
    start = 0
    for i in range(1, len(text) + 1):
        if i == len(text) or chars[i] != chars[start]:
            yield text[start:i], chars[start]
            start = i


def _foreground(color):
    if len(color) == 7:
        return f'foreground="{color}"'
    alpha = max(1, round(int(color[7:9], 16) * 65535 / 255))  # Pango refuses alpha 0
    return f'foreground="{color[:7]}" alpha="{alpha}"'


def markup(text, base, spans, scale=1.0):
    """One Pango markup string. Sizes are in points, so lay it out at 72 dpi: 1 pt is then 1 px."""
    out = []
    for words, over in _runs(text, expand(text, spans)):
        style = {**NEUTRAL, "tracking": base.get("tracking", 0), "italic": base.get("italic", False), **base, **over}
        size = base["size"] * over.get("size_scale", 1.0) * scale
        attrs = [f'font_family="{escape(base["font"], {chr(34): "&quot;"})}"',
                 f'size="{round(size * 1024)}"',
                 f'weight="{WEIGHTS[style["weight"]]}"',
                 f'style="{"italic" if style["italic"] else "normal"}"',
                 _foreground(style["color"])]
        if style["dy"]:
            attrs.append(f'rise="{round(-style["dy"] * scale * 1024)}"')
        if style["tracking"]:
            attrs.append(f'letter_spacing="{round(style["tracking"] * scale * 1024)}"')
        out.append(f'<span {" ".join(attrs)}>{escape(words)}</span>')
    return "".join(out)
