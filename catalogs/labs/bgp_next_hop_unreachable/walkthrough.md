# “The branch LAN shows up, but nothing gets to it”

## See the problem for yourself

Check `ISP1`’s BGP routing table for `10.31.31.0/24`, and ping `ISP2`’s link address (`198.51.100.2`) to verify the two provider routers can reach each other.

On ISP1:

```
show ip route bgp
ping 198.51.100.2
```

### How it works

- In `show ip route bgp`, `[20/0]` is an external BGP (eBGP) route with administrative distance `20`; `[200/0]` is an internal BGP (iBGP) route with administrative distance `200`. (`show ip route bgp` itself is explained in “Our provider connection is up, but nothing goes through it”.)

### What you should see

From `show ip route bgp` (codes legend omitted):

```text
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 11 subnets, 3 masks
B        10.10.10.0/24 [20/20] via 198.51.100.6, 00:00:04
B        10.20.20.0/24 [20/0] via 198.51.100.10, 00:00:04
B        10.32.32.0/24 [20/0] via 198.51.100.14, 00:00:04
B        10.100.0.0/30 [20/0] via 198.51.100.6, 00:00:04
B        10.100.0.4/30 [20/0] via 198.51.100.6, 00:00:04
B        10.100.0.8/30 [20/20] via 198.51.100.6, 00:00:04
B        10.255.10.1/32 [20/0] via 198.51.100.6, 00:00:04
B        10.255.10.2/32 [20/11] via 198.51.100.6, 00:00:04
B        10.255.10.10/32 [20/11] via 198.51.100.6, 00:00:04
B        10.255.20.1/32 [20/0] via 198.51.100.10, 00:00:04
B        10.255.32.1/32 [20/0] via 198.51.100.14, 00:00:04
      203.0.113.0/32 is subnetted, 2 subnets
B        203.0.113.2 [200/0] via 198.51.100.2, 00:00:04
```

From `ping 198.51.100.2`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 198.51.100.2, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/1 ms
```

`10.31.31.0/24` (and `10.255.31.1/32`) are absent from `ISP1`’s routing table, even though `ISP1` can reach `ISP2` (`198.51.100.2`) and already learns `203.0.113.2/32` over iBGP.

### Why this matters

The link and iBGP peering between `ISP1` and `ISP2` are up, so something is keeping `10.31.31.0/24` out of `ISP1`’s routing table.

## Find the route the second ISP has

Check `ISP2`’s BGP table and BGP routing table to see whether `ISP2` has a working route to `10.31.31.0/24`.

On ISP2:

```
show ip bgp
show ip route bgp
```

### What you should see

From `show ip bgp` (legends and unrelated routes omitted):

```text
     Network          Next Hop            Metric LocPrf Weight Path
 *>   10.31.31.0/24    198.51.100.22            0             0 65301 i
 *>   10.255.31.1/32   198.51.100.22            0             0 65301 i
```

From `show ip route bgp` (codes legend and unrelated routes omitted):

```text
      10.0.0.0/8 is variably subnetted, 13 subnets, 3 masks
B        10.31.31.0/24 [20/0] via 198.51.100.22, 00:00:11
B        10.255.31.1/32 [20/0] via 198.51.100.22, 00:00:11
```

(`show ip bgp` is explained in “I can’t reach the PCs at the Branch 1 office”.)

`ISP2` has valid best eBGP routes (`*>`, distance `20`) to both `10.31.31.0/24` and `10.255.31.1/32` via `198.51.100.22`.

### Why this matters

Branch 1 is advertising its LAN properly to `ISP2`, so the fault is between `ISP2` and `ISP1`.

## Find the next hop that ISP1 cannot reach

Check `ISP1`’s BGP table for `10.31.31.0/24`, then test whether `ISP1` has a route to that entry’s next hop.

On ISP1:

```
show ip bgp
show ip route 198.51.100.22
```

### How it works

(Why iBGP preserves the external next hop and how `next-hop-self` fixes it are explained in the lesson *How BGP works inside one company*.)

- In `show ip bgp`, an entry marked `* i` without `>` is a valid iBGP route that BGP is not choosing as best—often because its `Next Hop` cannot be reached.

### What you should see

From `show ip bgp` (legends omitted):

```text
     Network          Next Hop            Metric LocPrf Weight Path
 * i  10.10.10.0/24    198.51.100.18           20    100      0 65100 ?
 *>                    198.51.100.6            20             0 65100 ?
 *>   10.20.20.0/24    198.51.100.10            0             0 65200 i
 * i  10.31.31.0/24    198.51.100.22            0    100      0 65301 i
 *>   10.32.32.0/24    198.51.100.14            0             0 65302 i
 * i  10.100.0.0/30    198.51.100.18            0    100      0 65100 ?
 *>                    198.51.100.6             0             0 65100 ?
 *>   10.100.0.4/30    198.51.100.6             0             0 65100 ?
 * i  10.100.0.8/30    198.51.100.18            0    100      0 65100 ?
 *>                    198.51.100.6            20             0 65100 ?
 *>   10.255.10.1/32   198.51.100.6             0             0 65100 i
 * i  10.255.10.2/32   198.51.100.18            0    100      0 65100 i
 *>                    198.51.100.6            11             0 65100 ?
 * i  10.255.10.10/32  198.51.100.18           11    100      0 65100 ?
 *>                    198.51.100.6            11             0 65100 ?
 *>   10.255.20.1/32   198.51.100.10            0             0 65200 i
 * i  10.255.31.1/32   198.51.100.22            0    100      0 65301 i
 *>   10.255.32.1/32   198.51.100.14            0             0 65302 i
 *>   203.0.113.1/32   0.0.0.0                  0         32768 i
 *>i  203.0.113.2/32   198.51.100.2             0    100      0 i
