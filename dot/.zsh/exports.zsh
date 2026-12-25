# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.

# ── Environment ─────────────────────────────────────────────
# `typeset -U path` keeps every PATH entry once (first occurrence wins).

typeset -U path PATH
export PATH="$HOME/.gems/bin:$PATH:$HOME:/opt/bin:$HOME/.local/bin:/usr/bin/ruby3.0:$HOME/.go/bin:$HOME/.cargo/bin:$HOME/.rvm/bin:/usr/local/zig:/snap/bin:$HOME/go/bin:$HOME/.pdtm/go/bin:/usr/local/bin:/opt/pentest/bin/linux"

export DEBIAN_FRONTEND=noninteractive
export GEM_HOME="$HOME/.gems"
export GOPATH=$HOME/.go
export TERM=xterm-256color
export TERMINAL=kitty              # default terminal for scripts/launchers that honour $TERMINAL
export _JAVA_AWT_WM_NONREPARENTING=1
# target defaults to the default gateway; a set target (~/.zshrc, written by setg / the bar) overrides it
export rhost="$(ip -4 route show default 2>/dev/null | awk '{print $3; exit}')"
