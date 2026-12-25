# ── Prompt ──────────────────────────────────────────────────

setopt prompt_subst

# shorten_path: print $PWD with every component but the last cut to one letter (~/a/b/last).
shorten_path() {
    local path=${PWD/#$HOME/\~}
    local is_absolute=0
    [[ "$path" == /* ]] && is_absolute=1
    local elements=("${(@s:/:)path}")
    elements=("${(@)elements:#}")
    local shortened=""

    if [[ "$path" == "~" ]]; then
        echo "~"
        return
    fi

    if [[ "$path" == "~/"* ]]; then
        shortened="~/"
        elements=("${elements[@]:1}")
    elif (( is_absolute )); then
        shortened="/"
    fi

    local num_elements=${#elements[@]}

    for ((i=1; i < num_elements; i++)); do
        shortened+="${elements[i][1]}/"
    done

    if (( num_elements > 0 )); then
        shortened+="${elements[-1]}"
    fi

    [[ "$shortened" == "/" ]] && echo "/" && return
    echo "${shortened}"
}

# update_prompt (precmd): build $PROMPT for the current PROMPT_STYLE (see styles.zsh).
update_prompt() {
    local symbol='@'
    local FGCOLOR='%{%B%F{red}%}'
    local BGCOLOR=''
    local ENDCOLOR='%{%b%f%k%}'
    local WHITE='%{%B%F{white}%}'
    local BLUE='%{%B%F{blue}%}'
    local RED='%{%B%F{red}%}'

    # root: skull symbol on a red background
    if [[ $EUID -eq 0 ]]; then
        symbol='󰚌'
        FGCOLOR='%{%B%F{white}%}'
        BGCOLOR='%{%K{#ff0000}%}'
    fi

    case $PROMPT_STYLE in
        detailed)
            local REPLY; _ipaddr_cached; local ipaddr=$REPLY
            PROMPT="${BGCOLOR}${FGCOLOR}${RED}%n${symbol}$ipaddr${WHITE}:${BLUE}%1~${WHITE}%(#.#.$)${ENDCOLOR} "
            ;;
        ipdir)
            local REPLY; _ipaddr_cached; local ipaddr=$REPLY
            PROMPT="${BGCOLOR}${RED}$ipaddr${WHITE}:${BLUE}%1~${RED}${WHITE}%(#.#.$)${ENDCOLOR} "
            ;;
        dir)
            PROMPT="${BGCOLOR}%d${WHITE}%(#.#.$)${ENDCOLOR} "
            ;;
        minimal)
            PROMPT="${BGCOLOR}${WHITE}%(#.#.$)${ENDCOLOR} "
            ;;
    esac
}

# get_next_prompt_style CURRENT forward|reverse: cycle ipdir -> dir -> minimal (+ detailed when enabled).
get_next_prompt_style() {
    local current="$1" direction="$2"
    if [[ "$ENABLE_DETAILED_PROMPT" == true ]]; then
        if [[ "$direction" == "forward" ]]; then
            case "$current" in
                detailed) echo "ipdir" ;;
                ipdir) echo "dir" ;;
                dir) echo "minimal" ;;
                *) echo "detailed" ;;
            esac
        else
            case "$current" in
                minimal) echo "dir" ;;
                dir) echo "ipdir" ;;
                ipdir) echo "detailed" ;;
                *) echo "minimal" ;;
            esac
        fi
    else
        if [[ "$direction" == "forward" ]]; then
            case "$current" in
                ipdir) echo "dir" ;;
                dir) echo "minimal" ;;
                detailed) echo "ipdir" ;;
                *) echo "ipdir" ;;
            esac
        else
            case "$current" in
                minimal) echo "dir" ;;
                dir) echo "ipdir" ;;
                detailed) echo "dir" ;;
                *) echo "minimal" ;;
            esac
        fi
    fi
}

# ── Prompt style keys ───────────────────────────────────────

# Ctrl+P cycles forward, Ctrl+Alt+P backwards.
toggle_prompt() {
    PROMPT_STYLE=$(get_next_prompt_style "$PROMPT_STYLE" "forward")
    update_prompt
    zle reset-prompt
}

zle -N toggle_prompt
bindkey '^P' toggle_prompt

toggle_prompt_reverse() {
    PROMPT_STYLE=$(get_next_prompt_style "$PROMPT_STYLE" "reverse")
    update_prompt
    zle reset-prompt
}

zle -N toggle_prompt_reverse
bindkey '^[^P' toggle_prompt_reverse

enable_detailed_prompt() {
    ENABLE_DETAILED_PROMPT=true
    echo "Detailed prompt enabled. Use Ctrl+P to cycle through all styles."
}

disable_detailed_prompt() {
    ENABLE_DETAILED_PROMPT=false
    if [[ "$PROMPT_STYLE" == "detailed" ]]; then
        PROMPT_STYLE="ipdir"
        update_prompt
        zle reset-prompt 2>/dev/null || true
    fi
    echo "Detailed prompt disabled. Cycling through: ipdir -> dir -> minimal"
}

# ── Transient prompt ────────────────────────────────────────

# After Enter, redraw the finished line with a bare "$ " so scrollback stays clean; Ctrl+D on an empty line exits.
zle-line-init() {
    emulate -L zsh
    [[ $CONTEXT == start ]] || return 0
    bindkey -e

    local ret
    while true; do
        zle .recursive-edit
        ret=$?
        [[ $ret == 0 && $KEYS == $'\4' ]] || break
        [[ -o ignore_eof ]] || exit 0
    done

    local saved_prompt=$PROMPT
    PROMPT="%(#.#.$) "
    zle .reset-prompt
    PROMPT=$saved_prompt

    (( ret )) && zle .send-break || zle .accept-line
    return ret
}
zle -N zle-line-init

autoload -Uz add-zsh-hook
add-zsh-hook precmd update_prompt
