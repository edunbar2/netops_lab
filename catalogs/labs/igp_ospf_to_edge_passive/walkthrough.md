# “The core can’t reach one of our edge devices directly”

## See the problem for yourself

Check `COMPA_CORE`’s OSPF neighbors and ping `COMPA_EDGE2`’s link address (`10.100.0.9`).

On COMPA_CORE:

```
show ip ospf neighbor
ping 10.100.0.9
```

### What you should see

(`show ip ospf neighbor` is explained in “The new branch can’t reach head office”, and `ping` from a router in “I can’t reach the shared folder on the other side”.)

```text
Neighbor ID     Pri   State           Dead Time   Address         Interface
10.10.10.1        1   FULL/BDR        00:00:31    10.100.0.5      Ethernet0/0
```

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.100.0.9, timeout is 2 seconds:
.!!!!
Success rate is 80 percent (4/5), round-trip min/avg/max = 1/1/2 ms
```

`COMPA_CORE` can ping `10.100.0.9` directly (`80 percent (4/5)`—the first packet drops while hardware addresses are learned), yet `COMPA_CORE` only has `10.10.10.1` (`COMPA_EDGE1`) as an OSPF neighbor on `Ethernet0/0`. `COMPA_EDGE2` (`10.10.10.2`) is missing.

### Why this matters

The link to `COMPA_EDGE2` works at IP level, so the problem is in OSPF configuration rather than cabling or addressing.

## Find the edge router that is missing from OSPF

Check which interfaces `COMPA_EDGE2` runs OSPF on, then inspect its routing protocols and `router ospf` configuration.

On COMPA_EDGE2:

```
show ip ospf interface brief
show ip protocols
show running-config | section router ospf
```

### What you should see

(`show ip ospf interface brief`, `show ip protocols`, `| section`, and wildcard masks in `network` statements are explained in “The new branch can’t reach head office”.)

From `show ip ospf interface brief`:

```text
Interface    PID   Area            IP Address/Mask    Cost  State Nbrs F/C
Lo0          10    0               10.255.10.2/32     1     LOOP  0/0
Et0/1        10    0               10.100.0.2/30      10    DR    1/1
```

From `show ip protocols`, keeping only the `ospf 10` block (ignoring the `application` and `bgp 65100` blocks):

```text
Routing Protocol is "ospf 10"
  Outgoing update filter list for all interfaces is not set
  Incoming update filter list for all interfaces is not set
  Router ID 10.10.10.2
  Number of areas in this router is 1. 1 normal 0 stub 0 nssa
  Maximum path: 4
  Routing for Networks:
    10.100.0.0 0.0.0.3 area 0
    10.255.10.2 0.0.0.0 area 0
  Routing Information Sources:
    Gateway         Distance      Last Update
    10.10.10.10          110      00:00:28
    10.10.10.1           110      00:00:44
  Distance: (default is 110)
```

From `show running-config | section router ospf`:

```text
router ospf 10
 router-id 10.10.10.2
 network 10.100.0.0 0.0.0.3 area 0
 network 10.255.10.2 0.0.0.0 area 0
