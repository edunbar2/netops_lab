# “R3 and R4 are neighbors, but traffic won’t use that link”

## See the problem for yourself

Check the OSPFv3 neighbors on `R3` and `R4`, and ping `R4` (`10.60.34.2`) and `SVC_SRV` (`10.60.40.101`) from `R3`.

On R3:

```
show ipv6 ospf neighbor
```

On R4:

```
show ipv6 ospf neighbor
```

On R3:

```
ping 10.60.34.2
ping 10.60.40.101
```

### What you should see

(`show ipv6 ospf neighbor` is explained in “Our branch can only reach other sites on the old address”, `FULL/  -` in “HQ PCs can’t reach the branch PCs”, and `ping` from a router in “I can’t reach the shared folder on the other side”.)

From `R3`:

```text
            OSPFv3 Router with ID (3.3.3.3) (Process ID 10)

Neighbor ID     Pri   State           Dead Time   Interface ID    Interface
4.4.4.4           0   FULL/  -        00:00:34    2               Ethernet0/1
1.1.1.1           1   FULL/BDR        00:00:32    2               Ethernet0/0
```

From `R4`:

```text
            OSPFv3 Router with ID (4.4.4.4) (Process ID 10)

Neighbor ID     Pri   State           Dead Time   Interface ID    Interface
3.3.3.3           1   FULL/BDR        00:00:39    2               Ethernet0/1
2.2.2.2           1   FULL/BDR        00:00:38    2               Ethernet0/0
```

From `R3`’s two pings:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.60.34.2, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.60.40.101, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

Both routers show `FULL`, and both pings succeed `100 percent (5/5)` even while broken! The clue is the role mismatch on `Ethernet0/1`: `R3` prints `Pri 0` and `FULL/  -` (no DR/BDR election), while `R4` prints `Pri 1` and `FULL/BDR` (expecting a DR/BDR election).

### Why this matters

Unlike a timer mismatch, a `POINT_TO_POINT` versus `BROADCAST` mismatch still reaches `FULL`—so you have to look past `FULL` and passing pings to catch it.

## Find the network type on both ends

Inspect OSPFv3 details on `Ethernet0/1` on both `R3` and `R4`, and view `R3`’s running configuration for `Ethernet0/1`.

On R3:

```
show ipv6 ospf interface Ethernet0/1
```

On R4:

```
show ipv6 ospf interface Ethernet0/1
```

On R3:

```
show running-config interface Ethernet0/1
```

### How it works

(`Network Type` mismatches are explained in “R1_ABR and R3_AREA10 won’t stay neighbors”, and `show running-config interface` in “Since I moved desks, nothing works”.)

- `show ipv6 ospf interface <interface>` is the OSPFv3 counterpart to `show ip ospf interface`. It shows `Link Local Address`, `Network Type`, `State`, DR/BDR choices, `Timer intervals configured`, and adjacent neighbors.
- Because both `POINT_TO_POINT` and `BROADCAST` use `Hello 10, Dead 40`, the routers form a `FULL` adjacency. Still, one side describes the link without a DR while the other expects a DR/BDR network, so their link maps disagree and neither side calculates routes across `Ethernet0/1`.

### What you should see

From `R3`’s `show ipv6 ospf interface Ethernet0/1`, keeping the key lines:

```text
Ethernet0/1 is up, line protocol is up
  Link Local Address FE80::A8BB:CCFF:FE00:910, Interface ID 2 (snmp-if-index)
  Area 0, Process ID 10, Instance ID 0, Router ID 3.3.3.3
  Network Type POINT_TO_POINT, Cost: 10
  Transmit Delay is 1 sec, State POINT_TO_POINT
  Timer intervals configured, Hello 10, Dead 40, Wait 40, Retransmit 5
  Neighbor Count is 1, Adjacent neighbor count is 1
    Adjacent with neighbor 4.4.4.4
```

From `R4`’s `show ipv6 ospf interface Ethernet0/1`, keeping the key lines:

