# How OSPF works for IPv6

Reading time: 3 minutes

IPv6 uses much longer addresses, so OSPF for IPv4 (OSPFv2) needed a new version: **OSPFv3**. Picture a warehouse dispatch team switching to a brand-new aisle-numbering format. The core job stays the same; only how workers plug in, call each other, and label parcels shifts.

First, notice what **does not** change. OSPFv3 keeps the same core design as OSPF for IPv4: areas and Area 0, Hello checks, neighbor states, DR and BDR elections, link costs (speed-based route scores), the LSDB (the shared network map), SPF calculations (finding shortest paths), and IP protocol number `89` (now riding inside IPv6).

Three practical differences matter right away:

- **Enabled on each interface:** Instead of matching networks in one central list, you turn OSPFv3 on directly at each participating interface and assign its area there. Think of flipping a switch at every individual warehouse doorway. If one doorway is left off, no neighbor forms across that link, and nothing gets shared there. Turning it on per interface fits IPv6 well, because one link can carry several prefixes or only a link-local address.
- **Link-local neighbor talk:** On normal links, neighbors speak from their IPv6 **link-local addresses** (starting with `fe80`), like coworkers calling across a single doorway by intercom ID instead of using a public mailing address. Control packets go to link-local multicast addresses: `ff02::5` for all OSPF routers and `ff02::6` for the DR and BDR. Learned IPv6 routes even use the neighbor’s link-local address as the next hop.
- **A 32-bit Router ID:** Even on an IPv6-only network, every router still wears a **32-bit Router ID** written like an IPv4 address (for example `192.0.2.1`). It is just a unique employee badge number, not a reachable IPv4 address. Routers normally pick one automatically from an existing IPv4 address, so if a router has no IPv4 addresses at all, an engineer must set the Router ID by hand before OSPFv3 can form neighbors.

```networks
title: OSPFv3 neighbors communicating over link-local addresses
Router R1 (ID 192.0.2.1) | fe80::1 on link | 2001:db8:10::/64 LAN | Area 0 on link
Shared link | IP protocol 89 | Multicast ff02::5 (all) and ff02::6 (DR/BDR)
Router R2 (ID 192.0.2.2) | fe80::2 on link | 2001:db8:20::/64 LAN | Area 0 on link
caption: OSPFv3 advertises global prefixes as routes while exchanging Hellos and next hops with fe80:: addresses.
```

Earlier OSPFv3 carried only IPv6 routes. A newer extension adds **address families**, letting one OSPFv3 process sort IPv6 and IPv4 routes separately, like one doorway crew tracking two parcel types on separate clipboards while talking over the same IPv6 link-local intercom. Each family keeps its own neighbor tracking and route database.

## Words to know

- **OSPFv3:** the version of OSPF built to run over IPv6 and advertise IPv6 prefixes (and optionally IPv4 with address families).
- **Per-interface enable:** turning OSPFv3 on at each individual interface rather than listing prefixes centrally.
- **ff02::5 and ff02::6:** link-local IPv6 multicast addresses for all OSPF routers and for DR/BDR routers.
- **32-bit Router ID:** a router’s unique four-number OSPF badge, required even with no IPv4 addresses configured.
- **Address family:** a separate route table and database inside one OSPFv3 process, such as IPv6 unicast or IPv4 unicast.

## Check yourself

### How do you decide which links participate in OSPFv3?

- [x] You enable OSPFv3 directly on each participating interface and assign its area there
- [ ] You enter global IPv6 prefixes into one central list, and matching links join automatically
- [ ] You turn OSPFv3 on only on a loopback interface, which activates every other port

OSPFv3 is enabled per interface rather than by matching subnets in a central list. Leaving one interface off keeps that link from forming a neighbor.

### Which source address do two OSPFv3 neighbors normally use when sending Hellos on an Ethernet link?

- [ ] Their global IPv6 addresses, such as 2001:db8:10::1
- [x] Their IPv6 link-local addresses, starting with fe80
- [ ] Their 32-bit Router IDs inside an IPv4 packet

OSPFv3 runs over IPv6 and normally sources Hello packets from each interface’s fe80 link-local address, sending to link-local multicast addresses like ff02::5.

### A router runs only IPv6 and has no IPv4 addresses anywhere. What must happen for OSPFv3 to form neighbors?

- [ ] OSPFv3 invents a 128-bit Router ID from the interface’s link-local address
- [ ] An IPv4 address must be added to every routed interface
- [x] An engineer must set a 32-bit Router ID by hand

OSPFv3 still requires a 32-bit Router ID formatted like an IPv4 address. With no IPv4 address to borrow automatically, it must be set manually.

### What do address families let a single OSPFv3 process do?

- [ ] Merge Area 0 and all branch areas into one flat area
- [x] Carry IPv6 and IPv4 routes separately using one OSPFv3 process and IPv6 link-local transport
- [ ] Replace link-local multicast Hellos with IPv4 broadcasts

Address families (RFC 5838) allow one OSPFv3 process to keep separate databases for IPv6 and IPv4 while still exchanging control traffic over IPv6 link-local addresses.
