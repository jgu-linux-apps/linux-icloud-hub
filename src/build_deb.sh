#!/bin/bash
# Builds dist/linux-icloud-hub_<version>_all.deb
set -euo pipefail
cd "$(dirname "$0")"
VER=$(python3 -c "import re;print(re.search(r'VERSION = \"(.+?)\"', open('linux_icloud_hub/__init__.py').read()).group(1))")
ID=io.github.jaro.LinuxIcloudHub
B=build/deb
rm -rf build && mkdir -p $B/DEBIAN dist
install -Dm755 packaging/linux-icloud-hub $B/usr/bin/linux-icloud-hub
mkdir -p $B/usr/lib/linux-icloud-hub/linux_icloud_hub
for f in linux_icloud_hub/*.py; do install -m644 "$f" $B/usr/lib/linux-icloud-hub/linux_icloud_hub/; done
# release entry point without the developer test hook
cat > $B/usr/lib/linux-icloud-hub/linux_icloud_hub/__main__.py <<'PY'
import sys


def main():
    from .app import App
    return App().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
PY
install -Dm644 packaging/$ID.desktop $B/usr/share/applications/$ID.desktop
install -Dm644 packaging/$ID.metainfo.xml $B/usr/share/metainfo/$ID.metainfo.xml
install -Dm644 data/icons/$ID.svg $B/usr/share/icons/hicolor/scalable/apps/$ID.svg
install -Dm644 data/icons/$ID-dark.svg $B/usr/share/icons/hicolor/scalable/apps/$ID-dark.svg
for s in 16 24 32 48 64 128 256 512; do
  mkdir -p $B/usr/share/icons/hicolor/${s}x${s}/apps
  rsvg-convert -w $s -h $s data/icons/$ID.svg -o $B/usr/share/icons/hicolor/${s}x${s}/apps/$ID.png
  rsvg-convert -w $s -h $s data/icons/$ID-dark.svg -o $B/usr/share/icons/hicolor/${s}x${s}/apps/$ID-dark.png
done
mkdir -p $B/usr/share/linux-icloud-hub/icons
install -m755 packaging/icon-watch.sh $B/usr/share/linux-icloud-hub/icon-watch.sh
install -m644 data/icons/linux-icloud-hub-panel*.svg data/icons/$ID.svg data/icons/$ID-dark.svg $B/usr/share/linux-icloud-hub/icons/
# GNOME Shell extension: the desktop widget (only reads the snapshot the hub writes)
WUUID=linux-icloud-hub-widget@jgu
WDIR=$B/usr/share/gnome-shell/extensions/$WUUID
install -d $WDIR/lib $WDIR/schemas
install -m644 widget-extension/extension.js widget-extension/stylesheet.css $WDIR/
install -m644 widget-extension/lib/*.js $WDIR/lib/
install -m644 widget-extension/schemas/*.gschema.xml $WDIR/schemas/
sed "s/\"version-name\": \"[^\"]*\"/\"version-name\": \"$VER\"/" widget-extension/metadata.json > $WDIR/metadata.json
chmod 644 $WDIR/metadata.json
glib-compile-schemas $WDIR/schemas && chmod 644 $WDIR/schemas/gschemas.compiled
install -Dm644 LICENSE $B/usr/share/doc/linux-icloud-hub/copyright
install -Dm644 README.md $B/usr/share/doc/linux-icloud-hub/README.md
SIZE=$(du -sk $B/usr | cut -f1)
cat > $B/DEBIAN/control <<CTL
Package: linux-icloud-hub
Version: $VER
Section: utils
Priority: optional
Architecture: all
Installed-Size: $SIZE
Depends: python3 (>= 3.10), python3-gi (>= 3.42), gir1.2-gtk-4.0, gir1.2-adw-1 (>= 1.5), python3-icalendar, python3-dateutil, policykit-1 | polkitd, libglib2.0-bin, librsvg2-common
Recommends: gnome-shell-extension-appindicator
Replaces: linux-icloud-all-in-one
Conflicts: linux-icloud-all-in-one
Maintainer: JGu <noreply@localhost>
Homepage: https://github.com/jgu-linux-apps/linux-icloud-hub
Description: One hub for the iCloud and Apple apps of JGu Linux Apps
 Linux iCloud Hub is a GTK 4 / libadwaita hub for the iCloud and
 Apple apps of the JGu Linux Apps series (Mail, Calendar, Photos,
 iMessage, iPhone Calls, Apple Music).
 .
 Features: a Today dashboard filled from the apps' local data, one tray
 icon with counters, a search across mail, contacts, events, messages and
 music, and installing or updating every app from its latest GitHub
 release. Light/dark Aurora theme with matching icons, and an optional
 desktop widget (a GNOME Shell extension) with Mail and Calendar.
CTL
cat > $B/DEBIAN/postinst <<'SH'
#!/bin/sh
set -e
if [ "$1" = "configure" ]; then
    command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -qtf /usr/share/icons/hicolor || true
    command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q /usr/share/applications || true
fi
exit 0
SH
cat > $B/DEBIAN/postrm <<'SH'
#!/bin/sh
set -e
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -qtf /usr/share/icons/hicolor || true
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q /usr/share/applications || true
exit 0
SH
chmod 755 $B/DEBIAN/postinst $B/DEBIAN/postrm
find $B -type d -exec chmod 755 {} +
dpkg-deb --root-owner-group -Zxz --build $B dist/linux-icloud-hub_${VER}_all.deb
echo "built dist/linux-icloud-hub_${VER}_all.deb"
