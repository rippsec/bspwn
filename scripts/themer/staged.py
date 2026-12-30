# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
"""Changes made in any tab and not yet written: one list, one Apply, one Revert."""

# themes first (they write the mode profile), the bar last (it may re-apply the mode)
ORDER = ("themes", "fonts", "wallpaper", "colors", "terminal", "windows", "bar")


class Staged:
    def __init__(self):
        self.changes = {}  # key -> (owner, label, apply, revert)
        self.listeners = []

    def put(self, key, label, apply, revert, owner=None):
        self.changes[key] = (owner or key, label, apply, revert)
        self._notify()

    def drop(self, key, owner=None):
        """Forget a change, unless another tab has taken the key over meanwhile."""
        if key in self.changes and self.changes[key][0] == (owner or key):
            del self.changes[key]
            self._notify()

    def labels(self):
        return [self.changes[k][1] for k in ORDER if k in self.changes]

    def apply(self):
        """Apply everything. Returns (messages, errors); what failed stays staged."""
        messages, errors = [], []
        for key in [k for k in ORDER if k in self.changes]:
            if key not in self.changes:
                continue
            entry = self.changes[key]
            try:
                messages.append(entry[2]())
            except Exception as e:  # reported in the window, never a crash
                errors.append(f"{entry[1]}: {e}")
                continue
            if self.changes.get(key) is entry:
                del self.changes[key]
        self._notify()
        return messages, errors

    def revert(self):
        entries, self.changes = list(self.changes.values()), {}
        for entry in entries:
            entry[3]()
        self._notify()

    def _notify(self):
        for listener in self.listeners:
            listener()
