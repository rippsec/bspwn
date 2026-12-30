#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
#
# Claude Code indicator for polybar (module/claude, custom/ipc).
#   claude-status.sh set busy|wait|done   called by Claude Code hooks (reads the hook JSON on stdin)
#   claude-status.sh end                  session ended: forget it
#   claude-status.sh bar [FRAME]          print the icon for polybar once (FRAME 0-3 = spinner step)
#   claude-status.sh watch                loop for a tail=true module: prints on change, and turns a
#                                         one-character spinner / - \ | while working
#   claude-status.sh clear                drop finished sessions (click on the icon)
# One state file per session in $XDG_RUNTIME_DIR/bspwn-claude. The bar shows the most urgent state:
# wait (needs input) > busy (working) > done. Nothing is shown when no session is active.
#
# "done" plays a toaster ding (assets/sounds/toaster.mp3). To change it:
#   claude-status.sh sound                show the setting and the file that would play
#   claude-status.sh sound FILE           play FILE once, then use it from now on
#   claude-status.sh sound none|default   mute | go back to the toaster
#   claude-status.sh sound test           play the current sound
# FILE is played from where it is, and a clone is kept in $XDG_DATA_HOME/bspwn/sounds (~/.local/share/...), which
# plays if FILE disappears. When FILE changes, the clone follows and the old one stays as NAME.~1~, NAME.~2~, ...
# The setting is one line in $XDG_CONFIG_HOME/bspwn-claude-sound.conf; BSPWN_CLAUDE_SOUND (a path or none) overrides it.

DIR="${XDG_RUNTIME_DIR:-/tmp}/bspwn-claude"
SOUND_DEFAULT="$HOME/.bspwn/assets/sounds/toaster.mp3"
SOUND_CONF="${XDG_CONFIG_HOME:-$HOME/.config}/bspwn-claude-sound.conf"
SOUND_CLONES="${XDG_DATA_HOME:-$HOME/.local/share}/bspwn/sounds"

ICON_WAIT=$'\U000f009e'   # bell: waiting for an answer or a permission
ICON_DONE=$'\U000f1063'   # finished

refresh() { polybar-msg action "#claude.hook.0" >/dev/null 2>&1 & }

session_id() {
  local json id
  json=$(cat)
  id=$(jq -r '.session_id // empty' <<<"$json" 2>/dev/null)
  echo "${id:-default}" | tr -cd 'A-Za-z0-9_-'
}

usable() { [[ -f $1 && -r $1 && -s $1 ]]; }

sound_setting() {   # the chosen path, "none", or nothing for the default
  local v=${BSPWN_CLAUDE_SOUND:-}
  [[ -z $v && -r $SOUND_CONF ]] && IFS= read -r v <"$SOUND_CONF"
  [[ $v == default ]] || printf '%s' "$v"
}

clone_sound() {   # clone FILE if it is new or changed; the previous clone is kept as a numbered backup
  local clone="$SOUND_CLONES/${1##*/}" tmp
  cmp -s -- "$1" "$clone" && return 0
  mkdir -p -- "$SOUND_CLONES" && tmp=$(mktemp "$SOUND_CLONES/.clone.XXXXXX") || return 1
  # copy to a temporary file first, so that an interrupted copy never replaces a good clone
  cp -- "$1" "$tmp" && mv --backup=numbered -T -- "$tmp" "$clone" && return 0
  rm -f -- "$tmp"
  return 1
}

sound_file() {   # what to play: the chosen file > its clone > the toaster; nothing when muted
  local v; v=$(sound_setting)
  if [[ $v == none ]]; then return
  elif [[ -n $v ]] && usable "$v"; then printf '%s' "$v"
  elif [[ -n $v ]] && usable "$SOUND_CLONES/${v##*/}"; then printf '%s' "$SOUND_CLONES/${v##*/}"
  else printf '%s' "$SOUND_DEFAULT"
  fi
}

play() {
  if command -v paplay >/dev/null; then paplay "$1"
  elif command -v pw-play >/dev/null; then pw-play "$1"
  else echo "claude-status: paplay or pw-play is needed to play sounds" >&2; return 1
  fi
}

chime() {
  local v f
  v=$(sound_setting); f=$(sound_file)
  [[ -n $f ]] || return
  [[ $f == "$v" ]] && clone_sound "$f"
  play "$f" &
}

