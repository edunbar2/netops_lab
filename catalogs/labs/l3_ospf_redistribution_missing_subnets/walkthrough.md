# “The new network never appears anywhere else”

## See the problem for yourself

Check the OSPF routes on `R2_AREA0` to see whether `172.16.100.0/24` is learned, and ping `R4_ASBR`’s loopback (`10.255.4.4`) from `R1_ABR` to confirm basic OSPF reachability.

On R2_AREA0:

```
show ip route ospf
```

On R1_ABR:

```
ping 10.255.4.4
```

### What you should see

From `R2_AREA0` (codes legend omitted):

```text
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 10 subnets, 4 masks
O IA     10.0.13.0/30 [110/20] via 10.0.12.1, 00:00:34, Ethernet0/0
O IA     10.10.0.0/16 [110/21] via 10.0.12.1, 00:00:32, Ethernet0/0
O        10.20.20.0/24 [110/20] via 10.0.24.2, 00:00:32, Ethernet0/1
O        10.255.1.1/32 [110/11] via 10.0.12.1, 00:00:34, Ethernet0/0
O        10.255.4.4/32 [110/11] via 10.0.24.2, 00:00:32, Ethernet0/1
```

From `R1_ABR`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.255.4.4, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

(`show ip route ospf` and `ping` from a router are explained in the CCNA foundations track.)

`R2_AREA0` learns `R4_ASBR`’s connected networks (`10.20.20.0/24` and `10.255.4.4/32`), and `R1_ABR` reaches `10.255.4.4` with `100 percent (5/5)`, but `172.16.100.0/24` is missing.

### Why this matters

OSPF itself works between `R1_ABR`, `R2_AREA0`, and `R4_ASBR`, so the missing network is specifically a problem with getting `172.16.100.0/24` from `R4_ASBR` into OSPF.

## Find the static route on the ASBR

Compare the active static routes on `R4_ASBR` with what is configured, then look up the configured next hop (`10.20.30.2`).

On R4_ASBR:

```
show ip route static
show running-config | include ip route
show ip route 10.20.30.2
```

### What you should see

From `show ip route static` (codes legend omitted):

```text
Gateway of last resort is not set
```

From `show running-config | include ip route`:

```text
ip route 172.16.100.0 255.255.255.0 10.20.30.2
```

From `show ip route 10.20.30.2`:

```text
% Subnet not in table
```

(`show ip route static` is explained in “The other office went dark after a change”; `% Subnet not in table` is explained in “The link to the branch keeps dropping”.)

The static route to `172.16.100.0/24` is in the configuration pointing at `10.20.30.2`, yet it is not in the routing table, and `R4_ASBR` has no route to `10.20.30.2`.

### Why this matters

A router installs a static route only while it can reach that route’s next hop. Because `10.20.30.2` is unreachable, the static route stays inactive and never enters the routing table.

## See what the routing table holds for the next hop

Check `R4_ASBR`’s connected networks and its OSPF redistribution settings.

On R4_ASBR:

```
show ip route connected
show ip protocols
```

### How it works

(How route redistribution copies only active routes from the routing table, and how newer Cisco releases add `subnets` automatically, are explained in the lesson *Passing routes between protocols*.)

- `show ip route connected` shows only directly connected networks (`C`) and the router’s own interface addresses (`L`).
- Under `Redistributing External Routes from,` in `show ip protocols`, `static, includes subnets in redistribution` confirms that `R4_ASBR` is already redistributing static routes—including subnets.

### What you should see

From `show ip route connected` (codes legend omitted):

```text
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 10 subnets, 4 masks
C        10.0.24.0/30 is directly connected, Ethernet0/0
L        10.0.24.2/32 is directly connected, Ethernet0/0
C        10.20.20.0/24 is directly connected, Ethernet0/1
L        10.20.20.1/32 is directly connected, Ethernet0/1
C        10.255.4.4/32 is directly connected, Loopback0
```

