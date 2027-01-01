# “WAN traffic keeps going through the backup router”

## See the problem for yourself

Check which next hop and metric `DIST1` uses to reach `10.100.30.1`, then trace the path the packets take.

On DIST1:

```
show ip route 10.100.30.1
traceroute 10.100.30.1
```

### What you should see

(`show ip route <network>` is explained in “Why does our traffic use the slow backup link?”, and `traceroute` in “I can’t reach the shared folder on the other side”.)

From `show ip route 10.100.30.1`:

```text
Routing entry for 10.100.30.0/24
  Known via "ospf 10", distance 110, metric 30, type intra area
  Last update from 10.100.0.2 on Ethernet0/2, 00:03:15 ago
  Routing Descriptor Blocks:
  * 10.100.0.2, from 3.3.3.3, 00:03:15 ago, via Ethernet0/2
      Route metric is 30, traffic share count is 1
```

From `traceroute 10.100.30.1`:

```text
Tracing the route to 10.100.30.1
VRF info: (vrf in name/id, vrf out name/id)
  1 10.100.0.2 2 msec 1 msec 1 msec
  2 10.100.22.2 2 msec 1 msec 1 msec
```

Your route age and millisecond times will differ. `DIST1` forwards `10.100.30.1` to `10.100.0.2` (`DIST2`, via `Ethernet0/2`) with a total OSPF metric of `30`, taking two hops to reach `WAN1` (`10.100.22.2`).

### Why this matters

Traffic is detouring through the backup distribution router (`DIST2`) instead of using `DIST1`’s own direct link to `WAN1`.

## Find the cost on the primary link

Inspect `DIST1`’s `Ethernet0/0` configuration and compare the OSPF interface costs on `DIST1` and `DIST2`.

On DIST1:

```
show running-config interface Ethernet0/0
show ip ospf interface brief
```

On DIST2:

```
show ip ospf interface brief
```

### What you should see

(`show ip ospf interface brief` and OSPF interface cost are explained in “The new branch can’t reach head office” and “Traffic from DIST1 takes the long way to CORE1”.)

From `DIST1`’s `show running-config interface Ethernet0/0` (header lines omitted):

```text
interface Ethernet0/0
 description to WAN1
 ip address 10.100.12.1 255.255.255.252
 ip ospf cost 500
 service-policy output WAN-EDGE-OUT
end
```

From `DIST1`’s `show ip ospf interface brief`:

```text
Interface    PID   Area            IP Address/Mask    Cost  State Nbrs F/C
Lo0          10    0               10.100.255.1/32    1     LOOP  0/0
Et0/2        10    0               10.100.0.1/30      10    BDR   1/1
Et0/1.99     10    0               10.100.99.11/24    10    DR    0/0
Et0/1.30     10    0               10.100.31.11/24    10    DR    0/0
Et0/1.20     10    0               10.100.20.11/24    10    DR    0/0
Et0/1.10     10    0               10.100.10.11/24    10    DR    0/0
Et0/0        10    0               10.100.12.1/30     500   BDR   1/1
```

From `DIST2`’s `show ip ospf interface brief`:

```text
Interface    PID   Area            IP Address/Mask    Cost  State Nbrs F/C
Lo0          10    0               10.100.255.2/32    1     LOOP  0/0
Et0/2        10    0               10.100.0.2/30      10    DR    1/1
Et0/1.99     10    0               10.100.99.12/24    10    DR    0/0
Et0/1.30     10    0               10.100.31.12/24    10    DR    0/0
Et0/1.20     10    0               10.100.20.12/24    10    DR    0/0
Et0/1.10     10    0               10.100.10.12/24    10    DR    0/0
Et0/0        10    0               10.100.22.1/30     10    BDR   1/1
```

`DIST1`’s `Et0/0` (`to WAN1`) is up with a `FULL` neighbor (`1/1`), yet its `Cost` is `500` because of `ip ospf cost 500`. `Et0/2` (toward `DIST2`) and `DIST2`’s `Et0/0` (toward `WAN1`) both have cost `10`.

### Why this matters

OSPF adds the costs along each path and picks the lowest total, so cost `500` forces `DIST1` to prefer the two-hop path via `DIST2` (metric `30`).

## Remove the extra cost on the primary link

Remove the manual OSPF cost from `Ethernet0/0` on `DIST1`, then wait about 60 seconds so OSPF recalculates the route.

On DIST1:

```
configure terminal
interface Ethernet0/0
no ip ospf cost
end
<!-- wait 60 -->
```

### How it works

(`no ip ospf cost` is explained in “Traffic from DIST1 takes the long way to CORE1”.) Leaving off the number `500` removes whichever manual cost is configured on the interface.

### What you should see

The prompt returns to `DIST1#`, and a `%SYS-5-CONFIG_I` message appears (your timestamp will differ). Wait about 60 seconds before checking.

### Why this matters

Removing the override restores `Ethernet0/0` to its default cost (`10`), making the direct link cheaper than going through `DIST2`.

## Prove that it’s fixed

Check the route and trace the path to `10.100.30.1` from `DIST1` again.

On DIST1:

```
show ip route 10.100.30.1
traceroute 10.100.30.1
```

### What you should see

From `show ip route 10.100.30.1`:

```text
Routing entry for 10.100.30.0/24
  Known via "ospf 10", distance 110, metric 20, type intra area
  Last update from 10.100.12.2 on Ethernet0/0, 00:01:02 ago
  Routing Descriptor Blocks:
  * 10.100.12.2, from 3.3.3.3, 00:01:02 ago, via Ethernet0/0
      Route metric is 20, traffic share count is 1
```

From `traceroute 10.100.30.1`:

```text
Tracing the route to 10.100.30.1
VRF info: (vrf in name/id, vrf out name/id)
  1 10.100.12.2 2 msec 2 msec 1 msec
```

Your route age and millisecond times will differ. The metric dropped from `30` to `20`, and `traceroute` now reaches `10.100.30.1` in a single hop across `10.100.12.2` (`Ethernet0/0`).

### Why this matters

WAN traffic now leaves directly through `DIST1`’s primary link to `WAN1`, proving the manual cost of `500` was the fault.
