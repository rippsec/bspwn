# ── System helpers ──────────────────────────────────────────

apt() {
    export DEBIAN_FRONTEND=noninteractive
    sudo /usr/bin/apt -y "$@"
}

# System info without logo, printed and copied to the clipboard.
ff() {
    fastfetch --logo none --pipe | grep -vE "\[40m|^$" | tee /dev/tty | xclip -selection clipboard
}

# center TEXT: print TEXT centred in the terminal width.
center() {
    local text="$1"
    local width=$(tput cols)
    local pad=$(( (width - ${#text}) / 2 ))
    (( pad < 0 )) && pad=0
    printf "%${pad}s%s\n" "" "$text"
}
