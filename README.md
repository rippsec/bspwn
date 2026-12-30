# bspwn

A bspwm desktop for a ThinkPad T450 running Kali/Debian, with a muted monochrome look and a handful of small custom tools (live theme switcher, keyboard backlight, "server mode" for closing the lid without suspending). Everything is plain config files and small Python/bash scripts.

![desktop](docs/screenshots/desktop.png)

**Full documentation:** the [user manual](docs/BSPWN-manual.md) ([PDF](docs/BSPWN-manual.pdf), with diagrams and a table of contents), a one-page [cheatsheet](docs/BSPWN-cheatsheet.md) ([PDF](docs/BSPWN-cheatsheet.pdf))
and an [interactive manual](docs/interactive.html) (open the file in a browser: clickable bar, key explorer, tiling playground, quiz, recipes).

This README is the front page and the **reference for every custom setting**: [Reading the screen](#reading-the-screen) explains every symbol in the bar and every block of the HUD, and [Settings you can tweak](#settings-you-can-tweak)
lists every custom setting. To make it fit your own computer, see [Adapting it to your machine](#adapting-it-to-your-machine-with-claude-code).

## Contents

[What is in here](#what-is-in-here) · [Install](#install) · [Reading the screen](#reading-the-screen) · [Keys](#everyday-keys) · [Settings you can tweak](#settings-you-can-tweak) ·
[Themes](#themes) · [Terminal colours](#terminal-colours) · [Other pieces](#other-pieces) · [Adapting it / Claude Code](#adapting-it-to-your-machine-with-claude-code) · [Layout](#repo-layout) · [License](#license)

## What is in here

- **Two modes, switched live** (`super+ctrl+u`): *cockpit* (default: monochrome, polybar, conky HUD, tiling) and *undercover* (a Windows 10 look, tint2, floating windows with Windows-10 frames drawn by xfwm4).
- **Terminal palette** (kitty + alacritty) with a contrast checker.
- **Themer**: a small GTK app that previews GTK and icon themes and applies them live, no relogin.
- **Keyboard backlight that follows your typing** and **server mode** (keep running with the lid closed).
- Dotfiles for bspwm, sxhkd, polybar, picom, conky, dunst, rofi, tmux, zsh, nvim, kitty, alacritty and more, with an installer. Neovim includes [neoart.nvim](https://github.com/jeangiraldoo/neoart.nvim) for ASCII painting (`:Neoart new`).

## Install

```sh
git clone https://github.com/rippsec/bspwn && cd bspwn
./install.sh --help       # all options; read it first on a machine you care about
./install.sh -config      # only link the configs (also the way to update)
./install.sh -themes      # GTK theme + icons + Qt setup
./install.sh -wallpaper   # personal wallpaper with your user name
./install.sh -full        # everything, see below
```

`-full` installs the packages and fonts, links the configs, sets up themes and Neovim, installs the system files (ACPI lid handler, X11 and a bspwm session entry)
and finally **installs XFCE + LightDM and enables LightDM as your login manager** (reboot, then pick the *bspwm* session). Use the smaller options if you do not want that.

The installer copies the project to `~/.bspwn` and symlinks `~/.config/<app>` to `~/.bspwn/dot/.config/<app>`, so editing either path edits the same file.
It targets Debian/Kali (apt) and was only run on one ThinkPad; for anything else see [Adapting it](#adapting-it-to-your-machine-with-claude-code).

## Reading the screen

Three parts: the **bar** (top), the optional **HUD** (right, off by default: `CONKY=1` in the mode profile turns it on) and the **wallpaper** (`scripts/wallpaper/gen_rippsec.py`: flat `#151515` with a centred word in `#f0f0f0` and a red `#e06c75` asterisk). `./install.sh -wallpaper` (also in `-full`) makes a personal version with your user name, saved to `~/.local/share/bspwn/wallpaper.jpg`; delete it to go back to the default. Its font, BigBlueTermPlus Nerd Font Mono, is not bundled: without it the personal version is drawn in Atkinson Hyperlegible Mono.

### The bar, symbol by symbol

![polybar](docs/screenshots/polybar.png)

Three islands: left (with the launcher), centre and right (with the power button). Numbers match the picture.

| # | Symbol | What it shows | Click / scroll |
| --- | --- | --- | --- |
| 1 | Kali logo | **App launcher** | click: full-screen launcher (rofi); click again to close |
| 2 | ten dots | **Desktops** 1-9 and 0. Filled white dot = the desktop you are on, ring with a dot = has windows, faint ring = empty | click a dot to go there |
| 3 | terminal | **Terminal** | left: terminal attached to the `tmux` session (created if missing, same as `super+Return`); right: plain terminal |
| 4 | globe | **Browser** (Brave) | left: open it |
| 5 | folder | **File manager** (Thunar) | left: your home folder; right: Downloads |
| 6 | chip + block | **CPU load** | none. The small block grows with load: dim grey, grey, white, and turns into an *inverted* `!` when it is in alarm (same width, so nothing in the bar shifts) |
| 7 | memory + block | **RAM in use** | none. Same block as above |
| 8 | disk + block | **Root disk fullness**: the block rises (and brightens) as the disk fills; a full bright block = almost no space left | none |
| 9 | thermometer + block | **CPU temperature** | none |
| 10 | keyboard | **Modifier keys.** Dim keyboard when idle; while you hold Super, Ctrl, Alt or Shift (or Caps Lock is on) it shows that one key lit with a line above and below. If several are held only the highest priority shows: Super > Ctrl > Alt > Shift > Caps | none |
| 11 | date and time | **Clock** | click: calendar dropdown under the clock |
| 12 | link icon + address | **LHOST**: your address for lab work (a chosen interface or a custom IP) | left: pick an interface or type an IP inline; right or double click: copy. Saved in `~/.current_ip` |
| 13 | crosshair + address | **RHOST**: the target address; the default gateway when none is set | left: set/edit inline; right or double click: copy. Saved in `~/.current_target`, and it **writes `export rhost=...` into `~/.zshrc`** so shells see `$rhost` |
| - | `/` / bell / 󱁣 | **Claude Code status**, shown only while a session is active (not in the picture): a turning one-character spinner (`/ - \ \|`) = working, **red** bell = needs an answer or a permission, underlined 󱁣 = done (plays a chime). See [Claude Code indicator](#claude-code-indicator) | click: clear finished sessions |
| - | microphone | **Mic.** Shown only while live (unmuted), lit **red**; hidden while muted | click: mute; unmute with the Fn mic key |
| - | mask | **Mode switch**: cockpit <-> undercover. Not in the bar by default (`modetoggle`) | click: switch (same as `super+ctrl+u`) |
| 14 | server rack | **Server mode** (lid closed = keep running). Hidden while off; **red** with lines above and below while on; shows the battery % while on battery | on/off with `super+ctrl+s`; click: turn off, see [Server mode](#server-mode-lid-closed-laptop-keeps-running) |
| 15 | speaker + block | **Volume.** A **red** speaker with lines above and below means muted | scroll: volume up/down (with a notification) |
| 16 | sun/gear + block | **Screen brightness** | scroll: up/down (with a notification) |
| 17 | Wi-Fi | **Wi-Fi** | click: menu to connect, disconnect or switch network |
| 18 | clipboard | **Clipboard** (xfce4-clipman) | left: history menu; right: searchable history window |
| 19 | battery | **Battery, all batteries combined** into one icon (a bolt when charging on AC) | click: notification with each battery and the AC state |
| 20 | arrow | **Systray drawer**: icons of running apps, 8 per row | click: show or hide it |
| 21 | power symbol | **Power menu** | click: full-screen menu with Lock, Sleep, **Hibernate** (suspend to disk: no battery drain while off; it powers off and on resume the machine boots, asks the disk passphrase, then restores your session, so it looks like a reboot but nothing is lost), Logout, Restart, Shutdown; Esc or a second click closes it |

### Claude Code indicator

`dot/.config/polybar/scripts/claude-status.sh` shows the state of every running [Claude Code](https://claude.com/claude-code) session in the bar, fed by hooks in `~/.claude/settings.json`:

```json
"hooks": {
  "UserPromptSubmit": [{"hooks": [{"type": "command", "command": "~/.config/polybar/scripts/claude-status.sh set busy"}]}],
  "PreToolUse":   [{"matcher": "AskUserQuestion|ExitPlanMode", "hooks": [{"type": "command", "command": "~/.config/polybar/scripts/claude-status.sh set wait"}]}],
  "PostToolUse":  [{"matcher": "*", "hooks": [{"type": "command", "command": "~/.config/polybar/scripts/claude-status.sh set busy"}]}],
  "Notification": [{"matcher": "permission_prompt|elicitation_dialog", "hooks": [{"type": "command", "command": "~/.config/polybar/scripts/claude-status.sh set wait"}]}],
  "Stop":         [{"hooks": [{"type": "command", "command": "~/.config/polybar/scripts/claude-status.sh set done"}]}],
  "SessionEnd":   [{"hooks": [{"type": "command", "command": "~/.config/polybar/scripts/claude-status.sh end"}]}]
}
```

The most urgent state wins (needs input > working > done); a number shows when several sessions run. "Done" plays a toaster ding, `assets/sounds/toaster.mp3`. Needs `jq` and `paplay` or `pw-play`.

To use another sound:

```sh
~/.config/polybar/scripts/claude-status.sh sound ~/.sounds/claude.mp3   # any file, anywhere: plays it once, then uses it
~/.config/polybar/scripts/claude-status.sh sound                        # show the setting and what would play
~/.config/polybar/scripts/claude-status.sh sound test                   # play the current sound
~/.config/polybar/scripts/claude-status.sh sound none                   # mute
~/.config/polybar/scripts/claude-status.sh sound default                # back to the toaster
```

| File | What |
| --- | --- |
| `~/.config/bspwn-claude-sound.conf` | the setting: one line with the path, or `none` |
| `~/.local/share/bspwn/sounds/` | a clone of each chosen sound; it plays if the original is deleted or moved |

If the original changes, the clone follows the next time it plays and the previous one stays next to it as `claude.mp3.~1~`, `.~2~`, ... If both are gone, the toaster plays. `XDG_CONFIG_HOME` and `XDG_DATA_HOME` are respected, and `BSPWN_CLAUDE_SOUND` (a path or `none`) in the environment overrides the setting.

### The HUD column (right side)

A [conky](https://github.com/brndnmtthws/conky) widget, `dot/.config/conky/hud.conf`. It is a desktop widget, so windows cover it; it is turned off while on battery (the power profile stops conky, and picom if it runs, to save power).

| Block | What it shows |
| --- | --- |
| clock and calendar | time, date and a month calendar with today highlighted |
| **SYSTEM** | host name, kernel, uptime and load average |
| **CPU** | load %, frequency, temperature, a load graph, and the top processes by CPU |
| **MEMORY** | RAM used / total with a bar, and swap |
| **THERMAL** | CPU temperature and fan speed |
| **STORAGE** | root disk used / total with a bar, and read/write rates |
| **NETWORK** | Wi-Fi name and signal, the interface address, received/sent bytes and a traffic graph |
| **POWER** | one bar per battery: **INTERNAL** and **SLICE** (the ThinkPad's second battery) with % and status; the value changes colour at 20% or below |

### Modes

`super+ctrl+u` (or symbol 15) switches the whole desktop live, with no logout: **cockpit** is the monochrome rice described here; **undercover** is a Windows 10 look (theme, icons, tint2 panel, floating windows).
Each mode is a profile in `dot/.config/bspwm/modes/*.conf` (theme names, wallpaper, panel, gaps, borders). The active mode is remembered in `~/.cache/bspwn-mode`.

> **Cockpit settings, all in one file: `dot/.config/bspwm/modes/cockpit.conf`**
>
> Change a value, then apply it with `~/.config/bspwm/scripts/mode.sh apply` (or `Super+Esc`). It stays across reloads and logins.
>
> | Setting | What it does |
> | --- | --- |
> | `CONKY=1` / `CONKY=0` | conky HUD on / off (on battery it is always off) |
> | `PANEL` | `polybar` or `tint2` |
> | `FLOATING` | `1` = new windows float, `0` = tiling |
> | `GAP` | space between windows, in px |
> | `BORDER`, `BORDER_LINE`, `DOUBLE_BORDER`, `BORDER_GAP_COLOR` | window frame: `BORDER=9`, `BORDER_LINE=1` with `DOUBLE_BORDER=1` = 1 px line + 8 px inner gap |
> | `PRESEL_COLOR` | area where the next window will open (preselection) |
> | `FOCUSED_COLOR`, `ACTIVE_COLOR`, `NORMAL_COLOR` | frame line colours (focused / other windows) |
> | `GTK_THEME_NAME`, `ICON_THEME`, `CURSOR_THEME`, `UI_FONT`, `COLOR_SCHEME` | look of the apps (`themer` writes these) |
> | `WALLPAPER` | background image |
> | `OUTER_GAP` | gap between the screen edge and the bar and windows, in px |
> | `TOP_PAD`, `BOTTOM_PAD` | room kept free for the bar, on top of `OUTER_GAP` |
> | `PICOM_CONF` | picom config, used only when `PICOM=1` in `power.conf` |
>
> Power, battery and compositor on/off are in `dot/.config/bspwm/power.conf`. Undercover mode has the same keys in `modes/undercover.conf`.

Cockpit windows have a **double border**: a 1 px line (`#000000`, focused or not) and an 8 px inner gap in the terminal background colour, so every window looks padded. bspwm draws one solid border; `scripts/double-border.py` repaints it as a two-band X border pixmap after each bspwm event (idle: no CPU; no subprocess per event; bursts coalesced; bspwm's own border colours are the gap colour, so focus changes do not flash). Profile keys: `BORDER=9` (line + gap), `BORDER_LINE=1` (the line), `DOUBLE_BORDER=1`, `BORDER_GAP_COLOR`. Set `DOUBLE_BORDER=0` and `BORDER=1` for a plain 1 px border.
In the **bspwn** login session (`/usr/local/bin/bspwn-session` -> `scripts/session.sh`) undercover swaps bspwm for **xfwm4** (`WM=xfwm4`), so windows get real Windows-10 frames; the switch keeps all windows open and bspwm puts them back on their desktops on return. In the plain **bspwm** session undercover only floats the windows.
`super+ctrl+e` switches to undercover, minimises every window and opens an OnlyOffice spreadsheet maximised on top (`scripts/boss.sh`).

### Overview

`super+Tab` (or `alt+Tab`) shows every occupied desktop with previews of its windows. Keep the modifier held and press `Tab` / `shift+Tab` to step through windows, most recently used first; release to switch. A quick tap goes back to the previous window. While it is open: arrows move between desktops, `1`-`9`, `0` jump to one, `Enter` or a click switches, middle click closes a window, `Esc` cancels.

Previews are copies taken while a window is on screen (every 2 s), held in memory only. A window not seen since login shows its icon and name. No compositor is needed. Script: `scripts/overview.py` in the bspwm config.

### Full area

`super+shift+f` (cockpit only) keeps windows tiled but gives them the whole screen: bar hidden, no padding, gaps or borders. Hovering the top edge does not bring the bar up;
`super+ctrl+f` shows it and keeps it shown, and on an empty desktop it is always shown. While the screen is locked it never shows or raises the bar. Press `super+shift+f` again to restore the layout. The state is not kept across logins. Script: `scripts/fullarea.py` in the bspwm config.

## Everyday keys

| Keys | Action |
| --- | --- |
| `super+Return` / `super+shift+Return` | terminal (attached to tmux) / plain terminal |
| `super+d` / `super+r` | app menu (jgmenu) / launcher (rofi) |
| `super+Tab`, `alt+Tab` | desktop and window overview with previews ([details](#overview)) |
| `super+ctrl+u` | toggle cockpit / undercover mode |
| `super+shift+f` / `super+ctrl+f` | full area on/off / keep its bar shown |
| `super+ctrl+e` | undercover + minimise everything + OnlyOffice spreadsheet on top |
| `super+ctrl+s` | **toggle server mode** |
| `super+x` | lock the screen (it also locks by itself after 5 min idle, turning the screen off once the lock is up, and before suspend) |
| `super+Left/Right`, `super+alt+Left/Right` | previous/next desktop, move window there |
| `super+p` | toggle focus-follows-pointer |
| `super+e` | toggle touchpad |
| `Print`, `super+shift+s` | screenshot (flameshot) |
| `shift+Print` | full screen after 5 s (open menus) |
| `super+Escape`, `alt+shift+Escape` | restart bspwm, reload sxhkd |

**Idle lock: lock first, then screen off.** `bspwm/start` turns X's own screensaver and DPMS timers off (`xset s off`, `xset dpms 0 0 0`) and starts
`scripts/idle-lock.sh`. Its watcher reads the idle time; after 300 s (`IDLE_LOCK`) it runs `xlock`, waits until the lock is on screen, and only then turns the
display off, so waking the screen shows the lock, never the desktop. The script also keeps `xss-lock` running (it locks before suspend) and restarts it if it exits
(log: `journalctl -t idle-lock`). xss-lock has to run inside the login session.
Started from a tmux shell it aborts after each lock ("NoSessionForPID"), so restart it with `super+Escape`, not by hand.

## External screen (mirroring)

Plug in HDMI/DisplayPort and the laptop picture is mirrored onto it, scaled to fit without stretching; unplug and the laptop goes back to normal
(`bspwm/scripts/mirror.sh`, started by `bspwm/start`). While mirroring, closing the lid neither suspends nor locks; the idle lock still applies.

| Command | Does |
|---|---|
| `mirror margin 6` | black margin in % (0-20, default 3, saved) for screens that cut off the edges |
| `mirror off` / `mirror on` | stop / start mirroring by hand |
| `mirror status` | connected screens, margin, lid inhibitor |

Sound output is not switched automatically. The lid handler is `system/etc/acpi/lid.sh` (installed by `install.sh -system`).

## Settings you can tweak

### Power tools (`power.conf`)

All power settings live in **`~/.config/bspwm/power.conf`** (a symlink to `dot/.config/bspwm/power.conf`). It is plain `KEY=VALUE`, read live: save the file and the change applies
within a few seconds, no restart. The scripts are in `dot/.config/bspwm/scripts/` (`kbd-backlight.py`, `servermode.py`, shared `powerlib.py`) and start from `bspwm/start`.
No root is needed: the keyboard LED is set through logind and the lid is handled with a logind inhibitor lock.

#### Compositor (picom)

| Setting | Shipped | Meaning |
| --- | --- | --- |
| `PICOM` | `0` | `0` = never run it (AC and battery). `1` = run [picom](https://github.com/yshui/picom) on AC; it is always stopped on battery. The cockpit mode uses `picom/picom.conf`: shadows and a short fade, opaque windows, no blur. |


#### Phone link (KDE Connect)

| Setting | Shipped | Meaning |
| --- | --- | --- |
| `KDECONNECT` | `0` | `1` = run `kdeconnectd` on AC; it is always stopped on battery. `0` = never run it (about 70 MB less). |

`scripts/power-mode.sh` reads it whenever the power source changes or a mode is applied; to apply it at once run `~/.config/bspwm/scripts/power-mode.sh auto --force`.
Without picom, window transparency (e.g. alacritty's `opacity`), shadows and animations are off. The bar, rofi menus and dunst use opaque backgrounds, so they look the same with or without picom.

#### Keyboard backlight

A keypress lights the backlight at the minimal level; it turns off `KBD_IDLE_AC`/`KBD_IDLE_BAT` seconds (default 30) after the last key (or pointer input, see `KBD_WAKE_POINTER`). Held keys count as typing. A manual off (Fn+Space) stays off until the next keypress, and it stays off while the lid is closed. Keys come from XInput raw events (also seen on the lock screen). Works with any `/sys/class/leds/*kbd_backlight*`; does nothing without one.

| Setting | Shipped | Meaning |
| --- | --- | --- |
| `KBD_AUTO` | `1` | `0` = never touch the keyboard backlight |
| `KBD_IDLE_AC` | `30` | seconds after the last input before it turns off, on AC. Use `1` for a quick off, `9` for a short glow, `0` = never turn off |
| `KBD_IDLE_BAT` | `30` | the same, on battery |
| `KBD_LEVEL` | `1` | level a keypress lights it to (`1` = minimal; `0` = the level it had before) |
| `KBD_WAKE_POINTER` | `1` | `1` = pointer input also lights it: movement or clicks from the touchpad, TrackPoint or any USB/Bluetooth mouse (XInput raw events, so devices plugged in later count too); `0` = keyboard only |

#### Server mode (lid closed, laptop keeps running)

For leaving a laptop on a desk running things you reach remotely (ssh, a remote shell, file transfers, remote-controlled sessions): **closing the lid does not suspend**.
The screen locks and goes dark and the keyboard light turns off, but the system and its connections keep running.

![server mode button](docs/screenshots/polybar-server-mode.png)

- **Turn it on/off**: press `super+ctrl+s` (the bar icon (14) then appears; click it to turn off), or run `~/.config/bspwm/scripts/servermode.py on|off|toggle|status`.
- **On AC** it runs until you turn it off. **On battery** it keeps running until the watched charge drops below a threshold, then it turns itself off and the laptop behaves normally
  (it suspends if the lid is closed). Which charge is watched is `SERVER_BATTERY` (shipped `active`: whichever battery is powering the laptop).
- It is **off after every reboot/logout** on purpose (state lives in `$XDG_RUNTIME_DIR`).
- **Safe by design**: the lid is ignored only while the daemon holds an inhibitor lock, which the kernel releases the moment the daemon exits or crashes.
- When server mode ends on a low battery with the lid closed it normally suspends; if the [battery guard](#battery-guard) is keeping the laptop awake it stays up and shuts down cleanly instead.

| Setting | Shipped | Meaning |
| --- | --- | --- |
| `SERVER_BATTERY_MIN` | `auto` | battery % below which server mode ends. `auto` = 20 on laptops with two batteries (ThinkPad with the slice), 55 on single-battery laptops; or a number, e.g. `60` |
| `SERVER_BATTERY` | `active` | which charge is compared with the minimum. `active` = the battery powering the laptop right now; `auto` = the slice (`BAT1`) on a two-battery ThinkPad, the only battery on a one-battery laptop; or `total` (all batteries, the default when unset), `lowest`, or one battery by name (`ls /sys/class/power_supply`). A name that does not exist falls back to `total` |
| `SERVER_TEMP_MAX` | *(commented out)* | uncomment (e.g. `88`) to also end server mode, and suspend, above a temperature in °C. Off by default |
| `SERVER_LOCK` | `1` | lock the screen when the lid closes (the ACPI lid handler usually does it first; this is the fallback) |
| `SERVER_SCREEN_OFF` | `1` | turn the display off while the lid is closed |

Troubleshooting: `servermode.py status`, `systemd-inhibit --list | grep bspwn` (the lock is held while it is on), `journalctl -t bspwn-power` (daemon log).
Wi-Fi power saving should be off for remote access to stay snappy (`iw dev wlan0 get power_save`).
The logic is covered by tests on a fake sysfs: `python3 scripts/tests/test_power.py`.

#### Battery guard

Never lets the battery run out with the laptop on (or asleep). On battery it watches the battery that powers the laptop and:

1. **warns** at 15%, when about 8 minutes are left at the current draw, or when the battery's **voltage** falls to 11.0 V;
2. at 7%, about 4 minutes left or 10.85 V shows a **countdown (30 s, or 5 s when the voltage triggered it), then hibernates**: the session is saved to disk and comes back on the
   next power-on. Plugging in power cancels it;
3. below 30% or 11.0 V **does not suspend** (lid, idle timeout or the power menu): a laptop that runs out of battery *while asleep* just loses power. With the lid closed it locks and
   blanks the screen like server mode and stays awake until it is safe to act.

Why the voltage: a worn battery's percentage can lie. This ThinkPad's external battery read 59% and was empty 15 seconds later (seen during a `tlp recalibrate`), while its voltage
was already down at 10.76 V. The voltage falls steadily before the collapse, so it gives a warning the percentage does not. The values suit 3-cell packs (11.1 V nominal);
the readings are smoothed so a short load spike does not trigger it.

**Two batteries (ThinkPad T450 with an external battery):** the firmware drains the external first, and when it runs *dry* the switch to the internal battery can fail and cut the power,
while pulling the external out with the laptop running is a clean switch. The firmware only lets Linux choose the battery while on AC (`charge_behaviour` = `force-discharge` is rejected on
battery), so the switch cannot be automated. Instead the warnings tell you to **pull the external battery out** (the laptop carries on with the internal one) or plug in.
If the power does cut out, the internal battery can stay locked out afterwards (it boots on AC and dies when AC is unplugged, even with the external removed). Both batteries use a TLP charge range of 85-90%
(`system/etc/tlp.d/01-rip.conf`): charging stops at 90% to reduce cell wear and resumes below 85%.
Apply a change with `sudo tlp setcharge START STOP BAT1` (or reboot).

It uses minutes as well as % because a small or worn battery's percentage is unreliable. It was built for this ThinkPad: when its external battery *runs out*, the laptop has sometimes
cut off instead of switching to the internal one (which works fine on its own, tested), and Linux's own low-battery action never fires because it averages both batteries.

| Setting | Shipped | Meaning |
| --- | --- | --- |
| `GUARD_ENABLED` | `1` | `0` turns the guard off |
| `GUARD_BATTERY` | `active` | battery to watch: `active` = whichever battery is powering the laptop (follows the battery switch); or the `SERVER_BATTERY` values |
| `GUARD_WARN_PCT` / `GUARD_WARN_MIN` | `15` / `8` | warn at this % or with this many minutes left |
| `GUARD_ACT_PCT` / `GUARD_ACT_MIN` | `7` / `4` | start the countdown at this % or minutes left |
| `GUARD_WARN_MV` / `GUARD_ACT_MV` | `11000` / `10850` | warn / start the countdown at this battery voltage in millivolts (`0` = off, the code default). Set them for your pack: about 3.67 / 3.62 V per cell, below the flat middle of the discharge (this external sits at 11.1-11.26 V from 58% to 31% at ~5 W) |
| `GUARD_MV_HOLD` | `6` | the voltage must stay at or below the setting this many seconds before it counts (a load spike sags a worn pack by ~0.4 V for a moment) |
| `GUARD_GRACE_MV` | `5` | countdown in seconds when the voltage triggered it (a worn pack collapses within seconds) |
| `GUARD_ACTION` | `hibernate` | `hibernate` (only if resuming from hibernation is set up on your system; it is here), `poweroff` or `none` (notifications only) |
| `GUARD_SWAP_HINT` | `1` | with two batteries, the warnings suggest pulling the low one out while the other still has charge |
| `GUARD_GRACE` | `30` | seconds of countdown |
| `GUARD_NO_SUSPEND_BELOW` | `30` | on battery below this % (or below `GUARD_WARN_MV`), the laptop does not suspend |

`servermode.py status` shows the guard's state (`ac`, `armed`, `warned`, `countdown`); `journalctl -t bspwn-power` logs what it did.

### Themes

`themer` (installed to `~/.local/bin/themer`, also in the app menu) is the desktop's control window: eight tabs (`Ctrl+1` … `Ctrl+8`), an **Ink** (dark) and a **Paper** (light) look, and one bar at the bottom for all of them.
Changes are only **staged** while you make them; **Apply Changes** (`Ctrl+Enter`) writes them and **Revert Preview** drops them. `Esc` closes without applying. In a narrow (tiled) window the top row shortens itself and the page scrolls sideways.

![themer](docs/screenshots/themer.png)

The **Themes** tab lists GTK themes, icon themes and saved pairs (**Presets**), with search and All / Dark / Light / Mine filters. The choice is shown on a mock desktop: bar, a window of real widgets drawn by that GTK theme, notification, terminal and icons. Applying
makes it live: xsettingsd and gsettings (running apps), GTK 2/3/4 settings, Qt (qt5ct/qt6ct icons), rofi, and the active mode profile so a mode switch or `bspc wm -r` keeps it.

```sh
themer                                   # GUI
themer --gtk Adwaita-dark --icons Papirus   # headless
themer --list      # installed themes        themer --current   # what is live
```
The **Fonts** tab has global defaults (family, weight, size) and one row each for the bar, rofi menus, notifications, kitty and alacritty, with an **Inherit global** switch per row. The font list is searchable, filters to monospace and previews a name when you point at it. Icon fonts are kept, terminals only take monospace fonts and rofi sizes stay fixed.

```sh
themer --font "DejaVu Sans Mono"                      # all of them
themer --font "DejaVu Sans Mono" --size 12 --for polybar
themer --weight Bold                                  # weight only
```

**Configs** (bottom bar, on every tab) keeps whole setups: **Save current** stores themes, fonts, wallpaper, bar, windows and colours under a name; **Load** applies one at once, **Export** writes it to a file (the wallpaper is inside it), **Import…** reads such a file and **×** deletes without asking. Staged changes are not saved. Saved configs are in `~/.local/share/bspwn/themer-configs/`.

The **Wallpaper** tab shows the bundled pictures and `~/Pictures/wallpapers`, with search and a **Current** badge. Click stages a picture, double-click (or **Set now**) sets it at once; **Choose file…** takes any image (`themer --wallpaper IMAGE`, `themer --wallpaper default` to restore). **Folder…** lists another folder instead, such as `/usr/share/backgrounds/kali-16x9`, and remembers it; **Default folders** goes back (`themer --wallpaper-folder DIR|default`, `themer --list-wallpapers`).

The **Create** tab typesets one line of text as a wallpaper. Set the default style (font, weight, size, colour, italic, tracking), then select any letters to give them their own colour, weight, slant, size, rise or letter spacing. The canvas is a solid colour (with swatches taken from the current wallpaper), transparent, or the current wallpaper; the frame is none, single or double. The preview is the real Pango rendering at the screen size, 1366×768 or a custom size, with an optional safe-area guide; **Set as wallpaper** applies it and **Export PNG…** saves it, keeping transparency. From a terminal:

```sh
themer create --text "RippSec:#d8dee9" --text "*:#e06c75" --bg "#111214"
themer create --frame double --width 3 --gap 6 --margin 40     # options change only what they name
themer create --out preview.png --frame single --width 24      # write an image, set nothing
themer create --show                                           # print the saved design
```

The design is saved in `~/.local/share/bspwn/wallpaper-design.json`; edit it and run `themer create` to redraw. Styles of letter ranges are its `spans` list; designs saved by earlier versions are converted when read. `themer create --reset` starts over, `themer --wallpaper default` restores the shipped wallpaper, and `themer create -h` lists every option (`--font`, `--weight`, `--size`, `--transparent`, `--bg-image`, `--resolution`, `--frame-color`). Keep the margin at about 40 px or more so the bar does not cover the frame.

The **Bar** tab sets the gap around the screen (screen edge to the bar and windows; `OUTER_GAP` in `modes/cockpit.conf`), the gap between two polybar islands (`ISLAND_GAP` in `polybar/launch.sh`), the bar's height, corner radius, frame width and its colours including background opacity (`polybar/config.ini`), with a drawing to scale. The gaps also work from a terminal: `themer --outer-gap N --island-gap N`.

The **Windows** tab sets bspwm's borders: a plain line or a line plus inner gap, their widths, the gap between windows, and the focused, active, inactive, inner gap and preselection colours. They are kept in the mode profile and applied by `mode.sh windows`, which leaves the bar and the compositor running. **Match the bar's frame** copies the bar's line colour and width. A change of the bar's height or frame, or of the window gap, also moves `TOP_PAD`, so windows stay clear of the bar.

The **System** tab gives one colour to several places at once. Each role (lines, quiet lines, background, text, accent, and the line width) lists where it can go: bar, windows, tmux, kitty, Alacritty, notifications and rofi. Ticked places follow the role, unticking gives a place its own colour back, and **Use everywhere** ticks them all. Menus, the calendar, the tray and notifications copy the bar's frame by themselves. GTK and Qt apps keep the colours of their theme.

The **Terminal** tab edits the colours of kitty, Alacritty, xterm, GNOME Terminal and tmux, with a sample session as preview. **All** changes every terminal at once; the other choices change one. **Match all terminals** copies one palette to the rest. Only the colours that changed are written, into the configs themselves. Running windows follow at once; xterm shows them in new windows. GNOME Terminal follows the desktop theme until a colour is applied here, and then gets the whole palette. tmux can name a colour (`red`): it then follows the terminal's palette, until you pick another one.

`themer tui` edits the same colours inside a terminal, also in tmux, over ssh or without a display:

| Key | Does |
| --- | --- |
| `↑` `↓`, `Tab` | choose the colour, choose the terminal (or tmux) |
| `h` `s` `b`, `←` `→` | choose hue, saturation or brightness, and change it (`Shift`: steps of 10) |
| `#` or `Enter` | type a hex value |
| `y`, `p` | copy the colour, put it on another one |
| `u`, `r` | undo one step, go back to what is applied |
| `m` | give every terminal the colours of this one |
| `w`, `q` | write and reload, quit (asks when something is not applied) |

The mouse works too: click a colour or a terminal, drag a slider, scroll the list. `≠` marks a colour that is not the same in every terminal, and the contrast with its background is shown beside each one.

Every colour opens the same picker: a saturation and brightness field, a hue strip (and an opacity strip where opacity applies), saturation and brightness sliders with their percentages, an eyedropper that takes any pixel of the screen (`Esc` cancels), copy, HEX / RGB / HSL entry, and swatches from the theme, the wallpaper and the colours used last. The arrow keys move the handles, with `Shift` in larger steps. The HEX box takes only 0-9 and A-F. `Enter` in a colour or number box applies the staged changes, like **Apply Changes**.

The window's own fonts, Newsreader and IBM Plex Mono (both SIL Open Font License, texts beside them in `scripts/themer/typefaces/`), are loaded only by Themer and are not installed system-wide.

The drop-downs follow the bar: `polybar/launch.sh` writes its geometry for the rofi search bar and boxes, the calendar, the tray drawer and dunst (`~/.cache/bspwn/bar.rasi` and `dunst/dunstrc.d/60-bar.conf`), so their positions need no hand edits. When the bar has a border, the launcher, the rofi boxes, the calendar and notifications copy its size and colour (critical notifications stay bright).

The systray drawer (`stalonetray`, started by `polybar/scripts/tray-start.py` with the bar) is only as wide as its icons: it grows to the left up to 8 per row, then adds rows below. Icon size and icons per row are set at the top of that script.


A standalone, window-manager-agnostic version (no bspwm specifics, a hooks directory for your own targets) lives at
[rippsec/themer](https://github.com/rippsec/themer).

The default theme here is `Flat-Remix-GTK-Slate-Darkest`, a custom variant generated with the upstream
[flat-remix-gtk](https://github.com/daniruiz/flat-remix-gtk) script and bundled in `dot/theme/themes` (icons: Flat-Remix-Black-Dark, downloaded by `install/themes.sh` from upstream, pinned commit).
To make your own: `./generate-color-theme.sh Name '#HIGHLIGHT' '#HIGHLIGHT_TEXT'` (needs `make inkscape sassc optipng`), then copy the result to `dot/theme/themes/` and `~/.themes/`.
Modes keep their theme names in `dot/.config/bspwm/modes/*.conf`.

### Terminal colours

![terminals](docs/screenshots/terminals.png)

`dot/.config/kitty/cockpit.conf` and the `[colors]` block of `dot/.config/alacritty/alacritty.toml` hold the same palette (alacritty reloads by itself; kitty: `ctrl+shift+f5`).
Background `#111111` in alacritty and `#1b1d21` in kitty, text `#d0cdc6`, Aptos Mono Medium: a low-contrast dark scheme. The shipped look uses **Aptos Mono Medium** (bar, notifications, launcher and terminals). Aptos Mono is a Microsoft font that is not included here: install it yourself, or pick another with `themer` (Atkinson Hyperlegible Mono is bundled).
`super+Return` and `super+shift+Return` open alacritty; kitty is the default elsewhere (the polybar terminal module, rofi and `$TERMINAL`): its graphics protocol shows images and previews (yazi, `kitten icat`), also inside tmux (`allow-passthrough`). alacritty stays installed.
`alafont` (`scripts/alacritty-font.py`) picks the alacritty font in a terminal UI with live preview, also inside tmux (arrows: font and size, `/` search, `Enter` keep, `Esc` restore).
Lifted background, soft off-white text, no deep blue; every colour differs by **lightness as well as hue**, so a symlink (cyan) and a directory (blue) are never confused.

Change them with `themer` (Terminal tab) or `themer tui`; both write kitty and alacritty together.

```sh
python3 scripts/palette_check.py         # contrast + colour-difference report; exit 1 if a target is missed
```

It checks text contrast, that every pair of hues is far enough apart (CIEDE2000 ≥ 20, ≥ 14 at 60% chroma) and that bright variants differ from normal ones.
Edit both files together, re-run the checker, and look at it in a real terminal. `lsd` (the `ls` alias) is mapped onto the palette in `dot/.config/lsd/`.

## Shell: fzf and completion

`~/.zshrc` is tiny: it sources `dot/.zsh/init.zsh`, which loads `config/`, `prompt/`, `plugins/`, `aliases/`, `functions/`, `pentest/`, then `exports.zsh` and `theme.zsh` in that fixed order
(documented in the file). Put machine-specific extras in `~/.zshrc.local` (not in git); a new plugin, alias file or function file is picked up by dropping a `*.zsh` into its folder.

- **`Ctrl+F`** fuzzy-finds any file on the system and pastes it (`dot/.zsh/plugins/fzf.zsh`). Matching is exact and case-insensitive, so `claude` is a plain substring.
  For a whole word, quote it: `'claude'` matches `claude-code` and `/x/claude/y` but not `claudette`. Also `!word` (exclude), `^word`, `word$`, and space = AND.
- **Completion menu**: opens only on Tab (the as-you-type menu of `zsh-autocomplete` is permanently disabled; its settings are kept, unused, in `dot/.zsh/config/completion.zsh`). Autosuggestions (`zsh-autosuggestions`) show a grey history hint after the cursor; Right arrow or End accepts it. `Ctrl+R` opens fzf's history list (fuzzy search over the whole history; Enter pastes the command); fzf's file finder is on `Ctrl+F`. Tab / Shift-Tab cycle through the options (Tab next, Shift-Tab previous; Shift-Tab used to be `undo`)
  (`dot/.zsh/config/completion.zsh`).

## Other pieces

- **Wallpapers**: generated with Pillow by `scripts/wallpaper/gen_*.py` into `assets/wallpaper/`; the active one is set in `modes/cockpit.conf` and `bspwm/start`.
- **system/**: root-level files (ACPI lid handler, X11, tlp, display manager, resume hook) installed by `./install.sh -system`.
  `usr/lib/systemd/system-sleep/bspwn-cpufreq` re-applies the CPU governor after suspend or hibernate: on this firmware the CPU can otherwise
  stay at its lowest clock (about 0.8 GHz) after resume while the governor still reads `performance`. Log: `journalctl -t bspwn-cpufreq`.
- **Volume keys**: `sxhkd/scripts/volume_control.sh` uses `pactl` only and takes a lock, so a held key (about 25 repeats per second) cannot queue more runs than the machine can finish; a press that arrives while one is running is dropped.
- **Audio output**: `pipewire/pipewire-pulse.conf.d/switch-on-connect.conf` loads `module-switch-on-connect`, so sound moves to a newly connected output (Bluetooth, USB). Linked by `install.sh -config`; applies after `systemctl --user restart pipewire-pulse`.
- **Autostart**: `bspwm/start` runs `jgmenu`, the overview and `unclutter` in the background and replaces any old copy, so `bspc wm -r` no longer leaves extra `start` shells or helpers behind.
- **Stale polybar helpers**: `bspwm/scripts/polybar-reap.sh` stops module scripts (`tail = true` modules such as `micvol.sh` or `servermode.py bar --follow`) that outlive their bar. `polybar/launch.sh` and `mode.sh` run `polybar-reap.sh all` after stopping polybar, and `power-watch.sh` runs `polybar-reap.sh orphans` every 60 s. The module list is read from `polybar/config.ini`. Log: `journalctl -t bspwn-reap`.

## Adapting it to your machine (with Claude Code)

This setup was built on one laptop, so some values are tied to it: screen size, network and battery names, the ThinkPad TrackPoint and charge-threshold settings, Intel video acceleration, Debian package names.
The repo ships a [Claude Code](https://claude.com/claude-code) skill that knows where all of that lives and how to change it safely:

```sh
cd ~/.bspwn        # or wherever you cloned it
claude             # Claude Code picks up .claude/skills/adapt-bspwn automatically
> adapt this setup to my laptop        # or: "my battery is called BAT0 only", "I have a 4K screen", "port it to Arch"
```

The repo also has a [`CLAUDE.md`](CLAUDE.md) at its root: Claude Code reads it automatically and learns how this desktop is organised, how to reload each part and what it must not touch,
so you can ask it for any change ("add a shortcut", "change the browser button", "make the bar bigger"). The skill ([`.claude/skills/adapt-bspwn/SKILL.md`](.claude/skills/adapt-bspwn/SKILL.md)) makes Claude inspect your hardware first (read-only), show you a plan, change only what differs, and verify with the tests and the palette checker.
It will not run the full installer, touch system files or lock your screen without asking. The table of machine-specific places is in
[`references/hardware-map.md`](.claude/skills/adapt-bspwn/references/hardware-map.md), which is also a good checklist to follow by hand.
Only the ThinkPad has been tested so far: expect other laptops (a Dell, say) to need some of the items in that table, and verify each one instead of assuming.

## Repo layout

```
dot/.config/<app>/      app configs (symlinked into ~/.config)      dot/theme/     bundled GTK theme
dot/.config/bspwm/      bspwmrc, start (autostart), modes/, power.conf, scripts/ (mode.sh, power tools, ...)
scripts/                themer/, palette_check.py, wallpaper/, tests/
install.sh, install/    installer (packages, fonts, themes, configs, ...)       system/   root-level files
.claude/skills/         adapt-bspwn: the Claude Code skill for adapting this setup to another machine
docs/                   manual (md+pdf), cheatsheet, interactive.html, screenshots/, diagrams/; sources in docs/src/ (built by scripts/docs/build.py)
CLAUDE.md, NOTICE.md    instructions for Claude Code; authorship and third-party licences
```

## License

Code and configuration: **GPL-2.0-only**, see [LICENSE](LICENSE). Copyright (c) 2025-2026 **rippsec ([github.com/rippsec](https://github.com/rippsec)) and contributors**.
Documentation (`docs/`): **CC BY-SA 4.0**. You are free to use, change and share this, but you must keep the copyright and licence notices, publish your changes under the same licence and not present
it as your own work. [NOTICE.md](NOTICE.md) has the details, the authorship record and the licences of the bundled third-party themes, icons and fonts. The public git history is the proof of who made what and when. Official channel of the author: [GitHub](https://github.com/rippsec); nothing else is official.
