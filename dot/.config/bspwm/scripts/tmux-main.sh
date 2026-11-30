#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
#
# Attach to the main tmux session, creating it if missing. The session is named after the
# machine: the pretty hostname (hostnamectl, keeps upper case) or else `hostname`.
# tmux does not allow "." or ":" in session names, so they become "-".
# Used by Super+Return and the polybar terminal button.
name=$(hostnamectl --pretty 2>/dev/null)
[[ -n $name ]] || name=$(hostname)
name=${name//[.:]/-}
name=${name:-main}
exec tmux new-session -A -s "$name"
