# ── App launchers & environment switches ────────────────────

zat()   { zathura "$@" &! }
atril() { command atril "$@" &! }

rsp() { sudo rsync -rhazc --info=progress2 $@ }

# Copy the resolved path to the clipboard (prints nothing).
realpath() { command realpath "$@" | xsel -b }

w32() { export WINEARCH=win32 WINEPREFIX=~/.wine32 }
w64() { export WINEARCH=win64 WINEPREFIX=~/.wine }

# _java_use VERSION: switch the system JDK.
_java_use() {
    echo "switching to java $1..."
    sudo update-java-alternatives -s java-1.$1.0-openjdk-amd64
    export PATH=$PATH:$JAVA_HOME
    java --version
}
java11() { _java_use 11 }
java17() { _java_use 17 }
