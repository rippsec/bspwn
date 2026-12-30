#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# Show/hide the systray drawer (stalonetray, started by tray-start.py). Usage: traytoggle.sh [toggle|show|hide]
act=${1:-toggle}
# its window: a child of the root window with that class, wider than the 1 px helper windows
win=$(xwininfo -root -children | awk '/\("stalonetray" / && $(NF-1) !~ /^1x1\+/ {print $1; exit}')
[ -n "$win" ] || exit 0
if [ "$act" = toggle ]; then
  xwininfo -id "$win" | grep -q 'Map State: IsViewable' && act=hide || act=show
fi
case $act in
  show) xdotool windowmap "$win" windowraise "$win" ;;
  hide) xdotool windowunmap "$win" ;;
esac