sound_cmd() {
  local v f
  case "$1" in
    "")
      v=$(sound_setting); f=$(sound_file)
      echo "setting: ${v:-default}${BSPWN_CLAUDE_SOUND:+ (from BSPWN_CLAUDE_SOUND)}"
      echo "plays:   ${f:-nothing (muted)}"
      return ;;
    test)
      f=$(sound_file)
      [[ -n $f ]] || { echo "muted"; return; }
      play "$f"; return ;;
    default) rm -f -- "$SOUND_CONF" || return 1 ;;
    none) mkdir -p -- "${SOUND_CONF%/*}" && echo none >"$SOUND_CONF" || return 1 ;;
    *)
      f=$(realpath -s -- "$1") || return 1
      usable "$f" || { echo "claude-status: not a readable sound file: $f" >&2; return 1; }
      # a file the player cannot decode is refused (124 = still playing after 5 s, so it works)
      export -f play
      timeout 5 bash -c 'play "$1"' _ "$f"
      case $? in 0|124) ;; *) echo "claude-status: could not play $f; setting not changed" >&2; return 1 ;; esac
      clone_sound "$f" || { echo "claude-status: could not clone $f; setting not changed" >&2; return 1; }
      mkdir -p -- "${SOUND_CONF%/*}" && printf '%s\n' "$f" >"$SOUND_CONF" || return 1 ;;
  esac
  [[ -n ${BSPWN_CLAUDE_SOUND:-} ]] && echo "note: BSPWN_CLAUDE_SOUND is set and overrides this setting" >&2
  sound_cmd ""
}

case "$1" in
  set)
    state=$2
    [[ $state =~ ^(busy|wait|done)$ ]] || exit 0
    mkdir -p "$DIR"
    file="$DIR/$(session_id)"
    [[ -f $file && $(<"$file") == "$state" ]] && exit 0   # unchanged: no bar update
    echo "$state" >"$file"
    [[ $state == 'done' ]] && chime
    refresh
    ;;
  end)
    rm -f "$DIR/$(session_id)"
    refresh
    ;;
  sound)
    sound_cmd "$2"
    exit
    ;;
  clear)
    grep -lx 'done' "$DIR"/* 2>/dev/null | xargs -r rm -f
    refresh
    ;;
  bar|watch)
    # working: one-character spinner, so that the right island does not overflow (plain ASCII: every font has it, the width never changes)
    SPIN=('/' '-' '\' '|')
    ACCENT=${PB_ACCENT:-#f2efe9}   # the bar accent, exported by launch.sh
    # sessions untouched for 12 h are treated as gone (crashed or killed terminal)
    prune() { find "$DIR" -type f -mmin +720 -delete 2>/dev/null; }
    scan() {   # sets STATE (wait > busy > done, empty = no session) and N, using builtins only (no forks)
      local f s w=0 b=0
      STATE=; N=0
      for f in "$DIR"/*; do
        [[ -f $f ]] || continue
        while IFS= read -r s || [[ -n $s ]]; do
          (( N++ ))
          case $s in wait) w=1 ;; busy) b=1 ;; esac
        done <"$f"
      done
      (( N == 0 )) && return
      if (( w )); then STATE='wait'; elif (( b )); then STATE='busy'; else STATE='done'; fi
    }
    render() {   # render FRAME -> OUT
      case $STATE in
        "")   OUT="" ;;
        wait) OUT="%{F#e5383b}${ICON_WAIT}%{F-}" ;;
        busy) OUT="%{F$ACCENT}${SPIN[$1]}%{F-}" ;;
        *)    OUT="%{F$ACCENT}%{u$ACCENT}%{+u}${ICON_DONE}%{-u}%{F-}" ;;
      esac
    }
    prune
    if [[ $1 == bar ]]; then
      f=${2:-0}; [[ $f =~ ^[0-3]$ ]] || f=0
      scan; render "$f"; echo "$OUT"; exit 0
    fi
    # sleep without forking: read with a timeout on a pipe that never delivers data
    exec {NAP}<> <(:)
    nap() { read -rt "$1" -u "$NAP" _ 2>/dev/null; }
    f=0; last=; pruned=$SECONDS
    while :; do
      (( SECONDS - pruned >= 60 )) && { prune; pruned=$SECONDS; }
      scan; render "$f"
      if [[ $OUT != "$last" ]]; then echo "$OUT"; last=$OUT; fi
      if [[ $STATE == busy ]]; then
        f=$(( (f + 1) % ${#SPIN[@]} )); nap 0.12
      else
        f=0; nap 0.5
      fi
    done
    ;;
esac
exit 0