```

From `show ip route 198.51.100.22`:

```text
% Subnet not in table
```

`ISP1` receives `10.31.31.0/24` (and `10.255.31.1/32`) with `Next Hop` `198.51.100.22`, and there is no `>` on either line. `ISP1` has no route to `198.51.100.22` (`% Subnet not in table`). Notice the same problem affects `198.51.100.18` on the other `* i` entries.

### Why this matters

Because `ISP2` kept the customer’s eBGP next hop when passing routes to `ISP1`, and `ISP1` has no route to `198.51.100.22`, `ISP1` cannot install `10.31.31.0/24` into its routing table.

## Make the second ISP advertise itself as the next hop

Configure `neighbor 198.51.100.1 next-hop-self` under `router bgp 65000` on `ISP2`. Wait about 60 seconds after returning to `ISP2#` before checking.

On ISP2:

```
configure terminal
router bgp 65000
neighbor 198.51.100.1 next-hop-self
end
<!-- wait 60 -->
```

### How it works

- `neighbor 198.51.100.1 next-hop-self` tells `ISP2` to replace the external peer’s next hop with its own peering address (`198.51.100.2`) when advertising eBGP-learned routes to `ISP1` (`198.51.100.1`).

### What you should see

The prompt returns to `ISP2#`. Wait about 60 seconds for `ISP2` to send the updated next hops and for `ISP1` to install the routes.

### Why this matters

`ISP1` can already reach `198.51.100.2`, so every iBGP route from `ISP2` will now have a usable next hop.

## Prove that it’s fixed

Check `ISP1`’s BGP routing table and the detailed BGP entry for `10.31.31.0/24`.

On ISP1:

```
show ip route bgp
show ip bgp 10.31.31.0
```

### How it works

- `show ip bgp <prefix>` displays every BGP path for one network: how many are available (`Paths: (1 available, best #1, table default)`), the `next hop from <peer> (<router-id>)` line, and its attributes (`Origin`, `metric`, `localpref`, `valid, internal, best`).

### What you should see

From `show ip route bgp` (codes legend omitted):

```text
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 13 subnets, 3 masks
B        10.10.10.0/24 [20/20] via 198.51.100.6, 00:01:17
B        10.20.20.0/24 [20/0] via 198.51.100.10, 00:01:17
B        10.31.31.0/24 [200/0] via 198.51.100.2, 00:00:32
B        10.32.32.0/24 [20/0] via 198.51.100.14, 00:01:17
B        10.100.0.0/30 [20/0] via 198.51.100.6, 00:01:17
B        10.100.0.4/30 [20/0] via 198.51.100.6, 00:01:17
B        10.100.0.8/30 [200/0] via 198.51.100.2, 00:00:32
B        10.255.10.1/32 [20/0] via 198.51.100.6, 00:01:17
B        10.255.10.2/32 [200/0] via 198.51.100.2, 00:00:32
B        10.255.10.10/32 [20/11] via 198.51.100.6, 00:01:17
B        10.255.20.1/32 [20/0] via 198.51.100.10, 00:01:17
B        10.255.31.1/32 [200/0] via 198.51.100.2, 00:00:32
B        10.255.32.1/32 [20/0] via 198.51.100.14, 00:01:17
      203.0.113.0/32 is subnetted, 2 subnets
B        203.0.113.2 [200/0] via 198.51.100.2, 00:01:17
```

From `show ip bgp 10.31.31.0`:

```text
BGP routing table entry for 10.31.31.0/24, version 15
Paths: (1 available, best #1, table default)
  Advertised to update-groups:
     1         
  Refresh Epoch 1
  65301
    198.51.100.2 from 198.51.100.2 (203.0.113.2)
      Origin IGP, metric 0, localpref 100, valid, internal, best
      rx pathid: 0, tx pathid: 0x0
      Updated on Dec 31 2026 17:20:28 UTC
```

`10.31.31.0/24` and `10.255.31.1/32` are now installed as `[200/0] via 198.51.100.2`, and `show ip bgp 10.31.31.0` reports `198.51.100.2` as the next hop with `valid, internal, best`.

### Why this matters

Changing the next hop to `ISP2`’s own reachable address lets `ISP1` turn the received BGP route into an installed forwarding entry for Branch 1.
