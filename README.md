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
- stays where you put it: only the network you picked is enabled, a lost link
  gets 25 s to come back before another known network is tried, and scanning
  never makes `wpa_supplicant` change networks (on FreeBSD such a move breaks
  the connection)
- Bluetooth tethering: a phone paired through
  [bluezd](https://github.com/b3nzobash/freebsd-bluezd) shows up as a device;
  connecting runs `btpand` and `dhclient`

**Status:** works for me every day, but it's a personal project, not
polished software. Don't expect everything to be perfect.

Supported: Wi-Fi (open, WPA-PSK, WPA3-SAE with a passphrase), Ethernet
status, Wi-Fi on/off and airplane mode, editing saved networks (SSID,
password, autoconnect).
Not supported: VPN, hotspot, IPv6 configuration, enterprise (802.1X) Wi-Fi,
mobile broadband.

Tested on FreeBSD 15.2, KDE Plasma 6.8, Intel AX211 Wi-Fi (iwx; earlier
iwlwifi).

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
switched off in the applet. The card is detected automatically (`iwlwifi0`,
`iwx0`, ...).

```sh
install -m 555 extras/iwlwifi_sleep /usr/local/etc/rc.d/
sysrc iwlwifi_sleep_enable=YES
```

## extras/wifi_driver: iwx first, iwlwifi as fallback

On FreeBSD 15 `if_iwlwifi` runs Linux's driver through LinuxKPI, and that
layer can deadlock in the kernel when wpa_supplicant moves to another access
point (for example between the 2.4 and 5 GHz networks of one router). Then
`dmesg` shows

```
iwlwifi0: lkpi_sta_scan_to_auth: no channel set for iv_bss ...
iwlwifi0: lkpi_iv_newstate: error 22 during state transition 0 (INIT) -> 2 (AUTH)
```

wpa_supplicant logs `Reject scan trigger since one is already pending` every
second, and `ifconfig wlan0 down` hangs for good. Nothing short of a reboot
brings Wi-Fi back. nmd detects this, gives up the connection and logs
"only a reboot helps" instead of poking the interface (that would leave
processes stuck in the kernel, which can hang shutdown).

The native `if_iwx` driver (AX200/AX201/AX210/AX211) does not use LinuxKPI,
so this deadlock cannot happen there. `wifi_driver` loads the drivers in order at boot and keeps
the first one that gives a Wi-Fi device; if a driver attaches but no Wi-Fi
appears (e.g. no firmware), the card is handed to the next one.

```sh
install -m 555 extras/wifi_driver /usr/local/etc/rc.d/
sysrc wifi_driver_enable=YES
sysrc wifi_driver_order="iwx iwlwifi"            # "iwlwifi iwx" to prefer iwlwifi
sysrc devmatch_blocklist+=" if_iwx if_iwlwifi"   # let wifi_driver load them
sysrc wlans_iwx0="wlan0" wlans_iwlwifi0="wlan0"
```

The chosen driver is logged (tag `wifi_driver`) and written to
`/var/run/wifi_driver`. To go back to iwlwifi only, set
`wifi_driver_order="iwlwifi"` and reboot.

## extras/if_iwx: patches for the driver

For FreeBSD 15.2, `sudo sh extras/if_iwx/rebuild.sh`:

- the signal looked up to 27 dB weaker than it is (-85 instead of -58 dBm)
- after a firmware crash the driver restarted the card once a second forever;
  only a reboot helped
- the access point was never told when we left, so it kept the old session and
  the next connection failed at first: 13-20 s instead of about 1 s
- packets were written to queues that were already removed

## Tests

They run on a private bus with a simulated `wpa_supplicant` or phone:

```sh
dbus-run-session -- python3.12 -I tests/wifi.py nmd
dbus-run-session -- python3.12 -I tests/tethering.py nmd
```

## See also

[freebsd-bluezd](https://github.com/b3nzobash/freebsd-bluezd): the same idea for Bluetooth (KDE's
Bluedevil applet).

## Credits and license

`nmd` and the scripts were written for this project: BSD-2-Clause (see
`LICENSE`). `nmd` implements the D-Bus interfaces of NetworkManager, but
contains none of its code. Except:

- `modemmanager/`: unmodified ModemManager 1.22.0 headers under their own
  licenses (GPL-2.0-or-later or LGPL-2.1-or-later, as stated at the top of each
  file).
- `extras/if_iwx/if_iwx.diff` changes FreeBSD's `if_iwx.c`, which comes from
  OpenBSD, and stays under the licenses of that file (ISC and, for the parts
  from Intel's iwlwifi, BSD-3-Clause). Its authors: The FreeBSD Foundation,
  Future Crew LLC, genua gmbh, Fixup Software Ltd., Stefan Sperling, Damien
  Bergamini, Intel; see the file for the full list.

Not included, but used at run time: plasma-nm and NetworkManagerQt by the KDE
community, and `wpa_supplicant`, `btpand`, `dhclient` of FreeBSD.
