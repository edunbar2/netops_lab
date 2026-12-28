# How EIGRP picks a path

Reading time: 3 minutes

When packets travel across an enterprise network, routers must decide which neighbor should handle each hop. Enhanced Interior Gateway Routing Protocol, or EIGRP, is a routing protocol in which routers discover neighbors and share paths.

Think of EIGRP like a cooperative fleet of delivery drivers sharing commute times. Drivers do not know every distant side street firsthand. Instead, they consult trusted colleagues stationed at nearby dispatch depots to find the best way forward.

To share routes, two routers must first become neighbors. Just like drivers on the same delivery team, routers only partner up if they share the same autonomous system number, a group identifier for their routing domain. They must also sit on the same local subnet and agree on how they score paths, using matching metric weights.

When rating a route, distance alone is not enough. A short route stuck behind a bottleneck is worse than a longer trip on a wide highway. By default, EIGRP calculates its route score, called the metric, using two factors:

- **Slowest bandwidth:** the lowest bandwidth along the path. This bottleneck limits total throughput.
- **Total delay:** the sum of transit delays across every link on the path.

```networks
title: Three routers connecting a branch office to a server network
Branch LAN | 10.10.10.0/24 | Router R1 .1 | PC1 .10
Primary Link | 10.1.12.0/30 | Router R1 .1 | Router R2 .2
Backup Link | 10.1.13.0/30 | Router R1 .1 | Router R3 .2
Server LAN | 10.20.20.0/24 | Router R2 .1 | Router R3 .2 | SERVER .10
caption: R1 learns two paths to Server LAN through neighbor routers R2 and R3.
```

Above, router `R1` needs to reach `Server LAN` (`10.20.20.0/24`). Both neighbor `R2` and neighbor `R3` offer a path, each advertising its own score:

- **Reported distance:** the metric advertised by a neighbor, showing its own cost to the destination. (Also called advertised distance.)
- **Feasible distance:** the local router’s total metric, calculated by adding the link cost to reach that neighbor to the neighbor’s reported distance.

The neighbor offering the lowest feasible distance becomes the **successor**. This is the primary path, installed directly into the routing table.

To prepare for failures, `R1` also keeps a backup path, called a **feasible successor**. To guarantee loop-free routing, EIGRP enforces the **feasibility condition**: a neighbor qualifies as a feasible successor only if its reported distance is strictly lower than the current successor’s feasible distance. Because that neighbor is already closer to the destination than `R1`’s entire best route, it cannot possibly route through `R1`.

When the primary path fails:

- **With a feasible successor:** `R1` immediately promotes `R3` to successor. Traffic shifts instantly without delay.
- **Without a feasible successor:** `R1` cannot trust any alternate path without asking. It marks the route active, queries all neighbors for a new path, and waits for replies before traffic can flow again.

## Words to know

- **Autonomous system:** a group of routers managed under one administration sharing a common domain number.
- **Feasible distance:** the total metric calculated by the local router to reach a destination network.
- **Reported distance:** the metric advertised by a neighbor router representing its own distance to the destination.
- **Successor:** the primary neighbor on the path with the lowest feasible distance, installed into the routing table.
- **Feasible successor:** a backup neighbor whose reported distance is lower than the current feasible distance, ready for immediate switchover.

## Check yourself

### What must two routers agree on before they can become EIGRP neighbors?

- [ ] They must have matching interface IP addresses
- [x] They must share the same autonomous system number
- [ ] They must use identical hello timer intervals

EIGRP routers only form an adjacency if they share the same autonomous system number, sit on the same IP subnet, and use matching metric weights. Their hello timers do not need to match.

### By default, which two link measurements does EIGRP use to calculate its metric?

- [ ] Hop count and packet loss rate
- [x] Slowest bandwidth along the path and total delay
- [ ] Interface speed and maximum transmission unit

EIGRP calculates its default metric using the slowest link along the path (the bottleneck bandwidth) plus the cumulative transit delay across all links.

### Which rule must a neighbor satisfy to become a feasible successor?

- [x] Its reported distance must be lower than the current feasible distance
- [ ] Its reported distance must equal the local router’s feasible distance
- [ ] Its feasible distance must be lower than the neighbor’s reported distance

The feasibility condition requires a neighbor’s reported distance to be strictly less than the current successor’s feasible distance. This guarantees that the neighbor cannot route traffic back through the local router.

### What happens when the primary path fails and the router has a valid feasible successor?

- [ ] The router sends queries to all neighbors and waits for replies
- [ ] The router drops all packets until an administrator intervenes
- [x] The router immediately installs the backup path into the routing table

Because the feasible successor has already passed the loop-free feasibility test, the router promotes it to successor instantly without querying its neighbors.
