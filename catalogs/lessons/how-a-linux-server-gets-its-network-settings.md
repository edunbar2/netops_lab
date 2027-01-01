# How a Linux server gets its network settings

Reading time: 3 minutes

When a new Red Hat Enterprise Linux (RHEL) 9 server boots, it needs the same core facts as any other computer on the network: an IP address with its prefix length (the number after the slash, such as `/24`), a default gateway, and a DNS server for turning names into addresses.

Think of each network card on the server like an office phone jack built into the wall, paired with a stack of preset cards that hold its settings.

First, Linux gives each network **interface** a **predictable name** based on where the hardware sits, instead of older names like `eth0` that could shift after hardware changes. You might see names such as `eno1` (built onto the motherboard), `ens3` (a slot), or `enp1s0` (a PCI path, or slot address on the hardware bus). In RHEL 9, the background service **NetworkManager** looks after those jacks and their settings, and engineers commonly work with it through a tool called `nmcli`.

NetworkManager splits the world into two parts:

- **Device:** the actual network interface, like `ens3` (the wall jack itself).
- **Connection profile:** a saved set of network settings stored on disk (a preset card). One device can have several profiles saved, though only one profile is active on it at a time.

Each profile chooses how the server gets its settings:

- **Static (manual):** you write an IP address with prefix length (such as `192.0.2.10/24`), a **default gateway** (`192.0.2.1`), and a **DNS server** (`192.0.2.53`) directly into the profile. Servers usually use static settings so their address never shifts.
- **DHCP (automatic):** the server asks a DHCP server on the local network to lease those same settings automatically.

```networks
title: How a RHEL 9 server applies a saved profile
Saved profile | Address 192.0.2.10/24 | Gateway 192.0.2.1 | DNS 192.0.2.53
Active device ens3 | Receives live address and gateway when the profile activates
File /etc/resolv.conf | Written by NetworkManager from the active DNS setting
caption: Changing the saved profile only affects the running server once the connection activates again.
```

Editing a connection profile updates the card on disk, not the live jack. The new settings take effect when you **activate** the connection again. Because the profile lives on disk (and usually starts automatically at boot), those settings remain after a restart.

When an application looks up a name like `web.example`, Linux reads **`/etc/resolv.conf`** to learn which DNS server to ask. By default on RHEL 9, NetworkManager automatically generates `/etc/resolv.conf` from the active connection’s DNS settings. That means you change DNS inside the connection profile; if you edit `/etc/resolv.conf` by hand instead, NetworkManager will overwrite your edit later.

## Words to know

- **Interface (device):** the physical or virtual network card that connects Linux to a network.
- **Predictable interface name:** a stable name like `ens3` or `enp1s0` tied to hardware location.
- **NetworkManager:** the RHEL 9 service that manages network devices, profiles, and DNS.
- **Connection profile:** a saved configuration stored on disk and applied to a device.
- **DHCP:** a service that hands out an address, prefix, gateway, and DNS automatically.
- **`/etc/resolv.conf`:** the file Linux reads to find which DNS servers to query.

## Check yourself

### What is the difference between a device and a connection profile in NetworkManager?

- [ ] A device holds DNS settings while a profile holds the cable speed
- [x] A device is the network interface itself, while a connection profile is a saved set of settings applied to it
- [ ] A device is only used for DHCP, while a profile is only used for static addresses

The device is the physical or virtual card, such as ens3. A connection profile holds saved settings like the IP address, gateway, and DNS, and only one profile is active on a device at a time.

### You change a RHEL 9 server’s saved connection profile to a new static IP address. When does the running server start using that address?

- [ ] Only after you manually replace /etc/resolv.conf
- [ ] Immediately while the file changes, even if the connection is never reloaded
- [x] When the connection is activated again so the live device loads the updated profile

Editing a profile updates the configuration saved on disk. The running interface picks up the change when the connection is activated again, and keeps it across restarts.

### What happens if you leave a server with a static profile and restart it?

- [x] The settings stay in place because the profile is saved on disk
- [ ] The server forgets its address and switches back to DHCP
- [ ] NetworkManager deletes the profile on every reboot

Connection profiles are stored on disk so they survive restarts, unlike temporary live-only edits.

### Why should you normally update DNS in the NetworkManager profile instead of editing /etc/resolv.conf directly on RHEL 9?

- [ ] Linux ignores /etc/resolv.conf during name lookups
- [ ] /etc/resolv.conf only stores the default gateway
- [x] NetworkManager writes /etc/resolv.conf from active profiles by default and overwrites manual edits

By default on RHEL 9, NetworkManager manages /etc/resolv.conf automatically based on the active connection’s DNS settings, so updating the profile keeps DNS consistent.
