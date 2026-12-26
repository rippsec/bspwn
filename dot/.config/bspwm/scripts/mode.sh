#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
# Desktop mode switcher: cockpit (monochrome rice) <-> undercover (Windows 10 look).
#   mode.sh cockpit | undercover | toggle | apply | windows
# "windows" re-applies only the gaps and borders of the current profile (no panel or compositor restart).
# Everything is applied LIVE (no logout): GTK via xsettingsd + gsettings, geometry via
# explicit bspc paddings (not panel struts), panels/compositor restarted, wallpaper set.
# The chosen mode is stored in ~/.cache/bspwn-mode; "apply" re-applies it (login, bspc wm -r).
# Cockpit is the default and is restored by re-applying its profile, nothing is undone.
# Window manager: under the session launcher (scripts/session.sh, from ~/.xsession) a profile with WM=xfwm4
# runs xfwm4 instead of bspwm (real window frames). The switch restarts the WM, keeping every window open:
# bspwm's desktops are remembered and restored when bspwm comes back. Without the launcher bspwm stays.
BASE="$HOME/.config/bspwm"
STATE="$HOME/.cache/bspwn-mode"
FLOATED="$HOME/.cache/bspwn-mode-floated"
DESKS="$HOME/.cache/bspwn-mode-desktops"   # "window desktop" pairs saved when bspwm hands over to xfwm4
mkdir -p "$HOME/.cache"

# PID lock (not flock: a flock fd would leak into the panels/daemons started below and stay held)
LOCK="${XDG_RUNTIME_DIR:-/tmp}/bspwn-mode.pid"
for _ in $(seq 50); do
  if [[ -r $LOCK ]] && kill -0 "$(cat "$LOCK" 2>/dev/null)" 2>/dev/null; then sleep 0.2; else break; fi
done
echo $$ > "$LOCK"
trap 'rm -f "$LOCK"' EXIT

ONLY_WINDOWS=
cur=$(cat "$STATE" 2>/dev/null)
[[ -f $BASE/modes/$cur.conf ]] || cur=cockpit
case ${1:-toggle} in
  toggle)    [[ $cur == cockpit ]] && new=undercover || new=cockpit ;;
  apply)     new=$cur ;;
  windows)   new=$cur; ONLY_WINDOWS=1 ;;
  cockpit|undercover) new=$1 ;;
  *) echo "usage: mode.sh [cockpit|undercover|toggle|apply|windows]" >&2; exit 2 ;;
esac
# shellcheck disable=SC1090
source "$BASE/modes/$new.conf"
echo "$new" > "$STATE"

# ---- window manager (bspwm | xfwm4): switch first, the new WM runs `mode.sh apply` itself
want_wm=bspwm
[[ ${WM:-bspwm} == xfwm4 && -n $BSPWN_SESSION ]] && command -v xfwm4 >/dev/null && want_wm=xfwm4
cur_wm=$("$BASE/scripts/session.sh" wm)
[[ -n $ONLY_WINDOWS && $cur_wm != bspwm ]] && exit 0   # saved in the profile, used when bspwm runs
if [[ -z $ONLY_WINDOWS && -n $BSPWN_SESSION && $cur_wm != none && $cur_wm != "$want_wm" ]]; then
  if [[ $cur_wm == bspwm ]]; then
    # xfwm4 only manages mapped windows: remember each window's desktop, then gather them all
    # (shown) on the first desktop. bspwm puts them back when it returns (see below).
    : > "$DESKS"
    first=$(bspc query -D -d '^1')
    for n in $(bspc query -N -n .window); do
      echo "$n $(bspc query -D -n "$n" --names)" >> "$DESKS"
      bspc node "$n" -g hidden=off 2>/dev/null
      bspc node "$n" -d "$first" 2>/dev/null
    done
    bspc desktop -f "$first"
  fi
  [[ $1 == apply ]] || notify-send -u low "Mode: $new (restarting the window manager)" 2>/dev/null
  rm -f "$LOCK"
  exec "$BASE/scripts/session.sh" switch "$want_wm"
fi
if [[ $cur_wm == bspwm && -s $DESKS ]]; then
  # back from xfwm4: bspwm adopted every window on one desktop, return them to where they were
  while read -r n d; do bspc node "$n" -d "$d" 2>/dev/null; done < "$DESKS"
  : > "$DESKS"
