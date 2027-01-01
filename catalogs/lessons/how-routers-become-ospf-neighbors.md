# How routers become OSPF neighbors

Reading time: 3 minutes

Before two OSPF routers share routes, they have to trust each other as neighbors. Picture two crew members on a job site doing a quick radio check before swapping work checklists. OSPF routers run that check with **Hello packets**.

Two routers only become neighbors if their Hello checks match on the ground rules:

- **Area ID:** both interfaces sit in the same area.
- **Subnet mask:** required to match on shared links like Ethernet (RFC 2328, the OSPF standard, ignores this check on point-to-point links).
- **Hello and dead timers:** how often they call out and how long they wait before marking a peer gone.
- **Authentication:** matching type and key, if turned on.
- **Stub area flag:** both sides agree on whether the area is a stub (blocks external routes).
- **Unique Router ID:** each router needs its own call sign; duplicates fail.

To finish syncing full checklists later, their **MTU** (maximum packet size) must also match so updates fit without dropping.

From **Down** to **Full**, a neighbor walks through eight states. Seeing where it pauses points straight to the fault:

- **Down:** no recent Hellos heard (dead link, OSPF off, or a passive interface).
- **Attempt:** on some non-broadcast links, Hellos are sent to a silent peer.
- **Init:** you heard their Hello, without seeing your Router ID inside it (one-way traffic or a filter).
- **2-Way:** both routers see their own Router ID in the other’s Hello.
- **Exstart** and **Exchange:** peers pick who leads and trade checklist summaries (database description, or DBD, packets). Stuck here strongly suggests an MTU mismatch or duplicate Router ID.
- **Loading:** routers request missing updates. Stuck here suggests lost or corrupt packets.
- **Full:** checklists match completely.

On a shared Ethernet link, every crew member swapping checklists with everyone else gets noisy fast. Instead, routers elect one **Designated Router (DR)** and one **Backup Designated Router (BDR)**. Every other router (**DROther**) reaches Full only with the DR and BDR, staying at **2-Way** with fellow DROthers. That 2-Way state is normal.

```networks
title: OSPF roles on a shared link (192.0.2.0/24)
R1 (DR) | 192.0.2.1 | Full with R2, R3, R4 | Shares updates with the link
R2 (BDR) | 192.0.2.2 | Full with R1, R3, R4 | Ready if R1 fails
R3 (DROther) | 192.0.2.3 | Full with R1 and R2 | 2-Way with R4 (normal)
R4 (DROther) | 192.0.2.4 | Full with R1 and R2 | 2-Way with R3 (normal)
caption: On a shared link, DROthers stay at 2-Way with each other instead of forming a full mesh.
```

A **passive interface** unplugs the radio mic on one port. The router stops sending Hellos (and, on Cisco routers, ignores incoming ones), so no neighbor forms there. It still advertises that port’s subnet to active neighbors. That keeps user LANs quiet, though setting it on a router-to-router link breaks the adjacency (full neighbor relationship).

## Words to know

- **Hello packet:** the periodic message routers use to discover neighbors and confirm matching settings.
- **Router ID:** a router’s unique OSPF name; neighbors on the link cannot share one.
- **MTU:** the largest packet size an interface accepts without splitting.
- **DR and BDR:** the elected lead and backup routers on a shared link.
- **DROther:** a router on a shared link that stays at 2-Way with other DROthers.
- **Passive interface:** an interface that suppresses Hellos while still advertising its subnet.

## Check yourself

### Two OSPF routers on a shared Ethernet link stay stuck in Exstart. Which mismatch most commonly causes this?

- [ ] Different passive interface settings
- [x] Different MTU sizes on the link
- [ ] Different link costs toward the backbone

Hello checks pass before Exstart. MTU is checked when routers begin exchanging database description packets, so a mismatch stalls them in Exstart or Exchange.

### On a shared link with four routers, R3 and R4 are both DROthers and show each other in 2-Way. What does that mean?

- [x] It is normal because DROthers reach Full only with the DR and BDR
- [ ] Their Hello timers do not match
- [ ] Both routers have passive interfaces facing the switch

On multi-access links, DROthers confirm two-way reachability with each other and stop at 2-Way, syncing full databases only through the DR and BDR.

### What happens when a router interface is set to passive in OSPF?

- [ ] The router removes the interface’s subnet from OSPF completely
- [x] No neighbor forms on that link, yet its subnet is still advertised to active neighbors
- [ ] The router skips the DR election and jumps straight to Full

Passive stops Hello traffic so no adjacency can form, while keeping that subnet advertised inside the area to active OSPF neighbors.

### Router A lists Router B as Init after receiving a Hello from Router B. What does Init tell you?

- [ ] Both routers finished syncing their full databases
- [ ] Router B is a DROther on a shared link
- [x] Communication is one-way so far because Router A did not see its own Router ID in the Hello

Init means a Hello arrived, but the neighbor has not confirmed hearing Router A yet. Once Router A sees its own Router ID back, the state moves to 2-Way.
