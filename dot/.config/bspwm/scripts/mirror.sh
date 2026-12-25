#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
# Mirror the laptop panel onto an external screen (HDMI / DP), scaled to fit it, with a margin for
# screens that cut off the edges. The idea of fit + margin follows github.com/qesito/aero-bspwm (GPL-2.0).
#
#   mirror.sh on|off       start / stop mirroring
#   mirror.sh margin N     black margin in %, 0-20 (saved; re-applied at once if mirroring)
#   mirror.sh status       what is connected and what is active
#   mirror.sh tint         warm tint on the laptop panel only
#   mirror.sh watch        mirror on plug, restore on unplug (started by bspwm/start)
#
# While mirroring, closing the lid neither suspends nor locks (the idle lock still applies).
# Test without a screen: MIRROR_QUERY_FILE=<saved xrandr --query> MIRROR_DRY_RUN=1 mirror.sh on
run=${XDG_RUNTIME_DIR:-/tmp}
flag=$run/bspwn-mirroring        # read by /etc/acpi/lid.sh and servermode.py
inh=$run/bspwn-mirror.inhibit    # pid of the lid inhibitor
conf=${XDG_CONFIG_HOME:-$HOME/.config}/bspwn-mirror.conf
self=$(readlink -f "$0")

MARGIN=3
[[ -r $conf ]] && source "$conf"

query() { if [[ -n $MIRROR_QUERY_FILE ]]; then command cat "$MIRROR_QUERY_FILE"; else xrandr --query; fi; }
run_cmd() { if [[ -n $MIRROR_DRY_RUN ]]; then echo "$*"; else "$@"; fi; }
note() { echo "$1"; [[ -n $MIRROR_DRY_RUN ]] || notify-send -a mirror "Mirror" "$1" 2>/dev/null; }
internal() { query | awk '/ connected/ && $1 ~ /^(eDP|LVDS)/ {print $1; exit}'; }
externals() { query | awk '/ connected/ && $1 !~ /^(eDP|LVDS)/ {print $1}'; }
# preferred ("+") mode of an output, else its first one
mode_of() {
  query | awk -v o="$1" '$1==o {in_o=1; next} /^[^ \t]/ {in_o=0}
    in_o && $1 ~ /^[0-9]+x[0-9]+$/ { if (!first) first=$1; if (/\+/) {print $1; found=1; exit} }
    END { if (!found) print first }'
}
# 1 if a non-internal connector has a screen on it (sysfs: cheap, no reprobe)
plugged() {
  local f
  for f in /sys/class/drm/card*-{HDMI,DP,DVI,VGA}*/status; do
    [[ -r $f && $(<"$f") == connected ]] && return 0
  done
  return 1
}
# xrandr transform (output pixel -> laptop pixel): same shape, centred, shrunk by the margin
matrix() {
  awk -v r="$1" -v o="$2" -v m="$MARGIN" 'BEGIN {
    split(r,R,"x"); split(o,O,"x")
    s=O[1]/R[1]; if (O[2]/R[2] < s) s=O[2]/R[2]
    # no margin and (nearly) the same shape: fill the screen exactly, no rounding strip at the edges
    x=O[1]/R[1]; y=O[2]/R[2]
    if (m==0 && x/y>0.99 && x/y<1.01) { printf "%.6f,0,0,0,%.6f,0,0,0,1", 1/x, 1/y; exit }
    s*=1-m/100
    printf "%.6f,0,%.4f,0,%.6f,%.4f,0,0,1", 1/s, -(O[1]-R[1]*s)/2/s, 1/s, -(O[2]-R[2]*s)/2/s }'
}

# Sound follows the screen: on = HDMI output (laptop mic kept), off = laptop speakers.
audio() {
  [[ -n $MIRROR_DRY_RUN ]] && return
  local card prof sink i
  card=$(pactl list cards short | awk '$2 ~ /pci/ {print $2; exit}')
  [[ -n $card ]] || return
  if [[ $1 == on ]]; then
    for i in 1 2 3 4 5; do      # the screen can report its speakers a moment after the plug
      prof=$(LC_ALL=C pactl list cards |
        sed -nE 's/^\s+(output:hdmi-stereo(-extra[0-9])?\+input:analog-stereo): .*available: yes\)$/\1/p' | head -n1)
      [[ -n $prof ]] && break
      sleep 1
    done
    [[ -n $prof ]] || { note "The screen reports no audio output"; return; }
  else
    prof=output:analog-stereo+input:analog-stereo
  fi
  pactl set-card-profile "$card" "$prof" || { note "Could not switch audio"; return; }
  sleep 0.5
  sink=$(pactl list sinks short | awk -v k="$([[ $1 == on ]] && echo hdmi || echo analog)" '$2 ~ /pci/ && $2 ~ k {print $2; exit}')
  [[ -n $sink ]] && pactl set-default-sink "$sink"
}

# Warm tint on the laptop panel only: redshift tints every screen, so put the external ones back to neutral.
tint() {
  local out
  redshift -P -O 3500 >/dev/null 2>&1
  for out in $(externals); do xrandr --output "$out" --gamma 1:1:1; done
}

