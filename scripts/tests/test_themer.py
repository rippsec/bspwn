#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Themer's models and renderer: span editing, design files, the bar writer and staged changes.

Nothing is written outside a temporary directory and the desktop is not touched.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "themer"))

import bar  # noqa: E402
import creator  # noqa: E402
import spans  # noqa: E402
from staged import Staged  # noqa: E402

POLYBAR = """[colors]
bg       = #FF111214
bg-solid = #111214
fg       = #e6e3dd
fg-dim   = #8e9099
accent   = #f2efe9
border   = #2a2b30

[bar/base]
height = 24
radius = 0
border-size = 1
border-color = #000000

[bar/left]
height = 99
"""


class Spans(unittest.TestCase):
    def test_compress_reverses_expand(self):
        given = [{"start": 0, "end": 1, "color": "#ff0000"}, {"start": 7, "end": 8, "dy": -10}]
        self.assertEqual(spans.compress(spans.expand("RippSec*", given)), given)

    def test_typing_and_deleting_keep_styles_on_their_letters(self):
        chars = spans.expand("Sec*", [{"start": 3, "end": 4, "color": "#ff0000"}])
        spans.splice(chars, 0, 0, 4)  # "Ripp" typed in front
        self.assertEqual(spans.compress(chars), [{"start": 7, "end": 8, "color": "#ff0000"}])
        spans.splice(chars, 7, 1, 0)
        self.assertEqual(spans.compress(chars), [])

    def test_bad_spans_are_refused(self):
        for bad in ({"start": 0, "end": 9}, {"start": 0, "end": 1, "color": "red"},
                    {"start": 0, "end": 1, "size_scale": 9}, {"start": 0, "end": 1, "blink": True}):
            with self.assertRaises(ValueError):
                spans.expand("abc", [bad])

    def test_one_markup_string_with_rise_and_escaping(self):
        base = creator.default()["base_style"]
        out = spans.markup("a<*", base, [{"start": 2, "end": 3, "dy": -10}])
        self.assertIn("a&lt;</span>", out)
        self.assertIn('rise="10240"', out)


class Design(unittest.TestCase):
    OLD = {"text": [["RippSec", "#f0f0f0"], ["*", "#e06c75"]], "font": "DejaVu Sans Mono", "size": 80,
           "background": "#151515", "frame": "single", "frame_color": "#000000"}

    def test_first_format_is_migrated(self):
        design = creator.check(creator.migrate(self.OLD))
        self.assertEqual(design["text"], "RippSec*")
        self.assertEqual(design["base_style"]["color"], "#f0f0f0")
        self.assertEqual(design["spans"], [{"start": 7, "end": 8, "color": "#e06c75"}])
        self.assertEqual(design["frame"]["style"], "single")
        self.assertEqual(design["canvas"]["color"], "#151515")

    def test_load_reads_a_saved_file_of_either_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "design.json"
            with mock.patch.object(creator, "DESIGN_FILE", path):
                self.assertEqual(creator.load(), creator.default())
                path.write_text(json.dumps(self.OLD))
                first = creator.load()
                creator.save(first)
                self.assertEqual(creator.load(), first)

    def test_transparent_export_keeps_alpha(self):
        from PIL import Image

        design = creator.default()
        design["base_style"]["font"] = "DejaVu Sans Mono"
        design["canvas"]["mode"] = "transparent"
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "a.png"
            creator.export(design, out, (640, 360))
            alpha = Image.open(out).getchannel("A")
        self.assertEqual(alpha.getpixel((0, 0)), 0)
        self.assertIsNotNone(alpha.getbbox())

    def test_shifting_a_letter_does_not_move_the_others(self):
        design = creator.default()
        design["base_style"]["font"] = "DejaVu Sans Mono"
        level = creator.render(design, (640, 360))
        design["spans"][0]["dy"] = -40
        raised = creator.render(design, (640, 360))
        left = lambda s: b"".join(bytes(s.get_data())[y * s.get_stride():][:1200] for y in range(360))  # noqa: E731
        self.assertEqual(left(level), left(raised))
        self.assertNotEqual(bytes(level.get_data()), bytes(raised.get_data()))

    def test_frame_that_does_not_fit_is_refused(self):
        design = creator.default()
        design["frame"].update(style="single", margin=300)
        with self.assertRaisesRegex(ValueError, "does not fit"):
            creator.render(design, (400, 300))


class Bar(unittest.TestCase):
    def test_writes_only_its_section_and_polybar_alpha_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config.ini"
            config.write_text(POLYBAR)
            with mock.patch.object(bar, "_config", lambda: config):
                text = bar._styled(POLYBAR, {"height": 30, "bg": "#101112cc", "border-color": "#ff0000"})
                config.write_text(text)
                self.assertEqual(bar.style()["height"], 30)
                self.assertEqual(bar.style()["bg"], "#101112cc")
        self.assertIn("bg       = #CC101112", text)
        self.assertIn("bg-solid = #101112", text)
        self.assertIn("height = 99", text)

    def test_out_of_range_is_refused(self):
        with self.assertRaises(ValueError):
            bar._styled(POLYBAR, {"radius": 500})


class Staging(unittest.TestCase):
    def test_apply_order_and_failures_stay_staged(self):
        done, staged = [], Staged()

        def fail():
            raise ValueError("no")

        staged.put("bar", "bar", lambda: done.append("bar"), lambda: None)
        staged.put("themes", "themes", lambda: done.append("themes"), lambda: None)
        staged.put("fonts", "fonts", fail, lambda: None)
        _messages, errors = staged.apply()
        self.assertEqual(done, ["themes", "bar"])
        self.assertEqual(errors, ["fonts: no"])
        self.assertEqual(staged.labels(), ["fonts"])

    def test_a_tab_cannot_drop_what_another_took_over(self):
        staged = Staged()
        staged.put("wallpaper", "text", str, str, owner="design")
        staged.put("wallpaper", "picture", str, str, owner="picture")
        staged.drop("wallpaper", owner="design")
        self.assertEqual(staged.labels(), ["picture"])

    def test_revert_runs_every_revert(self):
        done, staged = [], Staged()
        staged.put("bar", "bar", str, lambda: done.append(1))
        staged.revert()
        self.assertEqual((done, staged.labels()), ([1], []))


if __name__ == "__main__":
    unittest.main()
