#!/bin/sh
# Applies if_iwx.diff to /usr/src, rebuilds the Wi-Fi driver and installs it.
# Run as root; the original stays as /boot/kernel/if_iwx.ko.stock.  Run it
# again after freebsd-update.
# For a trial run as a normal user: SRC=<copy of the sources> DESTDIR=<empty dir>
set -e
REPO=$(cd "$(dirname "$0")" && pwd)
SRC=${SRC:-/usr/src}
[ -n "$DESTDIR" ] || [ "$(id -u)" = 0 ] || { echo "run as root"; exit 1; }
[ -f "$SRC/sys/dev/iwx/if_iwx.c" ] || { echo "no $SRC"; exit 1; }
cd "$SRC"
if patch -N -C -s -f -p1 < "$REPO/if_iwx.diff" >/dev/null 2>&1; then
	patch -N -s -f -p1 < "$REPO/if_iwx.diff"
elif patch -R -C -s -f -p1 < "$REPO/if_iwx.diff" >/dev/null 2>&1; then
	echo "the patch is applied already"
else
	echo "The patch does not apply to $SRC: it was made for FreeBSD 15.2"
	exit 1
fi
O=$(mktemp -d /var/tmp/if_iwx.XXXXXX)
trap 'rm -rf "$O"' EXIT
cp -R sys "$O/sys"
chmod -R u+w "$O/sys"
find "$O/sys/modules/iwx" \( -name '.depend*' -o -name '*.o' -o -name '*.ko*' \) -delete
(cd "$O/sys/amd64/conf" && config -d "$O/opt" GENERIC > /dev/null)
cd "$O/sys/modules/iwx"
make SRCTOP="$O" SYSDIR="$O/sys" KERNBUILDDIR="$O/opt" MODULE_TIED=1 DEBUG_FLAGS= > log 2>&1 || { tail -20 log; exit 1; }
K=$DESTDIR/boot/kernel
mkdir -p "$K"
[ ! -e "$K/if_iwx.ko" ] || [ -e "$K/if_iwx.ko.stock" ] || cp -p "$K/if_iwx.ko" "$K/if_iwx.ko.stock"
install -m 555 if_iwx.ko "$K/"
[ -n "$DESTDIR" ] || kldxref /boot/kernel
echo "Done. Reboot."