```

`network 10.100.0.0 0.0.0.3 area 0` matches only `10.100.0.0` through `10.100.0.3`—so it covers `Et0/1` (`10.100.0.2/30`) and leaves `COMPA_EDGE2`’s link to `COMPA_CORE` (`10.100.0.9/30`) out of OSPF.

### Why this matters

Because the wildcard mask is too tight (`0.0.0.3` instead of `0.0.0.255`), OSPF never turns on for `COMPA_EDGE2`’s link to `COMPA_CORE`.

## Compare with the core’s interfaces

Check `COMPA_CORE`’s active OSPF interfaces and its OSPF routes to see the missing direct path.

On COMPA_CORE:

```
show ip ospf interface brief
show ip route ospf
```

### What you should see

(`show ip route ospf` is explained in “The new branch can’t reach head office”.)

From `show ip ospf interface brief`:

```text
Interface    PID   Area            IP Address/Mask    Cost  State Nbrs F/C
Lo0          10    0               10.255.10.10/32    1     LOOP  0/0
Et0/2        10    0               10.10.10.1/24      10    DR    0/0
Et0/1        10    0               10.100.0.10/30     10    DR    0/0
Et0/0        10    0               10.100.0.6/30      10    DR    1/1
```

From `show ip route ospf`, leaving out the code legend:

```text
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 10 subnets, 3 masks
O        10.100.0.0/30 [110/20] via 10.100.0.5, 00:00:47, Ethernet0/0
O        10.255.10.1/32 [110/11] via 10.100.0.5, 00:00:55, Ethernet0/0
O        10.255.10.2/32 [110/21] via 10.100.0.5, 00:00:42, Ethernet0/0
```

`COMPA_CORE` already runs OSPF on `Et0/1` (`10.100.0.10/30`), with `0/0` neighbors. Notice it reaches `COMPA_EDGE2`’s loopback (`10.255.10.2/32`) only indirectly through `COMPA_EDGE1` (`10.100.0.5`, metric `21`), instead of directly over `Et0/1`.

### Why this matters

This confirms `COMPA_CORE` is ready for the neighbor on `10.100.0.8/30`—only `COMPA_EDGE2`’s `network` statement needs fixing.

## Put the second link back into OSPF

On `COMPA_EDGE2`, replace `network 10.100.0.0 0.0.0.3 area 0` with `network 10.100.0.0 0.0.0.255 area 0`, then wait about 60 seconds for the adjacencies and routes to settle.

On COMPA_EDGE2:

```
configure terminal
router ospf 10
no network 10.100.0.0 0.0.0.3 area 0
network 10.100.0.0 0.0.0.255 area 0
end
<!-- wait 60 -->
```

### How it works

(`no` is explained in “I can’t reach the shared folder on the other side”.)

- Changing the wildcard mask from `0.0.0.3` to `0.0.0.255` covers `10.100.0.0` through `10.100.0.255`, keeping `Et0/1` (`10.100.0.2`) and adding `Et0/2` (`10.100.0.9`) to area `0`.

### What you should see

As you replace the line, `COMPA_EDGE2` briefly drops and restores its neighbor with `10.10.10.1` (`COMPA_EDGE1`) on `Ethernet0/1`, and brings up `10.10.10.10` (`COMPA_CORE`) on `Ethernet0/2` (your timestamps will differ):

```text
*Dec 31 16:53:19.958: %OSPF-5-ADJCHG: Process 10, Nbr 10.10.10.1 on Ethernet0/1 from FULL to DOWN, Neighbor Down: Interface down or detached
*Dec 31 16:53:20.809: %OSPF-5-ADJCHG: Process 10, Nbr 10.10.10.1 on Ethernet0/1 from LOADING to FULL, Loading Done
*Dec 31 16:53:20.809: %OSPF-5-ADJCHG: Process 10, Nbr 10.10.10.10 on Ethernet0/2 from LOADING to FULL, Loading Done
```

Wait about 60 seconds before checking `COMPA_CORE`.

### Why this matters

`COMPA_EDGE2` now runs OSPF on both its link to `COMPA_EDGE1` and its direct link to `COMPA_CORE`.

## Prove that it’s fixed

Check `COMPA_CORE`’s OSPF neighbors and OSPF routing table again.

On COMPA_CORE:

```
show ip ospf neighbor
show ip route ospf
```

### How it works

- When two OSPF paths have the exact same total metric, IOS lists both next hops under the same route entry (**equal-cost multipath**), splitting traffic between them.

### What you should see

During the wait, `COMPA_CORE` logs the new adjacency (your timestamp will differ):

```text
*Dec 31 16:53:20.812: %OSPF-5-ADJCHG: Process 10, Nbr 10.10.10.2 on Ethernet0/1 from LOADING to FULL, Loading Done
```

From `show ip ospf neighbor`:

```text
Neighbor ID     Pri   State           Dead Time   Address         Interface
10.10.10.2        1   FULL/BDR        00:00:36    10.100.0.9      Ethernet0/1
10.10.10.1        1   FULL/BDR        00:00:39    10.100.0.5      Ethernet0/0
```

From `show ip route ospf`, leaving out the code legend:

```text
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 10 subnets, 3 masks
O        10.100.0.0/30 [110/20] via 10.100.0.9, 00:01:03, Ethernet0/1
                       [110/20] via 10.100.0.5, 00:01:03, Ethernet0/0
O        10.255.10.1/32 [110/11] via 10.100.0.5, 00:02:02, Ethernet0/0
O        10.255.10.2/32 [110/11] via 10.100.0.9, 00:01:03, Ethernet0/1
```

`10.10.10.2` (`COMPA_EDGE2`) is now `FULL/BDR` on `Ethernet0/1`, `10.255.10.2/32` drops from metric `21` to metric `11` directly via `10.100.0.9`, and `10.100.0.0/30` now shows equal-cost paths (`[110/20]`) via both edge routers.

### Why this matters

Broadening the `network` statement restored the direct OSPF adjacency between `COMPA_CORE` and `COMPA_EDGE2` and restored direct routing.
