# How firewalld uses zones

Reading time: 3 minutes

A network server rarely treats every incoming connection with the same level of trust. Traffic arriving from a locked-down office network deserves different rules than traffic arriving from the open internet. On Red Hat Enterprise Linux (RHEL) 9, **`firewalld`** is the dynamic firewall front end that manages those rules cleanly while translating them into packet filters enforced by **`nftables`** in the Linux kernel.

Think of `firewalld` like a building’s security desk using color-coded visitor passes. Each pass color represents a **zone**, which is a named trust level holding a set of allowed traffic rules. RHEL 9 includes several built-in zones for common situations:

- **`public`:** cautious by default for untrusted networks, blocking most incoming traffic except selected services like SSH.
- **`internal`:** meant for private internal networks with higher peer trust, while still choosing which services to allow.
- **`trusted`:** accepts all incoming connections.
- **`drop`:** silently discards unsolicited incoming packets without replying.

When a packet arrives, the security desk decides which pass color applies by checking two bindings in a strict order:

1. **Source match first:** if the packet’s source IP address or block of addresses (a subnet, such as `198.51.100.0/24`) is bound to a zone, that zone handles the packet.
2. **Interface match second:** if no source matches, `firewalld` uses the zone assigned to the incoming network interface (such as `ens3`, the server’s first network card). If neither matches, it falls back to the default zone, usually `public`.

```networks
title: How firewalld picks a zone for an incoming packet
1. Source binding | Checked first | 198.51.100.0/24 | Assigned to internal zone
2. Interface binding | Checked second | Device ens3 | Assigned to public zone
3. Default zone | Fallback if unmatched | Usually public | Allows only listed rules
caption: Source-matched zones are evaluated before interface-bound zones.
```

Inside a zone, you open access in three main ways. A **service** (like `http` or `ssh`) is a named bundle of ports and protocols, much like a pre-approved errand pass that is easy to read and audit. Opening a **raw port** (like `8080/tcp`) works when a custom application has no predefined service name. When a whole-zone service is too broad, a **rich rule** adds fine-grained conditions: for example, permitting SSH only from one management subnet (`192.0.2.0/24`), explicitly rejecting a single client, or logging matched packets.

Finally, `firewalld` keeps two separate configurations, like sticky notes on the security desk versus the permanent rule binder:

- **Runtime configuration:** lives in memory and applies immediately to live traffic, but vanishes on a firewall reload or server reboot.
- **Permanent configuration:** saved to disk and survives reboots, taking effect after `firewalld` reloads or the server restarts.

## Words to know

- **`firewalld`:** RHEL 9’s dynamic firewall front end built on `nftables`.
- **`nftables`:** the Linux kernel packet-filtering framework enforcing `firewalld` rules.
- **Zone:** a named trust level (`public`, `internal`, `trusted`, or `drop`) holding traffic rules.
- **Service:** a named bundle of ports and protocols, such as `http` or `ssh`.
- **Rich rule:** a detailed rule adding conditions like a source subnet, logging, or reject.
- **Runtime vs. permanent:** runtime applies immediately until reload or reboot; permanent saves to disk for reload or boot.

## Check yourself

### A packet from 198.51.100.25 arrives on interface ens3. Subnet 198.51.100.0/24 is bound to the internal zone, while interface ens3 is bound to the public zone. Which zone evaluates the packet?

- [x] The internal zone, because source-matched zones are evaluated before interface-bound zones
- [ ] The public zone, because physical network interfaces always take priority over IP subnets
- [ ] Both zones at the same time, allowing traffic if either zone permits it

Firewalld checks source address bindings before interface bindings. Because 198.51.100.25 matches the subnet bound to internal, the internal zone handles the packet.

### When is a rich rule the right choice instead of adding a standard service to a zone?

- [ ] When you want a change to survive a server reboot
- [x] When you need finer conditions, such as allowing SSH only from one subnet or rejecting a specific host
- [ ] When you want to replace nftables with a different Linux kernel

Adding a standard service opens that service to every client in the zone. A rich rule lets you add narrower criteria like a source address, logging, or a targeted reject.

### You allow HTTP in a zone as a runtime-only change, confirm web traffic works, and then reload firewalld without saving the change permanently. What happens?

- [ ] The HTTP rule stays active because it already passed live traffic
- [ ] Firewalld automatically copies runtime changes to disk during a reload
- [x] The HTTP rule disappears because runtime-only changes are lost on reload or reboot

Runtime rules exist only in memory. Reloading firewalld replaces the live rule set with the permanent configuration stored on disk.

### You add a new rule only to firewalld’s permanent configuration. When does the live firewall begin enforcing it?

- [ ] Immediately as soon as the permanent command finishes
- [x] After firewalld reloads its configuration or the server reboots
- [ ] Only after you switch the interface to the trusted zone

Permanent changes update the files on disk without altering the live rules right away. They take effect once firewalld reloads or the system boots.
