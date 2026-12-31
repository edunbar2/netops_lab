# “Our branch can only reach other sites on the old address”

## See the problem

Test two IPv6 pings from R1—one directly to R3’s link address (`2001:db8:60:13::2`) and one to BRANCH_PC (`2001:db8:60:30::101`). Then check R1’s OSPFv3 neighbors and look at every `ipv6` line in R3’s running configuration.

On R1:

```
ping 2001:db8:60:13::2
ping 2001:db8:60:30::101
show ipv6 ospf neighbor
```

On R3:

```
show running-config | include ipv6
```

### How it works

(`| include` is explained in “Which router is this switch connected to?”.)

- You do not have to type `ipv6` after `ping` when you give Cisco IOS an IPv6 address; it recognizes the colons and sends IPv6 pings automatically.
- `show ipv6 ospf neighbor` lists the routers that have formed an OSPFv3 neighbor relationship with this router, the same idea as `show ip ospf neighbor` (explained in “The new branch can’t reach head office”).

### What you should see

From R1’s pings:

```text
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/2/6 ms
```

```text
% No valid route for destination
Success rate is 0 percent (0/1)
```

From R1’s `show ipv6 ospf neighbor`:

```text
            OSPFv3 Router with ID (1.1.1.1) (Process ID 10)

Neighbor ID     Pri   State           Dead Time   Interface ID    Interface
2.2.2.2           1   FULL/DR         00:00:31    1               Ethernet0/0
```

From R3’s `show running-config | include ipv6`:

```text
no ipv6 cef
 ipv6 address 2001:DB8:60:3::3/128
 ipv6 address 2001:DB8:60:13::2/64
 ipv6 address 2001:DB8:60:34::1/64
 ipv6 address 2001:DB8:60:30::1/64
```

- R1 can ping R3’s link address directly, so the link and R3’s IPv6 addresses work.
- R1 has no route to BRANCH_PC (`2001:db8:60:30::101`), and R3 (`3.3.3.3`) is missing from R1’s OSPFv3 neighbor list (only R2, `2.2.2.2`, appears).
- On R3, `ipv6 unicast-routing` is missing—and there are no `ipv6 router ospf` or `ipv6 ospf` lines either.

### Why this matters

Cisco IOS keeps **no** OSPFv3 settings on a router while IPv6 unicast routing is turned off. To fix R3, you will have to turn on IPv6 routing **and** configure OSPFv3 again.

## Compare with R2, which routes IPv6

Check what R2 has enabled for IPv6 unicast routing.

On R2:

```
show running-config | include ipv6 unicast
```

### What you should see

```text
ipv6 unicast-routing
```

R2 has `ipv6 unicast-routing` turned on; R3 does not.

### Why this matters

Without `ipv6 unicast-routing`, a Cisco router can answer pings to its own IPv6 addresses, but it will not forward IPv6 traffic between subnets or run OSPFv3.

## Turn on IPv6 routing and OSPFv3 on R3

Enable IPv6 unicast routing first, then re-create OSPFv3 process `10` with router ID `3.3.3.3` and turn it on for all four of R3’s IPv6 interfaces (`Ethernet0/0`, `Ethernet0/1`, `Ethernet0/2`, and `Loopback0`). Wait about 60 seconds afterward so OSPFv3 finishes forming neighbors and sharing routes.

On R3:

```
configure terminal
ipv6 unicast-routing
ipv6 router ospf 10
router-id 3.3.3.3
interface Ethernet0/0
ipv6 ospf 10 area 0
interface Ethernet0/1
ipv6 ospf 10 area 0
interface Ethernet0/2
ipv6 ospf 10 area 0
interface Loopback0
ipv6 ospf 10 area 0
end
<!-- wait 60 -->
```

### How it works

(`router-id` is explained in “Nobody can reach the branch office”, and configuration levels in “I can’t reach the shared folder on the other side”.)

- `ipv6 unicast-routing` turns on IPv6 packet forwarding and routing protocols for the whole router. Because IOS dropped OSPFv3 settings while this was off, turning it on alone is not enough.
- `ipv6 router ospf 10` creates OSPFv3 process `10`, and `router-id 3.3.3.3` gives R3 its unique ID (OSPFv3 still uses a 32-bit dotted number for the router ID).
- `ipv6 ospf 10 area 0` turns on OSPFv3 directly on each interface instead of using `network` statements. You enter it on `Ethernet0/0` (to R1), `Ethernet0/1` (to R4), `Ethernet0/2` (BRANCH_PC’s LAN), and `Loopback0`.

### What you should see

As you add the commands, R3 logs that OSPFv3 starts and forms `FULL` neighbors with R1 (`1.1.1.1`) and R4 (`4.4.4.4`):

```text
*Dec 31 07:46:05.884: %OSPFv3-6-DFT_OPT: Protocol timers for fast convergence are Enabled.
*Dec 31 07:46:06.799: %OSPFv3-6-NEW_RTRID: New router-id will take effect immediately. If OSPF adjacencies are UP for OSPFv3-10-IPv6 they will be reset
*Dec 31 07:46:08.663: %OSPFv3-5-ADJCHG: Process 10, Nbr 1.1.1.1 on Ethernet0/0 from LOADING to FULL, Loading Done
*Dec 31 07:46:10.511: %OSPFv3-5-ADJCHG: Process 10, Nbr 4.4.4.4 on Ethernet0/1 from LOADING to FULL, Loading Done
```

Wait about 60 seconds after `end` before testing.

### Why this matters

Turning on `ipv6 unicast-routing` lets R3 forward IPv6 traffic, and re-entering the OSPFv3 process and interface commands lets R3 share its routes with R1 and R4.

## Prove that it’s fixed

Check R1’s OSPFv3 neighbors and repeat the ping to BRANCH_PC (`2001:db8:60:30::101`).

On R1:

```
show ipv6 ospf neighbor
ping 2001:db8:60:30::101
```

### What you should see

```text
            OSPFv3 Router with ID (1.1.1.1) (Process ID 10)

Neighbor ID     Pri   State           Dead Time   Interface ID    Interface
3.3.3.3           1   FULL/BDR        00:00:38    1               Ethernet0/1
2.2.2.2           1   FULL/DR         00:00:35    1               Ethernet0/0
```

```text
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/2/5 ms
```

- R3 (`3.3.3.3`) now appears as `FULL/BDR` on R1’s `Ethernet0/1`.
- All five pings from R1 to BRANCH_PC succeed.

### Why this matters

The branch PC is now reachable over IPv6 and R3 has full OSPFv3 adjacency, confirming that both IPv6 unicast routing and the OSPFv3 settings had to be restored.
