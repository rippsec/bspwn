#!/usr/bin/env zsh

# ── Pentest variables (setg / unsetg) ───────────────────────
# Metasploit-style globals, persisted as 'export <var>=' lines in the real ~/.zshrc.
# The polybar LHOST/RHOST widgets edit the same lines; lhost follows ~/.current_ip (see prompt/ip-detection.zsh).

_SETG_VARS=(lhost lport rhost rport ssl proto)

# FLAG: the colour codes below lost their ESC byte, so they print literally (kept as-is).
show_options() {
    local var
    echo "┌── Current Configuration Options ──"
    for var in "${_SETG_VARS[@]}"; do
        if [[ -v $var ]]; then
            printf "│ [1;36m%-6s[0m ▸ %s\n" "$var" "${(P)var}"
        else
            printf "│ [1;31m%-6s[0m ▸ %s\n" "$var" "(not set)"
        fi
    done
    echo "└───────────────────────────────────"
}

# _setg_check NAME: fail with a message unless NAME is a managed variable.
_setg_check() {
    if [[ ! " ${_SETG_VARS[@]} " =~ " $1 " ]]; then
        echo "Error: '$1' is not a configurable variable"
        echo "Allowed variables: ${_SETG_VARS[@]}"
        return 1
    fi
}

# _setg_line NAME VALUE: the export line to persist. lhost stays dynamic
# ("$(get_ipaddr)") unless ~/.current_ip is in custom mode.
_setg_line() {
    if [[ $1 == "lhost" && (! -f "$HOME/.current_ip" || $(head -n 1 "$HOME/.current_ip" | cut -d':' -f1) != "custom") ]]; then
        echo "export $1=\"\$(get_ipaddr)\""
    else
        echo "export $1=\"$2\""
    fi
}

# _setg_rc NAME [VALUE]: in the real ~/.zshrc, replace (or append) NAME's export line,
# or delete every 'export NAME=' line when VALUE is omitted.
_setg_rc() {
    local rc=$(readlink -f ~/.zshrc)
    local tmp=$(mktemp)
    local line found=0
    while IFS= read -r line; do
        if [[ "$line" =~ ^export\ $1= ]]; then
            (( $# == 2 )) && _setg_line "$1" "$2" >> "$tmp"
            found=1
        else
            echo "$line" >> "$tmp"
        fi
    done < "$rc"
    (( $# == 2 && ! found )) && _setg_line "$1" "$2" >> "$tmp"
    cat "$tmp" > "$rc"
    rm "$tmp"
}

setg() {
    if [ $# -eq 0 ]; then
        echo "Usage: setg <variable> [value]"
        return 1
    fi
    local var_name="${1:l}" var_value
    _setg_check "$var_name" || return 1

    case $var_name in
        lhost)
            if [ $# -eq 1 ]; then
                update_ip_config "auto"
                var_value=$(get_ipaddr)
                echo "Using auto-detected IP: $var_value"
            elif [[ "$2" =~ ^[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}$ ]]; then
                update_ip_config "custom" "$2"
                var_value="$2"
            elif update_ip_config "interface" "$2"; then
                var_value=$(get_ipaddr)
                echo "Using IP from interface $2: $var_value"
            else
                update_ip_config "auto"
                var_value=$(get_ipaddr)
                echo "Falling back to auto-detected IP: $var_value"
            fi ;;
        rhost)
            if [ $# -ne 2 ]; then
                echo "Error: rhost requires an IP address value"
                return 1
            elif [[ "$2" != "none" ]] && ! [[ "$2" =~ ^[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}$ ]]; then
                echo "Error: Invalid IP address format for rhost"
                return 1
            fi
            var_value="$2" ;;
        *)
            if [ $# -ne 2 ]; then
                echo "Error: $var_name requires a value"
                return 1
            fi
            var_value="$2" ;;
    esac

    _setg_rc "$var_name" "$var_value"
    export ${var_name}="$var_value"
    echo "Global variable ${var_name} set to $var_value"

    if [[ $var_name == "rhost" ]]; then
        echo "$var_value" > ~/.current_target
        echo "Updated ~/.current_target with rhost value"
    fi
}

unsetg() {
    if [ $# -ne 1 ]; then
        echo "Usage: unsetg <variable>"
        return 1
    fi
    local var_name="${1:l}"
    _setg_check "$var_name" || return 1

    _setg_rc "$var_name"
    unset "$var_name"
    echo "[+] Removed variable \"${var_name}\""

    if [[ $var_name == "rhost" ]]; then
        echo "none" > ~/.current_target
        echo "Cleared ~/.current_target"
    elif [[ $var_name == "lhost" ]]; then
        echo "auto:" > "$HOME/.current_ip"
        echo "Reset IP configuration to auto mode"
    fi
    return 0
}

clear_all() {
    local i
    for i in "${_SETG_VARS[@]}"; do
        unsetg "$i"
    done
}

# ── Network & wiping ────────────────────────────────────────

# FLAG: broken as committed: the awk string holds a raw newline and no ESC bytes, so awk
# fails with "unterminated string". Kept byte-identical; see the refactor FLAGS.
mac() {
    find /sys/class/net -mindepth 1 -maxdepth 1 ! -name lo -printf "%P: " -execdir cat {}/address \; \
        | sort -n -r \
        | awk '{printf "[01;32m%s[0m - [01;31m%s[0m
",$1,$2 }'
}

macc() {
    sudo ifconfig $1 down
    sudo macchanger -A $1
    sudo ifconfig $1 up
}

# Securely wipe files/directories (scrub DoD pattern, then shred).
rmk() {
    local item
    for item in "$@"; do
        if [[ -d "$item" ]]; then
            find "$item" -type f -exec scrub -p dod {} \; -exec shred -zvun 9 -v {} \;
            if find "$item" -depth -type d -exec rmdir {} \;; then
                echo "Directory $item and its contents have been securely removed."
            else
                echo "Failed to remove directory $item or some of its contents."
            fi
        elif [[ -f "$item" ]]; then
            scrub -p dod "$item"
            shred -zvun 9 -v "$item"
        else
            echo "Item $item does not exist or is neither a file nor a directory."
        fi
    done
}

get_resolution() {
    xrandr | grep '*' | awk '{print $1}'
}

lock_screen() {
    local resolution=$(get_resolution)
    convert ~/.config/i3lock/stop.png -gravity center -background black -extent "$resolution" ~/.config/i3lock/centered_stop.png
    i3lock -c 000000 -i ~/.config/i3lock/centered_stop.png
}
