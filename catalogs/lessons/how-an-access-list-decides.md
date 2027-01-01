# How an access list decides

Reading time: 3 minutes

An **access list** (also called an **ACL**) tells a router which packets to allow and which to drop. Think of it like a security guard standing at a building doorway with a clipboard checklist. Unlike a real guard, the router checks only packet headers (never people or full contents), and it reads that checklist the same way every time.

Two rules control every checklist:

- **Top down, first match wins:** The router reads lines from top to bottom. Once a line matches, it obeys that permit or deny and stops reading. A broad “permit everyone” line above a “deny one PC” line hides the deny line.
- **Implicit deny:** Every list ends with a hidden rule that drops anything unmatched. A list containing only deny lines blocks all traffic unless you add a permit line.

Two main types of IPv4 access list exist:

- **Standard list:** Matches **only the source address** (numbers `1` to `99`, `1300` to `1999`, or a name). Like a simple badge check, it ignores destination and service, so engineers usually place it close to the destination.
- **Extended list:** Matches **source, destination, protocol** (the transport or control protocols carrying traffic, such as TCP, UDP, or ICMP), and **port numbers** (like web port `443`), using numbers `100` to `199`, `2000` to `2699`, or a name. Engineers usually place it close to the source to drop unwanted traffic early.

A list does nothing until placed on an interface in one direction: **in** or **out**. Stand inside the router facing each doorway. Traffic entering toward you is **in** (checked before routing); traffic leaving away from you is **out** (checked after routing). One interface can hold one IPv4 list for `in` and one for `out`. The wrong direction guards the exit while traffic walks in unchecked.

```networks
title: Standing inside router R1 to pick in or out
Users LAN | 192.168.10.0/24 | R1 Eth0/0 (in from users) | PC1 .10
Servers LAN | 192.168.20.0/24 | R1 Eth0/1 (out to servers) | APP .10
caption: Traffic from PC1 to APP enters R1 (in) on Eth0/0 and leaves R1 (out) on Eth0/1.
```

To match address ranges, lines use a **wildcard mask**, the flip of a subnet mask: `0` bits must match and `1` bits are ignored. Take `192.168.10.0` with `0.0.0.255`. You get that wildcard by subtracting the `/24` mask, `255.255.255.0`, from `255.255.255.255`. The zeros lock `192.168.10`, and `255` ignores the last number, matching `.0` through `.255`. Wildcard `0.0.0.0` matches one host; `255.255.255.255` matches any address.

## Words to know

- **Access list (ACL):** an ordered list of permit and deny rules used to filter traffic.
- **Implicit deny:** the hidden rule at the end of every list that drops any unmatched packet.
- **Standard list:** an IPv4 list matching only the source address.
- **Extended list:** an IPv4 list matching source, destination, protocol, and port numbers.
- **In and out:** traffic entering (`in`) or leaving (`out`) an interface, viewed from inside the router.
- **Wildcard mask:** a mask where `0` bits must match and `1` bits are ignored.

## Check yourself

### An access list has permit any on line 10 and deny 192.168.10.10 on line 20. What happens to traffic from 192.168.10.10?

- [ ] It is denied, because deny lines always beat permit lines
- [x] It is permitted, because line 10 matches first and the router stops reading
- [ ] It hits the implicit deny at the end and is dropped

Access lists are read from top to bottom, and the first matching line wins. Line 10 permits everything before line 20 is ever checked.

### You build an access list with only one deny line blocking a single PC, then apply it to an interface. What happens to every other PC?

- [ ] They are permitted, because they did not match the deny line
- [ ] They are automatically routed around the interface
- [x] They are dropped by the implicit deny at the end of the list

Every access list ends with an invisible deny rule. Without an explicit permit line, any packet that misses your deny line gets dropped too.

### What can an extended access list match that a standard access list cannot?

- [x] Destination address, protocol, and port numbers
- [ ] The implicit deny rule
- [ ] Only the source address of a packet

A standard list checks only the source address. An extended list adds destination address, protocol, and port numbers.

### A packet travels from a PC on interface Eth0/0 to a server on interface Eth0/1. From the router’s point of view, which direction describes the packet on Eth0/1?

- [ ] In, because it is heading toward the server
- [x] Out, because it is leaving the router through Eth0/1
- [ ] Both in and out on Eth0/1

Direction is always judged from inside the router. The packet enters on Eth0/0 (in) and exits through Eth0/1 (out).
