# “R2 and R4 have addresses, but never become neighbors”

## See the problem for yourself

Check `R2`’s OSPFv3 neighbors and ping `R4`’s link address (`10.60.24.2`).

On R2:

```
show ipv6 ospf neighbor
ping 10.60.24.2
```

### What you should see

(`show ipv6 ospf neighbor` is explained in “Our branch can only reach other sites on the old address”, and `ping` from a router in “I can’t reach the shared folder on the other side”.)

```text
            OSPFv3 Router with ID (2.2.2.2) (Process ID 10)

Neighbor ID     Pri   State           Dead Time   Interface ID    Interface
1.1.1.1           1   FULL/BDR        00:00:33    1               Ethernet0/0
```

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.60.24.2, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

`R2` reaches `R4` over the link with `100 percent (5/5)`, yet `R2` only sees `1.1.1.1` (`R1`) as an OSPFv3 neighbor—`R4` (`4.4.4.4`) is missing.

### Why this matters

Basic IP connectivity across the `R2`–`R4` link works, so focus on why OSPFv3 is silent on it.

## Find the link that has no neighbor

List `R2`’s OSPFv3 interfaces, and check `R4`’s OSPFv3 neighbor table too.

On R2:

```
show ipv6 ospf interface brief
```

On R4:

```
show ipv6 ospf neighbor
```

### How it works

(`show ip ospf interface brief` is explained in “The new branch can’t reach head office”, and `Interface ID` in “R1 and R3 never become neighbors on the new addresses”.)

- `show ipv6 ospf interface brief` works like the IPv4 version, except it replaces the `IP Address/Mask` column with `Intf ID` (the interface number OSPFv3 uses on the link).

### What you should see

From `R2`:

```text
Interface    PID   Area            Intf ID    Cost  State Nbrs F/C
Lo0          10    0               43         1     LOOP  0/0
Et0/2        10    0               4          10    DR    0/0
Et0/1        10    0               3          10    DR    0/0
Et0/0        10    0               2          10    DR    1/1
```

From `R4`:

```text
            OSPFv3 Router with ID (4.4.4.4) (Process ID 10)

Neighbor ID     Pri   State           Dead Time   Interface ID    Interface
3.3.3.3           1   FULL/BDR        00:00:39    2               Ethernet0/1
```

`Et0/1` is enabled in OSPFv3 process `10`, area `0` on `R2`, yet `Nbrs F/C` is `0/0`. Meanwhile, `R4` only sees `3.3.3.3` (`R3`)—neither router sees the other.

### Why this matters

Because `Et0/1` is already enabled in the right process and area, something is stopping OSPFv3 Hellos on the link.

## Look for the setting on the router

Filter `R2`’s running configuration for `passive-interface`, and run `show ipv6 protocols`.

On R2:

```
show running-config | include passive-interface
show ipv6 protocols
```

### How it works

(Passive interfaces are explained in “We added a router, but nobody can use it”, and `| include` in “Which router is this switch connected to?”.)

- `show ipv6 protocols` is the IPv6 counterpart to `show ip protocols`. It lists active IPv6 routing protocols and, under `ospf 10`, the router ID and the interfaces assigned to each area.

### What you should see

From `show running-config | include passive-interface`:

```text
 passive-interface Ethernet0/1
```

From `show ipv6 protocols`:

```text
IPv6 Routing Protocol is "connected"
IPv6 Routing Protocol is "application"
IPv6 Routing Protocol is "ND"
IPv6 Routing Protocol is "ospf 10"
  Router ID 2.2.2.2
  Number of areas: 1 normal, 0 stub, 0 nssa
  Interfaces (Area 0):
    Loopback0
    Ethernet0/2
    Ethernet0/1
    Ethernet0/0
  Redistribution:
    None
```

`Ethernet0/1` is marked `passive-interface` inside `R2`’s OSPFv3 configuration, even though it connects to `R4`.

### Why this matters

A passive interface advertises its subnet but sends no Hellos, so `R2` and `R4` can never become OSPFv3 neighbors across `Ethernet0/1`.

