# How prefix lists and route maps decide

Reading time: 3 minutes

Advertising every route in sight clutters routing tables and leaks private subnets. Engineers control which routes enter, leave, or get modified with **prefix lists**, **route maps**, **distribute lists**, and **route summarization** (combining adjacent subnets into one shorter route).

Picture a company mailroom sorting route cards. A **prefix list** is a stencil that checks two things at once: the network prefix **and** the prefix length (subnet mask). Entries run top-down by sequence number, stopping at the first match. Anything unmatched hits a hidden **implicit deny** at the end and is dropped.

Prefix lists match strictly unless you specify a length range:

- **Exact match:** `permit 192.0.2.0/24` matches only `192.0.2.0/24`, never `192.0.2.1/32` or `192.0.2.0/25`. Likewise, permitting only a `/32` blocks `/24` networks.
- **Range match (`ge` / `le`):** adding `ge 24 le 26` permits prefixes in that block with masks from `/24` to `/26`.

A **route map** is the mailroom’s full rulebook. It contains numbered `permit` or `deny` clauses, each pairing **`match`** criteria (such as a prefix list) with optional **`set`** actions (such as changing a metric or OSPF metric type). Clauses run top-down until the first match, and every route map ends with an **implicit deny**. If you write a `deny` clause for one prefix and forget a trailing empty `permit` clause, every other route is dropped too.

```networks
title: Route map filtering versus an OSPF inbound distribute list
Route Map Clause 10 | Match prefix list (10.20.0.0/16 ge 24 le 24) | Permit and set metric-type E1
Route Map End | Unmatched prefixes | Dropped by implicit deny
OSPF Distribute List (in) | LSDB keeps all LSAs unchanged | Local RIB blocks denied routes
caption: Route maps filter and modify routes; an OSPF distribute list filters only the local RIB.
```

In OSPF, an inbound **distribute list** (`distribute-list ... in`) acts like a tray filter on one clerk’s desk. Because every router in an OSPF area must share an identical **Link-State Database (LSDB)**, a distribute list does **not** remove LSAs (link-state advertisements, individual OSPF route records) from the LSDB or stop flooding to neighbors. It only blocks matched routes from entering that router’s local **RIB**.

Finally, **route summarization** merges contiguous subnets into one shorter prefix (such as `10.10.0.0/24` through `10.10.3.0/24` into `10.10.0.0/22`). Picking the exact **summary mask** is critical: too long leaves gaps, while too short swallows neighboring subnets you never meant to advertise.

## Words to know

- **Prefix list:** an ordered filter matching both network prefix and mask length, ending in an implicit deny.
- **ge and le:** prefix-list keywords matching a minimum (`ge`) and maximum (`le`) prefix length.
- **Route map:** numbered `permit`/`deny` clauses combining `match` checks and `set` actions, ending in an implicit deny.
- **Distribute list (OSPF):** an inbound filter blocking routes from the local RIB without altering the OSPF LSDB.
- **Summary mask:** the shorter mask combining contiguous subnets into one summary route.

## Check yourself

### A prefix list has a single line permitting 198.51.100.0/24 with no ge or le keywords. What does it match?

- [ ] Any subnet inside 198.51.100.0/24, including /25 and /32 prefixes
- [x] Only the exact prefix 198.51.100.0 with a /24 mask
- [ ] Every /24 network on the router regardless of address

Without ge or le keywords, a prefix list requires an exact match on both the network bits and the prefix length.

### In what order does a route map evaluate its numbered permit and deny clauses?

- [ ] It runs all deny clauses last, after every permit clause has been checked
- [x] It checks clauses from top to bottom and stops at the first clause that matches
- [ ] It applies every matching clause at once and combines their set actions

A route map processes its numbered clauses in sequence from lowest to highest and stops at the first match, applying any set actions in that clause.

### You apply an inbound distribute list under OSPF on Router A to block 10.40.1.0/24. What happens to the OSPF LSDB and neighboring routers?

- [ ] Router A deletes the LSA from its LSDB and stops flooding it to neighbors
- [ ] Every router in the same OSPF area removes 10.40.1.0/24 from its routing table
- [x] Router A keeps the LSA in its LSDB and still floods it, but blocks the route from entering its own local RIB

Because routers in an OSPF area must share an identical LSDB, an inbound distribute list filters only what enters the local router’s RIB.

### What is the risk of using a summary mask that is too short (for example, /20 instead of /22)?

- [x] The summary can swallow neighboring subnets that belong elsewhere and attract traffic meant for another part of the network
- [ ] Routers will drop all routes inside the summary as invalid
- [ ] OSPF will stop forming neighbor adjacencies on all interfaces

A shorter mask covers a wider address block. If the summary is wider than the subnets you actually own, it can overlap other networks and misdirect traffic.
