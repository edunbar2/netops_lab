# What a firewall does to addresses

Reading time: 3 minutes

Inside users browsing the web share one public IP through dynamic PAT. Publishing a company web server in a DMZ works the opposite way: outside clients need one fixed public IP they can reach anytime, without exposing your internal network.

Think of publishing a server like a lobby directory paired with a prioritized mail chute. The street sign shows a public suite number while keeping room numbers private. When a visitor arrives, reception translates the suite to the real room number before checking the security list.

To publish a DMZ server such as `WEB1` (`10.10.30.100`), you configure **static NAT**: a permanent one-to-one mapping between its **real IP address** (`10.10.30.100`) and its **mapped IP address** (`203.0.113.100`). Inbound traffic to `203.0.113.100` reaches `10.10.30.100`, and outbound connections from `WEB1` translate to `203.0.113.100`.

Static NAT alone does not open the door. Because external traffic moves from `outside` (level 0) to `dmz` (level 50), you must pair it with an inbound **ACL** bound to the `outside` interface allowing only the required port, such as TCP 443 for HTTPS. Binding the ACL to the wrong interface leaves the service unreachable.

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

### On a Cisco ASA (version 8.3 or newer), a DMZ web server has real IP 10.10.30.100 and mapped public IP 203.0.113.100. Which destination IP must the outside inbound ACL permit?

- [ ] 203.0.113.100, the mapped public address
- [x] 10.10.30.100, the server’s real IP address
- [ ] The firewall’s own outside interface IP address

On ASA 8.3 and later, the firewall evaluates access lists against the host’s real IP address rather than its mapped public address.

### In what order does a Cisco ASA evaluate its three NAT sections?

- [x] Section 1 Manual (Twice) NAT, then Section 2 Auto (Object) NAT, then Section 3 After-Auto NAT
- [ ] Section 2 Auto (Object) NAT first, then Section 1 Manual NAT, then Section 3 After-Auto NAT
- [ ] Alphabetically by object name across all sections at once

The ASA checks Section 1 Manual NAT first in line order, then Section 2 Auto (Object) NAT, and finally Section 3 After-Auto NAT, stopping at the first match.

### A DMZ web server has a Section 2 static NAT rule, yet connections it opens to the internet translate to the firewall’s outside interface IP instead. What is the most likely cause?

- [ ] Static NAT only works for inbound traffic and never translates outbound sessions
- [ ] The outside ACL is blocking outbound HTTPS replies
- [x] A broad dynamic NAT rule in Section 1 is matching first and shadowing the Section 2 static rule

Because Section 1 is evaluated before Section 2, a broad manual dynamic NAT rule there catches outbound traffic from the DMZ server before its object static NAT rule is reached.

### You configured static NAT for a DMZ HTTPS server, yet external clients still cannot load the page on TCP port 443. What else must be in place?

- [ ] A second static NAT rule in Section 3 for the same server
- [x] An inbound ACL applied to the outside interface permitting TCP port 443 to the server’s real IP
- [ ] Changing the DMZ interface to security level 0

Static NAT only translates addresses. Because external requests travel from lower security (outside) to higher security (DMZ), an inbound ACL on the outside interface must explicitly allow TCP port 443 to the real IP.
