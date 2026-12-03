#!/usr/bin/env zsh
# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
# server.zsh - the two-line Parrot-style "server" prompt (see prompt.zsh):
#
#   ┌─[user@host]─[ip]─[ branch]─[venv:name]─[⚙ 1 bg]─[✗ code]─[~/full/path]
#   └──╼ $
#
# Colours: frame red, user green (root: red with a skull), @ white, host cyan, IP yellow
# (red when offline), git branch magenta, path blue. Branch, venv, jobs and exit code only
# appear when there is something to show. No process is spawned except the cached `ip` call.

VIRTUAL_ENV_DISABLE_PROMPT=1   # the prompt shows the Python venv itself

# _srv_last_status (first precmd hook): remember the exit code of the last command.
typeset -gi _SRV_LAST_STATUS=0
_srv_last_status() { _SRV_LAST_STATUS=$? }
precmd_functions=(_srv_last_status ${precmd_functions:#_srv_last_status})

# _srv_git_branch: current git branch (or short commit) in REPLY, pure zsh (no git process).
_srv_git_branch() {
    REPLY=
    local d=$PWD head
    while true; do
        if [[ -f $d/.git/HEAD ]]; then
            IFS= read -r head < $d/.git/HEAD
            break
        elif [[ -f $d/.git ]]; then                  # worktree / submodule: "gitdir: path"
            local gd; IFS= read -r gd < $d/.git; gd=${gd#gitdir: }
            [[ $gd != /* ]] && gd=$d/$gd
            [[ -r $gd/HEAD ]] && IFS= read -r head < $gd/HEAD
            break
        fi
        [[ -z $d || $d == / ]] && return
        d=${d:h}
    done
    [[ -z $head ]] && return
    if [[ $head == ref:\ refs/heads/* ]]; then REPLY=${head#ref: refs/heads/}
    else REPLY="${head[1,7]}"; fi
}

# _srv_build_prompt: set PROMPT for the "server" style.
_srv_build_prompt() {
    local G='%{%B%F{green}%}' R='%{%B%F{red}%}' W='%{%B%F{white}%}' B='%{%B%F{blue}%}'
    local Y='%{%B%F{yellow}%}' C='%{%B%F{cyan}%}' M='%{%B%F{magenta}%}' E='%{%b%f%k%}'
    local L='%{%F{red}%}'                              # frame colour (lines and brackets)
    local REPLY

    local who
    if (( EUID == 0 )); then who="${R}󰚌 root${W}@${R}%m"
    else who="${G}%n${W}@${C}%m"; fi

    # IP (VPN tun0 first, then wifi/ethernet; see ip-detection.zsh)
    _ipaddr_cached; local ip=$REPLY ipcol=$Y
    [[ $ip == offline ]] && ipcol=$R

    # full path, $HOME shown as ~
    local dir=${PWD/#$HOME/\~}
    dir=${dir//\%/%%}
    local lock=''
    [[ -w $PWD ]] || lock=" ${R}(solo lectura)"

    local extra=''
    _srv_git_branch
    [[ -n $REPLY ]] && extra+="${L}─[${M} ${REPLY//\%/%%}${L}]"
    [[ -n $VIRTUAL_ENV ]] && extra+="${L}─[${Y}venv:${VIRTUAL_ENV:t}${L}]"
    extra+="%(1j.${L}─[${C}⚙ %j bg${L}].)"
    (( _SRV_LAST_STATUS )) && extra+="${L}─[${R}✗ ${_SRV_LAST_STATUS}${L}]"

    PROMPT="${L}┌─[${who}${L}]─[${ipcol}${ip}${L}]${extra}${L}─[${B}${dir}${lock}${L}]${E}
${L}└──╼ ${W}%(#.${R}#.$)${E} "
}
