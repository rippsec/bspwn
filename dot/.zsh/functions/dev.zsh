# ── Dev & package helpers ───────────────────────────────────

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
