# “The internet test network never shows up”

## See the problem for yourself

Check the BGP routes on `R2_EDGE`, and ping `ISP` (`203.0.113.1`) to confirm the edge link works.

On R2_EDGE:

```
show ip route bgp
ping 203.0.113.1
```

### What you should see

From `show ip route bgp` (codes legend omitted):

```text
Gateway of last resort is 203.0.113.1 to network 0.0.0.0
```

From `ping 203.0.113.1`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 203.0.113.1, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

(`show ip route bgp` is explained in “Our provider connection is up, but nothing goes through it”.)

`R2_EDGE` can reach `203.0.113.1` (`5/5`), yet `show ip route bgp` lists no BGP routes—`198.51.100.0/24` is missing.

### Why this matters

Because the link to `ISP` is up, the missing prefix must be either not advertised by `ISP` or filtered between them.

## Find the network the ISP advertises

Check `ISP`’s connected routes, its BGP table, and every `network` line in its configuration.

On ISP:

```
show ip route connected
show ip bgp
show running-config | include network
```

### What you should see

From `show ip route connected` (codes legend omitted):

```text
Gateway of last resort is not set

      9.0.0.0/32 is subnetted, 1 subnets
C        9.9.9.9 is directly connected, Loopback0
      198.51.100.0/24 is variably subnetted, 2 subnets, 2 masks
C        198.51.100.0/24 is directly connected, Ethernet0/1
L        198.51.100.1/32 is directly connected, Ethernet0/1
      203.0.113.0/24 is variably subnetted, 2 subnets, 2 masks
C        203.0.113.0/30 is directly connected, Ethernet0/0
L        203.0.113.1/32 is directly connected, Ethernet0/0
```

From `show ip bgp` (legends omitted):

```text
     Network          Next Hop            Metric LocPrf Weight Path
 *>   10.140.1.1/32    203.0.113.2             11             0 65010 ?
 *>   10.140.2.2/32    203.0.113.2              0             0 65010 i
 *>   10.140.3.3/32    203.0.113.2             21             0 65010 ?
 *>   10.140.4.4/32    203.0.113.2             31             0 65010 ?
 *>   10.140.12.0/30   203.0.113.2              0             0 65010 ?
 *>   10.140.13.0/30   203.0.113.2             20             0 65010 ?
 *>   10.140.34.0/30   203.0.113.2             30             0 65010 ?
 *>   10.140.100.0/22  203.0.113.2             21             0 65010 ?
 *>   10.140.200.0/24  203.0.113.2             20             0 65010 ?
 *>   10.140.201.0/24  203.0.113.2             20             0 65010 ?
 *>   10.140.202.0/24  203.0.113.2             20             0 65010 ?
```

From `show running-config | include network`:

```text
 network 10.140.0.0 0.0.255.255 area 0
 network 198.51.100.0 mask 255.255.255.128
```

(`show ip route connected` is explained in “The new network never appears anywhere else”; `show ip bgp` is explained in “I can’t reach the PCs at the Branch 1 office”.)

`ISP` receives all of AS `65010`’s routes over BGP—so the peering is up—and has `198.51.100.0/24` connected on `Ethernet0/1`. Yet `198.51.100.0/24` is not in `ISP`’s own BGP table, and its BGP `network` line specifies mask `255.255.255.128` (`/25`). (The first `network` line in the output belongs to OSPF, which uses a wildcard mask.)

### Why this matters

If `ISP` does not put `198.51.100.0/24` into its own BGP table, it can never advertise it to `R2_EDGE`.

## Check the mask against the route table

Look up `198.51.100.0` in `ISP`’s routing table to compare the exact route prefix and mask.

On ISP:

```
show ip route 198.51.100.0
```

### How it works

- Under `router bgp`, `network <prefix> mask <subnet-mask>` does not create a route or match subnets inside a range. It injects a route into BGP only when the routing table holds an entry matching **both** the exact network address and the exact subnet mask.

### What you should see

```text
Routing entry for 198.51.100.0/24, 2 known subnets
  Attached (2 connections)
  Variably subnetted with 2 masks
C        198.51.100.0/24 is directly connected, Ethernet0/1
L        198.51.100.1/32 is directly connected, Ethernet0/1
```

The routing table has `198.51.100.0/24` (`255.255.255.0`), not `198.51.100.0/25` (`255.255.255.128`).

### Why this matters

Because `/25` does not exactly match the `/24` connected route, BGP ignores the `network` statement and advertises nothing.

## Set the network statement to the route the ISP really has

Remove the `/25` `network` statement and add the `/24` statement matching the routing table. Wait about 60 seconds after returning to `ISP#` before checking.

On ISP:

```
configure terminal
router bgp 65000
no network 198.51.100.0 mask 255.255.255.128
network 198.51.100.0 mask 255.255.255.0
end
<!-- wait 60 -->
```

### What you should see

The prompt returns to `ISP#`. Wait about 60 seconds for BGP to install the prefix and send it to `R2_EDGE`.

### Why this matters

`network 198.51.100.0 mask 255.255.255.0` matches `C 198.51.100.0/24` exactly, so BGP originates and advertises it.

## Prove that it’s fixed

Check `ISP`’s BGP table and `R2_EDGE`’s BGP routing table.

On ISP:

```
show ip bgp
```

On R2_EDGE:

```
show ip route bgp
```

### What you should see

After waiting on `ISP`, the change message appears by itself (your timestamp will differ):

```text
*Dec 31 17:07:08.093: %SYS-5-CONFIG_I: Configured from console by console
```

From `show ip bgp` on `ISP` (legends omitted):

```text
     Network          Next Hop            Metric LocPrf Weight Path
 *>   10.140.1.1/32    203.0.113.2             11             0 65010 ?
 *>   10.140.2.2/32    203.0.113.2              0             0 65010 i
 *>   10.140.3.3/32    203.0.113.2             21             0 65010 ?
 *>   10.140.4.4/32    203.0.113.2             31             0 65010 ?
 *>   10.140.12.0/30   203.0.113.2              0             0 65010 ?
 *>   10.140.13.0/30   203.0.113.2             20             0 65010 ?
 *>   10.140.34.0/30   203.0.113.2             30             0 65010 ?
 *>   10.140.100.0/22  203.0.113.2             21             0 65010 ?
 *>   10.140.200.0/24  203.0.113.2             20             0 65010 ?
 *>   10.140.201.0/24  203.0.113.2             20             0 65010 ?
 *>   10.140.202.0/24  203.0.113.2             20             0 65010 ?
 *>   198.51.100.0     0.0.0.0                  0         32768 i
```

From `show ip route bgp` on `R2_EDGE` (codes legend omitted):

```text
Gateway of last resort is 203.0.113.1 to network 0.0.0.0

B     198.51.100.0/24 [20/0] via 203.0.113.1, 00:01:03
```

In `ISP`’s BGP table, `Next Hop 0.0.0.0` and `Weight 32768` mark a locally originated route, and IOS omits `/24` on the `198.51.100.0` line because `/24` is its default classful mask. `R2_EDGE` installs `B 198.51.100.0/24 [20/0] via 203.0.113.1`.

### Why this matters

`198.51.100.0/24` is now originated by `ISP` and learned over eBGP on `R2_EDGE`.
