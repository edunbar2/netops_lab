# How BGP chooses the best path

Reading time: 3 minutes

Inside a local network, OSPF (Open Shortest Path First) compares link speed to choose the fastest path. BGP works differently. Because BGP links independent organizations with business policies, BGP **ignores raw link speed**. Once a candidate route has a reachable **NEXT_HOP** (the next router on the path), BGP walks a strict ordered checklist of **path attributes** until one winner remains.

Think of BGP as a corporate travel coordinator comparing flights to the same city. First, the coordinator checks one basic rule: can you actually reach the departure gate (is the `NEXT_HOP` reachable)? Unreachable options are dropped immediately. Next, the coordinator walks the company’s ranked policy checklist from top to bottom, stopping at the first tie-breaker that decides a winner.

On Cisco routers, BGP evaluates candidate paths in this order:

1. **Highest Weight (Cisco-proprietary):** local to one router and never advertised. Locally originated routes default to `32768`; neighbor-learned routes default to `0`.
2. **Highest Local Preference (`LOCAL_PREF`):** shared across the entire AS via iBGP (default `100`). Raising it on one edge router steers **outbound** traffic for the whole company out that exit.
3. **Locally originated:** prefers routes originated on this router (via `network`, `aggregate-address`, or redistribution) over peer-learned paths.
4. **Shortest `AS_PATH`:** prefers the fewest AS hops. Engineers sometimes prepend their own AS number to make a backup path look longer.
5. **Lowest Origin type:** prefers `IGP` (`i`, from `network`) over `EGP` (`e`, historic) over `Incomplete` (`?`, from redistribution).
6. **Lowest MED (Multi-Exit Discriminator):** a non-transitive hint (default `0`) sent to an **adjacent AS** to influence **inbound** entry selection. By default, MED is compared only among routes from the **same neighbor AS**.
7. **eBGP over iBGP:** prefers a route learned from another company (eBGP) over one learned inside the same company (iBGP).

```networks
title: Steering outbound and inbound traffic between AS 64496 and AS 64497
Edge-1 (Preferred) | Sets LOCAL_PREF 200 on received routes | Sends MED 50 outbound
Edge-2 (Backup) | Keeps default LOCAL_PREF 100 | Sends MED 200 outbound
Result | Outbound leaves via Edge-1 (higher LOCAL_PREF) | Inbound enters via Edge-1 (lower MED)
caption: Higher Local Preference steers outbound exits; lower MED hints where a neighbor AS should enter.
```

If paths still tie after step 7, BGP compares the lowest IGP cost to `NEXT_HOP`, then oldest eBGP path and lowest Router ID (each router’s unique identifier). Notice the pairing: **Local Preference** (higher wins) steers **outbound** traffic inside your AS, while **MED** (lower wins) hints to a neighbor AS on **inbound** traffic.

## Words to know

- **Path attributes:** properties carried with a BGP route (such as `LOCAL_PREF`, `AS_PATH`, and `MED`) used to rank paths.
- **Weight:** a Cisco-proprietary, router-local score (highest wins; defaults to `32768` local, `0` learned), never advertised.
- **Local Preference (`LOCAL_PREF`):** an AS-wide attribute (default `100`, highest wins) steering outbound traffic toward a preferred exit.
- **Origin type:** records how a route entered BGP, ranked best to worst as `IGP`, `EGP`, then `Incomplete`.
- **MED (Multi-Exit Discriminator):** a non-transitive attribute (default `0`, lowest wins) advising an adjacent AS on inbound entry.

## Check yourself

### Two BGP paths to 203.0.113.0/24 have reachable next hops and equal Weight. Path A has Local Preference 200 with a 4-hop AS_PATH; Path B has Local Preference 100 with a 1-hop AS_PATH. Which path wins?

- [x] Path A, because Local Preference is evaluated before AS_PATH and the higher value wins
- [ ] Path B, because a shorter AS_PATH always overrides Local Preference
- [ ] Neither, because BGP averages Local Preference with interface bandwidth

BGP walks its best-path checklist strictly in order. Because Local Preference is checked before AS_PATH, Path A’s higher Local Preference (200) wins immediately.

### How does Weight differ from Local Preference on a Cisco router?

- [ ] Weight prefers the lowest value, while Local Preference prefers the highest value
- [ ] Weight is sent to eBGP neighbors, while Local Preference stays on one router
- [x] Weight is Cisco-proprietary and local to a single router, while Local Preference is shared across the entire AS via iBGP

Both Weight and Local Preference prefer the highest number, but Weight never leaves the router where it is set, whereas Local Preference propagates to all iBGP peers in the AS.

### Which BGP path attribute is designed to hint to an adjacent AS which of two shared links it should use for inbound traffic toward your network?

- [ ] Weight, set to a lower number on the preferred link
- [x] MED (Multi-Exit Discriminator), set to a lower number on the preferred entry link
- [ ] Origin type, set to Incomplete on the preferred link

MED is sent to a neighboring AS to influence inbound traffic across multiple links between the two ASes, and the lower MED value is preferred.

### By default, when does BGP compare the MED attribute between two competing paths?

- [x] Only when both paths are learned from the same neighboring autonomous system
- [ ] Only when both paths have a Weight greater than 32768
- [ ] Whenever one path is learned over eBGP and the other over iBGP

MED is a non-transitive metric whose meaning belongs to the advertising neighbor AS, so BGP compares MED by default only between routes arriving from that same neighbor AS.
