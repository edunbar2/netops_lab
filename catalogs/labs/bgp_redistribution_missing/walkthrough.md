# “Nobody on the internet can reach our office PCs”

## See the problem for yourself

Check which BGP routes `ISP1` currently installs, and ping `COMPA_CORE` (`10.100.0.6`) from `COMPA_EDGE1` to confirm the internal link works.

On ISP1:

```
show ip route bgp
```

On COMPA_EDGE1:

```
ping 10.100.0.6
```

### What you should see

From `ISP1` (codes legend omitted):

```text
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 13 subnets, 3 masks
B        10.10.10.0/24 [200/20] via 198.51.100.2, 00:00:10
B        10.20.20.0/24 [20/0] via 198.51.100.10, 00:00:10
B        10.31.31.0/24 [200/0] via 198.51.100.2, 00:00:10
B        10.32.32.0/24 [20/0] via 198.51.100.14, 00:00:10
B        10.100.0.0/30 [200/0] via 198.51.100.2, 00:00:10
B        10.100.0.4/30 [200/20] via 198.51.100.2, 00:00:10
B        10.100.0.8/30 [200/0] via 198.51.100.2, 00:00:10
B        10.255.10.1/32 [20/0] via 198.51.100.6, 00:00:10
B        10.255.10.2/32 [200/0] via 198.51.100.2, 00:00:10
B        10.255.10.10/32 [200/11] via 198.51.100.2, 00:00:10
B        10.255.20.1/32 [20/0] via 198.51.100.10, 00:00:10
B        10.255.31.1/32 [200/0] via 198.51.100.2, 00:00:10
B        10.255.32.1/32 [20/0] via 198.51.100.14, 00:00:10
      203.0.113.0/32 is subnetted, 2 subnets
B        203.0.113.2 [200/0] via 198.51.100.2, 00:00:10
```

From `COMPA_EDGE1`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.100.0.6, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/1 ms
```

(`show ip route bgp` is explained in “Our provider connection is up, but nothing goes through it”; administrative distance `200` vs `20` is explained in “The branch LAN shows up, but nothing gets to it”.)

`ISP1` already has `10.10.10.0/24`, `10.100.0.0/30`, `10.100.0.4/30`, `10.100.0.8/30`, and `10.255.10.10/32`, but it learns all of them through `198.51.100.2` (iBGP from `ISP2`, distance `200`), not through its direct eBGP peer `COMPA_EDGE1` (`198.51.100.6`, distance `20`). The only route `ISP1` installs via `198.51.100.6` is `10.255.10.1/32`. Meanwhile, `COMPA_EDGE1` reaches `10.100.0.6` with `100 percent (5/5)`.

### Why this matters

Company A’s office routes are reaching `ISP1` only through `198.51.100.2` (the other edge router’s path via `ISP2`), not from `COMPA_EDGE1`, even though `COMPA_EDGE1` has working connectivity to `COMPA_CORE` and to `ISP1`.

## Find which company routes the edge learns

Check OSPF routes, BGP neighbor status, and the `router bgp` configuration on `COMPA_EDGE1`.

On COMPA_EDGE1:

```
show ip route ospf
show ip bgp summary
show running-config | section router bgp
```

### What you should see

From `show ip route ospf` (codes legend omitted):

```text
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 15 subnets, 3 masks
O        10.10.10.0/24 [110/20] via 10.100.0.6, 00:00:50, Ethernet0/2
O        10.100.0.8/30 [110/20] via 10.100.0.6, 00:00:50, Ethernet0/2
                       [110/20] via 10.100.0.2, 00:00:40, Ethernet0/1
O        10.255.10.2/32 [110/11] via 10.100.0.2, 00:00:41, Ethernet0/1
O        10.255.10.10/32 [110/11] via 10.100.0.6, 00:00:50, Ethernet0/2
```

From `show ip bgp summary` (memory and activity summary lines omitted):

```text
BGP router identifier 10.255.10.1, local AS number 65100
Neighbor        V           AS MsgRcvd MsgSent   TblVer  InQ OutQ Up/Down  State/PfxRcd
198.51.100.5    4        65000      14       5        2    0    0 00:01:11        8
```

From `show running-config | section router bgp`:

```text
router bgp 65100
 bgp log-neighbor-changes
 network 10.255.10.1 mask 255.255.255.255
 neighbor 198.51.100.5 remote-as 65000
```

(`show ip bgp summary` and `show running-config | section router bgp` are explained in earlier BGP walkthroughs.)

`COMPA_EDGE1` learns `10.10.10.0/24`, `10.100.0.8/30`, `10.255.10.2/32`, and `10.255.10.10/32` via OSPF, and its eBGP session to `198.51.100.5` (AS `65000`) is established (`8` prefixes received). Under `router bgp 65100`, however, it only has a `network` statement for `10.255.10.1` and no `redistribute ospf` command.

### Why this matters

Because nothing tells BGP to take routes from OSPF, `COMPA_EDGE1` advertises only its loopback (`10.255.10.1/32`) to `ISP1`.

## Compare with what the ISP receives

Inspect `ISP1`’s BGP table before making a change.

On ISP1:

```
show ip bgp
```

### What you should see

`ISP1`’s BGP table (legends omitted):

```text
     Network          Next Hop            Metric LocPrf Weight Path
 *>i  10.10.10.0/24    198.51.100.2            20    100      0 65100 ?
 *>   10.20.20.0/24    198.51.100.10            0             0 65200 i
 *>i  10.31.31.0/24    198.51.100.2             0    100      0 65301 i
 *>   10.32.32.0/24    198.51.100.14            0             0 65302 i
 *>i  10.100.0.0/30    198.51.100.2             0    100      0 65100 ?
 *>i  10.100.0.4/30    198.51.100.2            20    100      0 65100 ?
 *>i  10.100.0.8/30    198.51.100.2             0    100      0 65100 ?
 *>   10.255.10.1/32   198.51.100.6             0             0 65100 i
 *>i  10.255.10.2/32   198.51.100.2             0    100      0 65100 i
 *>i  10.255.10.10/32  198.51.100.2            11    100      0 65100 ?
 *>   10.255.20.1/32   198.51.100.10            0             0 65200 i
 *>i  10.255.31.1/32   198.51.100.2             0    100      0 65301 i
 *>   10.255.32.1/32   198.51.100.14            0             0 65302 i
 *>   203.0.113.1/32   0.0.0.0                  0         32768 i
 *>i  203.0.113.2/32   198.51.100.2             0    100      0 i