# A new screen layout resets the gamma ramps and bspwm's monitor: put the warm tint and the bar space back.
restore_look() {
  [[ -n $MIRROR_DRY_RUN ]] && return
  local mode top bottom side m
  mode=$(command cat "$HOME/.cache/bspwn-mode" 2>/dev/null)
  # same sums as mode.sh
  read -r top bottom side < <(source "${self%/scripts/*}/modes/${mode:-cockpit}.conf" &&
    echo "$(( TOP_PAD + ${OUTER_GAP:-0} )) $(( BOTTOM_PAD + ${OUTER_GAP:-$GAP} - GAP )) $(( ${OUTER_GAP:-$GAP} - GAP ))")
  for m in $(bspc query -M); do
    bspc config -m "$m" top_padding "${top:-28}"
    bspc config -m "$m" bottom_padding "${bottom:-0}"
    bspc config -m "$m" left_padding "${side:-0}"
    bspc config -m "$m" right_padding "${side:-0}"
  done
  tint
}

# Keep windows inside the visible panel, drop the placeholder desktop bspwm may add, redraw the bar.
tidy() {
  [[ -n $MIRROR_DRY_RUN ]] && return
  local m n first
  sleep 0.5
  for m in $(bspc query -M --names); do bspc monitor "$m" -g "$1+0+0"; done
  if bspc query -D -d Desktop >/dev/null 2>&1; then
    first=$(bspc query -D --names | grep -vx Desktop | head -n1)
    for n in $(bspc query -N -d Desktop -n .window); do bspc node "$n" -d "$first"; done
    bspc desktop Desktop -r
  fi
  restore_look
  "$HOME/.config/polybar/launch.sh" >/dev/null 2>&1
}

release_lid() {
  [[ -r $inh ]] && kill -- "-$(<"$inh")" 2>/dev/null
  command rm -f "$inh" "$flag"
}

on() {
  local int ext int_mode ext_mode
  int=$(internal); ext=$(externals | head -n1)
  [[ -n $int && -n $ext ]] || { note "No external screen found"; return 1; }
  int_mode=$(mode_of "$int"); ext_mode=$(mode_of "$ext")
  run_cmd bspc config merge_overlapping_monitors true
  run_cmd bspc config remove_unplugged_monitors true
  run_cmd xrandr --output "$int" --mode "$int_mode" --primary --transform none \
    --output "$ext" --mode "$ext_mode" --same-as "$int" --transform "$(matrix "$int_mode" "$ext_mode")" \
    || { note "xrandr could not set up $ext"; return 1; }
  if [[ -z $MIRROR_DRY_RUN ]]; then
    release_lid
    : >"$flag"
    setsid systemd-inhibit --what=handle-lid-switch --who=bspwn-mirror --why="Mirroring to an external screen" \
      --mode=block sleep infinity >/dev/null 2>&1 &
    echo $! >"$inh"
  fi
  tidy "$int_mode"
  audio on
  note "$int ($int_mode) on $ext ($ext_mode), margin $MARGIN%"
}

off() {
  local int int_mode out args
  int=$(internal); int_mode=$(mode_of "$int")
  args=(--output "$int" --mode "$int_mode" --primary --transform none)
  # every other output, unplugged ones included (they stay configured until switched off)
  for out in $(query | awk '/^[^ ]+ (dis)?connected/ && $1 !~ /^(eDP|LVDS)/ {print $1}'); do args+=(--output "$out" --off); done
  run_cmd xrandr "${args[@]}" --fb "$int_mode"
  [[ -n $MIRROR_DRY_RUN ]] || release_lid
  tidy "$int_mode"
  audio off
}

watch() {
  exec 9>"$run/bspwn-mirror.lock"
  flock -n 9 || exit 0
  local was=0 now
  [[ -e $flag ]] && was=1
  check() {
    plugged && now=1 || now=0
    (( now == was )) && return
    was=$now
    if (( now )); then
      "$self" on 9>&-
    else
      "$self" off 9>&-
      note "External screen removed"
      # lid still shut: do what a closed lid normally does (server mode handles itself)
      if grep -q closed /proc/acpi/button/lid/*/state && [[ ! -e $run/bspwn-servermode ]]; then systemctl suspend; fi
    fi
  }
  check
  udevadm monitor -u -s drm 2>/dev/null 9>&- | while read -r line; do
    [[ $line == UDEV* ]] || continue
    sleep 2                       # let the screen finish waking up
    check
  done
}

case ${1:-status} in
  on) on ;;
  off) off ;;
  watch) watch ;;
  tint) tint ;;
  margin)
    [[ $2 =~ ^[0-9]+$ ]] && (( $2 <= 20 )) || { echo "margin: a whole number from 0 to 20" >&2; exit 1; }
    echo "MARGIN=$2" >"$conf"; MARGIN=$2
    if [[ -e $flag ]]; then on; else echo "margin saved: $2%"; fi ;;
  status)
    echo "external: $(externals | tr '\n' ' ')"
    echo "mirroring: $([[ -e $flag ]] && echo yes || echo no)   margin: $MARGIN%"
    echo "lid inhibitor: $([[ -r $inh ]] && kill -0 "$(<"$inh")" 2>/dev/null && echo held || echo none)" ;;
  *) echo "usage: mirror.sh on|off|margin N|status|tint|watch" >&2; exit 1 ;;
esac
