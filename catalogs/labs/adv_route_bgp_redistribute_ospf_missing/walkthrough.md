# “The ISP never sees our internal networks”

## See the problem for yourself

Check which prefixes `ISP` has in its BGP table.

On ISP:

```
show ip bgp
```

### What you should see

Omitting the status, origin, and RPKI legends:

```text
     Network          Next Hop            Metric LocPrf Weight Path
 *>   10.140.2.2/32    203.0.113.2              0             0 65010 i
 *>   198.51.100.0     0.0.0.0                  0         32768 i
```

(`show ip bgp` and its columns are explained in “I can’t reach the PCs at the Branch 1 office”.)

`ISP` receives only `R2_EDGE`’s loopback (`10.140.2.2/32`) from AS `65010`, alongside its own `198.51.100.0`. All of the other internal and branch `10.140.x.x` networks are missing.

### Why this matters

Because `10.140.2.2/32` is already present via `203.0.113.2`, the BGP session between `R2_EDGE` and `ISP` is up. The problem is that `R2_EDGE` is not passing its OSPF routes into BGP.

## Find where the fault is

Check the `router bgp` configuration on `R2_EDGE`.

On R2_EDGE:

```
show running-config | section router bgp
```

### What you should see

```text
router bgp 65010
 bgp log-neighbor-changes
 network 10.140.2.2 mask 255.255.255.255
 neighbor 203.0.113.1 remote-as 65000
```

Only the `network` statement for `10.140.2.2/32` is configured. There is no `redistribute ospf` command to copy the enterprise’s OSPF routes into BGP.

### Why this matters

OSPF and BGP keep separate routing tables (as explained in *How BGP works inside one company* and *Passing routes between protocols*). Without redistribution or explicit `network` statements, `R2_EDGE` advertises only `10.140.2.2/32` to `ISP`.

## Redistribute OSPF into BGP

Under `router bgp 65010` on `R2_EDGE`, redistribute OSPF process `10`, including internal and external routes. After `end`, wait about 60 seconds for BGP to advertise the new prefixes to `ISP`.

On R2_EDGE:

```
configure terminal
router bgp 65010
redistribute ospf 10 match internal external 1 external 2
end
<!-- wait 60 -->
```

### How it works

- `redistribute ospf 10 match internal external 1 external 2` tells BGP to copy routes learned from OSPF process `10`.
- By default, redistributing OSPF into BGP includes only internal OSPF routes and skips external (`E1` and `E2`) routes. The branch networks (`10.140.200.0/24`, `10.140.201.0/24`, and `10.140.202.0/24`) are external OSPF routes redistributed by `R4_BRANCH`, so `match internal external 1 external 2` is required to advertise them too.

### What you should see

The prompt returns to `R2_EDGE#`. The `%SYS-5-CONFIG_I` message may appear afterward to note that the configuration changed.

### Why this matters

Including `external 1` and `external 2` ensures both internal core subnets and redistributed branch LANs are advertised to `ISP`.

## Prove that it's fixed

Check `ISP`’s BGP table again, and check `R2_EDGE`’s BGP summary.

On ISP:

```
show ip bgp
```

On R2_EDGE:

```
show ip bgp summary
```

### What you should see

From `ISP` (omitting the status, origin, and RPKI legends):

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

From `R2_EDGE` (omitting memory and activity summary lines):

```text
BGP router identifier 10.140.2.2, local AS number 65010
Neighbor        V           AS MsgRcvd MsgSent   TblVer  InQ OutQ Up/Down  State/PfxRcd
203.0.113.1     4        65000       6      12       13    0    0 00:02:22        1
```

(`show ip bgp summary` is explained in “Our provider connection is up, but nothing goes through it”.)

`ISP` now has all the internal and branch routes from AS `65010`, including `10.140.200.0/24`, `10.140.201.0/24`, and `10.140.202.0/24`. Notice the `?` origin code on every redistributed route, and how BGP carries the OSPF cost into the `Metric` column (while `10.140.2.2/32` keeps `i` and metric `0` from its `network` statement). On `R2_EDGE`, the session to `203.0.113.1` remains up with `1` prefix received (`198.51.100.0`).

### Why this matters

Seeing both internal prefixes and the external branch networks (`10.140.200.0/24`–`10.140.202.0/24`) in `ISP`’s BGP table proves the full `redistribute ospf 10 match internal external 1 external 2` command is working.