```

(`show ip bgp` and the `?` origin code for redistributed routes are explained in “I can’t reach the PCs at the Branch 1 office”.)

Notice that `10.10.10.0/24` is already present via `198.51.100.2` (`*>i`, AS path `65100 ?`), so it is already redistributed by Company A’s other edge router. There is no path for `10.10.10.0/24` through `198.51.100.6`.

### Why this matters

Saving this baseline prevents confusion later: checking only whether `10.10.10.0/24` exists on `ISP1` would miss the fault. The real change after the fix will be a second path through `198.51.100.6`.

## Redistribute OSPF into BGP

Add `redistribute ospf 10` under `router bgp 65100` on `COMPA_EDGE1`. Wait about 60 seconds after returning to `COMPA_EDGE1#` before checking.

On COMPA_EDGE1:

```
configure terminal
router bgp 65100
redistribute ospf 10
end
<!-- wait 60 -->
```

### How it works

(Redistributing between protocols and into BGP are explained in the lessons *Passing routes between protocols* and *How BGP works inside one company*.)

- `redistribute ospf 10` under `router bgp 65100` takes internal OSPF routes from process `10` on `COMPA_EDGE1` and advertises them into BGP (with origin `?`, incomplete).

### What you should see

The prompt returns to `COMPA_EDGE1#`. Wait about 60 seconds for BGP to advertise the redistributed prefixes to `ISP1`.

### Why this matters

`COMPA_EDGE1` now advertises Company A’s OSPF networks directly to `ISP1` over eBGP instead of leaving all of them to the other edge router.

## Prove that it’s fixed

Check `ISP1`’s BGP routing table and the detailed BGP entry for `10.10.10.0/24`.

On ISP1:

```
show ip route bgp
show ip bgp 10.10.10.0
```

### What you should see

From `show ip route bgp` (codes legend omitted):

```text
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 13 subnets, 3 masks
B        10.10.10.0/24 [20/20] via 198.51.100.6, 00:00:54
B        10.20.20.0/24 [20/0] via 198.51.100.10, 00:01:23
B        10.31.31.0/24 [200/0] via 198.51.100.2, 00:01:23
B        10.32.32.0/24 [20/0] via 198.51.100.14, 00:01:23
B        10.100.0.0/30 [20/0] via 198.51.100.6, 00:00:54
B        10.100.0.4/30 [20/0] via 198.51.100.6, 00:00:54
B        10.100.0.8/30 [200/0] via 198.51.100.2, 00:01:23
B        10.255.10.1/32 [20/0] via 198.51.100.6, 00:01:23
B        10.255.10.2/32 [200/0] via 198.51.100.2, 00:01:23
B        10.255.10.10/32 [20/11] via 198.51.100.6, 00:00:54
B        10.255.20.1/32 [20/0] via 198.51.100.10, 00:01:23
B        10.255.31.1/32 [200/0] via 198.51.100.2, 00:01:23
B        10.255.32.1/32 [20/0] via 198.51.100.14, 00:01:23
      203.0.113.0/32 is subnetted, 2 subnets
B        203.0.113.2 [200/0] via 198.51.100.2, 00:01:23
```

From `show ip bgp 10.10.10.0`:

```text
BGP routing table entry for 10.10.10.0/24, version 17
Paths: (2 available, best #1, table default)
  Advertised to update-groups:
     1          2         
  Refresh Epoch 1
  65100
    198.51.100.6 from 198.51.100.6 (10.255.10.1)
      Origin incomplete, metric 20, localpref 100, valid, external, best
      rx pathid: 0, tx pathid: 0x0
      Updated on Dec 31 2026 17:23:29 UTC
  Refresh Epoch 1
  65100
    198.51.100.2 from 198.51.100.2 (203.0.113.2)
      Origin incomplete, metric 20, localpref 100, valid, internal
      rx pathid: 0, tx pathid: 0
      Updated on Dec 31 2026 17:22:59 UTC
```

(`show ip bgp <prefix>` is explained in “The branch LAN shows up, but nothing gets to it”. `Origin incomplete` matches the `?` code shown in `show ip bgp`.)

Before the fix, `ISP1` already had `10.10.10.0/24` through `198.51.100.2`. The proof of the fix is `Paths: (2 available, best #1, table default)` with the new `external, best` path through `198.51.100.6` (`10.255.10.1`), which also replaces the `200/20` route via `198.51.100.2` with `[20/20] via 198.51.100.6` in `show ip route bgp` (alongside `10.100.0.0/30`, `10.100.0.4/30`, and `10.255.10.10/32`).

### Why this matters

`COMPA_EDGE1` now redistributes Company A’s internal OSPF routes into BGP, giving `ISP1` a direct eBGP path through `198.51.100.6` in addition to the existing path through `198.51.100.2`.