From `show ip protocols` (the `ospf 10` section):

```text
Routing Protocol is "ospf 10"
  Outgoing update filter list for all interfaces is not set
  Incoming update filter list for all interfaces is not set
  Router ID 4.4.4.4
  It is an autonomous system boundary router
 Redistributing External Routes from,
    static, includes subnets in redistribution
  Number of areas in this router is 1. 1 normal 0 stub 0 nssa
  Maximum path: 4
  Routing for Networks:
  Routing on Interfaces Configured Explicitly (Area 0):
    Loopback0
    Ethernet0/1
    Ethernet0/0
  Routing Information Sources:
    Gateway         Distance      Last Update
    1.1.1.1              110      00:00:44
    2.2.2.2              110      00:00:44
  Distance: (default is 110)
```

None of `R4_ASBR`’s connected subnets contains `10.20.30.2`, and OSPF is already redistributing static routes with subnets included.

### Why this matters

This rules out a missing `subnets` keyword. Redistribution has nothing to advertise only because the static route’s next hop does not exist in `R4_ASBR`’s routing table, so the route is never installed.

## Point the static route at Null0

Remove the static route pointing to `10.20.30.2` and replace it with one pointing to `Null0`. Wait about 60 seconds after returning to `R4_ASBR#` before checking.

On R4_ASBR:

```
configure terminal
no ip route 172.16.100.0 255.255.255.0 10.20.30.2
ip route 172.16.100.0 255.255.255.0 Null0
end
<!-- wait 60 -->
```

### How it works

- `Null0` is a built-in virtual discard interface that is always up, so a static route pointing to `Null0` always stays active in the routing table. That lets OSPF redistribute it when there is no real next-hop device behind the prefix.

### What you should see

The prompt returns to `R4_ASBR#`. Wait about 60 seconds so the route enters the table and OSPF floods it to neighbors.

### Why this matters

Replacing the broken next hop with `Null0` puts `172.16.100.0/24` into `R4_ASBR`’s routing table, where redistribution can finally pick it up.

## Prove that it’s fixed

Verify the static route is active on `R4_ASBR` and check that `R2_AREA0` now learns `172.16.100.0/24` through OSPF.

On R4_ASBR:

```
show ip route static
```

On R2_AREA0:

```
show ip route ospf
```

### What you should see

After waiting on `R4_ASBR`, the change message appears by itself (your timestamp will differ):

```text
*Dec 31 17:29:55.844: %SYS-5-CONFIG_I: Configured from console by console
```

From `show ip route static` on `R4_ASBR` (codes legend omitted):

```text
Gateway of last resort is not set

      172.16.0.0/24 is subnetted, 1 subnets
S        172.16.100.0 is directly connected, Null0
```

From `show ip route ospf` on `R2_AREA0` (codes legend omitted):

```text
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 10 subnets, 4 masks
O IA     10.0.13.0/30 [110/20] via 10.0.12.1, 00:01:52, Ethernet0/0
O IA     10.10.0.0/16 [110/21] via 10.0.12.1, 00:01:50, Ethernet0/0
O        10.20.20.0/24 [110/20] via 10.0.24.2, 00:01:50, Ethernet0/1
O        10.255.1.1/32 [110/11] via 10.0.12.1, 00:01:52, Ethernet0/0
O        10.255.4.4/32 [110/11] via 10.0.24.2, 00:01:50, Ethernet0/1
      172.16.0.0/24 is subnetted, 1 subnets
O E2     172.16.100.0 [110/20] via 10.0.24.2, 00:01:03, Ethernet0/1
```

`O E2` marks an OSPF External Type 2 route, and `[110/20]` shows OSPF’s administrative distance (`110`) and the default redistributed seed metric (`20`).

### Why this matters

`172.16.100.0/24` is now installed as an active static route on `R4_ASBR` (`is directly connected, Null0`) and learned as `O E2` by `R2_AREA0` via `10.0.24.2`, proving redistribution is working.
