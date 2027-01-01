# “R1 and R2 are neighbors on the old addresses, not the new”

## See the problem

Check R1’s OSPFv3 neighbors and ping R2’s link address (`2001:db8:60:12::2`) over IPv6.

On R1:

```
show ipv6 ospf neighbor
ping 2001:db8:60:12::2
```

### What you should see

(`show ipv6 ospf neighbor` is explained in “Our branch can only reach other sites on the old address”, and `ping` with an IPv6 address in the same lab.)

```text
            OSPFv3 Router with ID (1.1.1.1) (Process ID 10)

Neighbor ID     Pri   State           Dead Time   Interface ID    Interface
3.3.3.3           1   FULL/DR         00:00:34    1               Ethernet0/1
```

```text
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/2/6 ms
```

- R1 can ping R2 directly over IPv6, so the link and addresses are fine.
- R2 (`2.2.2.2`) is missing from R1’s OSPFv3 neighbor list; only R3 (`3.3.3.3`) appears.

### Why this matters

Because direct IPv6 pings work, the fault is in OSPFv3 itself, not in the cable or IPv6 addressing.

## Check the area on each end

Compare the `Ethernet0/0` running configuration on R2 and on R1.

On R2:

```
show running-config interface Ethernet0/0
```

On R1:

```
show running-config interface Ethernet0/0
```

### What you should see

From R2:

```text
interface Ethernet0/0
 description to R1
 ip address 10.60.12.2 255.255.255.252
 ipv6 address 2001:DB8:60:12::2/64
 ipv6 ospf 10 area 1
end
```

No warning prints at this point. Changing R2's area makes R1 print an `AREA_MISMATCH` message.

```text
*Dec 31 07:30:24.789: %OSPFv3-4-AREA_MISMATCH: OSPFv3-10-IPv6 Received packet with incorrect area from FE80::A8BB:CCFF:FE00:200, Ethernet0/0, area 0.0.0.0, packet area 0.0.0.1
```

```text
interface Ethernet0/0
 description to R2
 ip address 10.60.12.1 255.255.255.252
 ipv6 address 2001:DB8:60:12::1/64
 ipv6 ospf 10 area 0
end
```

- R1’s `Ethernet0/0` is in `area 0` (`0.0.0.0`).
- R2’s `Ethernet0/0` is in `area 1` (`0.0.0.1`).
- `%OSPFv3-4-AREA_MISMATCH` names both areas: R1 expected `area 0.0.0.0`, and R2 sent `packet area 0.0.0.1`.

### Why this matters

Two routers can become OSPFv3 neighbors only when both ends of a shared link belong to the same area. You have found the cause.

## Put R2’s link back in area 0

Remove `area 1` from R2’s `Ethernet0/0` and put it in `area 0`, then wait about 60 seconds for the neighbor relationship to form.

On R2:

```
configure terminal
interface Ethernet0/0
no ipv6 ospf 10 area 1
ipv6 ospf 10 area 0
end
<!-- wait 60 -->
```

### How it works

(`ipv6 ospf 10 area 0` is explained in “Our branch can only reach other sites on the old address”.)

- Remove the wrong `ipv6 ospf 10 area 1` line with `no` before entering `ipv6 ospf 10 area 0`.

### What you should see

The prompt moves to `R2(config-if)#` and returns to `R2#` after `end`. Wait about 60 seconds before testing.

### Why this matters

Both ends of the link now agree on area `0`, matching the rest of the backbone.

## Prove that it’s fixed

Check R1’s OSPFv3 neighbor table again.

On R1:

```
show ipv6 ospf neighbor
```

### What you should see

An adjacency message arrives, and R2 (`2.2.2.2`) appears in the table:

```text
*Dec 31 07:30:36.140: %OSPFv3-5-ADJCHG: Process 10, Nbr 2.2.2.2 on Ethernet0/0 from LOADING to FULL, Loading Done
```

```text
            OSPFv3 Router with ID (1.1.1.1) (Process ID 10)

Neighbor ID     Pri   State           Dead Time   Interface ID    Interface
3.3.3.3           1   FULL/DR         00:00:37    1               Ethernet0/1
2.2.2.2           1   FULL/BDR        00:00:34    1               Ethernet0/0
```

R2 is now `FULL/BDR` on R1’s `Ethernet0/0`.

### Why this matters

The `%OSPFv3-4-AREA_MISMATCH` errors stop and R1 and R2 reach `FULL` adjacency, proving the wrong area on R2 `Ethernet0/0` was the fault.
