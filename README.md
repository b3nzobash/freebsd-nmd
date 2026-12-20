# nmd: KDE's network applet on FreeBSD

`nmd` is a small daemon that implements the NetworkManager D-Bus API
(`org.freedesktop.NetworkManager`) on top of FreeBSD's own tools. With it,
KDE Plasma's network applet (plasma-nm) and the Wi-Fi page in System Settings
work on FreeBSD without changes.

NetworkManager itself is Linux-only. plasma-nm doesn't touch Wi-Fi directly,
it only talks to NetworkManager over D-Bus, so `nmd` answers in its place:

- Wi-Fi: talks to `wpa_supplicant` through its control socket (scan,
  connect, add/remove networks)
- saved networks: kept in `/etc/wpa_supplicant.conf`, edited in place (other
  entries are left as they are)
- addresses and routes: `ifconfig` / `netstat`; DHCP stays with `dhclient`
  as usual
- wrong or missing password: asks through the applet's password dialog

**Status:** works for me every day, but it's a personal project, not
polished software. Don't expect everything to be perfect.

Supported: Wi-Fi (open, WPA-PSK, WPA3-SAE with a passphrase), Ethernet
status, Wi-Fi on/off and airplane mode, editing saved networks (SSID,
password, autoconnect).
Not supported: VPN, hotspot, IPv6 configuration, enterprise (802.1X) Wi-Fi,
mobile broadband.

Tested on FreeBSD 15.1, KDE Plasma 6.8, Intel AX201 Wi-Fi (iwlwifi).

## Requirements

- Wi-Fi already set up the usual FreeBSD way (`wlans_iwlwifi0="wlan0"`,
  `ifconfig_wlan0="WPA SYNCDHCP"` in rc.conf), so `wpa_supplicant` runs with
  a control socket in `/var/run/wpa_supplicant`
- `ctrl_interface=/var/run/wpa_supplicant` in `/etc/wpa_supplicant.conf`
- KDE Plasma 6 from pkg

## Install

FreeBSD packages don't include plasma-nm, so it has to be built from source
(about 10-20 minutes):

```sh
git clone https://github.com/b3nzobash/freebsd-nmd && cd freebsd-nmd
sudo sh build-plasma-nm.sh   # networkmanager-qt, modemmanager-qt, plasma-nm
sudo sh install.sh           # nmd + rc.d + D-Bus policy, enables and starts it
```

Then log out and back in. If the applet isn't in the tray, right-click the
tray, choose "Configure System Tray" and enable "Networks".

Members of the `wheel` group can control the network (see
`dbus/org.freedesktop.NetworkManager.conf`).

What `build-plasma-nm.sh` does, if you want to do it by hand:

1. installs the ModemManager API headers from `modemmanager/` (ModemManagerQt
   needs only the headers; they are unmodified copies from ModemManager 1.22.0, see License below)
2. builds `libnm-stub/libnmstub.so.0`: the few libnm functions plasma-nm links
   against that `networkmanager-shim` doesn't have (VPN import and similar,
   they just return "not supported")
3. builds networkmanager-qt and modemmanager-qt with
   `-DKF_IGNORE_PLATFORM_CHECK=ON`
4. builds plasma-nm with `-DBUILD_OPENCONNECT=OFF` and linked with `-lnmstub`

## Debugging

```sh
grep nmd /var/log/daemon.log
service nmd stop; /usr/local/libexec/nmd -d     # run in the foreground with debug output
```

You can test it without touching the real system on a private bus:
`dbus-run-session -- /usr/local/libexec/nmd -d --session`.

## extras/iwlwifi_sleep

An rc.d script for Intel Wi-Fi cards that die after suspend/resume
("Queue 2 is stuck", firmware SYSASSERT). Before sleep it detaches the card,
after resume it attaches it again and brings `wlan0` back. It honours Wi-Fi
switched off in the applet.

```sh
install -m 555 extras/iwlwifi_sleep /usr/local/etc/rc.d/
sysrc iwlwifi_sleep_enable=YES
sysrc iwlwifi_sleep_pci="pci0:0:20:3"   # your card: pciconf -l | grep iwlwifi
```

## See also

[freebsd-bluezd](https://github.com/b3nzobash/freebsd-bluezd): the same idea for Bluetooth (KDE's
Bluedevil applet).

## License

BSD-2-Clause (see `LICENSE`), except `modemmanager/`: those are unmodified
ModemManager 1.22.0 headers under their own licenses (GPL-2.0-or-later or
LGPL-2.1-or-later, as stated at the top of each file).
