# How spanning tree prevents loops

Reading time: 3 minutes

One switch link is a single point of failure, so engineers add spare cables between switches. Without a safeguard, those extra links form a loop. Picture office buildings joined by hallways. If every door stays open, a shout echoes around the ring and grows as people repeat it. Ethernet broadcasts have no hop limit like IP’s TTL (hop counter), so they circle endlessly and multiply into a **broadcast storm**. Worse, the same source MAC address arrives through different doors, so each switch keeps rewriting its **MAC address table** (the switch’s list of which device sits behind which port) and sending traffic the wrong way.

**Spanning Tree Protocol (STP)** prevents loops by choosing one main lobby as the center of the campus and latching just enough spare fire doors to break every ring. Every switch stays reachable, yet only one active path runs between any two switches.

First, switches elect that main lobby, the **root bridge**. They exchange **BPDUs** (spanning tree’s status messages) carrying each switch’s **Bridge ID**: a configurable **bridge priority** followed by its base **MAC address**. The lowest Bridge ID wins. If priorities tie (the default is 32768), the lowest MAC address wins.

Next, each switch adds up **path cost** back to the root bridge, like counting walk time down each hallway. Faster links have lower costs. Using total path cost (and breaking ties with sender Bridge ID and port ID), STP gives every port a role:

- **Root port:** on each non-root switch, the single door with the lowest path cost to the root bridge. Active ports on the root bridge itself are all designated.
- **Designated port:** the one door per link segment that forwards traffic onto that segment away from the root.
- **Blocking** (classic 802.1D) or **alternate** (802.1w / Rapid PVST+) port: the latched spare door that breaks the loop. It still listens for BPDUs so it knows when to open.

```networks
title: Three switches in a ring (equal link speeds)
SW1 (root) | Priority 4096 | MAC 00:00:5e:00:53:01 | Both links: Designated
SW2 | Priority 32768 | MAC 00:00:5e:00:53:02 | To SW1: Root | To SW3: Designated
SW3 | Priority 32768 | MAC 00:00:5e:00:53:03 | To SW1: Root | To SW2: Alternate (discarding)
caption: Latching one port between SW2 and SW3 breaks the ring while keeping a standby path.
```

Classic **802.1D STP** walks a waking port through **blocking**, **listening** (15 seconds), **learning** (15 seconds), and **forwarding**, and waits up to 20 seconds (**Max Age**, how long a switch trusts stored BPDU info) after an indirect failure. Those timer waits take 30 to 50 seconds so no temporary loop forms. **Rapid PVST+**, Cisco’s per-VLAN version of **IEEE 802.1w (RSTP)**, uses **discarding**, **learning**, and **forwarding**, plus quick proposal-and-agreement handshakes on point-to-point links, converging in a second or two.

When the root port goes down, the switch notices and opens the spare door. Classic STP waits out its timers before forwarding. In Rapid PVST+, if a root port drops and an alternate port is ready, the switch promotes it straight to forwarding, and switches flush stale MAC entries so traffic moves to the new path.

## Words to know

- **Broadcast storm:** endless, multiplying broadcasts circling a Layer 2 (switched Ethernet) loop.
- **Root bridge:** the elected center switch of a spanning tree.
- **Bridge ID:** bridge priority plus base MAC address; the lowest wins.
- **Path cost:** a link-speed score; lower cost means a faster path to the root.
- **Root port:** a non-root switch’s best port toward the root bridge.
- **Designated port:** the one port forwarding frames onto a link segment.
- **Alternate port:** a Rapid PVST+ standby port that discards traffic until needed.

## Check yourself

### Why does an unblocked Layer 2 loop cause a broadcast storm?

- [ ] Switches rewrite every broadcast into a unicast frame on each hop
- [x] Ethernet frames have no hop limit, so broadcast frames keep circling and multiplying
- [ ] Routers resend broadcast frames back onto every switch port

Unlike IP packets, which carry a TTL, Ethernet frames have no hop limit. A loop keeps repeating broadcasts until links and switch CPUs saturate.

### SW1 has priority 32768 and MAC 00:00:5e:00:53:01. SW2 has priority 4096 and MAC 00:00:5e:00:53:02. SW3 has priority 4096 and MAC 00:00:5e:00:53:03. Which switch becomes the root bridge?

- [ ] SW1, because it has the lowest MAC address overall
- [x] SW2, because it ties for the lowest priority and has the lower MAC address of the pair
- [ ] SW3, because it has the highest MAC address

STP checks bridge priority first, so priority 4096 beats 32768. Between SW2 and SW3, the lower base MAC address breaks the tie.

### On the diagram’s ring, SW2 and SW3 have equal path cost to the root bridge. What role does SW3’s port toward SW2 get?

- [ ] Root port, because each switch keeps a root port on every link
- [ ] Designated port, because every link needs two designated ports
- [x] Alternate port, so one side discards user traffic and breaks the loop

Each non-root switch picks one root port (toward SW1 here), and each link picks one designated port. SW2 wins designated with its lower MAC address, so SW3 holds its port in alternate.

### How does Rapid PVST+ recover faster than classic 802.1D when a root port fails and an alternate port is ready?

- [ ] It disables spanning tree permanently on the surviving link
- [x] It promotes the ready alternate port straight to forwarding instead of waiting out 802.1D timers
- [ ] It doubles the Max Age timer so old entries clear faster

Classic 802.1D waits through listening and learning timers (and Max Age on indirect failures), taking 30 to 50 seconds. Rapid PVST+ keeps alternate paths ready and promotes the backup port straight to forwarding.
