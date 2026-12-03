# Prompt setup
setopt prompt_subst

# Function to shorten path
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

# Update your update_prompt function
update_prompt() {
    # Determine symbol & prompt based on user
    local symbol='@'
    local FGCOLOR='%{%B%F{red}%}'
    local BGCOLOR='' #'%{%B%K{white}%}'
    local ENDCOLOR='%{%b%f%k%}'
    
    local WHITE='%{%B%F{white}%}'
    local BLUE='%{%B%F{blue}%}'
    local RED='%{%B%F{red}%}'

    # ROOT INDICATOR
    if [[ $EUID -eq 0 ]]; then
        symbol='󰚌'
        FGCOLOR='%{%B%F{white}%}'
        BGCOLOR='%{%K{#ff0000}%}'
        ENDCOLOR='%{%b%f%k%}'
    fi

    case $PROMPT_STYLE in
        server)
            # two lines, Parrot style (server.zsh)
            _srv_build_prompt
            ;;
        detailed)
            local REPLY; _ipaddr_cached; local ipaddr=$REPLY
            #PROMPT="${BGCOLOR}${FGCOLOR}[%n${symbol}$ipaddr:%~]%(#.#.$)${ENDCOLOR} "
            PROMPT="${BGCOLOR}${FGCOLOR}${RED}%n${symbol}$ipaddr${WHITE}:${BLUE}%1~${WHITE}%(#.#.$)${ENDCOLOR} "
            ;;
        ipdir)
            local REPLY; _ipaddr_cached; local ipaddr=$REPLY
            #PROMPT="${BGCOLOR}${FGCOLOR}[$ipaddr:%~]%(#.#.$)${ENDCOLOR} "
            PROMPT="${BGCOLOR}${RED}$ipaddr${WHITE}:${BLUE}%1~${RED}${WHITE}%(#.#.$)${ENDCOLOR} "
            ;;
        dir)
            #PROMPT="${BGCOLOR}${FGCOLOR}[%~]%(#.#.$)${ENDCOLOR} "
            PROMPT="${BGCOLOR}%d${WHITE}%(#.#.$)${ENDCOLOR} "
            ;;
        minimal)
            #PROMPT="${BGCOLOR}${FGCOLOR}%(#.#.$)${ENDCOLOR} "
            PROMPT="${BGCOLOR}${WHITE}%(#.#.$)${ENDCOLOR} "
            ;;
    esac
}

# Function to get next prompt style in sequence
get_next_prompt_style() {
    # Cycle order; "detailed" is only included when ENABLE_DETAILED_PROMPT=true.
    local -a styles=(server ipdir dir minimal)
    [[ "$ENABLE_DETAILED_PROMPT" == true ]] && styles=(server detailed ipdir dir minimal)
    local -i i=${styles[(Ie)$1]} n=${#styles}
    if (( i == 0 )); then
        [[ "$2" == forward ]] && echo ${styles[1]} || echo ${styles[-1]}
    elif [[ "$2" == forward ]]; then
        echo ${styles[i % n + 1]}
    else
        echo ${styles[(i + n - 2) % n + 1]}
    fi
}

# Toggle prompt styles forward
toggle_prompt() {
    PROMPT_STYLE=$(get_next_prompt_style "$PROMPT_STYLE" "forward")
    update_prompt
    zle reset-prompt
}

zle -N toggle_prompt
bindkey '^P' toggle_prompt

# Toggle prompt styles in reverse order
toggle_prompt_reverse() {
    PROMPT_STYLE=$(get_next_prompt_style "$PROMPT_STYLE" "reverse")
    update_prompt
    zle reset-prompt
}

zle -N toggle_prompt_reverse
bindkey '^[^P' toggle_prompt_reverse

# Convenience functions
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
    echo "Detailed prompt disabled. Cycling through: server -> ipdir -> dir -> minimal"
}

# Transient Prompt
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
    if [[ $PROMPT_STYLE == server ]]; then
        local d=${PWD/#$HOME/\~}
        PROMPT="%{%B%F{blue}%}${d//\%/%%}%{%b%f%} %(#.#.$) "
    else
        PROMPT="%(#.#.$) "
    fi
    zle .reset-prompt
    PROMPT=$saved_prompt

    (( ret )) && zle .send-break || zle .accept-line
    return ret
}
zle -N zle-line-init

# Final prompt setup
autoload -Uz add-zsh-hook
add-zsh-hook precmd update_prompt
