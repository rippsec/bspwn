# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Spacing around the screen and between the polybar islands.

OUTER_GAP lives in the bspwm mode profile (bar and windows), ISLAND_GAP in polybar/launch.sh.
"""
import re
import subprocess
from pathlib import Path

CFG = Path.home() / ".config"
LAUNCH = CFG / "polybar/launch.sh"
KEYS = {"OUTER_GAP": "Screen edge to the bar and windows", "ISLAND_GAP": "Between two bar islands"}
MAX = 100


def _profile():
    """The active mode profile if it has OUTER_GAP, else the cockpit one (the polybar mode)."""
    try:
        mode = (Path.home() / ".cache/bspwn-mode").read_text().strip()
    except OSError:
        mode = ""
    active = CFG / f"bspwm/modes/{mode}.conf"
    if mode and active.is_file() and re.search(r"^OUTER_GAP=", active.read_text(), re.M):
        return active
    return CFG / "bspwm/modes/cockpit.conf"


def _files():
    return {"OUTER_GAP": _profile(), "ISLAND_GAP": LAUNCH}


def current():
    """{"OUTER_GAP": px, "ISLAND_GAP": px}; a variable missing from its file is left out."""
    found = {}
    for key, path in _files().items():
        try:
            m = re.search(rf"^{key}=(\d+)", path.read_text(), re.M)
        except OSError:
            continue
        if m:
            found[key] = int(m[1])
    return found


def apply(values):
    """Write the values and apply them live. Returns a message."""
    changes = []
    for key, val in values.items():
        if not 0 <= val <= MAX:
            raise ValueError(f"{key} must be between 0 and {MAX}")
        path = _files()[key]
        text, n = re.subn(rf"^({key}=)\d+", rf"\g<1>{val}", path.read_text(), flags=re.M)
        if n != 1:
            raise ValueError(f"{key}= not found in {path}")
        changes.append((path, text))
    for path, text in changes:
        path.write_text(text)  # in place: symlinks and the executable bit stay
    done = " ".join(f"{k}={v}" for k, v in values.items())
    if subprocess.run(["pgrep", "-x", "polybar"], capture_output=True).returncode != 0:
        return f"{done} saved; polybar is not running."
    # the windows move too: re-apply the mode (it restarts the bar); else only the bar changed
    cmd = [str(CFG / "bspwm/scripts/mode.sh"), "apply"] if "OUTER_GAP" in values else [str(LAUNCH)]
    subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return f"{done} applied."