fi

# ---- snapshot tiled rectangles BEFORE any geometry changes (used to float windows in place)
declare -A RECT
if [[ $FLOATING == 1 && $cur_wm != xfwm4 ]]; then
  for n in $(bspc query -N -n .tiled.window); do
    RECT[$n]=$(bspc query -T -n "$n" | python3 -c \
      'import json,sys;r=json.load(sys.stdin)["client"]["tiledRectangle"];print(r["x"],r["y"],r["width"],r["height"])')
  done
  read -r SCR_H < <(bspc query -T -m | python3 -c 'import json,sys;print(json.load(sys.stdin)["rectangle"]["height"])')
fi

if [[ -z $ONLY_WINDOWS ]]; then
# ---- GTK / icons / cursor / font: live via XSETTINGS (xsettingsd) + gsettings (GTK4)
# DPI follows the panel: points -> pixels. 96 on the 1600x900 layout, 82 under 1500 px wide (less dense panel)
_sw=$(xrandr --current 2>/dev/null | sed -nE 's/.* connected (primary )?([0-9]+)x[0-9]+\+0\+0.*/\2/p' | head -1)
XFT_DPI=96; [ -n "$_sw" ] && [ "$_sw" -lt 1500 ] && XFT_DPI=82
mkdir -p "$HOME/.config/xsettingsd"
cat > "$HOME/.config/xsettingsd/xsettingsd.conf" <<XS
Net/ThemeName "$GTK_THEME_NAME"
Net/IconThemeName "$ICON_THEME"
Gtk/CursorThemeName "$CURSOR_THEME"
Gtk/CursorThemeSize $CURSOR_SIZE
Gtk/FontName "$UI_FONT"
Xft/DPI $((XFT_DPI * 1024))
Xft/Antialias 1
Xft/Hinting 1
Xft/HintStyle "hintnone"
XS
if pgrep -x xsettingsd >/dev/null; then pkill -HUP -x xsettingsd; else setsid xsettingsd >/dev/null 2>&1 & fi
gsettings set org.gnome.desktop.interface gtk-theme "$GTK_THEME_NAME" 2>/dev/null
gsettings set org.gnome.desktop.interface icon-theme "$ICON_THEME" 2>/dev/null
gsettings set org.gnome.desktop.interface cursor-theme "$CURSOR_THEME" 2>/dev/null
gsettings set org.gnome.desktop.interface font-name "$UI_FONT" 2>/dev/null
gsettings set org.gnome.desktop.interface color-scheme "$COLOR_SCHEME" 2>/dev/null
printf 'Xcursor.theme: %s\nXcursor.size: %s\n' "$CURSOR_THEME" "$CURSOR_SIZE" | xrdb -merge 2>/dev/null
xsetroot -cursor_name left_ptr 2>/dev/null

# ---- wallpaper
[[ -f $WALLPAPER ]] && feh --no-fehbg --bg-fill "$WALLPAPER" 2>/dev/null
fi   # not for "windows"

if [[ $cur_wm != xfwm4 ]]; then   # xfwm4 places windows itself and honours tint2's strut
# ---- bspwm geometry: explicit, so it never depends on a panel's struts (no stale sizes)
bspc config ignore_ewmh_struts true
# OUTER_GAP: screen edge to the bar and windows. bspwm adds window_gap inside the padding, so take it off.
SIDE_PAD=0
if [[ -n $OUTER_GAP ]]; then
  TOP_PAD=$(( OUTER_GAP + TOP_PAD ))
  SIDE_PAD=$(( OUTER_GAP - GAP ))
  BOTTOM_PAD=$(( OUTER_GAP - GAP + BOTTOM_PAD ))
fi
for m in $(bspc query -M); do
  bspc config -m "$m" top_padding "$TOP_PAD"
  bspc config -m "$m" bottom_padding "$BOTTOM_PAD"
  bspc config -m "$m" left_padding "$SIDE_PAD"
  bspc config -m "$m" right_padding "$SIDE_PAD"
done
bspc config window_gap "$GAP"
bspc config border_width "$BORDER"
if [[ ${DOUBLE_BORDER:-0} == 1 ]]; then
  # double border: bspwm repaints a border in one solid colour on every focus change before the helper
  # draws the line again; with the gap colour that moment is invisible (no bright band flashing)
  for c in focused active normal; do bspc config ${c}_border_color "${BORDER_GAP_COLOR:-#1b1d21}"; done
