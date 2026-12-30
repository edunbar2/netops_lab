# How BGP works inside one company

Reading time: 3 minutes

Earlier, we saw how autonomous systems exchange routes over eBGP at the network edge. Once an edge router learns external prefixes from a provider, internal routers need those routes too. That internal exchange is **iBGP (Internal BGP)**, and it follows three rules that often catch OSPF engineers off guard.

Think of iBGP peers as branch managers inside one courier company sharing outside schedules over an internal phone directory. Instead of calling a single desk line that dies if one cable snaps, managers dial a stable office extension. In iBGP, that extension is a **loopback interface**. An IGP like OSPF keeps every loopback reachable across redundant links, and `update-source` ties the session to the loopback so peering survives single link failures.

The first rule governs how routes enter BGP. Unlike OSPF’s `network` command (which enables OSPF on matching interfaces), BGP’s **`network` command** checks the local **routing table (RIB)** and advertises a prefix **only** if an **exact prefix and mask match** exists there. If the RIB holds `198.51.100.0/24` and BGP lists `198.51.100.0/25`, nothing is advertised. Routers can also inject internal prefixes with `redistribute` (such as redistributing OSPF into BGP), though explicit `network` statements keep tighter control over what leaves the company.

```networks
title: iBGP next-hop behavior inside AS 64496
Provider (AS 64497) | R3 (203.0.113.2) advertises 192.0.2.0/24 | eBGP link 203.0.113.0/30
Company Edge (AS 64496) | R1 loopback 10.0.0.1 (sets next-hop-self) | iBGP over OSPF to R2
Company Core (AS 64496) | R2 loopback 10.0.0.2 | Installs 192.0.2.0/24 via 10.0.0.1
caption: Without next-hop-self or an IGP route to 203.0.113.2, R2 marks the route inaccessible.
```

The second rule is **iBGP split horizon**. Because `AS_PATH` never changes inside one AS, BGP prevents internal loops by forbidding a router from re-advertising routes learned from one iBGP peer to another iBGP peer, like managers refusing to play telephone with colleague memos. Networks solve this with a **full iBGP mesh** or **Route Reflectors**, which safely relay routes to clients.

The third rule is **next-hop preservation**. When an edge router forwards an eBGP route over iBGP, it leaves the external peer’s IP (`203.0.113.2`) as **NEXT_HOP** by default. If internal routers lack an IGP route to that border link, BGP marks the route **inaccessible** and skips RIB installation. Fix this by advertising the border link into the IGP or configuring **`next-hop-self`** on the edge router so internal peers route to its loopback instead.

## Words to know

- **Loopback peering:** running iBGP between loopback interfaces (with `update-source`) so sessions survive single link failures.
- **BGP network command:** advertises a prefix into BGP only when an exact prefix and mask match exists in the local RIB.
- **iBGP split horizon:** the loop-prevention rule blocking a router from advertising iBGP-learned routes to another iBGP peer.
- **Route Reflector (RR):** an iBGP router permitted to relay iBGP routes to clients, avoiding a full mesh.
- **Next-hop-self:** an edge-router setting replacing an external eBGP next hop with the edge router’s own address over iBGP.

## Check yourself

### Why does BGP fail to advertise 198.51.100.0/24 when the local RIB holds 198.51.100.0/24 but the BGP network statement specifies a /25 mask?

- [ ] BGP cannot advertise prefixes shorter than /25
- [x] The BGP network command requires an exact prefix and mask match in the local RIB before advertising
- [ ] BGP requires OSPF to be disabled on the same subnet

Unlike OSPF, BGP’s network statement checks the RIB for an exact match on both network address and mask length; any mismatch prevents advertisement.

### Why do engineers commonly peer iBGP routers using loopback interfaces instead of physical link addresses?

- [ ] Loopback interfaces bypass the need for TCP port 179
- [ ] Loopbacks automatically override the iBGP split-horizon rule
- [x] As long as an IGP provides any path to the loopback, the iBGP session stays up even if a single physical link fails

Physical interface addresses go down when that cable or port fails, whereas a loopback stays up as long as the router is running and reachable over another internal path.

### Router B learns a prefix from Router A over iBGP. By default, what does Router B do with that prefix toward another iBGP peer, Router C?

- [x] Router B does not advertise it to Router C because of the iBGP split-horizon rule
- [ ] Router B prepends its own AS number and advertises it to Router C
- [ ] Router B automatically elects itself a Route Reflector and forwards it

Inside one AS, iBGP split horizon stops routers from relaying iBGP-learned routes to other iBGP peers unless a full mesh or Route Reflector design is configured.

### An internal router sees an eBGP prefix in its BGP table, but the route is not installed in the RIB because its next hop is unreachable. What is the standard fix on the edge router?

- [ ] Increase the BGP administrative distance to 255
- [x] Configure next-hop-self toward the internal iBGP peer (or advertise the external next-hop subnet into the IGP)
- [ ] Change the internal router’s AS number to match the provider

Edge routers leave the external eBGP next hop unchanged over iBGP by default. Enabling next-hop-self rewrites the next hop to the edge router’s own reachable address.
