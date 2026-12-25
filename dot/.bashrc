# ~/.bashrc
# NOTE: setg/unsetg rewrite 'export <var>=' lines at the end of this file (resolved via readlink).

# Non-interactive shells stop here.
case $- in
    *i*) ;;
    *) return ;;
esac

# ── Colors ──────────────────────────────────────────────────

red="\e[0;31m\033[1m"
green="\e[0;32m\033[1m"
yellow="\e[0;33m\033[1m"
blue="\e[0;34m\033[1m"
purple="\e[0;35m\033[1m"
cyan="\e[0;36m\033[1m"
gray="\e[0;37m\033[1m"
end="\033[0m\e[0m"

# --- History & shell options ---
HISTCONTROL=ignoreboth
HISTSIZE=1000
HISTFILESIZE=2000
shopt -s histappend checkwinsize

# ── Prompt ──────────────────────────────────────────────────

# First IPv4 address of interface $1 (empty if none).
_iface_ip() {
    ip -4 addr show "$1" 2>/dev/null | grep -Po 'inet \K\d{1,3}(\.\d{1,3}){3}' | head -n1
}

get_ipaddr() {
    local iface ipaddr
    for iface in tun0 tap0 eth0 wlan0 enp0s25 wlp3s0; do
        if ip link show "$iface" &>/dev/null; then
            ipaddr=$(_iface_ip "$iface")
            [[ -n $ipaddr ]] && { echo "$ipaddr"; return; }
        fi
    done
    echo "offline"
}

set_bash_prompt() {
    local esc=$'\033'
    local _red="\[${esc}[1;31m\]" _blue="\[${esc}[1;34m\]" _white="\[${esc}[1;37m\]" _reset="\[${esc}[0m\]"
    local ipaddr symbol='$'
    ipaddr=$(get_ipaddr)
    [[ $EUID -eq 0 ]] && symbol='#'
    PS1="${_red}${ipaddr}${_white}:${_blue}\W${_white}${symbol}${_reset} "
    case "$TERM" in
        xterm*|rxvt*|alacritty*|kitty*) PS1="\[${esc}]0;\u@${ipaddr}:\w\007\]${PS1}" ;;
    esac
}
PROMPT_COMMAND="set_bash_prompt"

# ── Terminal colors ─────────────────────────────────────────

if [ -x /usr/bin/dircolors ]; then
    test -r ~/.dircolors && eval "$(dircolors -b ~/.dircolors)" || eval "$(dircolors -b)"
    export LS_COLORS="$LS_COLORS:ow=30;44:"

    export LESS_TERMCAP_mb=$'\E[1;31m'
    export LESS_TERMCAP_md=$'\E[1;36m'
    export LESS_TERMCAP_me=$'\E[0m'
    export LESS_TERMCAP_so=$'\E[01;33m'
    export LESS_TERMCAP_se=$'\E[0m'
    export LESS_TERMCAP_us=$'\E[1;32m'
    export LESS_TERMCAP_ue=$'\E[0m'
fi

# ── Aliases ─────────────────────────────────────────────────
# NOTE: functions defined below this block get these aliases expanded (rm -Iv, cat=batcat, ip --color).

# --- Navigation ---
alias ls='lsd --icon never --group-directories-first'
alias l='ls -1'
alias la='ls -a1'
alias ll='ls -lh'
alias lla='ls -lha'
alias lra='ls -lRa'
alias lt='ls -1t'
alias lv='\ls -v1'
alias cls='clear'

# --- Files ---
alias cat='batcat --paging=never --style=plain'
alias less='batcat -p --color=always'
alias rm='rm -Iv'
alias del='/bin/rm -rfv'
alias copy='cp'
alias move='mv'
alias which='which -a'

# --- System (sudo) ---
alias btop='sudo btop'
alias docker='sudo docker'
alias htop='sudo htop'
alias lsof='sudo lsof'
alias top='sudo top'
alias root='sudo su'
alias hosts='sudoedit /etc/hosts'

