#!/bin/bash
# Cockpit polybar: three floating islands (see config.ini)
cd "$HOME" || exit 1   # the bar and its scripts keep this folder: never one that may be deleted
CFG="$HOME/.config/polybar/config.ini"
# Spacing in px (also set by `themer --outer-gap N --island-gap N` or its Bar tab).
# The screen edge gap is OUTER_GAP in the mode profile: the windows use it too.
MODE=$(cat "$HOME/.cache/bspwn-mode" 2>/dev/null)
EDGE=$(sed -nE 's/^OUTER_GAP=([0-9]+).*/\1/p' "$HOME/.config/bspwm/modes/${MODE:-cockpit}.conf" 2>/dev/null)
EDGE=${EDGE:-8}
ISLAND_GAP=2  # between two islands
# module scripts colour their output with the bar accent
export PB_ACCENT=$(awk -F' *= *' '/^\[/{c=($0=="[colors]")} c&&$1=="accent"{print $2}' "$CFG")
# bar height including its border (config.ini, [bar/base]); drop-downs open 2 px below the bar
H=$(awk -F' *= *' '/^\[/{b=($0=="[bar/base]")} b&&$1=="height"{h=$2} b&&$1=="border-size"{s=$2} END{print h+2*s}' "$CFG")
BELOW=$(( EDGE + H + 2 ))
# the launcher copies the bar's frame; a colour that is not plain #RRGGBB falls back to the background
FRAME=$(awk -F' *= *' '/^\[/{b=($0=="[bar/base]")} b&&$1=="border-size"{s=$2} END{print s+0}' "$CFG")
FRAME_COL=$(awk -F' *= *' '/^\[/{b=($0=="[bar/base]")} b&&$1=="border-color"{print $2}' "$CFG")
[[ $FRAME_COL =~ ^#[0-9a-fA-F]{6}$ ]] || FRAME_COL="#111214"
ROW=$(( H - 2 * FRAME > 20 ? (H - 2 * FRAME - 20) / 2 : 0 ))   # centres the launcher rows (20 px of content: rofi hides rows that do not fit, and some fonts are taller than 18)
export PB_Y=$EDGE
# Bar geometry from the screen width: EDGE + left + ISLAND_GAP + centre + ISLAND_GAP + right + EDGE = width.
# The config.ini defaults (1600 px layout) are used only when the width cannot be read.
SW=$(xrandr --current 2>/dev/null | sed -nE 's/.* connected (primary )?([0-9]+)x[0-9]+\+0\+0.*/\2/p' | head -1)
if [ -n "$SW" ]; then
  # left and right are equal (the right one takes an odd spare pixel)
  CW=200
  LW=$(( (SW - 2 * EDGE - 2 * ISLAND_GAP - CW) / 2 ))
  RW=$(( SW - 2 * EDGE - 2 * ISLAND_GAP - CW - LW ))
  export PB_LEFT_X=$EDGE PB_LEFT_W=$LW PB_CENTER_W=$CW PB_CENTER_X=$(( EDGE + LW + ISLAND_GAP )) \
         PB_RIGHT_W=$RW PB_RIGHT_X=$(( EDGE + LW + ISLAND_GAP + CW + ISLAND_GAP ))
fi
if [ -n "$SW" ] && [ "$SW" -lt 1500 ]; then
  # fonts: panels under 1500 px are less dense than the 1600x900 one: scale font sizes by 0.85 and px paddings by 0.7 in a generated copy
  CFG="${XDG_RUNTIME_DIR:-/tmp}/polybar-narrow.ini"
  perl -pe 's/^(font-\d+ = .*pixelsize=)(\d+)/$1.int($2*0.85+0.5)/e; s/^(\s*\S*padding\S* = )(\d+)px/$1.int($2*0.7+0.5)."px"/e' "$HOME/.config/polybar/config.ini" > "$CFG"
fi
# the drop-downs follow the bar: rofi themes and the calendar read bar.rasi, dunst reads its drop-in
mkdir -p "$HOME/.cache/bspwn" "$HOME/.config/dunst/dunstrc.d"
cat > "$HOME/.cache/bspwn/bar.rasi" <<RASI
/* written by polybar/launch.sh */
* {
    bar-top:    ${EDGE}px;
    bar-height: ${H}px;
    bar-width:  $(( ${SW:-1600} - 2 * EDGE ))px;
    below-bar:  ${BELOW}px;
    edge-neg:   -${EDGE}px;
    row-pad:    ${ROW}px 12px;
    frame:      ${FRAME}px;
    frame-col:  ${FRAME_COL};
$( (( FRAME )) && printf '    drop-frame: %dpx;\n    drop-col:   %s;\n    drop-radius: 0px;' "$FRAME" "$FRAME_COL" )
}
RASI
{
  printf '# written by polybar/launch.sh\n[global]\n    offset = (%d, %d)\n' "$EDGE" "$BELOW"
  # same frame as the bar; critical notifications keep their own bright one
  (( FRAME )) && printf '    frame_width = %d\n    frame_color = "%s"\n[urgency_normal]\n    frame_color = "%s"\n' "$FRAME" "$FRAME_COL" "$FRAME_COL"
} > "$HOME/.config/dunst/dunstrc.d/60-bar.conf"
pgrep -x dunst >/dev/null && dunstctl reload >/dev/null 2>&1
killall -q polybar
# the bar holding the systray can ignore SIGTERM: give it 2 s, then force it
for _ in $(seq 20); do pgrep -x polybar >/dev/null || break; sleep 0.1; done
killall -q -9 polybar 2>/dev/null
# the bars are gone: stop the module scripts they started (tail = true) before starting new ones
"$HOME/.config/bspwm/scripts/polybar-reap.sh" all
for bar in left center right; do
  polybar -q -r "$bar" -c "$CFG" >/dev/null 2>&1 &
done
disown -a
# the systray drawer (stalonetray): starts closed, the arrow button in the bar opens it
BG=$(awk -F' *= *' '$1=="bg-solid"{print $2; exit}' "$CFG")
"$HOME/.config/polybar/scripts/tray-start.py" "$EDGE" "$BELOW" "$FRAME" "$FRAME_COL" "${BG:-#111214}" "${SW:-1600}" >/dev/null 2>&1 &
disown -a
