#!/bin/sh
# Installs nmd, its rc.d script and D-Bus policy, and enables it.
set -e
REPO=$(cd "$(dirname "$0")" && pwd)
[ "$(id -u)" = 0 ] || { echo "run as root"; exit 1; }
pkg install -y python312 py312-dbus py312-pygobject
install -m 555 "$REPO/nmd" /usr/local/libexec/nmd
install -m 555 "$REPO/rc.d/nmd" /usr/local/etc/rc.d/nmd
install -d /usr/local/etc/dbus-1/system.d
install -m 644 "$REPO/dbus/org.freedesktop.NetworkManager.conf" /usr/local/etc/dbus-1/system.d/
dbus-send --system --type=method_call --dest=org.freedesktop.DBus / org.freedesktop.DBus.ReloadConfig
cp -p /etc/wpa_supplicant.conf /etc/wpa_supplicant.conf.bak-nmd 2>/dev/null || true
sysrc nmd_enable=YES
service nmd start
echo "nmd is running. Log out and back in to KDE, then add the Networks applet to the system tray if it is not there."
echo "Log: grep nmd /var/log/daemon.log"
