# “I can’t reach the PCs at the Branch 1 office”

## See the problem

Check whether `ISP2` has a BGP route for Branch 1's LAN (`10.31.31.0/24`), and check whether `BRANCH1`'s BGP session with its provider is up.

On ISP2:

```
show ip bgp
```

On BRANCH1:

```
show ip bgp summary
```

### How it works

(AS numbers and how BGP neighbors work are explained in the lesson *How networks trade routes with BGP*.)

- `show ip bgp` lists the routes in the BGP table. `*` means valid, `>` means best, and `i` next to `>` means learned from an internal BGP neighbor. `Path` shows the AS numbers the route passed through; the `i` at the end means it was originated with a `network` command (`?` means redistributed).
- `show ip bgp summary` gives one line per BGP neighbor. When `State/PfxRcd` shows a number instead of a word like `Idle` or `Active`, the session is established and that number is how many prefixes the neighbor sent.

### What you should see

The `ISP2` output (status/origin/RPKI legends and unrelated routes omitted to keep the lines that matter):

```text
     Network          Next Hop            Metric LocPrf Weight Path
 *>i  10.32.32.0/24    198.51.100.1             0    100      0 65302 i
 *>   10.255.31.1/32   198.51.100.22            0             0 65301 i
 *>i  10.255.32.1/32   198.51.100.1             0    100      0 65302 i
```

`ISP2` sees Branch 2's LAN (`10.32.32.0/24`) and Branch 1's loopback (`10.255.31.1/32`), both with `i` origin, but `10.31.31.0/24` is missing.

The `BRANCH1` output (memory and activity summary lines omitted):

```text
BGP router identifier 10.255.31.1, local AS number 65301
Neighbor        V           AS MsgRcvd MsgSent   TblVer  InQ OutQ Up/Down  State/PfxRcd
198.51.100.21   4        65000       9       5       10    0    0 00:01:13        8
```

`BRANCH1`'s session to AS `65000` is established. The number after `State/PfxRcd` is how many prefixes the ISP sent, and it can differ from the `8` in the example above (a run on the lab server showed `13`), so your count may be different. What matters is that it is a number, not `Idle` or `Active`.

### Why this matters

Because the session is up and `10.255.31.1/32` already reaches `ISP2`, the problem is not the peering—`BRANCH1` is simply not advertising `10.31.31.0/24`.

## Check what BRANCH1 announces

Read the `router bgp` configuration on `BRANCH1`.

On BRANCH1:

```
show running-config | section router bgp
```

### How it works

- Under `router bgp`, `network <prefix> mask <subnet-mask>` tells BGP to advertise a route that matches that exact prefix and mask in the routing table. Unlike OSPF, it uses a regular subnet mask, not a wildcard mask.

### What you should see

```text
router bgp 65301
 bgp log-neighbor-changes
 network 10.255.31.1 mask 255.255.255.255
 neighbor 198.51.100.21 remote-as 65000
```

Only the loopback (`10.255.31.1/32`) is listed. `10.31.31.0/24` is missing.

### Why this matters

BGP never advertises a connected LAN automatically, so without a `network` statement the provider never hears about it.

## Compare with BRANCH2, which announces its LAN

Check how `BRANCH2` configures BGP for comparison.

On BRANCH2:

```
show running-config | section router bgp
```

### What you should see

```text
router bgp 65302
 bgp log-neighbor-changes
 network 10.32.32.0 mask 255.255.255.0
 network 10.255.32.1 mask 255.255.255.255
 neighbor 198.51.100.13 remote-as 65000
```

`BRANCH2` includes a `network` statement for its LAN (`10.32.32.0 mask 255.255.255.0`) alongside its loopback.

### Why this matters

This confirms the exact pattern needed on `BRANCH1`.

## Announce the LAN from BRANCH1

Add the missing `network` statement under `router bgp 65301` on `BRANCH1`.

On BRANCH1:

```
configure terminal
router bgp 65301
network 10.31.31.0 mask 255.255.255.0
end
<!-- wait 60 -->
```

### What you should see

The prompt returns to `BRANCH1#`. Wait about 60 seconds for the update to reach `ISP2`.

### Why this matters

`BRANCH1` now advertises its `/24` LAN prefix into BGP without disturbing its existing peering or loopback announcement.

## Prove that it’s fixed

Check `ISP2`'s BGP table again, and run the gateway ping on `BR1_PC`.

On ISP2:

```
show ip bgp
```

On BR1_PC:

```
ping -c 4 10.31.31.1
```

### What you should see

The `ISP2` output (legends and unrelated routes omitted):

```text
     Network          Next Hop            Metric LocPrf Weight Path
 *>   10.31.31.0/24    198.51.100.22            0             0 65301 i
 *>i  10.32.32.0/24    198.51.100.1             0    100      0 65302 i
 *>   10.255.31.1/32   198.51.100.22            0             0 65301 i
```

And on `BR1_PC`:

```text
64 bytes from 10.31.31.1: seq=0 ttl=255 time=1.626 ms
64 bytes from 10.31.31.1: seq=1 ttl=255 time=1.657 ms
64 bytes from 10.31.31.1: seq=2 ttl=255 time=1.444 ms
64 bytes from 10.31.31.1: seq=3 ttl=255 time=1.529 ms

--- 10.31.31.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
```

Notice that `10.31.31.1` is `BR1_PC`'s own local gateway, so that ping does not prove the BGP fix—it only confirms the PC can reach `BRANCH1` on its own LAN. The proof of the fix is the new `*> 10.31.31.0/24` entry in `ISP2`'s BGP table via `198.51.100.22` with AS path `65301 i`.

### Why this matters

Always make sure your final test actually exercises the thing you fixed—here, the ISP's BGP table confirms Branch 1's LAN is now advertised across the backbone.
