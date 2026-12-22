#!/bin/sh
# Builds networkmanager-qt, modemmanager-qt and plasma-nm for FreeBSD and
# installs them to /usr/local. Run as root from the repository directory.
#
# The KDE versions must match what you have installed. By default they are
# taken from pkg; override with KF_VER=6.32.0 PLASMA_VER=6.8.3 sh build-plasma-nm.sh
set -e
REPO=$(cd "$(dirname "$0")" && pwd)
WORK=${WORK:-/tmp/nmd-build}
KF_VER=${KF_VER:-$(pkg query %v kf6-kcoreaddons | sed 's/_.*//')}
PLASMA_VER=${PLASMA_VER:-$(pkg query %v plasma6-plasma-workspace | sed 's/_.*//')}
KF_SHORT=${KF_VER%.*}
JOBS=${JOBS:-$(sysctl -n hw.ncpu)}

echo "KDE Frameworks $KF_VER, Plasma $PLASMA_VER, work dir $WORK"
pkg install -y cmake ninja pkgconf networkmanager-shim kf6-extra-cmake-modules

# 1. ModemManager headers (no ModemManager on FreeBSD, ModemManagerQt only needs the API headers)
install -d /usr/local/include/ModemManager /usr/local/libdata/pkgconfig
install -m 644 "$REPO"/modemmanager/include/ModemManager/*.h /usr/local/include/ModemManager/
install -m 644 "$REPO"/modemmanager/ModemManager.pc /usr/local/libdata/pkgconfig/

# 2. libnm symbols missing from networkmanager-shim
make -C "$REPO/libnm-stub" install clean

mkdir -p "$WORK"; cd "$WORK"
fetch_kde() { [ -f "$2" ] || fetch "https://download.kde.org/stable/$1/$2"; tar xf "$2"; }

build() {   # dir, extra cmake args...
	d=$1; shift
	rm -rf "$d/build"   # stale CMake cache keeps old pkg-config results
	cmake -S "$d" -B "$d/build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
	    -DCMAKE_INSTALL_PREFIX=/usr/local -DBUILD_TESTING=OFF \
	    -DKF_IGNORE_PLATFORM_CHECK=ON "$@"
	idprio 31 ninja -C "$d/build" -j "$JOBS"
	ninja -C "$d/build" install
}

# 3. NetworkManagerQt and ModemManagerQt
fetch_kde frameworks/$KF_SHORT networkmanager-qt-$KF_VER.tar.xz
fetch_kde frameworks/$KF_SHORT modemmanager-qt-$KF_VER.tar.xz
build networkmanager-qt-$KF_VER
build modemmanager-qt-$KF_VER

# 4. plasma-nm (the applet and the System Settings module)
fetch_kde plasma/$PLASMA_VER plasma-nm-$PLASMA_VER.tar.xz
L="-Wl,--no-as-needed -L/usr/local/lib -lnmstub"
build plasma-nm-$PLASMA_VER -DBUILD_OPENCONNECT=OFF \
    -DCMAKE_EXE_LINKER_FLAGS="$L" -DCMAKE_SHARED_LINKER_FLAGS="$L" -DCMAKE_MODULE_LINKER_FLAGS="$L"
ldconfig -m /usr/local/lib
echo "Done. Now run: sh install.sh"
