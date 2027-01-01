# “Company B can’t reach the Branch 2 office”

## See the problem for yourself

Check whether `COMPB_EDGE1` receives Branch 2’s LAN (`10.32.32.0/24`) in its BGP table.

First, wait until the BGP session to `ISP1` has been up for a few minutes. On `COMPB_EDGE1`, `show ip bgp summary` shows the session's `Up/Down` time in its last column, and a table that has only just formed can be incomplete.

On COMPB_EDGE1:

```
show ip bgp
```

### What you should see

(`show ip bgp` and its columns, `*`, `>`, `i`, and `Path` are explained in “I can’t reach the PCs at the Branch 1 office”.)

The output below omits the status, origin, and RPKI legends and unrelated routes:

```text
BGP table version is 16, local router ID is 10.255.20.1

     Network          Next Hop            Metric LocPrf Weight Path
 *>   10.31.31.0/24    198.51.100.9                           0 65000 65301 i
 *>   10.255.31.1/32   198.51.100.9                           0 65000 65301 i
 *>   10.255.32.1/32   198.51.100.9                           0 65000 65302 i
```

`COMPB_EDGE1` receives Branch 1’s LAN (`10.31.31.0/24`) and Branch 2’s loopback (`10.255.32.1/32`) from `ISP1` (`198.51.100.9`), but `10.32.32.0/24` is missing.

### Why this matters

Because Branch 2’s loopback (`10.255.32.1/32`) arrives from AS `65302` via `ISP1`, the peering works—something is filtering out `10.32.32.0/24` specifically.

## Find the prefix-list that denies the route

Check the prefix lists, route maps, and BGP configuration on `ISP1`.

On ISP1:

```
show ip prefix-list
show route-map
show running-config | section router bgp
```

### How it works

(`show ip prefix-list` is explained in “Only the core site can’t reach the branch LAN”, and `show route-map` in “Other sites can’t reach any branch network”.)

- When a route map matches a prefix list, read them as a pair: `permit` in the prefix list selects the prefix as a match, and the route map’s `deny` or `permit` decides whether that matched prefix is dropped or allowed.
- Under `router bgp`, `neighbor <ip> route-map <name> out` applies the route map to prefixes advertised out to that neighbor.

### What you should see

From `show ip prefix-list`:

```text
ip prefix-list DENY_BR2: 1 entries
   seq 5 permit 10.32.32.0/24
```

From `show route-map`:

```text
route-map FILTER_BR2, deny, sequence 10
  Match clauses:
    ip address prefix-lists: DENY_BR2 
  Set clauses:
  Policy routing matches: 0 packets, 0 bytes
route-map FILTER_BR2, permit, sequence 20
  Match clauses:
  Set clauses:
  Policy routing matches: 0 packets, 0 bytes
```

From `show running-config | section router bgp`:

```text
router bgp 65000
 bgp log-neighbor-changes
 network 203.0.113.1 mask 255.255.255.255
 neighbor 198.51.100.2 remote-as 65000
 neighbor 198.51.100.2 next-hop-self
 neighbor 198.51.100.6 remote-as 65100
 neighbor 198.51.100.10 remote-as 65200
 neighbor 198.51.100.10 route-map FILTER_BR2 out
 neighbor 198.51.100.14 remote-as 65302
```

`DENY_BR2` matches `10.32.32.0/24` (`seq 5 permit`). `FILTER_BR2` sequence `10` (`deny`) drops anything matching `DENY_BR2`, while sequence `20` (`permit`, no match clauses) lets all other prefixes through. The route map is applied outbound to `198.51.100.10` (`COMPB_EDGE1`, AS `65200`).

### Why this matters

This exact policy drops `10.32.32.0/24` before `ISP1` advertises it to `COMPB_EDGE1`, while allowing `10.255.32.1/32` and all other prefixes through.

## Remove the filter from the outbound policy

Remove the outbound route map from neighbor `198.51.100.10`, delete both clauses of `FILTER_BR2` and the `DENY_BR2` prefix list, and trigger a fresh outbound BGP update. Wait about 60 seconds after the `clear` command for `COMPB_EDGE1` to receive the route.

On ISP1:

```
configure terminal
router bgp 65000
no neighbor 198.51.100.10 route-map FILTER_BR2 out
exit
no route-map FILTER_BR2 deny 10
no route-map FILTER_BR2 permit 20
no ip prefix-list DENY_BR2
end
clear ip bgp 198.51.100.10 out
<!-- wait 60 -->
```

### How it works

- `clear ip bgp 198.51.100.10 out` resends outbound BGP updates to `198.51.100.10` without tearing down the neighbor session, so the policy change takes effect right away.

### What you should see

The prompt returns to `ISP1#`. Wait about 60 seconds before verifying on `COMPB_EDGE1`.

### Why this matters

Removing the outbound policy and refreshing the advertisement lets `ISP1` send `10.32.32.0/24` to `COMPB_EDGE1` without dropping the BGP peering.

## Prove that it’s fixed

Check `COMPB_EDGE1`’s BGP table and confirm `DENY_BR2` is gone on `ISP1`.

On COMPB_EDGE1:

```
show ip bgp
```

On ISP1:

```
show ip prefix-list
```

### What you should see

From `COMPB_EDGE1` (legends and unrelated routes omitted):

```text
BGP table version is 16, local router ID is 10.255.20.1

     Network          Next Hop            Metric LocPrf Weight Path
 *>   10.31.31.0/24    198.51.100.9                           0 65000 65301 i
 *>   10.32.32.0/24    198.51.100.9                           0 65000 65302 i
 *>   10.255.32.1/32   198.51.100.9                           0 65000 65302 i
```

The `BGP table version` moved from `15` to `16`, and `*> 10.32.32.0/24` now appears via `198.51.100.9` with AS path `65000 65302 i`.

On `ISP1`, a `%SYS-5-CONFIG_I: Configured from console by console` message may appear first; it only notes that the configuration changed. `show ip prefix-list` prints nothing because `DENY_BR2` has been removed.

### Why this matters

`COMPB_EDGE1` now has a valid best path to Branch 2’s LAN, and the outbound filter is completely removed from `ISP1`.
