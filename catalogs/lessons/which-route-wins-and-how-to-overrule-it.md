# Which route wins, and how to overrule it

Reading time: 3 minutes

A router often learns several paths to the same destination from OSPF, static routes, and BGP at once. To pick one path consistently, routers follow a strict rulebook, and engineers have three tools to back up or override that choice.

Picture a delivery dispatcher following a fixed priority ladder. An exact street address always beats a city name. Only when two routes cover the exact same block does the dispatcher ask which source is more trustworthy, and only inside one source does it compare travel cost.

That creates the three-step **routing decision hierarchy**:

1. **Longest prefix match (always first):** the most specific mask always wins, regardless of protocol or administrative distance. A `/28` from OSPF beats a `/24` static route for hosts inside that `/28`.
2. **Lowest Administrative Distance (AD):** for the **exact same prefix and mask**, the most trusted source wins: connected (`0`), static (`1`), eBGP (`20`), internal EIGRP (`90`), OSPF (`110`), and iBGP (`200`).
3. **Lowest metric:** within the **same** protocol for the same prefix, the lowest metric (such as OSPF cost) wins.

```networks
title: Policy-Based Routing override versus normal routing table (RIB) selection
Inbound Packet | Arrives on LAN interface | PBR checks ACL and route map first
PBR Match | Source 10.10.20.0/24 | Sent to alternate next hop
Normal RIB | Longest prefix, then lowest AD, then metric | Used if PBR does not match
Failover | Primary OSPF (AD 110) or tracked static | Floating static (AD 130) waits on standby
caption: PBR intercepts matching traffic on ingress before the normal routing table lookup runs.
```

Because static routes default to AD `1`, they outrank dynamic protocols like OSPF (`110`). To build a **floating static route** that activates only on failure, raise its AD above the primary protocol (such as `130` behind OSPF). Leaving AD at `1` makes the static route win even while OSPF is healthy, so it is not a backup at all.

To override destination-based routing entirely, like giving one department a VIP express lane, use **Policy-Based Routing (PBR)**. Applied **inbound** on the receiving interface, PBR runs before normal RIB lookup, using a route map (a rulebook of match and set clauses) and ACL (often matching **source subnet** or protocol) to steer packets to a chosen next hop (the neighbor router to forward to). If the ACL matches the wrong source, packets fall back to normal routing.

Finally, static routes stay installed while the local exit port is up, even if an upstream link fails. **IP SLA** sends periodic health probes to a remote target and updates a **track object**. When a static route references that track object, a failed probe withdraws the route for automatic failover, provided the probe checks the right target and the route tracks the matching object number.

## Words to know

- **Longest prefix match:** the rule that the most specific matching mask always wins, regardless of protocol or AD.
- **Administrative Distance (AD):** a trustworthiness score (lower wins) comparing different routing sources for the exact same prefix.
- **Floating static route:** a backup static route with a higher AD than the primary route so it installs only on failure.
- **Policy-Based Routing (PBR):** an inbound interface policy matching traffic (such as by source ACL) before normal RIB lookup.
- **IP SLA and tracking:** an active probe tied to a track object that withdraws a static route when the target fails.

## Check yourself

### A router has a static route to 10.50.0.0/16 (AD 1) and an OSPF route to 10.50.10.0/24 (AD 110). Which route forwards a packet to 10.50.10.5?

- [ ] The static route, because AD 1 is lower than AD 110
- [x] The OSPF route, because longest prefix match (/24 over /16) always wins before AD is compared
- [ ] Both routes load-balance the packet equally

Longest prefix match is always evaluated first. Administrative distance only breaks ties between routes that share the exact same prefix and mask length.

### You want a backup static route to activate only if an OSPF route (AD 110) disappears. Which administrative distance should you assign to the floating static route?

- [ ] 1, the default static administrative distance
- [ ] 90, so it prefers EIGRP over OSPF
- [x] 130, so it stays worse than OSPF while OSPF is healthy and installs only on failure

A floating static route must have a higher (less preferred) administrative distance than the primary routing protocol so it stays out of the RIB until the primary route fails.

### Where is Policy-Based Routing (PBR) applied, and when does it run?

- [x] Inbound on the receiving interface, before normal destination-based RIB lookup
- [ ] Outbound on the exit interface, after OSPF calculates its SPF tree
- [ ] Inside the BGP neighbor Open message before peers reach Established

PBR evaluates packets as they enter an interface and overrides the standard routing table lookup whenever the traffic matches the PBR route map and ACL.

### What causes a router to withdraw a static route that references an IP SLA track object?

- [ ] Only a physical cable unplug on the local exit interface
- [x] The track object changing to down when its IP SLA health probe fails
- [ ] An incoming PBR rule matching a different source subnet

A plain static route stays installed while its exit port is up. Linking it to a track object lets failed remote IP SLA probes withdraw the route so failover can occur.
