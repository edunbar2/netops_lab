# How a firewall decides

Reading time: 3 minutes

A router asks one question: where should this packet go? A firewall asks two: where should it go, and should it be allowed? Think of a firewall like a campus security gatehouse guarding three zones: the private office wing (`inside`), a visitor lobby for public servers (`dmz`), and the public street (`outside`).

First, even a strict gatehouse needs a campus map. A firewall still needs a **routing table**, including a **default route** (`0.0.0.0/0`) toward the outside next hop. If the default route is missing or points to the wrong neighbor, traffic fails even when security rules permit it.

Next come zone boundaries. On a Cisco ASA, every named interface receives a **security level** from **0** (least trusted) to **100** (most trusted), commonly `inside` at **100**, `dmz` at **50**, and `outside` at **0**. Without custom **ACLs** (Access Control Lists) overriding them, three defaults apply:

- **Higher to lower** (`inside` 100 to `outside` 0, or `inside` to `dmz` 50): permitted by default.
- **Lower to higher** (`outside` 0 to `dmz` 50 or `inside` 100): denied by default unless an inbound ACL permits it.
- **Same security level:** denied by default unless explicitly permitted. Setting a DMZ to 100 by mistake breaks the boundary between inside and DMZ.

How do web replies return from level 0 to level 100? Through **stateful inspection**. When staff walk from the office wing out to the street, the gatehouse logs the trip on a clipboard. A stateful firewall records each allowed outbound TCP or UDP flow in its **state table** (IPs, protocol, and ports). Returning packets match that entry and pass back automatically.

Here is the classic Cisco ASA catch: **ICMP** (used by `ping`) lacks TCP or UDP port numbers. By default, outbound ping requests leave from level 100 to level 0, yet the ASA does not track them in the state table, so returning echo replies get dropped. Enabling **ICMP inspection** (`inspect icmp`) tracks requests statefully so valid replies come back.

```networks
title: Security zones and defaults on firewall FW1
Inside | Security level 100 | 10.10.10.0/24 | Outbound allowed and tracked
DMZ | Security level 50 | 10.10.30.0/24 | Public servers isolated from inside
Outside | Security level 0 | 203.0.113.0/30 | Inbound denied without ACL; default route .1
caption: Higher-to-lower traffic flows out by default, and the state table permits matching replies.
```

Finally, protect the gatehouse’s own doors as carefully as the traffic passing through it. Administrative protocols like **SSH** (Secure Shell) should be permitted only from approved management subnets on trusted internal or management interfaces, never opened to any host on the untrusted `outside` interface.

## Words to know

- **Security level:** a Cisco ASA trust value from 0 (lowest) to 100 (highest) on a named interface.
- **DMZ (Demilitarized Zone):** a middle security zone isolating public-facing servers from internal users.
- **ACL (Access Control List):** an ordered list of permit and deny rules filtering interface traffic.
- **Stateful inspection:** tracking active sessions so valid return packets pass automatically.
- **State table:** the firewall’s live connection table used to recognize return traffic.
- **ICMP inspection:** an ASA feature that tracks outbound ICMP so echo replies can return.

## Check yourself

### On a Cisco ASA using default rules with no custom ACLs, which traffic flow is permitted automatically?

- [x] From inside (security level 100) to outside (security level 0)
- [ ] From outside (security level 0) to DMZ (security level 50)
- [ ] From DMZ (security level 50) to inside (security level 100)

By default, a Cisco ASA permits traffic moving from a higher security level to a lower security level and denies traffic moving from lower to higher.

### How does a stateful firewall allow return traffic for an allowed outbound TCP or UDP connection back through to a higher-security zone?

- [ ] It creates a permanent rule permitting every inbound connection from the outside subnet
- [x] It matches the returning packets against an active session entry recorded in its state table
- [ ] It raises the outside interface’s security level to match the inside interface

A stateful firewall logs allowed outbound TCP and UDP flows with their addresses, protocol, and ports. Matching reply packets are allowed back automatically without opening the inbound path to unsolicited traffic.

### What two questions must a firewall answer when deciding how to handle a packet?

- [ ] Which VLAN name to print in the log, and which switch port owns the MAC address
- [ ] Whether the packet carries a DNS query, and whether the user has an SSH session open
- [x] Where to forward the packet using its routing table, and whether security policy allows it

A firewall must both route the packet toward its destination and decide whether its rules and state table permit the flow.

### Where should administrative SSH access to a firewall be permitted?

- [ ] From any IP address on the outside interface so admins can connect anywhere
- [x] Only from authorized management subnets on trusted internal or management interfaces
- [ ] From every DMZ web server by default

Restricting SSH to known management subnets on trusted interfaces protects the firewall’s own management traffic from external scanning and login attacks.
