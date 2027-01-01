# “Traffic from DIST1 takes the long way to CORE1”

## See the problem

Check which path DIST1 currently picks to reach CORE1’s loopback (`10.255.1.1`), inspect the OSPF cost on DIST1’s interfaces, and verify that PC1 can still reach its gateway.

On DIST1:

```
show ip route 10.255.1.1
show ip ospf interface brief
show ip ospf interface Ethernet0/0
```

On PC1:

```
ping -c 4 10.10.10.1
```

### How it works

(`show ip route <network>` is explained in “Why does our traffic use the slow backup link?”, `show ip ospf interface brief` and `show ip ospf interface` in “The new branch can’t reach head office” and “We added a router, but nobody can use it”.)

- OSPF picks the path with the lowest total **cost** (called the **metric** in the routing table).
- Each outgoing OSPF link has a cost derived from its speed—unless someone sets a manual cost on the interface.

### What you should see

From DIST1’s `show ip route 10.255.1.1`:

```text
Routing entry for 10.255.1.1/32
  Known via "ospf 10", distance 110, metric 21, type intra area
  Last update from 10.0.0.13 on Ethernet0/1, 00:00:35 ago
  Routing Descriptor Blocks:
  * 10.0.0.13, from 1.1.1.1, 00:00:35 ago, via Ethernet0/1
      Route metric is 21, traffic share count is 1
```

From DIST1’s `show ip ospf interface brief`:

```text
Interface    PID   Area            IP Address/Mask    Cost  State Nbrs F/C
Et0/1        10    0               10.0.0.14/30       10    DR    1/1
Et0/0        10    0               10.0.0.6/30        500   DR    1/1
Vl10         10    0               10.10.10.2/24      1     DR    0/0
Vl20         10    0               10.10.20.2/24      1     DR    0/0
```

From DIST1’s `show ip ospf interface Ethernet0/0` (keeping only the header, cost, and neighbor lines; timer, NSF, FRR, and flood lines are left out):

```text
Ethernet0/0 is up, line protocol is up (connected) 
  Internet Address 10.0.0.6/30, Interface ID 36, Area 0
  Attached via Interface Enable
  Process ID 10, Router ID 11.11.11.11, Network Type BROADCAST, Cost: 500
  Topology-MTID    Cost    Disabled    Shutdown      Topology Name
        0           500       no          no            Base
  Neighbor Count is 1, Adjacent neighbor count is 1 
    Adjacent with neighbor 1.1.1.1  (Backup Designated Router)
```

From PC1’s `ping`:

```text
64 bytes from 10.10.10.1: seq=1 ttl=255 time=2.741 ms
64 bytes from 10.10.10.1: seq=2 ttl=255 time=2.464 ms
64 bytes from 10.10.10.1: seq=3 ttl=255 time=2.810 ms

--- 10.10.10.1 ping statistics ---
4 packets transmitted, 3 packets received, 25% packet loss
round-trip min/avg/max = 2.464/2.671/2.810 ms
```

- DIST1 reaches `10.255.1.1` through `Ethernet0/1` (`10.0.0.13`, toward CORE2) with a total metric of `21`, even though `Ethernet0/0` is up and `FULL` (`1/1`) with CORE1 (`1.1.1.1`).
- In the `Cost` column, `Et0/1` costs `10`, while `Et0/0` costs `500`.
- On PC1, the ping usually gets all or nearly all replies. Sometimes the first packet times out while PC1 resolves its gateway’s MAC address. Reachability is working; this is a path-choice problem, not an outage.

### Why this matters

OSPF avoids the direct link to CORE1 because `Ethernet0/0` looks 50 times more expensive than `Ethernet0/1`.

## Compare with the other uplink, which has no extra cost

Inspect the running configuration of both uplinks on DIST1.

On DIST1:

```
show running-config interface Ethernet0/0
show running-config interface Ethernet0/1
```

### What you should see

```text
interface Ethernet0/0
 description to CORE1
 no switchport
 ip address 10.0.0.6 255.255.255.252
 ip ospf 10 area 0
 ip ospf cost 500
end
```

```text
interface Ethernet0/1
 description to CORE2
 no switchport
 ip address 10.0.0.14 255.255.255.252
 ip ospf 10 area 0
end
```

`Ethernet0/0` has a manual `ip ospf cost 500` line. `Ethernet0/1` does not, so it uses its normal default cost of `10`.

### Why this matters

You have found the exact line forcing traffic away from CORE1.

## Remove the extra cost from the uplink to CORE1

Delete `ip ospf cost 500` from `Ethernet0/0` on DIST1, then wait about 60 seconds so OSPF recalculates the route.

On DIST1:

```
configure terminal
interface Ethernet0/0
no ip ospf cost 500
end
<!-- wait 60 -->
```

### How it works

- `no ip ospf cost 500` removes the manual override so `Ethernet0/0` falls back to its normal default cost (`10`), matching `Ethernet0/1`.

### What you should see

The prompt moves to `DIST1(config-if)#` and returns to `DIST1#` after `end`. A `%SYS-5-CONFIG_I` message follows. Wait about 60 seconds before checking.

### Why this matters

Removing the override restores equal default costs on both uplinks, so OSPF picks the shorter direct path to CORE1.

## Prove that it’s fixed

Check the route to `10.255.1.1`, the OSPF interface summary, and `Ethernet0/0` on DIST1.

On DIST1:

```
show ip route 10.255.1.1
show ip ospf interface brief
show ip ospf interface Ethernet0/0
```

### What you should see

From `show ip route 10.255.1.1`:

```text
Routing entry for 10.255.1.1/32
  Known via "ospf 10", distance 110, metric 11, type intra area
  Last update from 10.0.0.5 on Ethernet0/0, 00:01:02 ago
  Routing Descriptor Blocks:
  * 10.0.0.5, from 1.1.1.1, 00:01:02 ago, via Ethernet0/0
      Route metric is 11, traffic share count is 1
```

From `show ip ospf interface brief`:

```text
Interface    PID   Area            IP Address/Mask    Cost  State Nbrs F/C
Et0/1        10    0               10.0.0.14/30       10    DR    1/1
Et0/0        10    0               10.0.0.6/30        10    DR    1/1
Vl10         10    0               10.10.10.2/24      1     DR    0/0
Vl20         10    0               10.10.20.2/24      1     DR    0/0
```

From `show ip ospf interface Ethernet0/0` (again keeping only the header, cost, and neighbor lines):

```text
Ethernet0/0 is up, line protocol is up (connected) 
  Internet Address 10.0.0.6/30, Interface ID 36, Area 0
  Attached via Interface Enable
  Process ID 10, Router ID 11.11.11.11, Network Type BROADCAST, Cost: 10
  Topology-MTID    Cost    Disabled    Shutdown      Topology Name
        0           10        no          no            Base
  Neighbor Count is 1, Adjacent neighbor count is 1 
    Adjacent with neighbor 1.1.1.1  (Backup Designated Router)
```

- `Et0/0` is back to cost `10`, matching `Et0/1`.
- The route to `10.255.1.1` now uses `Ethernet0/0` (`10.0.0.5`, directly to CORE1), and its total metric dropped from `21` to `11`.

### Why this matters

Removing `ip ospf cost 500` lowered the metric and switched traffic straight back to CORE1, confirming that the manual cost was the cause.
