# Does the design verify the remote service properly?

## See the problem for yourself

This lab has nothing to configure. Start by checking the OSPF neighbors on `WAN1` and pinging `REMOTE_APP` (`10.100.30.100`) from `DIST1`.

On WAN1:

```
show ip ospf neighbor
```

On DIST1:

```
ping 10.100.30.100
```

### What you should see

(`show ip ospf neighbor` is explained in “This router isn’t talking to its neighbor”, and `ping` from a router in “I can’t reach the shared folder on the other side”.)

From `show ip ospf neighbor` on `WAN1` (dead times will differ):

```text
Neighbor ID     Pri   State           Dead Time   Address         Interface
2.2.2.2           1   FULL/BDR        00:00:38    10.100.22.1     Ethernet0/1
1.1.1.1           1   FULL/BDR        00:00:34    10.100.12.1     Ethernet0/0
```

From `ping 10.100.30.100` on `DIST1` (times will differ):

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.100.30.100, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

Both OSPF neighbor relationships on `WAN1` are `FULL/BDR`, and `DIST1` reaches `10.100.30.100` with `5/5` replies.

### Why this matters

The two commands test different layers: `show ip ospf neighbor` checks router-to-router transport links (underlay), whereas `ping 10.100.30.100` tests reachability to the remote service endpoint (overlay).

## Find the design note on WAN1

Read the design fault note embedded in `WAN1`’s running configuration.

On WAN1:

```
show running-config | include DESIGN FAULT
```

### What you should see

(`| include` is explained in “Which router is this switch connected to?”.)

```text
 description to DIST1 DESIGN FAULT: overlay service reachability is incorrectly mapped to underlay transport only
```

The note sits on the description line of the interface facing `DIST1` and states the mistake directly: overlay service reachability is mapped to underlay transport only.

### Why this matters

Treating a healthy underlay adjacency as proof that the overlay service works hides service-layer faults during troubleshooting.

## Check the underlay and the overlay separately

Look up `10.100.30.0` in the routing table on both `DIST1` and `WAN1`, then view `DIST1`’s full routing table.

On DIST1:

```
show ip route 10.100.30.0
```

On WAN1:

```
show ip route 10.100.30.0
```

On DIST1:

```
show ip route
```

### What you should see

(`show ip route` and `show ip route <network>` are explained in “I can’t reach the shared folder on the other side” and “A backup route never takes over”.)

From `show ip route 10.100.30.0` on `DIST1` (age will differ):

```text
Routing entry for 10.100.30.0/24
  Known via "ospf 10", distance 110, metric 20, type intra area
  Last update from 10.100.12.2 on Ethernet0/0, 00:04:32 ago
  Routing Descriptor Blocks:
  * 10.100.12.2, from 3.3.3.3, 00:04:32 ago, via Ethernet0/0
      Route metric is 20, traffic share count is 1
```

From `show ip route 10.100.30.0` on `WAN1`:

```text
Routing entry for 10.100.30.0/24
  Known via "connected", distance 0, metric 0 (connected, via interface)
  Routing Descriptor Blocks:
  * directly connected, via Ethernet0/2
      Route metric is 0, traffic share count is 1
```

From `show ip route` on `DIST1` (ages will differ):

```text
Codes: L - local, C - connected, S - static, R - RIP, M - mobile, B - BGP
       D - EIGRP, EX - EIGRP external, O - OSPF, IA - OSPF inter area 
       N1 - OSPF NSSA external type 1, N2 - OSPF NSSA external type 2
       E1 - OSPF external type 1, E2 - OSPF external type 2, m - OMP
       n - NAT, Ni - NAT inside, No - NAT outside, Nd - NAT DIA
       i - IS-IS, su - IS-IS summary, L1 - IS-IS level-1, L2 - IS-IS level-2
       ia - IS-IS inter area, * - candidate default, U - per-user static route
       H - NHRP, G - NHRP registered, g - NHRP registration summary
       o - ODR, P - periodic downloaded static route, l - LISP
       a - application route
       + - replicated route, % - next hop override, p - overrides from PfR
       & - replicated local route overrides by connected

Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 17 subnets, 3 masks
C        10.100.0.0/30 is directly connected, Ethernet0/2
L        10.100.0.1/32 is directly connected, Ethernet0/2
C        10.100.10.0/24 is directly connected, Ethernet0/1.10
L        10.100.10.11/32 is directly connected, Ethernet0/1.10
C        10.100.12.0/30 is directly connected, Ethernet0/0
L        10.100.12.1/32 is directly connected, Ethernet0/0
C        10.100.20.0/24 is directly connected, Ethernet0/1.20
L        10.100.20.11/32 is directly connected, Ethernet0/1.20
O        10.100.22.0/30 [110/20] via 10.100.12.2, 00:04:33, Ethernet0/0
                        [110/20] via 10.100.0.2, 00:04:33, Ethernet0/2
O        10.100.30.0/24 [110/20] via 10.100.12.2, 00:04:33, Ethernet0/0
C        10.100.31.0/24 is directly connected, Ethernet0/1.30
L        10.100.31.11/32 is directly connected, Ethernet0/1.30
C        10.100.99.0/24 is directly connected, Ethernet0/1.99
L        10.100.99.11/32 is directly connected, Ethernet0/1.99
C        10.100.255.1/32 is directly connected, Loopback0
O        10.100.255.2/32 [110/11] via 10.100.0.2, 00:04:39, Ethernet0/2
O        10.100.255.3/32 [110/11] via 10.100.12.2, 00:04:33, Ethernet0/0
```

`10.100.30.0/24` is directly connected on `WAN1`’s `Ethernet0/2` and learned on `DIST1` via OSPF (`10.100.12.2` on `Ethernet0/0`). Notice how the transport links (`10.100.0.0/30`, `10.100.12.0/30`, and `10.100.22.0/30`) are separate from the service subnet (`10.100.30.0/24`).

### Why this matters

Even if `show ip ospf neighbor` looks healthy, you only confirm underlay adjacencies until you also verify the route to the remote service subnet itself.

## Test the service itself, not only the links

Ping `REMOTE_APP` (`10.100.30.100`) from `DIST1` to verify end-to-end service reachability directly.

On DIST1:

```
ping 10.100.30.100
```

### What you should see

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.100.30.100, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/1 ms
```

(Your round-trip times will differ.)

### Why this matters

A direct test from `DIST1` to `10.100.30.100` verifies the overlay service endpoint itself rather than assuming reachability from underlay OSPF neighbors. With these checks complete, answer the design questions in the lab.
