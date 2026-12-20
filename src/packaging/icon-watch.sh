#!/bin/sh
# Linux iCloud Hub: small background helper that keeps the app icon (dock, app grid) in step with the
# system light/dark theme, also while the hub is closed. It does nothing else and does not start the hub.
DARK=/usr/share/linux-icloud-hub/icons/io.github.jaro.LinuxIcloudHub-dark.svg
[ -f "$DARK" ] || exit 0
DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps"
NAME=io.github.jaro.LinuxIcloudHub

is_dark() {
    # color-scheme first; gtk-theme only when color-scheme says nothing
    case "$(gsettings get org.gnome.desktop.interface color-scheme 2>/dev/null)" in
        *prefer-dark*) return 0 ;;
        *prefer-light*) return 1 ;;
    esac
    case "$(gsettings get org.gnome.desktop.interface gtk-theme 2>/dev/null)" in *-dark*|*-Dark*) return 0 ;; esac
    return 1
}

apply() {
    if is_dark; then
        mkdir -p "$DIR"
        cmp -s "$DARK" "$DIR/$NAME.svg" 2>/dev/null || cp "$DARK" "$DIR/$NAME.svg"
    else
        rm -f "$DIR/$NAME.svg"     # the light icon of the package is used
    fi
    touch "$DIR" "$DIR/.." "$DIR/../.." 2>/dev/null || true   # make the shell re-read the icon theme
}

[ ! -x /usr/bin/linux-icloud-hub ] && { rm -f "$DIR/$NAME.svg"; exit 0; }   # hub uninstalled
apply
gsettings monitor org.gnome.desktop.interface 2>/dev/null | while read -r line; do
    case "$line" in *color-scheme*|*gtk-theme*) apply ;; esac
done