## Turn the link back into an OSPFv3 link

Remove `passive-interface Ethernet0/1` under `ipv6 router ospf 10` on `R2`, then wait about 60 seconds for the neighbor relationship and IPv6 routes to settle.

On R2:

```
configure terminal
ipv6 router ospf 10
no passive-interface Ethernet0/1
end
<!-- wait 60 -->
```

### How it works

(`ipv6 router ospf` is explained in “Our branch can only reach other sites on the old address”, and `no passive-interface` in “We added a router, but nobody can use it”.)

- In OSPFv3, `passive-interface` lives under `ipv6 router ospf 10` (prompt `R2(config-rtr)#`), separate from the IPv4 `router ospf` block.

### What you should see

As soon as you finish, `R2` logs the new `FULL` adjacency with `4.4.4.4` (`R4`) (your timestamps will differ):

```text
*Dec 31 16:59:37.541: %OSPFv3-5-ADJCHG: Process 10, Nbr 4.4.4.4 on Ethernet0/1 from LOADING to FULL, Loading Done
*Dec 31 16:59:38.460: %SYS-5-CONFIG_I: Configured from console by console
```

Wait about 60 seconds before running the next checks.

### Why this matters

Removing `passive-interface Ethernet0/1` lets `R2` send and accept OSPFv3 Hellos toward `R4`.

## Prove that it’s fixed

Check `R2`’s OSPFv3 neighbors, its OSPFv3 routes, and ping `10.60.40.101` (`SVC_SRV`).

On R2:

```
show ipv6 ospf neighbor
show ipv6 route ospf
ping 10.60.40.101
```

### What you should see

(`show ipv6 route ospf` is explained in “Nobody can reach our services server on the new address”, and why OSPFv3 uses `FE80::` next hops in the lesson *How OSPF works for IPv6*.)

From `show ipv6 ospf neighbor`:

```text
            OSPFv3 Router with ID (2.2.2.2) (Process ID 10)

Neighbor ID     Pri   State           Dead Time   Interface ID    Interface
4.4.4.4           1   FULL/DR         00:00:37    1               Ethernet0/1
1.1.1.1           1   FULL/BDR        00:00:35    1               Ethernet0/0
```

From `show ipv6 route ospf`, leaving out the code legend:

```text
IPv6 Routing Table - default - 15 entries
O   2001:DB8:60:1::1/128 [110/10]
     via FE80::A8BB:CCFF:FE00:2400, Ethernet0/0
O   2001:DB8:60:3::3/128 [110/20]
     via FE80::A8BB:CCFF:FE00:2400, Ethernet0/0
     via FE80::A8BB:CCFF:FE00:2700, Ethernet0/1
O   2001:DB8:60:4::4/128 [110/10]
     via FE80::A8BB:CCFF:FE00:2700, Ethernet0/1
O   2001:DB8:60:13::/64 [110/20]
     via FE80::A8BB:CCFF:FE00:2400, Ethernet0/0
O   2001:DB8:60:30::/64 [110/30]
     via FE80::A8BB:CCFF:FE00:2400, Ethernet0/0
     via FE80::A8BB:CCFF:FE00:2700, Ethernet0/1
O   2001:DB8:60:34::/64 [110/20]
     via FE80::A8BB:CCFF:FE00:2700, Ethernet0/1
O   2001:DB8:60:40::/64 [110/20]
     via FE80::A8BB:CCFF:FE00:2700, Ethernet0/1
```

From `ping 10.60.40.101`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.60.40.101, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

`4.4.4.4` (`R4`) is now `FULL/DR` on `Ethernet0/1`, `R2` learns `2001:DB8:60:4::4/128`, `2001:DB8:60:34::/64`, and `2001:DB8:60:40::/64` directly via `Ethernet0/1` (and equal-cost paths to `R3`’s loopback and LAN), and `ping 10.60.40.101` succeeds `100 percent (5/5)`.

### Why this matters

Turning off passive mode on `Ethernet0/1` restored the `R2`–`R4` OSPFv3 adjacency and redundant IPv6 routing through the campus.
