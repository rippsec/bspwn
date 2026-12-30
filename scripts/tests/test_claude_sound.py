#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Tests for the sound setting of claude-status.sh, in a temporary HOME with a fake player (silent).

    python3 scripts/tests/test_claude_sound.py
"""
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "dot/.config/polybar/scripts/claude-status.sh"


class Sound(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="bspwn-sound-test-")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        fake = self.home / "bin"
        fake.mkdir()
        self.log = self.home / "played"
        (fake / "paplay").write_text(f'#!/bin/sh\ngrep -q BAD "$1" && exit 1\necho "$1" >>"{self.log}"\n')
        (fake / "polybar-msg").write_text("#!/bin/sh\n")
        for f in fake.iterdir():
            f.chmod(0o755)
        self.default = self.home / ".bspwn/assets/sounds/toaster.mp3"
        self.default.parent.mkdir(parents=True)
        self.default.write_text("toaster")
        self.src = self.home / "my sounds/claude.mp3"
        self.src.parent.mkdir()
        self.src.write_text("one")
        self.clones = self.home / ".local/share/bspwn/sounds"
        self.conf = self.home / ".config/bspwn-claude-sound.conf"
        self.env = {"HOME": str(self.home), "PATH": f"{fake}:{os.environ['PATH']}", "XDG_RUNTIME_DIR": str(self.home)}

    def run_script(self, *args, **env):
        return subprocess.run([str(SCRIPT), *map(str, args)], input="{}", text=True, capture_output=True,
                              env={**self.env, **env})

    def done(self, **env):
        """A session finishes: return the file that was played, or None."""
        self.log.unlink(missing_ok=True)
        self.run_script("set", "busy", **env)
        self.run_script("set", "done", **env)
        time.sleep(0.1)
        return Path(self.log.read_text().strip()) if self.log.exists() else None

    def test_default(self):
        self.assertEqual(self.done(), self.default)
        self.assertFalse(self.clones.exists())

    def test_custom_then_deleted_then_clone_deleted(self):
        r = self.run_script("sound", self.src)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.done(), self.src)
        self.src.unlink()
        self.assertEqual(self.done(), self.clones / "claude.mp3")
        (self.clones / "claude.mp3").unlink()
        self.assertEqual(self.done(), self.default)

    def test_changed_original_keeps_numbered_backups(self):
        self.run_script("sound", self.src)
        for text in ("two", "three"):
            self.src.write_text(text)
            self.done()
        self.done()   # unchanged: no extra backup
        self.assertEqual({p.name: p.read_text() for p in self.clones.iterdir()},
                         {"claude.mp3": "three", "claude.mp3.~1~": "one", "claude.mp3.~2~": "two"})

    def test_refused_files_leave_the_setting_alone(self):
        self.run_script("sound", self.src)
        bad = self.home / "bad.mp3"
        bad.write_text("BAD")
        for f in (bad, self.home / "missing.mp3", self.home):
            r = self.run_script("sound", f)
            self.assertNotEqual(r.returncode, 0)
            self.assertTrue(r.stderr)
        self.assertEqual(self.conf.read_text(), f"{self.src}\n")

    def test_none_and_default(self):
        self.run_script("sound", "none")
        self.assertIsNone(self.done())
        self.run_script("sound", "default")
        self.assertEqual(self.done(), self.default)

    def test_environment_overrides_and_is_cloned(self):
        self.run_script("sound", "none")
        env = {"BSPWN_CLAUDE_SOUND": str(self.src)}
        self.assertEqual(self.done(**env), self.src)
        self.src.unlink()
        self.assertEqual(self.done(**env), self.clones / "claude.mp3")

    def test_xdg_directories(self):
        env = {"XDG_CONFIG_HOME": str(self.home / "c"), "XDG_DATA_HOME": str(self.home / "d")}
        self.run_script("sound", self.src, **env)
        self.assertTrue((self.home / "c/bspwn-claude-sound.conf").is_file())
        self.assertTrue((self.home / "d/bspwn/sounds/claude.mp3").is_file())


if __name__ == "__main__":
    unittest.main()
