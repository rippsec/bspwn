#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
# Apply the userspace half of the power profile (TLP handles CPU/disk/wifi/PCIe).
#   battery: stop picom, conky HUD, kdeconnect, cap brightness  -> least drain
#   AC:      start them again, restore brightness               -> full eye candy
# usage: power-mode.sh [auto|battery|ac]   (auto = read /sys/class/power_supply/AC)
STATE="${XDG_RUNTIME_DIR:-/run/user/$UID}/power-mode.state"
BAT_BRIGHT=40          # % brightness cap on battery

# desktop mode (cockpit | undercover) decides which picom config runs and whether conky starts
DESK=$(cat "$HOME/.cache/bspwn-mode" 2>/dev/null)
# shellcheck source=/dev/null  # mode profile chosen at runtime
[[ -f $HOME/.config/bspwm/modes/$DESK.conf ]] && source "$HOME/.config/bspwm/modes/$DESK.conf"
PICOM_CONF=${PICOM_CONF:-$HOME/.config/picom/picom.conf}
CONKY=${CONKY:-1}
# power.conf PICOM=0 turns the compositor off on this machine (AC and battery); default 1 = picom on AC only
PICOM=$(sed -n 's/^PICOM=\([01]\).*/\1/p' "$HOME/.config/bspwm/power.conf" 2>/dev/null | tail -1)
PICOM=${PICOM:-1}
# power.conf KDECONNECT=0 keeps kdeconnectd off; default 1 = on AC only
KDECONNECT=$(sed -n 's/^KDECONNECT=\([01]\).*/\1/p' "$HOME/.config/bspwm/power.conf" 2>/dev/null | tail -1)
KDECONNECT=${KDECONNECT:-1}

mode=${1:-auto}
if [[ $mode == auto ]]; then
  [[ $(cat /sys/class/power_supply/AC*/online 2>/dev/null | head -1) == 1 ]] && mode=ac || mode=battery
fi
[[ $(cat "$STATE" 2>/dev/null | head -1) == "$mode" && $2 != --force ]] && exit 0

if [[ $mode == battery ]]; then
  # remember brightness once, then cap it
  cur=$(brightnessctl -m 2>/dev/null | cut -d, -f4 | tr -d %)
  if [[ -n $cur ]]; then
    prev=$(sed -n 's/^brightness=//p' "$STATE" 2>/dev/null)
    [[ -z $prev && $cur -gt $BAT_BRIGHT ]] && saved=$cur || saved=$prev
    [[ $cur -gt $BAT_BRIGHT ]] && brightnessctl -q set "${BAT_BRIGHT}%"
  fi
  pkill -x picom
  pkill -x conky
  pkill -x kdeconnectd
  printf 'battery\n' > "$STATE"; [[ -n $saved ]] && echo "brightness=$saved" >> "$STATE"
  [[ $2 != --force ]] && notify-send -u low "Power saver" "On battery: picom, conky and kdeconnect stopped" 2>/dev/null
else
  prev=$(sed -n 's/^brightness=//p' "$STATE" 2>/dev/null)
  [[ -n $prev ]] && brightnessctl -q set "${prev}%"
  if [[ $PICOM == 1 ]]; then
    pgrep -x picom >/dev/null || picom -b --config "$PICOM_CONF"
  else
    pkill -x picom
  fi
  [[ $CONKY == 1 ]] && { pgrep -x conky >/dev/null || setsid conky -q -c "$HOME/.config/conky/hud.conf" >/dev/null 2>&1 & }
  if [[ $KDECONNECT == 1 ]]; then
    pgrep -x kdeconnectd >/dev/null || { setsid kdeconnectd >/dev/null 2>&1 & }
  else
    pkill -x kdeconnectd
  fi
  printf 'ac\n' > "$STATE"
  # name only what power.conf and the mode profile leave enabled
  on=()
  [[ $PICOM == 1 ]] && on+=(picom)
  [[ $CONKY == 1 ]] && on+=(conky)
  [[ $KDECONNECT == 1 ]] && on+=(kdeconnect)
  msg="AC connected"
  (( ${#on[@]} )) && msg+=": ${on[*]} on"
  [[ $2 != --force ]] && notify-send -u low "Full power" "$msg" 2>/dev/null
fi
