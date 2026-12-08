# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
#
# yazi picks its image protocol by itself. Inside tmux, if the terminal does not answer the kitty
# graphics query (alacritty, or tmux nested over ssh), tmux advertises sixel and yazi sends sixel,
# which kitty and alacritty cannot draw ("SIXEL IMAGE ++++" boxes). In those cases set
# YAZI_TEXT_PREVIEW=1 so the textpreview plugin draws previews as chafa text instead.
function yazi() {
    local text=1
    if [[ -n $TMUX ]]; then
        # client_termtype is the outer terminal's XTVERSION ("kitty(0.x)", "tmux 3.x" when nested)
        case "$(command tmux display -p '#{client_termtype}|#{client_termname}' 2>/dev/null)" in
            kitty*|ghostty*|WezTerm*|*'|xterm-kitty'|*'|xterm-ghostty') text=0 ;;
        esac
    else
        case $TERM in
            xterm-kitty|xterm-ghostty|wezterm|foot*) text=0 ;;
        esac
    fi
    YAZI_TEXT_PREVIEW=${YAZI_TEXT_PREVIEW:-$text} command yazi "$@"
}
