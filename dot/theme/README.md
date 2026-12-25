# Theme

`themes/Flat-Remix-GTK-Slate-Darkest` is a custom Flat-Remix GTK variant, installed by `install/themes.sh`.
Regenerate it from https://github.com/daniruiz/flat-remix-gtk (needs make, inkscape, sassc, optipng):

    ./generate-color-theme.sh Slate '#26272C' '#f2efe9'   # highlight, highlight text

`themes/Flat-Remix-GTK-Mist-{Light,Dark,Darkest}` (each also `-Solid`) is a second custom variant, built the same way:

    ./generate-color-theme.sh Mist '#343846' '#f2efe9'

The Dark and Darkest folders also carry a light-blue link rule appended to their `gtk.css` files.

Icons (Flat-Remix-Black-Dark, unmodified upstream) are not bundled: `install/themes.sh` downloads only that folder from https://github.com/daniruiz/flat-remix, pinned to a tested commit (`FLAT_REMIX_COMMIT`).

## Switching themes live

`themer` (scripts/themer/themer.py, installed to `~/.local/bin/themer`) is a GTK app that previews GTK and icon
themes in its own window and applies the choice live, without relogin, to xsettingsd, gsettings, GTK 2/3/4,
Qt (qt5ct/qt6ct), rofi and the active bspwm mode profile. Headless: `themer --gtk NAME --icons NAME`, `themer --list`.
