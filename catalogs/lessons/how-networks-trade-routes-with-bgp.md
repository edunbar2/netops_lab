# How networks trade routes with BGP

Reading time: 3 minutes

Inside one office network, OSPF helps routers share every internal road. Across the internet, thousands of separate companies and providers each run their own network, called an **autonomous system (AS)**, stamped with a unique **AS number**. Think of independent courier companies trading delivery lists at a border depot. Because each company has its own rules and trust limits, they use **BGP** (Border Gateway Protocol) instead of OSPF to trade routes between autonomous systems.

Unlike OSPF, BGP routers do not shout out multicast Hellos to find each other. Engineers configure every neighbor’s IP address and expected AS number by hand. BGP then opens a reliable **TCP port 179** connection between peers. Only routing messages travel over port 179; ordinary user packets still forward hop by hop using the routing table. When the connection comes up, each router sends an **Open** message (the handshake starting a BGP session) announcing its own AS number. The AS number each side expects **must match** what the neighbor sends. If Router A expects AS `64497` and Router B announces AS `64498`, Router A sends a `Bad Peer AS` error notification and drops the session.

BGP runs in two ways:

- **eBGP (External BGP):** links routers in **different** autonomous systems, like two courier companies meeting at a border depot.
- **iBGP (Internal BGP):** links routers in the **same** autonomous system so internal border routers share those outside routes with each other.

```networks
title: External and internal BGP between two autonomous systems
AS 64496 (Office A) | R1 (.1) and R2 (.2) on 192.0.2.0/24 | iBGP inside AS 64496
Border link (eBGP) | 198.51.100.0/30 (R1 .1, R3 .2) | TCP port 179
AS 64497 (Provider B) | R3 originates 203.0.113.0/24 | Sends AS_PATH 64497
caption: R3 adds 64497 to AS_PATH when it originates the route over eBGP; R1 shares that prefix with R2 over iBGP.
```

To reach **Established** (actively trading routes), a BGP session walks through six states: **Idle**, **Connect** (trying to reach the peer), **Active**, **OpenSent** (Open message sent), **OpenConfirm** (waiting for final confirmation), and **Established**. Two stuck states tell you where to look:

- **Idle:** waiting to start or resting after an error. Stuck here suggests a neighbor shut down on purpose, no route to the peer, or resets after an error such as a **mismatched AS number**.
- **Active:** trying to complete **TCP port 179** and failing. Stuck here points to a wrong peer IP, a missing route back, a firewall blocking port 179, or a neighbor missing your entry on the far end.

Once Established, BGP advertises destination **prefixes** (destination networks, like `203.0.113.0/24`) with a list called **AS_PATH** (like stamping each carrier’s ID onto the front of a manifest). When advertising to an external peer, the **sending** router prepends its own AS number. That list stops loops between companies: if a router receives an external update that already contains its own AS number in **AS_PATH**, it drops the route. Inside one AS, iBGP uses a separate rule instead: routes learned from one iBGP peer are not re-advertised to another iBGP peer.

## Words to know

- **Autonomous system (AS):** an independent network under one organization’s control, identified by an AS number.
- **TCP port 179:** the reliable connection BGP neighbors use to exchange routing messages.
- **eBGP and iBGP:** BGP between different ASes versus inside the same AS.
- **Idle and Active:** early BGP states meaning waiting/stopped or failing to complete TCP port 179.
- **AS_PATH:** the list of AS numbers a prefix crossed, used to detect and drop looping routes.

## Check yourself

### How do two BGP routers discover each other to form a neighbor session?

- [ ] They send periodic multicast Hello packets until both sides match
- [x] An engineer configures each neighbor IP address and expected AS number by hand, and they connect over TCP port 179
- [ ] Any two routers on the same Ethernet switch automatically become BGP neighbors

BGP has no multicast neighbor discovery. Both peers must be configured manually and communicate over TCP port 179.

### A BGP session stays stuck in Active. What does that usually suggest?

- [ ] The session is Established and actively exchanging prefix updates
- [x] The TCP port 179 connection is failing due to a wrong IP, missing route, firewall, or missing peer entry
- [ ] The router dropped a prefix because its own AS number appeared in AS_PATH

Despite the name, Active means BGP is still trying and failing to establish the TCP connection on port 179.

### Router A expects Router B to be in AS 64497, but Router B sends AS 64498 in its Open message. What happens?

- [x] Router A rejects the session with an error notification and resets it instead of reaching Established
- [ ] Router A automatically updates its expected AS number to 64498
- [ ] The two routers silently switch to an iBGP session

Each side’s configured peer AS number must match what the neighbor sends in its Open message. A mismatch triggers a Bad Peer AS notification and tears down the session.

### How does BGP use AS_PATH to prevent routing loops between autonomous systems?

- [ ] It counts every individual router hop and drops routes after 15 hops
- [ ] It encrypts each prefix using the peer AS number
- [x] It drops any incoming external route update that already lists its own AS number in AS_PATH

Because each external sender prepends its own AS number, seeing your own AS number come back signals a loop, so the router discards that route.
