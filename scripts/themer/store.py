# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""The window's own memory: colour mode, font inheritance, presets and recent colours."""
import json
from pathlib import Path

FILE = Path.home() / ".local/share/bspwn/themer-studio.json"
DEFAULTS = {"mode": "dark", "recent": [], "inherit": {}, "global_font": {}, "presets": {}}


def load():
    try:
        saved = json.loads(FILE.read_text())
    except FileNotFoundError:
        saved = {}
    except json.JSONDecodeError as e:
        raise ValueError(f"{FILE} is not valid JSON: {e}") from e
    return {**json.loads(json.dumps(DEFAULTS)), **saved}


def update(**values):
    data = {**load(), **values}
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(data, indent=2) + "\n")


def remember_color(color):
    recent = [color] + [c for c in load()["recent"] if c != color]
    update(recent=recent[:8])
