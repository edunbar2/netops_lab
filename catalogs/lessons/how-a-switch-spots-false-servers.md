# How a switch spots false servers

Reading time: 3 minutes

Even when an access port allows only one PC, someone at a desk can still impersonate key network services. A laptop can run a rogue Dynamic Host Configuration Protocol (DHCP) server handing out a fake gateway, or send forged Address Resolution Protocol (ARP) replies claiming the router’s IP so office traffic detours through it.

Think of a protected switch like a building guard with an official sign-in ledger. Only the front desk may issue visitor badges, and anyone walking down the hall claiming a name and room gets checked against that ledger.

The first defense is **DHCP snooping**. When active, the switch divides ports into two roles:

- **Untrusted ports:** every port starts untrusted by default. Client requests (`DHCPDISCOVER`, `DHCPREQUEST`) pass, yet server replies (`DHCPOFFER`, `DHCPACK`, `DHCPNAK`) are dropped, stopping rogue DHCP servers at desks.
- **Trusted ports:** uplinks leading toward the real DHCP server or upstream switches. Server replies arrive here. Forgetting to trust an uplink blocks legitimate offers so clients get no IP address.

One detail trips up beginners often: DHCP snooping must be enabled in two places, globally on the switch and for each protected **VLAN**. Turning it on globally without listing VLAN 10 leaves VLAN 10 unprotected.

As valid leases complete on untrusted ports, the switch records each host’s **MAC address**, leased **IP address**, **VLAN**, **port**, and lease expiration time in its **DHCP snooping binding table** (the official sign-in ledger). Because the switch watched the real DHCP server approve that lease, it knows exactly which device belongs on each desk jack.

That ledger powers the second defense: **Dynamic ARP Inspection (DAI)**. Normally, switches trust any ARP packet, making **ARP spoofing** (man-in-the-middle interception) easy. With DAI enabled on a VLAN, the switch inspects every ARP packet arriving on an **untrusted port** and verifies its sender MAC and IP against the binding table (or a static ARP access list for static hosts). Matches pass; forged claims are dropped and logged.

```networks
title: DHCP snooping and DAI on access switch SW1 (VLAN 10)
Desk port | Untrusted (DHCP + DAI) | PC1 192.168.10.25 | Lease saved in binding table
Rogue port | Untrusted (DHCP + DAI) | Fake DHCP Offer or ARP | Dropped and logged by SW1
Uplink | Trusted (DHCP + DAI) | To upstream switch and DHCP | Real offers and ARP pass
caption: User ports stay untrusted and verified, while known uplinks are trusted.
```

Like DHCP snooping, DAI treats every port as untrusted by default and uses its own separate trust command. Because an access switch never sees DHCP leases for hosts behind upstream routers or switches, leaving an uplink untrusted for DAI drops legitimate upstream ARP traffic.

## Words to know

- **DHCP snooping:** a switch feature that blocks rogue DHCP replies on untrusted ports and logs valid leases.
- **Trusted port:** a port, usually an uplink, permitted to carry DHCP server replies or bypass DAI checks.
- **Untrusted port:** the default switch port state where DHCP server replies are dropped and ARP is checked.
- **DHCP snooping binding table:** the table mapping each client’s MAC address, IP address, VLAN, and port.
- **Dynamic ARP Inspection (DAI):** validation of ARP packets on untrusted ports against the binding table to stop ARP spoofing.

## Check yourself

### Which scope controls where a switch applies DHCP snooping?

- [ ] Enabling it on one trunk port automatically protects every VLAN on the switch
- [x] Enabling it globally and listing each VLAN you want protected
- [ ] Setting a static ARP access list on every PC connected to the switch

DHCP snooping uses both a global setting and a per-VLAN list, so it protects only the VLANs where it is enabled.

### On a VLAN protected by DHCP snooping, how does an untrusted port handle DHCP messages?

- [x] It allows client requests such as DHCPDISCOVER and DHCPREQUEST, and drops server replies such as DHCPOFFER, DHCPACK, and DHCPNAK
- [ ] It drops all DHCP packets in both directions, including client requests
- [ ] It forwards server replies from any device but blocks DHCPDISCOVER requests from PCs

Allowing client requests while dropping server replies lets PCs ask for a lease while blocking a rogue DHCP server plugged into an access port.

### How does Dynamic ARP Inspection decide whether an ARP packet arriving on an untrusted desk port is legitimate?

- [ ] It sends a ping to the default gateway for every ARP packet
- [ ] It checks whether the IP address is a public internet address
- [x] It compares the ARP sender IP and MAC address against the DHCP snooping binding table or a static ARP access list

DAI uses the DHCP snooping binding table as its trusted source of truth (along with static ARP access lists for manually addressed hosts) and drops mismatches.

### How does Dynamic ARP Inspection treat a port that is configured as trusted for DAI?

- [ ] It drops all ARP packets arriving on that port and logs them as forged
- [x] It forwards ARP packets arriving on that port without checking them against the binding table
- [ ] It automatically adds every sender IP and MAC on that port to the DHCP snooping binding table

A DAI-trusted port bypasses binding-table checks so ARP traffic is accepted there, while untrusted ports have every incoming ARP packet validated.