```text
Ethernet0/1 is up, line protocol is up
  Link Local Address FE80::A8BB:CCFF:FE00:1810, Interface ID 2 (snmp-if-index)
  Area 0, Process ID 10, Instance ID 0, Router ID 4.4.4.4
  Network Type BROADCAST, Cost: 10
  Transmit Delay is 1 sec, State DR, Priority 1
  Designated Router (ID) 4.4.4.4, local address FE80::A8BB:CCFF:FE00:1810
  Backup Designated router (ID) 3.3.3.3, local address FE80::A8BB:CCFF:FE00:910
  Timer intervals configured, Hello 10, Dead 40, Wait 40, Retransmit 5
  Neighbor Count is 1, Adjacent neighbor count is 1
    Adjacent with neighbor 3.3.3.3  (Backup Designated Router)
```

From `R3`’s `show running-config interface Ethernet0/1`:

```text
interface Ethernet0/1
 description to R4
 ip address 10.60.34.1 255.255.255.252
 ipv6 address 2001:DB8:60:34::1/64
 ipv6 ospf 10 area 0
 ipv6 ospf network point-to-point
end
```

`R3` forces `ipv6 ospf network point-to-point`, while `R4` uses the default `BROADCAST`.

### Why this matters

You found the exact line causing the two routers to disagree on how `Ethernet0/1` works.

## See which way the routes leave

Check `show ipv6 route ospf` on both `R3` and `R4` to see the real impact of the mismatch.

On R3:

```
show ipv6 route ospf
```

On R4:

```
show ipv6 route ospf
```

### What you should see

(`show ipv6 route ospf` is explained in “Nobody can reach our services server on the new address”.)

From `R3`, leaving out the code legend:

```text
IPv6 Routing Table - default - 15 entries
O   2001:DB8:60:1::1/128 [110/10]
     via FE80::A8BB:CCFF:FE00:210, Ethernet0/0
O   2001:DB8:60:2::2/128 [110/20]
     via FE80::A8BB:CCFF:FE00:210, Ethernet0/0
O   2001:DB8:60:4::4/128 [110/30]
     via FE80::A8BB:CCFF:FE00:210, Ethernet0/0
O   2001:DB8:60:12::/64 [110/20]
     via FE80::A8BB:CCFF:FE00:210, Ethernet0/0
O   2001:DB8:60:20::/64 [110/30]
     via FE80::A8BB:CCFF:FE00:210, Ethernet0/0
O   2001:DB8:60:24::/64 [110/30]
     via FE80::A8BB:CCFF:FE00:210, Ethernet0/0
O   2001:DB8:60:40::/64 [110/40]
     via FE80::A8BB:CCFF:FE00:210, Ethernet0/0
```

From `R4`, leaving out the code legend:

```text
IPv6 Routing Table - default - 15 entries
O   2001:DB8:60:1::1/128 [110/20]
     via FE80::A8BB:CCFF:FE00:610, Ethernet0/0
O   2001:DB8:60:2::2/128 [110/10]
     via FE80::A8BB:CCFF:FE00:610, Ethernet0/0
O   2001:DB8:60:3::3/128 [110/30]
     via FE80::A8BB:CCFF:FE00:610, Ethernet0/0
O   2001:DB8:60:12::/64 [110/20]
     via FE80::A8BB:CCFF:FE00:610, Ethernet0/0
O   2001:DB8:60:13::/64 [110/30]
     via FE80::A8BB:CCFF:FE00:610, Ethernet0/0
O   2001:DB8:60:20::/64 [110/20]
     via FE80::A8BB:CCFF:FE00:610, Ethernet0/0
O   2001:DB8:60:30::/64 [110/40]
     via FE80::A8BB:CCFF:FE00:610, Ethernet0/0
```

Here is the real symptom: `R3` reaches the services LAN (`2001:DB8:60:40::/64`) the long way around, over `Ethernet0/0` (cost `40`, through `R1` and `R2`), instead of directly across `Ethernet0/1` to `R4`. Likewise, `R4` reaches `R3`’s LAN (`2001:DB8:60:30::/64`) the long way over `Ethernet0/0` (cost `40`).

### Why this matters

Even though the neighbor reads `FULL`, the network-type mismatch leaves the direct `R3`–`R4` link completely unused for IPv6 routing.

## Remove the point-to-point setting on the branch side

Remove `ipv6 ospf network point-to-point` from `R3`’s `Ethernet0/1` so both ends default to `BROADCAST`, then wait about 60 seconds for the adjacency and routes to rebuild.

