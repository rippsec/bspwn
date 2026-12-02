#!/usr/bin/env zsh
# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
# server.zsh - helpers for the two-line "server" prompt style (see prompt.zsh).
#
#   ┌─[user@host]─[lan 192.0.2.10 · ts 100.64.0.1 · vpn 10.8.0.2]─[~/path]─[ branch]─[venv]
#   └─[14:32:05]─[✘ 1]─[⏱ 12s]─[⚙ 2]─[load 0.42]─$
#
# Everything is pure zsh except one `ip` call every 5 s (cached), so drawing
# the prompt spawns no process most of the time.

zmodload -F zsh/datetime p:EPOCHSECONDS p:EPOCHREALTIME 2>/dev/null

typeset -g _SRV_STATUS=0 _SRV_T0= _SRV_ELAPSED= _SRV_IPS= _SRV_IPS_T=0

# Last command: exit status (must run before any other precmd hook) and duration.
_srv_precmd() {
    _SRV_STATUS=$?
    _SRV_ELAPSED=
    if [[ -n $_SRV_T0 ]]; then
        local -i s=$(( EPOCHREALTIME - _SRV_T0 ))
        if (( s >= 3600 )); then _SRV_ELAPSED="$((s/3600))h$(( (s%3600)/60 ))m"
        elif (( s >= 60 )); then _SRV_ELAPSED="$((s/60))m$((s%60))s"
        elif (( s >= 2 )); then _SRV_ELAPSED="${s}s"
        fi
    fi
    _SRV_T0=
}
_srv_preexec() { _SRV_T0=$EPOCHREALTIME }

autoload -Uz add-zsh-hook
precmd_functions=(_srv_precmd ${precmd_functions:#_srv_precmd})
add-zsh-hook preexec _srv_preexec

# Addresses worth seeing at a glance: LAN, Tailscale, VPN (tun/tap/wg).
# Docker bridges, veth and loopback are skipped. Cached for 5 s.
_srv_ips() {
    if (( EPOCHSECONDS - _SRV_IPS_T < 5 )); then REPLY=$_SRV_IPS; return; fi
    local l lan= ts= vpn= ifc ip
    local -a w
    for l in ${(f)"$(ip -4 -o addr show 2>/dev/null)"}; do
        w=(${=l}); ifc=${w[2]}; ip=${w[4]%%/*}
        case $ifc in
            lo|docker*|br-*|veth*|virbr*) ;;
            tailscale*) [[ -z $ts ]] && ts=$ip ;;
            tun*|tap*|wg*) [[ -z $vpn ]] && vpn=$ip ;;
            *) [[ -z $lan ]] && lan=$ip ;;
        esac
    done
    local -a parts
    [[ -n $lan ]] && parts+=("%F{white}lan %F{green}$lan")
    [[ -n $ts  ]] && parts+=("%F{white}ts %F{cyan}$ts")
    [[ -n $vpn ]] && parts+=("%F{white}vpn %F{magenta}$vpn")
    (( $#parts )) || parts=("%F{yellow}offline")
    _SRV_IPS=${(j: %F{red}· :)parts} _SRV_IPS_T=$EPOCHSECONDS
    REPLY=$_SRV_IPS
}

# Git branch without running git: walk up to .git and read HEAD.
_srv_git() {
    REPLY=
    local d=$PWD g head
    while :; do
        if [[ -d $d/.git ]]; then g=$d/.git; break
        elif [[ -f $d/.git ]]; then
            IFS= read -r head < $d/.git; g=${head#gitdir: }
            [[ $g != /* ]] && g=$d/$g; break
        fi
        [[ -z $d || $d == / ]] && return
        d=${d:h}
    done
    [[ -r $g/HEAD ]] || return
    IFS= read -r head < $g/HEAD
    if [[ $head == ref:* ]]; then REPLY=${head#ref: refs/heads/}
    else REPLY=${head[1,7]}
    fi
}

# Builds PROMPT for the "server" style. $1 = user colour, $2 = background (root).
_srv_build_prompt() {
    local U=$1 BG=$2
    local F='%b%F{red}' W='%B%F{white}' E='%b%f%k'
    local seg host ips pth git ld rest

    host="%n%F{red}@%F{white}%m"
    [[ -n $SSH_CONNECTION ]] && host+=" %F{yellow}ssh"

    local REPLY
    _srv_ips; ips=$REPLY
    _srv_git; git=${REPLY//\%/%%}

    # Long paths keep the first and the last three parts.
    pth='%B%F{blue}%(5~|%-1~/…/%3~|%~)'

    seg="${F}┌─[${BG}${U}${host}${E}${F}]─[%B${ips}${F}]─[${pth}${F}]"
    [[ -n $git ]] && seg+="─[%B%F{yellow} ${git}${F}]"
    [[ -n $VIRTUAL_ENV ]] && seg+="─[%B%F{green}${VIRTUAL_ENV:t}${F}]"

    seg+=$'\n'"${F}└─[${W}%D{%H:%M:%S}${F}]"
    (( _SRV_STATUS )) && seg+="─[%B%F{red}✘ ${_SRV_STATUS}${F}]"
    [[ -n $_SRV_ELAPSED ]] && seg+="─[%B%F{yellow}⏱ ${_SRV_ELAPSED}${F}]"
    seg+="%(1j.─[%B%F{cyan}⚙ %j${F}].)"
    if [[ -r /proc/loadavg ]]; then
        IFS=' ' read -r ld rest < /proc/loadavg
        seg+="─[${W}load ${ld}${F}]"
    fi
    seg+="─${BG}${W}%(#.#.$)${E} "
    PROMPT=$seg
}
