#!/usr/bin/env zsh
# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
# server.zsh - the two-line "server" prompt style (see prompt.zsh):
#
#   ┌─[user@host]─[192.0.2.10]─[~/path]
#   └──╼ $
#
# The IP is the same one the other styles show (_ipaddr_cached in ip-detection.zsh).

# Builds PROMPT for the "server" style. $1 = user colour, $2 = background (root).
_srv_build_prompt() {
    local U=$1 BG=$2
    local F='%b%F{red}' W='%B%F{white}' E='%b%f%k'
    local REPLY; _ipaddr_cached

    PROMPT="${F}┌─[${BG}${U}%n%F{red}@%F{white}%m${E}${F}]─[%B%F{green}${REPLY}${F}]─[%B%F{blue}%~${F}]"$'\n'
    PROMPT+="${F}└──╼ ${BG}${W}%(#.#.$)${E} "
}