# --- Tools ---
alias grep='grep --color=auto'
alias egrep='egrep --color=auto'
alias fgrep='fgrep --color=auto'
alias grepi='grep -i'
alias igrep='grep -i'
alias diff='diff --color=auto'
alias dir='dir --color=auto'
alias vdir='vdir --color=auto'
alias ip='ip --color=auto'
alias acs='apt-cache search'
alias cal='ncal -bwyM'
alias ffetch='fastfetch --logo none --color red'
alias python='python -W ignore'
alias tra='trans --brief'
alias verse="verse | tr -s ' ' | tr -d '' | sed 's/^ //'"
alias bspwmrc='. ~/.config/bspwm/bspwmrc'

# --- Media & GUI apps ---
alias yp3='yt-dlp -x --audio-format mp3 --audio-quality 128K --output "%(title)s.%(ext)s"'
alias yp4='yt-dlp --format mp4 --output "%(title)s.%(ext)s"'
alias ydl='yt-dlp'
alias img='w3m -o ext_image_viewer=0'
alias kp='kolourpaint'
alias ris='ristretto'
alias virtualbox='virtualbox -style fusion %U'

# --- Pentest ---
alias autorecon='sudo autorecon'
alias responder='sudo responder'
alias smbmap='smbmap --no-banner'
alias caido='caido > /dev/null 2>&1'
alias target='setg rhost'
alias ctarget='unsetg rhost'
alias rhost='setg rhost'
alias rport='setg rport'
alias lhost='setg lhost'
alias lport='setg lport'
alias show-options='show_options'

# --- Encoding (ROT13 is its own inverse) ---
alias rot13-encode='tr "A-Za-z" "N-ZA-Mn-za-m"'
alias rot13-decode='tr "A-Za-z" "N-ZA-Mn-za-m"'

# ── Functions: system ───────────────────────────────────────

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

# Print $1, then copy it (without newline). Copying is best effort: no X must
# never hide the output.
_clip_echo() {
    printf '%s\n' "$1"
    printf '%s' "$1" | _clip
    return 0
}

realpath() {
    if [ -z "$1" ]; then
        echo "Usage: realpath <file>"
        return 1
    fi
    local file
    file=$(/usr/bin/realpath "$1") || return 1
    _clip_echo "$file"
}

# Copies only when typed at a prompt, so $(pwd) and pipes leave the clipboard alone.
pwd() {
    local dir
    dir=$(/usr/bin/pwd "$@") || return
    if [[ -t 1 ]]; then _clip_echo "$dir"; else printf '%s\n' "$dir"; fi
}

ff() {
    local info
    info=$(fastfetch --logo none --pipe | grep -vE "\[40m|^$")
    printf '%s\n' "$info"
    printf '%s\n' "$info" | _clip
    return 0
}

rsp() { sudo rsync -rhazc --info=progress2 "$@"; }
zat() { zathura "$@" & disown; }
atril() { command atril "$@" & disown; }

w32() { export WINEARCH=win32 WINEPREFIX=~/.wine32; }
w64() { export WINEARCH=win64 WINEPREFIX=~/.wine; }

# ── Functions: development ──────────────────────────────────

gip() {
    local answer
    git add . || return
    if ! git diff --cached --quiet; then
        git --no-pager diff --cached --name-status
        printf 'Commit and push these files? [y/N] '
        read -r answer
        if [[ $answer != [yYsS]* ]]; then
            echo "Cancelled. Files are still staged (git reset to unstage)."
            return 1
        fi
        git commit -m "$(date '+%Y-%m-%d_%H:%M:%S')" || return
    fi
    git push origin HEAD
}

afu() {
    sudo apt update -y
    export DEBIAN_FRONTEND=noninteractive
    sudo -E apt-get \
        -o Dpkg::Options::="--force-confold" \
        -o Dpkg::Options::="--force-confdef" \
        dist-upgrade -q -y \
        --allow-downgrades --allow-remove-essential --allow-change-held-packages
    apt -y autoremove
    apt -y purge
    apt -y clean
}

# _java_use VERSION: switch the system JDK and JAVA_HOME.
_java_use() {
    echo "Switching to Java $1..."
    sudo update-java-alternatives -s "java-1.$1.0-openjdk-amd64"
    export JAVA_HOME=$(readlink -f /usr/bin/java | sed "s:bin/java::")
    java -version
}
java11() { _java_use 11; }
java17() { _java_use 17; }

