#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Themer's models and renderer: span editing, design files, the bar writer and staged changes.

Nothing is written outside a temporary directory and the desktop is not touched.
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "themer"))

import bar  # noqa: E402
import colors  # noqa: E402
import configs  # noqa: E402
import creator  # noqa: E402
import spans  # noqa: E402
import terminal  # noqa: E402
import tui  # noqa: E402
import windows  # noqa: E402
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

    def test_a_taller_bar_pushes_the_windows_down(self):
        with tempfile.TemporaryDirectory() as tmp:
            config, profile = Path(tmp) / "config.ini", Path(tmp) / "cockpit.conf"
            config.write_text(POLYBAR)
            profile.write_text(PROFILE)
            idle = mock.Mock(returncode=1)  # polybar "not running": nothing is restarted
            with mock.patch.object(bar, "_config", lambda: config), mock.patch.object(bar, "_profile", lambda: profile), \
                    mock.patch.object(bar.subprocess, "run", return_value=idle):
                bar.apply({"OUTER_GAP": 4}, {"height": 30, "border-size": 2})
            self.assertIn("TOP_PAD=28 ", profile.read_text())
            self.assertIn("OUTER_GAP=4 ", profile.read_text())

    def test_out_of_range_is_refused(self):
        with self.assertRaises(ValueError):
            bar._styled(POLYBAR, {"radius": 500})


PROFILE = """OUTER_GAP=8             # screen edge
TOP_PAD=20              # room for the bar
GAP=8
BORDER=9                # total
FOCUSED_COLOR="#808080"
ACTIVE_COLOR="#55575e"
NORMAL_COLOR="#55575e"
DOUBLE_BORDER=1         # line and gap
BORDER_GAP_COLOR="#111111"   # inner
"""


class Windows(unittest.TestCase):
    def test_reads_line_and_inner_gap(self):
        found = windows.parse(PROFILE)
        self.assertEqual((found["double"], found["line"], found["inner"]), (True, 1, 8))
        self.assertEqual(found["PRESEL_COLOR"], windows.FALLBACK["PRESEL_COLOR"])

    def test_round_trip_keeps_comments_and_adds_missing_keys(self):
        wanted = {**windows.parse(PROFILE), "line": 3, "inner": 5, "FOCUSED_COLOR": "#e06c75"}
        text = windows.styled(PROFILE, wanted)
        self.assertEqual(windows.parse(text), wanted)
        self.assertIn("BORDER=8                # total", text)
        self.assertIn("\nBORDER_LINE=3\n", text)
        self.assertEqual(windows.styled(text, wanted), text)

    def test_plain_border_is_the_line_only(self):
        text = windows.styled(PROFILE, {**windows.parse(PROFILE), "double": False, "line": 2})
        self.assertIn("BORDER=2 ", text)
        self.assertIn("DOUBLE_BORDER=0", text)

    def test_window_gap_does_not_change_the_space_under_the_bar(self):
        text = windows.styled(PROFILE, {**windows.parse(PROFILE), "GAP": 30})
        self.assertIn("TOP_PAD=-2 ", text)

    def test_unsafe_values_are_refused(self):  # the profile is sourced by a shell
        for bad in ({"FOCUSED_COLOR": '#"; id; "'}, {"line": 900}):
            with self.assertRaises(ValueError):
                windows.styled(PROFILE, {**windows.parse(PROFILE), **bad})


class Colors(unittest.TestCase):
    DOT = Path(__file__).resolve().parents[2] / "dot"

    def home(self, tmp):
        for _title, spots in colors.PLACES.values():
            for name, _pattern in spots:
                (Path(tmp) / name).parent.mkdir(parents=True, exist_ok=True)
                (Path(tmp) / name).write_text((self.DOT / name).read_text())
        return Path(tmp)

    def test_every_place_exists_in_the_shipped_configs_and_can_be_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = self.home(tmp)
            self.assertEqual(set(colors.current(home)), set(colors.PLACES))
            wanted = {place: f"#{i:06x}" for i, place in enumerate(colors.PLACES, start=0x102030)}
            colors.write(wanted, home)
            self.assertEqual(colors.current(home), wanted)

    def test_only_the_six_digits_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = self.home(tmp)
            path = home / ".config/rofi/colors/cockpit.rasi"
            before = path.read_text()
            colors.write({"rofi.bg": "#123456"}, home)
            self.assertIn("background:     #123456FF;", path.read_text())
            self.assertEqual(len(before), len(path.read_text()))


# the tmux bar in its two shapes: plain styles, and one that changes while the prefix is pressed
TMUX_PREFIX = """set -g pane-border-style fg="#808080"
set -g status-style "#{?client_prefix,bg=#7aa2f7#,fg=black,bg=black#,fg=red}"   # blue while waiting
set -g window-status-current-style "#{?client_prefix,fg=black,fg=red}"
set -g window-status-style "#{?client_prefix,fg=black,fg=gray}"
set -g status-right "#[bg=#383a3d,fg=#e6e3dd] #{window_width} #[bg=#3c3f42] %H:%M #[default]"
bind -T root F12 set status-style "fg=colour245,bg=colour238"
"""


