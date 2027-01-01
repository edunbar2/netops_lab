# Why OSPF has areas

Reading time: 3 minutes

In single-area OSPF, every router shares the same map of every link. That works in a small office. In a large network, it is like stuffing every street of a whole country into one giant road atlas. It grows slow to carry, and when one side street closes, every driver re-checks the whole book. On OSPF routers, that map is a large **link-state database (LSDB)**, and re-checking triggers frequent **SPF** (Shortest Path First) runs that burn memory and CPU.

Multi-area OSPF splits the atlas into district booklets called **areas**. Each router keeps the full map only for its own area, built from **LSAs** (Link-State Advertisements), the updates routers flood (send to every neighbor) to describe links and routes.

All districts connect to one highway backbone: **Area 0**, the **backbone**. Sitting on the border is an **area border router (ABR)**, an interchange office touching Area 0 and at least one other area. It keeps a separate LSDB per area and passes routes between them using **summary LSAs** (Type 3).

```networks
title: Multi-area OSPF connecting districts through Area 0
Area 1 (Branch) | 10.10.0.0/24 to 10.10.3.0/24 | ABR R1 summarizes to 10.10.0.0/22
Area 0 (Backbone) | Central transit area | ABR R1 and ABR R2 connect areas
Area 2 (Stub) | A branch with one way out | ABR R2 blocks external routes, sends 0.0.0.0/0
caption: ABRs keep raw link details inside each area and share condensed updates across Area 0.
```

At an area border, an ABR can also **summarize** neighboring networks into one entry, just as an atlas lists “Downtown, Exit 4” instead of every alley. Turning `10.10.0.0/24` through `10.10.3.0/24` into `10.10.0.0/22` shrinks routing tables and hides single-link flaps (brief up-and-down link changes) inside Area 1 so distant routers avoid unnecessary work.

Some branch areas only have one way out anyway, so they do not need the full atlas. A **stub area** blocks **external LSAs** (Type 5), which carry routes brought into OSPF from outside routing protocols. Instead, the ABR advertises a single **default route** (`0.0.0.0/0`) for outside destinations, while still passing summary LSAs for other OSPF areas. A **totally stubby area** (a Cisco extension supported by other vendors too) goes further: the ABR also blocks other areas’ summary LSAs, leaving internal routers with only the routes from their own area plus that one default route.

One rule matters for every stub design: all routers inside a stub area must agree that it is a stub area. OSPF marks that setting as a flag inside **Hello** packets (periodic neighbor check-ins). If one neighbor is set as a stub area and the other is still a normal area, they reject each other’s Hellos and never form an adjacency (a full OSPF neighbor relationship).

## Words to know

- **LSDB (Link-State Database):** the topology map every router inside an area shares identically.
- **LSA (Link-State Advertisement):** an update describing links or routes used to build the LSDB.
- **SPF (Shortest Path First):** the algorithm OSPF runs on its LSDB to compute best paths.
- **Area 0 (backbone):** the central transit area connecting all other OSPF areas.
- **ABR (Area Border Router):** a router linking Area 0 to another area and sharing summaries between them.
- **Stub area:** an area that blocks external routes and uses a default route from its ABR.
- **Totally stubby area:** a stub area where the ABR also blocks inter-area summary routes.

## Check yourself

### Why does a very large single-area OSPF network struggle as it grows?

- [ ] Routers can only store ten networks in a single area
- [x] Every router holds a large LSDB and reruns SPF whenever any link changes
- [ ] OSPF disables routing tables once an area has more than one switch

In a single area, every router tracks every link. That swells the LSDB and forces all routers in the area to recalculate SPF when topology changes occur.

### What is the required role of Area 0 in multi-area OSPF?

- [ ] It is reserved for external internet routes only
- [ ] It acts as a stub area that blocks all summary LSAs
- [x] It is the backbone area that connects the other areas together

All non-backbone areas connect to Area 0 so traffic between areas passes through a single loop-free backbone hierarchy.

### How does a totally stubby area differ from a standard stub area?

- [x] Its ABR blocks other inter-area summary LSAs as well as external LSAs, leaving a default route for outside traffic
- [ ] It allows external Type 5 LSAs while blocking local area routes
- [ ] It merges directly into Area 0 without needing an ABR

Both block external Type 5 LSAs and rely on a default route from the ABR. A totally stubby area also suppresses summary LSAs from other OSPF areas.

### Router A inside Area 2 is set as a stub area, while Router B on the same Area 2 link is still set as a normal area. What happens?

- [ ] Router B silently switches itself into stub mode
- [x] They reject each other’s Hello packets and fail to form an adjacency
- [ ] They form an adjacency normally, but only share external routes

All routers in a stub area must agree on the stub flag carried in Hello packets. When one side disagrees, OSPF drops the Hellos and the neighbor relationship never forms.