On R3:

```
configure terminal
interface Ethernet0/1
no ipv6 ospf network point-to-point
end
<!-- wait 60 -->
```

### How it works

(`no` is explained in “I can’t reach the shared folder on the other side”.)

- Removing `ipv6 ospf network point-to-point` restores Ethernet’s default `BROADCAST` network type so both `R3` and `R4` elect DR/BDR and describe the link the same way.

### What you should see

The prompt returns to `R3#`. Wait about 60 seconds before checking.

### Why this matters

Matching network types lets both routers put the direct `R3`–`R4` link back into their shortest-path calculation.

## Prove that it’s fixed

Check `R3`’s `Ethernet0/1` OSPFv3 status, its OSPFv3 routes, and repeat the ping to `10.60.40.101`.

On R3:

```
show ipv6 ospf interface Ethernet0/1
show ipv6 route ospf
ping 10.60.40.101
```

### What you should see

During the wait, `R3` briefly drops and restores its neighbor with `4.4.4.4` (your timestamps will differ):

```text
*Dec 31 17:06:24.129: %OSPFv3-5-ADJCHG: Process 10, Nbr 4.4.4.4 on Ethernet0/1 from FULL to DOWN, Neighbor Down: Interface down or detached
*Dec 31 17:06:24.134: %OSPFv3-5-ADJCHG: Process 10, Nbr 4.4.4.4 on Ethernet0/1 from LOADING to FULL, Loading Done
*Dec 31 17:06:25.044: %SYS-5-CONFIG_I: Configured from console by console
```

From `show ipv6 ospf interface Ethernet0/1`, keeping the key lines:

```text
Ethernet0/1 is up, line protocol is up
  Link Local Address FE80::A8BB:CCFF:FE00:910, Interface ID 2 (snmp-if-index)
  Area 0, Process ID 10, Instance ID 0, Router ID 3.3.3.3
  Network Type BROADCAST, Cost: 10
  Transmit Delay is 1 sec, State BDR, Priority 1
  Designated Router (ID) 4.4.4.4, local address FE80::A8BB:CCFF:FE00:1810
  Backup Designated router (ID) 3.3.3.3, local address FE80::A8BB:CCFF:FE00:910
  Timer intervals configured, Hello 10, Dead 40, Wait 40, Retransmit 5
  Neighbor Count is 1, Adjacent neighbor count is 1
    Adjacent with neighbor 4.4.4.4  (Designated Router)
```

From `show ipv6 route ospf`, leaving out the code legend:

```text
IPv6 Routing Table - default - 15 entries
O   2001:DB8:60:1::1/128 [110/10]
     via FE80::A8BB:CCFF:FE00:210, Ethernet0/0
O   2001:DB8:60:2::2/128 [110/20]
     via FE80::A8BB:CCFF:FE00:210, Ethernet0/0
     via FE80::A8BB:CCFF:FE00:1810, Ethernet0/1
O   2001:DB8:60:4::4/128 [110/10]
     via FE80::A8BB:CCFF:FE00:1810, Ethernet0/1
O   2001:DB8:60:12::/64 [110/20]
     via FE80::A8BB:CCFF:FE00:210, Ethernet0/0
O   2001:DB8:60:20::/64 [110/30]
     via FE80::A8BB:CCFF:FE00:210, Ethernet0/0
     via FE80::A8BB:CCFF:FE00:1810, Ethernet0/1
O   2001:DB8:60:24::/64 [110/20]
     via FE80::A8BB:CCFF:FE00:1810, Ethernet0/1
O   2001:DB8:60:40::/64 [110/20]
     via FE80::A8BB:CCFF:FE00:1810, Ethernet0/1
```

From `ping 10.60.40.101`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.60.40.101, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

`R3`’s `Ethernet0/1` is now `BROADCAST` (`BDR`), and `R3` now reaches `2001:DB8:60:40::/64` directly over `Ethernet0/1` with metric `20` (instead of `40` over `Ethernet0/0`).

### Why this matters

Matching the network type on both ends restored direct IPv6 routing between `R3` and `R4` (and equal-cost paths to `R2`’s loopback and LAN).
