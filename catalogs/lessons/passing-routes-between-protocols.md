# Passing routes between protocols

Reading time: 3 minutes

Most networks run one routing protocol inside a building, such as OSPF. When companies merge, or when an OSPF core connects to static branch routes or BGP at the edge, routers must share paths across protocol boundaries. That handoff is **route redistribution**, performed on a boundary router speaking both protocols (an **ASBR** in OSPF).

Think of a boundary router as a transfer desk between two courier companies. Company A prices routes by link cost, while Company B prices them by hop count. Two rules apply before a clerk copies a route across. First, redistribution copies only active routes from the router’s own **routing table (RIB)**, never inactive static lines whose next hop is unreachable. Second, because protocol metrics (the cost numbers protocols use to rank routes) are incompatible, the receiving protocol needs a starting cost called a **seed metric**.

Protocols handle missing seed metrics differently:

- **OSPF** defaults to a seed metric of `20` for most redistributed protocols (such as static, EIGRP, or RIP) and `1` for BGP.
- **EIGRP and RIP** default to an **infinite** seed metric (unreachable), silently dropping redistributed routes unless you set an explicit metric or `default-metric` (aside from narrow exceptions like connected interfaces in EIGRP).

Older Cisco releases have another catch: without the **`subnets`** keyword, OSPF takes only whole classful networks (old fixed sizes such as `10.0.0.0`) and skips subnetted routes like `10.10.20.0/24`. Newer releases add the keyword for you, but you will still see it in many configurations, and writing it does no harm.

```networks
title: Boundary router translating routes into OSPF
Static / Connected | 10.10.20.0/24 (active in RIB) | Handed to ASBR
Boundary Router (ASBR) | Redistributes with subnets + seed metric 20 | Injects E1 or E2 route
OSPF Core | R1 (cost 10) and R2 (cost 30) to ASBR | E1 adds internal cost; E2 stays 20
caption: E2 routes keep a fixed external cost everywhere, while E1 routes add internal OSPF cost.
```

Redistributed OSPF routes use one of two external metric types:

- **External Type 2 (`E2`, default):** reports only the external seed metric everywhere, ignoring internal OSPF cost.
- **External Type 1 (`E1`):** adds internal OSPF cost to the seed metric so routers pick the closer boundary router.

Default routes follow a separate rule. Normal redistribution will not inject `0.0.0.0/0` into OSPF. Instead, **`default-information originate`** advertises a default route only if one already exists in the RIB, unless you add **`always`**.

Finally, **two-way redistribution** across multiple boundary routers risks **routing loops** and suboptimal paths unless you filter or tag redistributed routes.

## Words to know

- **Route redistribution:** copying active routes from the RIB of one source or protocol into another routing protocol.
- **Seed metric:** the starting cost assigned to a route entering a new routing protocol.
- **Subnets keyword:** an OSPF option that older Cisco releases need to redistribute subnetted prefixes. Newer releases add it themselves.
- **E1 and E2 routes:** OSPF external routes that add internal cost (`E1`) or keep a fixed external cost (`E2`).
- **Default-information originate:** the OSPF command that advertises `0.0.0.0/0`, requiring a RIB default route unless `always` is set.

## Check yourself

### Why does a router need a seed metric when redistributing routes into EIGRP or RIP?

- [ ] Both protocols reject routes unless they arrive over TCP port 179
- [x] Routing protocols use incompatible metric units, and EIGRP and RIP default to an infinite seed metric that drops redistributed routes
- [ ] Seed metrics encrypt route updates between two different autonomous systems

EIGRP and RIP cannot translate another protocol’s metric directly and assign an infinite (unreachable) default seed metric, so you must specify a starting metric or default-metric.

### What happens on an older Cisco release when you redistribute 10.10.20.0/24 into OSPF without the subnets keyword?

- [x] OSPF skips the subnetted prefix and redistributes only classful networks
- [ ] OSPF converts the route into an internal area 0 prefix
- [ ] OSPF advertises the prefix as a default route instead

Older releases redistribute only whole classful networks without the subnets keyword, so 10.10.20.0/24 is skipped. Newer releases add the keyword themselves.

### How does an OSPF External Type 1 (E1) route differ from an External Type 2 (E2) route?

- [ ] E1 routes are used only for default routes, while E2 routes are used for connected interfaces
- [ ] E2 routes have a lower administrative distance than E1 routes
- [x] E1 adds the internal OSPF cost to the external seed metric, while E2 keeps only the external seed metric

Both E1 and E2 carry external routes, but E1 combines internal and external cost so closer boundary routers are preferred, whereas E2 keeps the seed metric constant.

### An edge router runs OSPF with default-information originate (without always) and has no default route in its RIB. What does it advertise?

- [ ] It automatically originates 0.0.0.0/0 with a seed metric of 20
- [x] It does not originate a default route into OSPF until a default route exists in its RIB or the always keyword is added
- [ ] It redistributes its connected interfaces as 0.0.0.0/0

Without the always keyword, default-information originate checks the router’s own RIB first and suppresses the default advertisement if no default route is installed.
