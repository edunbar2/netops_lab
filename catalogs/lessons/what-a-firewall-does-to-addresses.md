# What a firewall does to addresses

Reading time: 3 minutes

Users inside browsing the web share one public IP through dynamic PAT (port address translation). Publishing a company web server in a DMZ (a separate zone for public servers) works the opposite way: outside clients need one fixed public IP they can reach anytime, without exposing your internal network.

Think of publishing a server like a building’s lobby directory. The street sign shows a public suite number while keeping room numbers private. When a visitor arrives, reception translates the suite to the real room number before checking the security list.

To publish a DMZ server such as `WEB1` (`10.10.30.100`), you configure **static NAT**: a permanent one-to-one mapping between its **real IP address** (`10.10.30.100`) and its **mapped IP address** (`203.0.113.100`). Inbound traffic to `203.0.113.100` reaches `10.10.30.100`, and outbound connections from `WEB1` translate to `203.0.113.100`.

Static NAT alone does not open the door. Because external traffic moves from `outside` (security level 0, least trusted) to `dmz` (level 50; higher numbers mean more trust), you must pair it with an inbound **ACL** bound to the `outside` interface allowing only the required port, such as TCP 443 for HTTPS. Binding the ACL to the wrong interface leaves the service unreachable.

Here is the rule that surprises newcomers on Cisco ASA 8.3 and newer: **ACLs match the server’s real IP address, not its mapped public IP.** Just like reception checking the real room number, the ASA evaluates the outside ACL against `10.10.30.100`. Permitting `203.0.113.100` instead drops every HTTPS request.

Firewalls often combine static NAT, dynamic PAT, and no-NAT exemptions for partner links. A Cisco ASA evaluates NAT rules top to bottom across three sections, and **first match wins**:

- **Section 1, Manual (Twice) NAT:** checked first in CLI order. It matches both source and destination (ideal for partner no-NAT rules when both objects are accurate).
- **Section 2, Auto (Object) NAT:** rules inside network objects, such as host static NAT, checked second and sorted by specificity.
- **Section 3, After-Auto NAT:** manual rules marked `after-auto`, checked last as broad catch-all rules.

```networks
title: Publishing a DMZ web server on a Cisco ASA
Outside client | Connects to 203.0.113.100:443 | Hits outside | Static NAT maps to 10.10.30.100
Outside ACL | Checks real IP 10.10.30.100 | Permits TCP 443 | Bound inbound on outside
NAT sections | 1. Manual (Twice) | 2. Auto (Object) | 3. After-Auto (catch-all)
caption: ACLs match the real IP, and earlier NAT sections override rules below them.
```

Because first match wins across sections, placing a broad dynamic NAT rule in Section 1 causes **rule shadowing**: it grabs outbound traffic from `WEB1` before the Section 2 static rule ever runs. Likewise, if a Section 1 no-NAT rule names the wrong destination object, partner traffic misses the rule completely.

## Words to know

- **Static NAT:** a fixed one-to-one mapping between a host’s private real IP and a public mapped IP.
- **Real IP address:** the actual private IP configured on an internal or DMZ server.
- **Mapped IP address:** the translated IP address presented to the outside network.
- **Manual (Twice) NAT:** Section 1 ASA rules evaluated first in line order, matching source and destination.
- **Auto (Object) NAT:** Section 2 ASA rules inside network objects, sorted automatically by specificity.
- **Rule shadowing:** an earlier or broader rule matching first and hiding a specific rule below it.

## Check yourself

### In a Cisco ASA static NAT entry, what is the difference between the real IP address and the mapped IP address?

- [ ] The real IP is used only for outside clients, and the mapped IP is assigned directly on the server’s network card
- [x] The real IP is the server’s actual private address, and the mapped IP is the translated address shown to the outside network
- [ ] Both addresses are always identical public IP addresses on the outside interface

Static NAT pairs a host’s configured private real address with a fixed mapped address presented externally, creating a permanent one-to-one translation in both directions.

### In what order does a Cisco ASA evaluate its three NAT sections?

- [x] Section 1 Manual (Twice) NAT, then Section 2 Auto (Object) NAT, then Section 3 After-Auto NAT
- [ ] Section 2 Auto (Object) NAT first, then Section 1 Manual NAT, then Section 3 After-Auto NAT
- [ ] Alphabetically by object name across all sections at once

The ASA checks Section 1 Manual NAT first in line order, then Section 2 Auto (Object) NAT, and finally Section 3 After-Auto NAT, stopping at the first match.

### How does a Cisco ASA order rules inside Section 1 Manual (Twice) NAT compared with Section 2 Auto (Object) NAT?

- [ ] Section 1 sorts rules alphabetically, and Section 2 always runs only for outbound traffic
- [ ] Both sections ignore rule order and apply every matching NAT rule in sequence
- [x] Section 1 is checked in line order, while Section 2 is sorted automatically by specificity, and the first match wins

The ASA stops at the first matching NAT rule. Manual NAT follows CLI order and can match both source and destination, whereas Auto NAT lives inside network objects and sorts by specificity.

### What does a static NAT rule do by itself on a Cisco ASA?

- [ ] It translates addresses and automatically permits all inbound traffic from outside to the DMZ
- [x] It only maps one address to another and does not override security-level filtering
- [ ] It opens TCP port 443 on every interface across the firewall

Static NAT handles address translation only. Security zones and access lists separately decide which traffic is permitted to enter.