class Terminal(unittest.TestCase):
    DOT = Path(__file__).resolve().parents[2] / "dot"

    def home(self, tmp, **texts):
        for target, name in terminal.FILES.items():
            (Path(tmp) / name).parent.mkdir(parents=True, exist_ok=True)
            (Path(tmp) / name).write_text(texts.get(target) or (self.DOT / name).read_text())
        return Path(tmp)

    def test_every_colour_of_the_shipped_configs_can_be_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = self.home(tmp)
            found = terminal.current(home, gnome=False)
            missing = {f"{t}.{r}" for t in terminal.FILES for r in terminal.roles(t)} - set(found)
            self.assertLessEqual(missing, {"xterm.cursor-text", "tmux.prefix-bg", "tmux.prefix-fg"})
            wanted = {key: f"#{i:06x}" for i, key in enumerate(found, start=0xA02030)}
            terminal.write(wanted, home)
            self.assertEqual(terminal.current(home, gnome=False), wanted)

    def test_prefix_colours_are_apart_from_the_bar(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = self.home(tmp, tmux=TMUX_PREFIX)
            terminal.write({"tmux.bar-bg": "#111111", "tmux.prefix-fg": "#D8DEE9", "tmux.clock-bg": "#222222"}, home)
            text = (home / ".tmux.conf").read_text()
            self.assertIn("bg=#7aa2f7#,fg=#d8dee9,bg=#111111#,fg=red}", text)  # never "#D8": a tmux variable
            self.assertIn("client_prefix,fg=#d8dee9,fg=gray}", text)
            self.assertIn("#[bg=#383a3d,fg=#e6e3dd] #{window_width} #[bg=#222222]", text)
            self.assertIn('"fg=colour245,bg=colour238"', text)
            lines = terminal.tmux_lines(["bar-bg"], text)
            self.assertEqual([line.split()[2] for line in lines], ["status-style"])

    def test_nothing_is_written_when_one_value_is_wrong(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = self.home(tmp)
            before = (home / terminal.FILES["kitty"]).read_text()
            for bad in ({"kitty.color1": "#123456", "tmux.bar-bg": '"; run-shell id'}, {"kitty.color1": "red"}):
                with self.assertRaises(ValueError):
                    terminal.write(bad, home)
            self.assertEqual((home / terminal.FILES["kitty"]).read_text(), before)

    def test_named_colours_follow_the_palette(self):
        values = {"kitty.color1": "#d78a7b", "tmux.a": "red", "tmux.b": "colour196", "tmux.c": "colour244"}
        self.assertEqual([terminal.shown(values, f"tmux.{k}") for k in "abc"], ["#d78a7b", "#ff0000", "#808080"])

    def test_match_leaves_tmux_and_kittys_own_colours(self):
        with tempfile.TemporaryDirectory() as tmp:
            values = terminal.current(self.home(tmp), gnome=False)
        result = terminal.match(values, "alacritty")
        self.assertEqual(terminal.differing(result), [])
        self.assertEqual(result["xterm.color3"], values["alacritty.color3"])
        self.assertEqual({k: c for k, c in result.items() if k.startswith("tmux.") or k == "kitty.url"},
                         {k: c for k, c in values.items() if k.startswith("tmux.") or k == "kitty.url"})


class TerminalEditor(unittest.TestCase):
    def setUp(self):
        self.written = []
        self.values = {f"{t}.{r}": "#808080" for t in ("kitty", "alacritty") for r in terminal.roles(t)}
        self.values.update({f"tmux.{r}": "red" for r in terminal.TMUX})
        self.editor = tui.Editor(self.values, lambda c: self.written.append(c) or "ok", lambda: self.editor.now)

    def test_typed_colour_goes_to_every_terminal_and_undo_takes_it_back(self):
        tui.feed(self.editor, "\x1b[B#e06c75\r")
        self.assertEqual(self.editor.changes(), {"kitty.foreground": "#e06c75", "alacritty.foreground": "#e06c75"})
        tui.feed(self.editor, "u")
        self.assertEqual(self.editor.changes(), {})

    def test_one_terminal_only(self):
        tui.feed(self.editor, "\t#fff\rw")
        self.assertEqual(self.written, [{"kitty.background": "#ffffff"}])

    def test_sliding_is_one_undo_step_and_black_keeps_the_hue(self):
        tui.feed(self.editor, "#3366cc\rb" + "\x1b[1;2D" * 9)
        self.assertEqual(self.editor.color(), "#000000")
        tui.feed(self.editor, "\x1b[1;2C" * 8)
        self.assertEqual(self.editor.color(), "#3366cc")
        tui.feed(self.editor, "u")
        self.assertEqual(self.editor.color(), "#3366cc")
        tui.feed(self.editor, "u")
        self.assertEqual(self.editor.color(), "#808080")

    def test_quitting_with_changes_asks(self):
        tui.feed(self.editor, "#123456\rq")
        self.assertFalse(self.editor.done)
        tui.feed(self.editor, "\x1b")
        self.assertFalse(self.editor.done or self.editor.leaving)
        tui.feed(self.editor, "qq")
        self.assertTrue(self.editor.done)
        self.assertEqual(self.written, [])

    def test_draws_at_any_size_and_the_mouse_hits_what_is_drawn(self):
        for size in ((20, 5), (74, 20), (100, 30), (250, 70)):
            for target in self.editor.targets:
                self.editor.switch(target)
                canvas = self.editor.draw(*size)
                self.assertEqual((len(canvas.cells), {len(r) for r in canvas.cells}), (size[1], {size[0]}))
        (x, y, _end), _what = next(s for s in self.editor.spots.items() if s[1] == ("target", "kitty"))
        tui.feed(self.editor, f"\x1b[<0;{x + 2};{y + 1}M\x1b[<0;{x + 2};{y + 1}m")
        self.assertEqual(self.editor.target, "kitty")
        self.editor.draw(100, 30)
        (x, y, end), _what = next(s for s in self.editor.spots.items() if s[1] == ("bar", 2))
        tui.feed(self.editor, f"\x1b[<0;{x + 5};{y + 1}M\x1b[<32;{end + 9};{y + 3}M\x1b[<0;1;1m")
        self.assertEqual(self.editor.color(), "#ffffff")


class PickerText(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import picker
        except (ImportError, ValueError) as e:
            raise unittest.SkipTest(f"GTK is not available: {e}")
        cls.picker = picker

    def test_every_format_reads_back(self):
        for color in ("#000000", "#ffffff", "#ff0000", "#6366f1", "#e06c75"):
            for form in ("HEX", "RGB"):
                self.assertEqual(self.picker.from_text(self.picker.to_text(color, form), form), color)
        self.assertEqual(self.picker.to_text("#ff0000", "HSL"), "0, 100%, 50%")
        self.assertEqual(self.picker.from_text("0, 100%, 50%", "HSL"), "#ff0000")

    def test_typed_characters(self):
        self.assertEqual(self.picker.typed_text("#a1b2c3", "HEX"), "A1B2C3")
        self.assertEqual(self.picker.typed_text("f", "HEX"), "F")
        for bad in ("g", "#", "-", " ", "12x"):
            self.assertFalse(self.picker.typed_text(bad, "HEX"), bad)
        self.assertEqual(self.picker.typed_text("1, 2, 3", "RGB"), "1, 2, 3")
        self.assertIsNone(self.picker.typed_text("a", "RGB"))
        self.assertIsNone(self.picker.typed_text("%", "RGB"))

    def test_unfinished_text_is_no_colour(self):
        for text, form in (("#12", "HEX"), ("1, 2", "RGB"), ("300, 0, 0", "RGB"), ("10, 200%, 5%", "HSL")):
            self.assertIsNone(self.picker.from_text(text, form))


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


class Configs(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        patcher = mock.patch.object(configs, "DIR", self.tmp / "configs")
        patcher.start()
        self.addCleanup(patcher.stop)
        now = {"format": configs.FORMAT, "theme": {}, "fonts": {}, "wallpaper": None, "colors": {"dunst.bg": "#111111"},
               "terminal": {}, "windows": {}, "gaps": {"OUTER_GAP": 8}, "bar": {}}
        patcher = mock.patch.object(configs, "snapshot", lambda _themer: json.loads(json.dumps(now)))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_save_export_import_delete(self):
        configs.save("mine", None)
        configs.export("mine", self.tmp / "mine.json")
        self.assertEqual(configs.add(self.tmp / "mine.json"), "mine 2")  # never overwrites
        configs.delete("mine")
        self.assertEqual(configs.names(), ["mine 2"])

    def test_bad_names_and_files_are_refused(self):
        for name in ("", ".hidden", "a/b", "x" * 61):
            with self.assertRaises(ValueError):
                configs.save(name, None)
        (self.tmp / "other.json").write_text('{"a": 1}')
        with self.assertRaises(ValueError):
            configs.add(self.tmp / "other.json")

    def test_load_writes_only_differences_of_the_right_type(self):
        configs.save("a", None)
        with mock.patch.object(configs.bar, "apply") as bar_apply, mock.patch.object(configs.colors, "apply") as paint:
            configs.load("a", None)
            bar_apply.assert_not_called()
            paint.assert_not_called()
            data = configs.read(configs.DIR / "a.json")
            data["gaps"] = {"OUTER_GAP": "8; reboot"}
            data["colors"] = {"dunst.bg": "#222222", "unknown.key": "x"}
            configs._write(configs.DIR / "a.json", data)
            with self.assertRaisesRegex(RuntimeError, "wrong type"):
                configs.load("a", None)
            bar_apply.assert_not_called()
            paint.assert_called_once_with({"dunst.bg": "#222222"})


if __name__ == "__main__":
    unittest.main()