else
  bspc config focused_border_color "$FOCUSED_COLOR"
  bspc config active_border_color  "$ACTIVE_COLOR"
  bspc config normal_border_color  "$NORMAL_COLOR"
fi
[[ -n $PRESEL_COLOR ]] && bspc config presel_feedback_color "$PRESEL_COLOR"

# ---- double border (thin line + inner gap): double-border.py repaints the borders when the profile asks for it.
# It exits by itself when bspwm restarts; the pid file stops the old one on a re-apply.
DB_PID="${XDG_RUNTIME_DIR:-/tmp}/bspwn-double-border.pid"
[[ -s $DB_PID ]] && kill "$(<"$DB_PID")" 2>/dev/null
rm -f "$DB_PID"
if [[ ${DOUBLE_BORDER:-0} == 1 ]]; then
  DB_FOCUSED=$FOCUSED_COLOR DB_NORMAL=$NORMAL_COLOR DB_GAP=${BORDER_GAP_COLOR:-#1b1d21} \
    DB_OUTER=${BORDER_LINE:-1} \
    setsid "$BASE/scripts/double-border.py" >/dev/null 2>&1 </dev/null &
  echo $! >"$DB_PID"
fi
[[ -n $ONLY_WINDOWS ]] && exit 0

# ---- window behaviour: floating (Windows-like) vs tiling
# remove ONLY our wildcard rule, by index (bspc rule -r PATTERN treats '*' as a wildcard and would
# delete every rule, including the ones from bspwmrc)
for _ in $(seq 20); do                      # bounded: never loop forever
  idx=$(bspc rule -l | grep -n -x '\*:\*:\* => state=floating' | head -1 | cut -d: -f1)
  [[ -n $idx ]] || break
  bspc rule -r "^$idx" || break             # ^N is 1-based and follows the `bspc rule -l` order
done
if [[ $FLOATING == 1 ]]; then
  bspc rule -a '*:*:*' state=floating
  : > "$FLOATED"
  for n in "${!RECT[@]}"; do
    read -r x y w h <<<"${RECT[$n]}"
    # clamp into the work area (below TOP_PAD, above the taskbar)
    (( y < TOP_PAD )) && y=$TOP_PAD
    (( y + h > SCR_H - BOTTOM_PAD )) && h=$(( SCR_H - BOTTOM_PAD - y ))
    bspc node "$n" -t floating && echo "$n" >> "$FLOATED"
    xdotool windowsize "$n" "$w" "$h" windowmove "$n" "$x" "$y" 2>/dev/null
  done
elif [[ -s $FLOATED ]]; then
  while read -r n; do                       # re-tile only the windows WE floated
    bspc node "$n" -t tiled 2>/dev/null
  done < "$FLOATED"
  : > "$FLOATED"
fi
fi   # bspwm only

# ---- panels
kill_polybar() {
  killall -q polybar
  for _ in $(seq 20); do pgrep -x polybar >/dev/null || return 0; sleep 0.1; done
  killall -q -9 polybar 2>/dev/null
  "$HOME/.config/bspwm/scripts/polybar-reap.sh" all
}
mkdir -p "$HOME/.cache/bspwn"
cat > "$HOME/.cache/bspwn/start-menu.desktop" <<DT
[Desktop Entry]
Type=Application
Name=Start
Icon=start-here
Exec=$BASE/scripts/launcher.sh
DT
case $PANEL in
  polybar)
    killall -q tint2
    "$HOME/.config/polybar/launch.sh" ;;
  tint2)
    kill_polybar
    killall -q stalonetray    # tint2 has its own tray
    killall -q tint2; sleep 0.2
    setsid tint2 -c "$HOME/.config/tint2/undercover.tint2rc" >/dev/null 2>&1 & ;;
esac

# ---- compositor + HUD (power-mode.sh starts picom/conky from the profile, honouring battery)
pkill -x picom
for _ in $(seq 30); do pgrep -x picom >/dev/null || break; sleep 0.1; done   # wait: power-mode.sh checks pgrep
[[ $CONKY == 1 ]] || pkill -x conky
"$BASE/scripts/power-mode.sh" auto --force

[[ $1 == apply ]] || notify-send -u low "Mode: $new (switched live)" 2>/dev/null
exit 0