# ── Functions: security ─────────────────────────────────────

# Variables managed by setg/unsetg (persisted as 'export' lines in this file).
_SETG_VARS=(lhost lport rhost rport ssl proto)

show_options() {
    local var
    echo "┌── Current Configuration Options ──"
    for var in "${_SETG_VARS[@]}"; do
        if [[ -v $var ]]; then
            printf "│ \033[1;36m%-6s\033[0m ▸ %s\n" "$var" "${!var}"
        else
            printf "│ \033[1;31m%-6s\033[0m ▸ %s\n" "$var" "(not set)"
        fi
    done
    echo "└───────────────────────────────────"
}

# _setg_check NAME: fail with a message unless NAME is in _SETG_VARS.
_setg_check() {
    if [[ ! " ${_SETG_VARS[*]} " =~ " $1 " ]]; then
        echo "Error: '$1' is not a configurable variable"
        echo "Allowed variables: ${_SETG_VARS[*]}"
        return 1
    fi
}

# _setg_rc NAME [VALUE]: in the real ~/.bashrc, replace (or append) 'export NAME="VALUE"',
# or delete every 'export NAME=' line when VALUE is omitted.
_setg_rc() {
    local rc tmp line found=0
    rc=$(readlink -f ~/.bashrc)
    tmp=$(mktemp)
    while IFS= read -r line; do
        if [[ "$line" =~ ^export\ $1= ]]; then
            [[ $# -eq 2 ]] && echo "export $1=\"$2\"" >> "$tmp"
            found=1
        else
            echo "$line" >> "$tmp"
        fi
    done < "$rc"
    [[ $# -eq 2 && $found -eq 0 ]] && echo "export $1=\"$2\"" >> "$tmp"
    cat "$tmp" > "$rc"
    rm "$tmp"
}

setg() {
    if [ $# -eq 0 ]; then
        echo "Usage: setg <variable> [value]"
        return 1
    fi
    local var_name="${1,,}" var_value iface_ip
    _setg_check "$var_name" || return 1

    case $var_name in
        lhost)
            if [ $# -eq 1 ]; then
                var_value=$(get_ipaddr)
                echo "Using auto-detected IP: $var_value"
            elif [[ "$2" =~ ^[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}$ ]]; then
                var_value="$2"
            else
                iface_ip=$(_iface_ip "$2")
                if [[ -n "$iface_ip" ]]; then
                    var_value="$iface_ip"
                    echo "Using IP from interface $2: $var_value"
                else
                    var_value=$(get_ipaddr)
                    echo "Falling back to auto-detected IP: $var_value"
                fi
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
        echo "Updated ~/.current_target"
    fi
}

unsetg() {
    if [ $# -ne 1 ]; then
        echo "Usage: unsetg <variable>"
        return 1
    fi
    local var_name="${1,,}"
    _setg_check "$var_name" || return 1

    _setg_rc "$var_name"
    unset "$var_name"
    echo "[+] Removed variable \"${var_name}\""

    if [[ $var_name == "rhost" ]]; then
        echo "none" > ~/.current_target
        echo "Cleared ~/.current_target"
    fi
    return 0
}

clear_all() {
    local i
    for i in "${_SETG_VARS[@]}"; do
        unsetg "$i"
    done
}

mac() {
    find /sys/class/net -mindepth 1 -maxdepth 1 ! -name lo -printf "%P: " \
        -execdir cat {}/address \; \
        | sort -n -r \
        | awk '{printf "\033[01;32m%s\033[0m - \033[01;31m%s\033[0m\n", $1, $2}'
}

macc() {
    sudo ifconfig "$1" down
    sudo macchanger -A "$1"
    sudo ifconfig "$1" up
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
    local resolution
    resolution=$(get_resolution)
    convert ~/.config/i3lock/stop.png -gravity center -background black \
        -extent "$resolution" ~/.config/i3lock/centered_stop.png
    i3lock -c 000000 -i ~/.config/i3lock/centered_stop.png
}

# ── Functions: pentest ──────────────────────────────────────

# mkt NAME: create an engagement folder tree and cd into recon/nmap.
mkt() {
    local fname="$*"
    if [[ -z "$fname" ]]; then
        echo >&2 "Provide a folder name"
        echo >&2 "usage: mkt <folder name>"
        return 1
    fi

    echo -e "\n\033[1;34m[ $PWD/$fname ]\033[0m\n"

    if ! mkdir -p "$fname"/{recon/nmap,loot,exploit,www} 2>/dev/null; then
        echo >&2 "Error: Failed to create directory structure"
        return 2
    fi
    if ! touch "$fname"/{notes.md,log.txt,credentials.txt,summary.md} 2>/dev/null; then
        echo >&2 "Error: Failed to create initial files"
        return 3
    fi

    ls -ld "$fname"
    cd "$fname/recon/nmap" || return
}

smap() {
    sudo nmap -sS -p- --open -n -Pn --min-rate=5000 --disable-arp-ping \
        --stats-every=5s -oA tcp-all "$1"
}

umap() {
    sudo nmap -sU -F --open -n -Pn --min-rate=5000 --disable-arp-ping \
        --stats-every=5s -oA udp-all "$1"
}

# xps FILE: build the targeted -sVC nmap command from an nmap result and copy it.
xps() {
    if [[ ! -r $1 ]]; then
        echo "Provide a readable file"
        echo "usage: xps <filename>"
        return 1
    fi

    local ips ports command
    ips=$(grep --color=never -oP '\d{1,3}(\.\d{1,3}){3}' "$1" | sort -u | paste -sd' ')
    ports=$(grep --color=never -oP '\d{1,5}(?=/open)' "$1" | sort -nu | paste -sd,)
    if [[ -z $ips || -z $ports ]]; then
        echo "No IPs or open ports found in $1 (expects nmap -oG / .gnmap output)"
        return 1
    fi
    command="sudo nmap -sVC -p$ports --disable-arp-ping --min-rate=5000 -n -Pn $ips --stats-every=5s -oA targeted"
    if printf '%s' "$command" | _clip; then
        echo "[+] Command copied to clipboard, run:"
    else
        echo "[!] Could not copy to clipboard, run:"
    fi
    printf '%s\n' "$command"
}

# ww [whatweb options] TARGET: whatweb with txt/xml/json logs named after the target.
ww() {
    if [ $# -eq 0 ]; then
        echo "Usage: ww [whatweb options] <URLs>"
        return 1
    fi

    local target="${@: -1}"
    if [[ ! "$target" =~ ^(https?://|[a-zA-Z0-9.-]+\.[a-zA-Z]+|[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+) ]]; then
        echo "Error: Last argument doesn't appear to be a valid target"
        echo "Usage: ww [whatweb options] <URLs>"
        return 1
    fi

    local base txt_file xml_file json_file
    base=$(echo "$target" | sed -E 's/https?:\/\///g' | sed -E 's/[:\/]/_/g' | sed -E 's/\./_/g')
    txt_file="./${base}.txt"
    xml_file="./${base}.xml"
    json_file="./${base}.json"

    local -a options=()
    [ $# -gt 1 ] && options=("${@:1:$#-1}")

    echo -e "[+] Scanning $target..."
    echo -e "[+] Options: ${options[*]}"
    echo -e "[+] Results will be saved to:\n----------------------"
    echo -e "\tText:  $txt_file"
    echo -e "\tXML:   $xml_file"
    echo -e "\tJSON:  $json_file"
    echo -e "----------------------\n"

    whatweb -v "${options[@]}" --log-xml="$xml_file" --log-json="$json_file" "$target" | tee "$txt_file"
    echo "Scan complete!"
}

# _xmap_merge_html_reports TARGET HTML...: merge per-protocol nmap HTML into targeted-TARGET.html.
_xmap_merge_html_reports() {
    local target_clean="$1"
    shift
    local html_files=("$@")
    local out="targeted-${target_clean}.html"

    cat > "$out" <<EOF
<!DOCTYPE html>
<html>
<head>
    <title>Consolidated Scan Report for ${target_clean}</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }
        .header { background: #2c3e50; color: white; padding: 20px; margin: -20px -20px 20px -20px; border-radius: 5px 5px 0 0; }
        .protocol-section { background: white; padding: 20px; margin: 20px 0; border-radius: 5px; box-shadow: 0 2px 5px rgba(0,0,0,0.1); }
        .tcp  { border-left: 5px solid #4CAF50; }
        .udp  { border-left: 5px solid #2196F3; }
        .sctp { border-left: 5px solid #FF9800; }
        h1 { margin: 0; }
        h2 { color: #333; margin-top: 0; padding-bottom: 10px; border-bottom: 2px solid #eee; }
        .timestamp { color: #ecf0f1; font-size: 0.9em; margin-top: 10px; }
        .protocol-content { margin-top: 15px; }
        table { border-collapse: collapse; width: 100%; }
        th, td { text-align: left; padding: 8px; }
        tr:nth-child(even) { background-color: #f2f2f2; }
    </style>
</head>
<body>
    <div class="header">
        <h1>Consolidated Scan Report</h1>
        <p class="timestamp">Generated on: $(date)</p>
        <p class="timestamp">Target: ${target_clean}</p>
    </div>
EOF

    local html_file protocol protocol_name
    for html_file in "${html_files[@]}"; do
        case $html_file in
            *tcp-svc-*)  protocol="tcp";  protocol_name="TCP" ;;
            *udp-svc-*)  protocol="udp";  protocol_name="UDP" ;;
            *sctp-svc-*) protocol="sctp"; protocol_name="SCTP" ;;
            *)           protocol="unknown"; protocol_name="Unknown" ;;
        esac

        cat >> "$out" <<EOF
    <div class="protocol-section ${protocol}">
        <h2>${protocol_name} Service Detection Results</h2>
        <div class="protocol-content">
EOF
        if [[ -f "$html_file" ]]; then
            sed -n '/<body>/,/<\/body>/p' "$html_file" \
                | grep -v '<body>' | grep -v '</body>' \
                | sed 's/<h1>Nmap/<h3>Nmap/g' \
                | sed 's/<\/h1>/<\/h3>/g' >> "$out"
        fi

        cat >> "$out" <<EOF
        </div>
        <p style="color: #888; font-size: 0.85em; margin-top: 15px;">Source: $html_file</p>
    </div>
EOF
    done

    cat >> "$out" <<EOF
</body>
</html>
EOF
    echo "Consolidated HTML report generated: $out"
}

# xmap TARGET [options]: full-port discovery, then -sVC on open ports, then an HTML report.
xmap() {
    local target="" scan_types="tcp,udp" min_rate=5000
    local tcp_only=false udp_only=false sctp_scan=false
    local run_service_scan=true generate_html=true

    while [[ $# -gt 0 ]]; do
        case $1 in
            -t|--tcp)  tcp_only=true; scan_types="tcp"; shift ;;
            -u|--udp)  udp_only=true; scan_types="udp"; shift ;;
            -s|--sctp)
                sctp_scan=true
                [[ "$scan_types" != "tcp" && "$scan_types" != "udp" ]] && scan_types="sctp"
                shift ;;
            -r|--range)
                if [[ -n "$2" && "$2" =~ ^[0-9]+$ ]]; then
                    min_rate="$2"; shift 2
                else
                    echo "Error: --range requires a numeric value"; return 1
                fi ;;
            --no-service|--no-svc) run_service_scan=false; shift ;;
            --no-html)             generate_html=false; shift ;;
            --help|-h)
                command cat <<'EOF'
Usage: xmap <target> [options]

Options:
  -t, --tcp         TCP scan only
  -u, --udp         UDP scan only
  -s, --sctp        SCTP scan (along with other selected scans)
  -r, --range N     Set minimum packet rate (default: 5000)
  --no-service      Skip service detection (-sVC) scan
  --no-html         Skip HTML report generation
  -h, --help        Show this help message

Examples:
  xmap 192.168.1.1              # Full scan: TCP+UDP+Service+HTML
  xmap 192.168.1.1 -t           # TCP only with service detection
  xmap 192.168.1.1 -u --no-html # UDP only, no HTML report
  xmap 192.168.1.1 --no-service # Skip service detection
EOF
                return 0 ;;
            -*)
                echo "Unknown option: $1"
                echo "Use --help for usage information"
                return 1 ;;
            *) target="$1"; shift ;;
        esac
    done

    if [[ -z "$target" ]]; then
        echo "Error: Target IP/hostname is required"
        echo "Usage: xmap <target> [options]"
        return 1
    fi

    local target_clean="${target//\//_}"

    if [[ "$tcp_only" = true && "$udp_only" = true ]]; then
        echo "Warning: Both -t and -u specified, defaulting to both TCP and UDP"
        scan_types="tcp,udp"
    fi

    local scan_array=()
    case $scan_types in
        tcp)     scan_array=("tcp") ;;
        udp)     scan_array=("udp") ;;
        tcp,udp) scan_array=("tcp" "udp") ;;
    esac
    [[ "$sctp_scan" = true ]] && scan_array+=("sctp")

    echo "Starting xmap scan for target: $target"
    echo "Scan types: ${scan_array[*]}"
    echo "Minimum rate: $min_rate packets/sec"
    echo "Service detection: $([ "$run_service_scan" = true ] && echo "Enabled" || echo "Disabled")"
    echo "HTML report: $([ "$generate_html" = true ] && echo "Enabled" || echo "Disabled")"
    echo ""

    # --- Phase 1: port discovery ---
    local scan_type
    for scan_type in "${scan_array[@]}"; do
        case $scan_type in
            tcp)
                echo "=== Starting TCP SYN scan (all ports) ==="
                sudo nmap -sS -p- --open -n -Pn --min-rate="$min_rate" --disable-arp-ping \
                    --stats-every=5s -oA "tcp-all-$target_clean" "$target" ;;
            udp)
                echo "=== Starting UDP scan (top 100 ports) ==="
                sudo nmap -sU -F --open -n -Pn --min-rate="$min_rate" --disable-arp-ping \
                    --stats-every=5s -oA "udp-all-$target_clean" "$target" ;;
            sctp)
                echo "=== Starting SCTP scan ==="
                sudo nmap -sY -p- --open -n -Pn --min-rate="$min_rate" --disable-arp-ping \
                    --stats-every=5s -oA "sctp-all-$target_clean" "$target" ;;
        esac
        echo ""
    done

    # --- Phase 2: service detection + HTML report ---
    if [[ "$run_service_scan" = true ]]; then
        echo "=== Processing results for service detection ==="

        local target_ip="" scan_file
        for scan_type in "${scan_array[@]}"; do
            scan_file="${scan_type}-all-${target_clean}.nmap"
            if [[ -f "$scan_file" && -z "$target_ip" ]]; then
                target_ip=$(grep -oP '^Nmap scan report for \K[0-9.]+' "$scan_file" 2>/dev/null \
                    || grep -Eo '[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}' "$scan_file" | head -1)
                [[ -n "$target_ip" ]] && break
            fi
        done

        if [[ -z "$target_ip" ]]; then
            echo "Warning: Could not extract target IP — skipping service detection"
            run_service_scan=false
        else
            echo "Target IP: $target_ip"
            local service_detection_files=() scan_ports

            for scan_type in "${scan_array[@]}"; do
                scan_file="${scan_type}-all-${target_clean}.nmap"
                [[ -f "$scan_file" ]] || continue
                echo "Checking $scan_type ports..."
                scan_ports=$(grep -E '^[0-9]+/.*open' "$scan_file" | awk -F'/' '{print $1}' | xargs | tr " " "," 2>/dev/null)

                if [[ -z "$scan_ports" ]]; then
                    echo "No open $scan_type ports found"
                    continue
                fi
                echo "Found $scan_type ports: $scan_ports"
                case $scan_type in
                    tcp)
                        echo "=== Running TCP service detection ==="
                        sudo nmap -sVC -p"$scan_ports" --disable-arp-ping --min-rate="$min_rate" \
                            -n -Pn "$target_ip" --stats-every=5s -oA "tcp-svc-$target_clean" ;;
                    udp)
                        echo "=== Running UDP service detection ==="
                        sudo nmap -sUVC -p"$scan_ports" --disable-arp-ping --min-rate="$min_rate" \
                            -n -Pn "$target_ip" --stats-every=5s -oA "udp-svc-$target_clean" ;;
                    sctp)
                        echo "=== Running SCTP service detection ==="
                        sudo nmap -sY -sV -p"$scan_ports" --disable-arp-ping --min-rate="$min_rate" \
                            -n -Pn "$target_ip" --stats-every=5s -oA "sctp-svc-$target_clean" ;;
                esac
                service_detection_files+=("${scan_type}-svc-${target_clean}.xml")
                echo ""
            done

            if [[ "$generate_html" = true && ${#service_detection_files[@]} -gt 0 ]]; then
                echo "=== Generating consolidated HTML report ==="
                if command -v xsltproc >/dev/null; then
                    local html_files=() xml_file html_output
                    for xml_file in "${service_detection_files[@]}"; do
                        if [[ -f "$xml_file" ]]; then
                            html_output="${xml_file%.xml}.html"
                            echo "Converting $xml_file to HTML..."
                            xsltproc -o "$html_output" "$xml_file"
                            [[ $? -eq 0 && -f "$html_output" ]] && html_files+=("$html_output") \
                                || echo "Warning: Failed to convert $xml_file"
                        fi
                    done
                    if [[ ${#html_files[@]} -gt 0 ]]; then
                        echo "Merging HTML reports..."
                        _xmap_merge_html_reports "$target_clean" "${html_files[@]}"
                    else
                        echo "Error: No HTML files were generated"
                    fi
                    if [[ -f "targeted-${target_clean}.html" ]]; then
                        xdg-open "targeted-${target_clean}.html" 2>/dev/null &
                    fi
                else
                    echo "Warning: xsltproc not installed — cannot generate HTML report"
                    echo "Install with: sudo apt-get install xsltproc"
                fi
            fi
        fi
    fi

    # --- Summary ---
    echo "=== Scan Summary ==="
    echo ""

    local kinds=(all) kind ext file created_files=()
    [[ "$run_service_scan" = true ]] && kinds+=(svc)
    for kind in "${kinds[@]}"; do
        for scan_type in "${scan_array[@]}"; do
            for ext in ".nmap" ".gnmap" ".xml"; do
                file="${scan_type}-${kind}-${target_clean}${ext}"
                [[ -f "$file" ]] && created_files+=("$file")
            done
        done
    done
    [[ "$run_service_scan" = true && -f "targeted-${target_clean}.html" ]] && created_files+=("targeted-${target_clean}.html")

    if [[ ${#created_files[@]} -gt 0 ]]; then
        echo "Created files:"
        for file in "${created_files[@]}"; do
            ls -lh "$file" 2>/dev/null || echo "  $file"
        done
    fi

    echo ""
    echo "=== Open Ports Summary ==="
    local open_count
    for scan_type in "${scan_array[@]}"; do
        scan_file="${scan_type}-all-${target_clean}.nmap"
        if [[ -f "$scan_file" ]]; then
            open_count=$(grep -c '^[0-9]\+/.*open' "$scan_file" 2>/dev/null || echo "0")
            echo "${scan_type^^}: $open_count open ports"
        fi
    done

    if [[ "$run_service_scan" = true ]]; then
        echo ""
        echo "=== Service Detection Results ==="
        for scan_type in "${scan_array[@]}"; do
            [[ -f "${scan_type}-svc-${target_clean}.nmap" ]] && echo "${scan_type^^} services in: ${scan_type}-svc-${target_clean}.nmap"
        done
        if [[ "$generate_html" = true && -f "targeted-${target_clean}.html" ]]; then
            echo "Consolidated HTML report: targeted-${target_clean}.html"
        fi
    fi
}

# ── PATH & exports ──────────────────────────────────────────

export TERM=xterm-256color
export GOPATH="$HOME/go"
export PATH="$PATH:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
export PATH="$PATH:$HOME/go/bin:$HOME/.pdtm/go/bin:$HOME/.local/bin:/opt/pentest/bin/linux:$HOME/.cargo/bin:$HOME/.rvm/bin"

# ── Completions ─────────────────────────────────────────────

if ! shopt -oq posix; then
    if [ -f /usr/share/bash-completion/bash_completion ]; then
        . /usr/share/bash-completion/bash_completion
    elif [ -f /etc/bash_completion ]; then
        . /etc/bash_completion
    fi
fi

[ -f ~/.bash_aliases ] && . ~/.bash_aliases
