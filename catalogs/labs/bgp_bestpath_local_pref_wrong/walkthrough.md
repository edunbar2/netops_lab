# “Our internet traffic leaves through the other provider”

## See which exit COMPA_EDGE1 picks

Check how `COMPA_EDGE1` ranks both paths to `10.32.32.0/24`, which path wins in its routing table, and whether a route map changes local preference. If the lab just started, give BGP a couple of minutes to finish exchanging routes first.

On COMPA_EDGE1:

```
show ip bgp 10.32.32.0
show ip route 10.32.32.0
show running-config | section route-map
```

### How it works

(`show ip bgp` is explained in “I can’t reach the PCs at the Branch 1 office”, `| section` in “The new branch can’t reach head office”, and BGP local preference in the lesson *How BGP chooses the best path*.)

- `show ip bgp <prefix>` prints full details for every path to one destination, including its `localpref`, whether it is `internal` (iBGP) or `external` (eBGP), and which one is `best`.
- In `show ip route <network>`, `distance 200` (`type internal`) marks an iBGP route, and `distance 20` (`type external`) marks an eBGP route.
- `show running-config | section route-map` shows both the `route-map` definition (`permit 10` and its `set` action) and the BGP `neighbor ... route-map ... in` line that applies it inbound.

### What you should see

From `show ip bgp 10.32.32.0`:

```text
BGP routing table entry for 10.32.32.0/24, version 21
Paths: (2 available, best #1, table default)
  Advertised to update-groups:
     1         
  Refresh Epoch 1
  65000 65302
    10.255.10.2 (metric 11) from 10.255.10.2 (10.255.10.2)
      Origin IGP, metric 0, localpref 100, valid, internal, best
      rx pathid: 0, tx pathid: 0x0
      Updated on Dec 31 2026 19:52:51 UTC
  Refresh Epoch 1
  65000 65302
    198.51.100.5 from 198.51.100.5 (203.0.113.1)
      Origin IGP, localpref 50, valid, external
      rx pathid: 0, tx pathid: 0
      Updated on Dec 31 2026 19:52:22 UTC
```

From `show ip route 10.32.32.0`:

```text
Routing entry for 10.32.32.0/24
  Known via "bgp 65100", distance 200, metric 0
  Tag 65000, type internal
  Last update from 10.255.10.2 00:02:40 ago
  Routing Descriptor Blocks:
  * 10.255.10.2, from 10.255.10.2, 00:02:40 ago
      opaque_ptr 0x7F16B26E4D48 
      Route metric is 0, traffic share count is 1
      AS Hops 2
      Route tag 65000
      MPLS label: none
```

From `show running-config | section route-map`:

```text
 neighbor 198.51.100.5 route-map SET_LOW_LOCAL_PREF in
route-map SET_LOW_LOCAL_PREF permit 10 
 set local-preference 50
```

Your timestamps, update ages, version number, and `opaque_ptr` will differ. `COMPA_EDGE1` receives `10.32.32.0/24` from both `10.255.10.2` (`internal`, `localpref 100`) and its direct eBGP peer `198.51.100.5` (`external`, `localpref 50`). Because higher local preference wins, `COMPA_EDGE1` chooses `10.255.10.2` (`distance 200`, `type internal`).

### Why this matters

`SET_LOW_LOCAL_PREF` lowers the direct provider link’s local preference from the default `100` down to `50`, sending traffic across the internal link to the other edge router instead of out through `198.51.100.5`.

## Remove the low local-preference policy

Detach `SET_LOW_LOCAL_PREF` from the eBGP neighbor `198.51.100.5` and remove the route map clause, then wait about 60 seconds for BGP to update its best path.

On COMPA_EDGE1:

```
configure terminal
router bgp 65100
no neighbor 198.51.100.5 route-map SET_LOW_LOCAL_PREF in
exit
no route-map SET_LOW_LOCAL_PREF permit 10
end
<!-- wait 60 -->
```

### How it works

- `no neighbor 198.51.100.5 route-map SET_LOW_LOCAL_PREF in` stops rewriting local preference on routes learned from `198.51.100.5`, so they return to the default value of `100`.
- `exit` steps back from `config-router` to global configuration mode so `no route-map SET_LOW_LOCAL_PREF permit 10` can remove the route map entry.

### What you should see

The prompt returns to `COMPA_EDGE1#`, and a `%SYS-5-CONFIG_I` message appears (your timestamp will differ). Wait about 60 seconds before checking.

### Why this matters

Removing the policy lets both paths compete at the default local preference of `100` without tearing down the BGP peering.

## Prove that it’s fixed

Check both the BGP table entry and the routing table entry for `10.32.32.0/24` on `COMPA_EDGE1`.

On COMPA_EDGE1:

```
show ip bgp 10.32.32.0
show ip route 10.32.32.0
```

### What you should see

From `show ip bgp 10.32.32.0`:

```text
BGP routing table entry for 10.32.32.0/24, version 27
Paths: (2 available, best #2, table default)
  Advertised to update-groups:
     2         
  Refresh Epoch 1
  65000 65302
    10.255.10.2 (metric 11) from 10.255.10.2 (10.255.10.2)
      Origin IGP, metric 0, localpref 100, valid, internal
      rx pathid: 0, tx pathid: 0
      Updated on Dec 31 2026 19:52:51 UTC
  Refresh Epoch 2
  65000 65302
    198.51.100.5 from 198.51.100.5 (203.0.113.1)
      Origin IGP, localpref 100, valid, external, best
      rx pathid: 0, tx pathid: 0x0
      Updated on Dec 31 2026 19:56:05 UTC
```

From `show ip route 10.32.32.0`:

```text
Routing entry for 10.32.32.0/24
  Known via "bgp 65100", distance 20, metric 0
  Tag 65000, type external
  Last update from 198.51.100.5 00:00:35 ago
  Routing Descriptor Blocks:
  * 198.51.100.5, from 198.51.100.5, 00:00:35 ago
      opaque_ptr 0x7F16B26E5D88 
      Route metric is 0, traffic share count is 1
      AS Hops 2
      Route tag 65000
      MPLS label: none
```

Your timestamps, update ages, version number, and `opaque_ptr` will differ. Both paths now show `localpref 100`, and because they also tie on AS path (`65000 65302`) and `Origin IGP`, BGP prefers `external` (`198.51.100.5`, `best #2`, `distance 20`) over `internal` (`10.255.10.2`).

### Why this matters

`COMPA_EDGE1` now sends traffic for `10.32.32.0/24` straight out to its direct provider (`198.51.100.5`) instead of detouring through `10.255.10.2`.
