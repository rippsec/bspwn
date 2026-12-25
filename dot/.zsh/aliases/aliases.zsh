# ── Aliases ─────────────────────────────────────────────────
# Loaded before functions/ and pentest/, so their bodies get these expanded (rm -Iv, cat=batcat).
# Colour aliases (grep, diff, ip, dir) live in theme.zsh, loaded last.

# --- Navigation ---
alias ls='lsd -v --icon never --group-directories-first'
alias l='ls -1v'
alias la='ls -a1'
alias ll='ls -lh'
alias lla='ls -lha'
alias lra='ls -lRa'
alias lt='ls -1t'
alias lv='\ls -v1 '    # trailing space: the next word is alias-expanded too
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
alias grepi='grep -i'
alias igrep='grep -i'
alias acs='apt-cache search'
alias cal='ncal -bwyM'
alias python='python -W "ignore"'
alias tra='trans --brief'
alias torwho='whois -h torwhois.com'
alias verse="verse | tr -s ' '| tr -d '' | sed 's/^ //'"
alias bspwmrc='. ~/.config/bspwm/bspwmrc'
alias alafont='~/.bspwn/scripts/alacritty-font.py'   # alacritty font picker (live preview)
alias nv='nvim'

# --- Media & GUI apps ---
alias yp3="yt-dlp -x --audio-format mp3 --audio-quality 128K --output '%(title)s.%(ext)s'"
alias yp4="yt-dlp --format mp4 --output '%(title)s.%(ext)s'"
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
