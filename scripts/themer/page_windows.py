# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Windows tab: bspwm's border style, widths, gaps and colours."""
import sketch
import ui
import windows


class WindowsPage:
    def __init__(self, app):
        self.app = app
        self.applied = windows.current()
        self.style = ui.Segmented((("plain", "Plain line"), ("double", "Line + inner gap")),
                                  "double" if self.applied["double"] else "plain", lambda _k: self.changed())
        self.fields, self.rows = {}, {}
        shape = ui.box(self.style, vertical=True, spacing=6)
        for key, (title, low, high) in windows.NUMBERS.items():
            self.fields[key] = ui.Numeric(low, high, self.applied[key], lambda _v: self.changed())
            self.rows[key] = ui.field(title, self.fields[key])
            shape.pack_start(self.rows[key], False, False, 0)
        inks = ui.box(vertical=True, spacing=6)
        for key, title in windows.COLORS.items():
            self.fields[key] = ui.ColorField(self.applied[key], lambda _v: self.changed())
            self.rows[key] = ui.field(title, self.fields[key])
            inks.pack_start(self.rows[key], False, False, 0)
        inks.pack_start(ui.button("Match the bar's frame", self.match_bar), False, False, 0)
        geometry = ui.panel("Border + gaps · px", "06·A", shape)
        colors = ui.panel("Colours", "06·B", inks)
        left = ui.scrolled(ui.box(geometry, colors, vertical=True, spacing=10))
        left.set_size_request(400, -1)

        self.sketch = sketch.Sketch(app.desktop)
        self.note = ui.label("", "note", wrap=True, max_width_chars=70)
        stage = ui.panel("Two windows, one focused", "06·C")
        stage.body.pack_start(self.sketch, True, True, 0)
        stage.body.pack_start(self.note, False, False, 0)
        self.widget = ui.box(left, spacing=12)
        self.widget.pack_start(stage, True, True, 0)
        self.panels = [geometry, colors, stage]
        self._refresh()

    def on_show(self):
        self._refresh()

    def values(self):
        return {"double": self.style.get() == "double", **{key: field.get() for key, field in self.fields.items()}}

    def _refresh(self):
        double = self.style.get() == "double"
        self.rows["inner"].set_sensitive(double)
        self.rows["BORDER_GAP_COLOR"].set_sensitive(double)
        self.rows["ACTIVE_COLOR"].set_sensitive(not double)  # double-border.py knows focused and the rest
        self.note.set_text("With an inner gap, every window without focus uses the inactive colour." if double else
                           "Active is the selected window of a desktop shown on another screen.")
        self.sketch.queue_draw()

    def set(self, values):
        """Take over some values, as if they had been typed here."""
        for key, value in values.items():
            self.fields[key].set(value)
        self.changed()

    def match_bar(self):
        frame = self.app.page("bar").values()
        found = {"FOCUSED_COLOR": frame["border-color"][:7]} if "border-color" in frame else {}
        if "border-size" in frame:
            found["line"] = frame["border-size"]
        self.set(found)

    def changed(self):
        self._refresh()
        now = self.values()
        count = sum(now[key] != self.applied[key] for key in now)
        if count:
            self.app.staged.put("windows", f"windows ({count} settings)", self.commit, self.revert)
        else:
            self.app.staged.drop("windows")

    def commit(self):
        now = self.values()
        message = windows.apply(now)
        self.applied = now
        return message

    def revert(self):
        self.style.set("double" if self.applied["double"] else "plain")
        for key, field in self.fields.items():
            field.set(self.applied[key])
        self._refresh()
