# ── System helpers ──────────────────────────────────────────

apt() {
    export DEBIAN_FRONTEND=noninteractive
    sudo /usr/bin/apt -y "$@"
}

# Copy stdin to the clipboard. Silent; returns non-zero if X is not reachable.
# `sudo su` drops DISPLAY/XAUTHORITY, so root falls back to the sudo user's cookie.
_clip() {
    local display=$DISPLAY xauth=$XAUTHORITY
    if [[ $EUID -eq 0 && -n $SUDO_HOME && -r $SUDO_HOME/.Xauthority ]]; then
        display=${display:-:0}
        xauth=${xauth:-$SUDO_HOME/.Xauthority}
    fi
    [[ -n $display ]] && command -v xsel &>/dev/null || return 1
    DISPLAY=$display XAUTHORITY=${xauth:-$HOME/.Xauthority} xsel --clipboard --input &>/dev/null
}

# System info without logo, printed and copied to the clipboard.
ff() {
    local info
    info=$(fastfetch --logo none --pipe | grep -vE "\[(40|100)m|^$")
    printf '%s\n' "$info"
    printf '%s\n' "$info" | _clip
    return 0
}

# center TEXT: print TEXT centred in the terminal width.
center() {
    local text="$1"
    local width=$(tput cols)
    local pad=$(( (width - ${#text}) / 2 ))
    (( pad < 0 )) && pad=0
    printf "%${pad}s%s\n" "" "$text"
}
