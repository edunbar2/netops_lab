# “Something is wrong between R3 and R4 on the new addresses”

## See the problem for yourself

Check `R3`’s OSPFv3 neighbors and ping `R4`’s link address (`10.60.34.2`).

On R3:

```
show ipv6 ospf neighbor
ping 10.60.34.2
```

### What you should see

(`show ipv6 ospf neighbor` is explained in “Our branch can only reach other sites on the old address”, and `ping` from a router in “I can’t reach the shared folder on the other side”.)

```text
            OSPFv3 Router with ID (3.3.3.3) (Process ID 10)

Neighbor ID     Pri   State           Dead Time   Interface ID    Interface
1.1.1.1           1   FULL/BDR        00:00:37    2               Ethernet0/0
```

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.60.34.2, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/1 ms
```

`R3` can ping `R4` (`100 percent (5/5)`), yet `R3` sees only `1.1.1.1` (`R1`) as an OSPFv3 neighbor—`R4` is missing.

### Why this matters

The physical link and IP addressing work, so the fault is inside OSPFv3 itself.

## Find the router ID on both ends

Check every `router-id` line on `R3` and `R4`, then run `show ipv6 ospf` on `R4`.

On R3:

```
show running-config | include router-id
```

On R4:

```
show running-config | include router-id
show ipv6 ospf
```

### How it works

(The OSPF router ID is explained in “Nobody can reach the branch office”, and `| include` in “Which router is this switch connected to?”.)

- `show running-config | include router-id` prints **two** lines on each dual-stack router here:
  - The **first** line belongs to IPv4 OSPF (`router ospf 10`).
  - The **second** line belongs to OSPFv3 (`ipv6 router ospf 10`).
- `show ipv6 ospf` is the IPv6 counterpart to `show ip ospf`. Its first line shows the active OSPFv3 process and router ID (`Routing Process "ospfv3 10" with ID ...`).

### What you should see

From `R3`:

```text
 router-id 3.3.3.3
 router-id 3.3.3.3
```

From `R4`’s `show running-config | include router-id`:

```text
 router-id 4.4.4.4
 router-id 3.3.3.3
```

From `R4`’s `show ipv6 ospf`, keeping the key lines:

```text
 Routing Process "ospfv3 10" with ID 3.3.3.3
 Number of areas in this router is 1. 1 normal 0 stub 0 nssa
    Area BACKBONE(0)
	Number of interfaces in this area is 4
```

On `R3`, both OSPF (first line) and OSPFv3 (second line) use `3.3.3.3`. On `R4`, the first line (IPv4 OSPF) is `4.4.4.4`, but the second line (OSPFv3) is `3.3.3.3`—and `show ipv6 ospf` confirms OSPFv3 on `R4` is running with `ID 3.3.3.3`.

### Why this matters

`R4` and `R3` share the same OSPFv3 router ID (`3.3.3.3`), so they cannot form an OSPFv3 neighbor relationship.

## Compare the IDs

Check `R2`’s OSPFv3 neighbors (it also connects to `R4`) and verify `R3`’s active OSPFv3 router ID.

On R2:

```
show ipv6 ospf neighbor
```

On R3:

```
show ipv6 ospf
```

### What you should see

From `R2`:

```text
            OSPFv3 Router with ID (2.2.2.2) (Process ID 10)

Neighbor ID     Pri   State           Dead Time   Interface ID    Interface
3.3.3.3           1   FULL/DR         00:00:39    1               Ethernet0/1
1.1.1.1           1   FULL/BDR        00:00:39    1               Ethernet0/0
```

From `R3`’s `show ipv6 ospf`, keeping the key lines:

```text
 Routing Process "ospfv3 10" with ID 3.3.3.3
 Number of areas in this router is 1. 1 normal 0 stub 0 nssa
    Area BACKBONE(0)
	Number of interfaces in this area is 4
```

Look closely at `R2`: it sees `3.3.3.3` on `Ethernet0/1` (which actually goes to `R4`!). Because `R4` is advertising `3.3.3.3`, both `R3` and `R4` claim the same ID.

### Why this matters

You have confirmed `R3` is legitimately `3.3.3.3` and `R4` is the router using the duplicate OSPFv3 ID.

## Set a unique OSPFv3 router ID on the services router

Change `R4`’s OSPFv3 router ID to `4.4.4.4`, then wait about 60 seconds for the neighbors to settle.

On R4:

```
configure terminal
ipv6 router ospf 10
router-id 4.4.4.4
end
<!-- wait 60 -->
```

### How it works

(`ipv6 router ospf` is explained in “Our branch can only reach other sites on the old address”.)

- On this router, the new OSPFv3 router ID takes effect **immediately**—it prints `%OSPFv3-6-NEW_RTRID` and resets active OSPFv3 adjacencies on its own, so you do not need to run `clear ipv6 ospf process`.

### What you should see

As soon as you enter `router-id 4.4.4.4` and `end`, `R4` applies the ID and rebuilds both OSPFv3 neighbors (your timestamps will differ):

```text
R4(config-rtr)#router-id 4.4.4.4
*Dec 31 17:02:42.263: %OSPFv3-6-NEW_RTRID: New router-id will take effect immediately. If OSPF adjacencies are UP for OSPFv3-10-IPv6 they will be reset
R4(config-rtr)#end
*Dec 31 17:02:42.362: %OSPFv3-5-ADJCHG: Process 10, Nbr 2.2.2.2 on Ethernet0/0 from FULL to DOWN, Neighbor Down: Interface down or detached
*Dec 31 17:02:42.368: %OSPFv3-5-ADJCHG: Process 10, Nbr 2.2.2.2 on Ethernet0/0 from LOADING to FULL, Loading Done
*Dec 31 17:02:42.371: %OSPFv3-5-ADJCHG: Process 10, Nbr 3.3.3.3 on Ethernet0/1 from LOADING to FULL, Loading Done
```

Wait about 60 seconds before running the final checks.

### Why this matters

`R4` now identifies itself as `4.4.4.4` in both OSPF and OSPFv3, eliminating the conflict with `R3` (`3.3.3.3`).

## Prove that it’s fixed

Check both `router-id` lines on `R4`, and check `R3`’s OSPFv3 neighbors.

On R4:

```
show running-config | include router-id
```

On R3:

```
show ipv6 ospf neighbor
```

### What you should see

From `R4`:

```text
 router-id 4.4.4.4
 router-id 4.4.4.4
```

During the wait, `R3` logs the new adjacency with `4.4.4.4` (your timestamp will differ):

```text
*Dec 31 17:02:42.370: %OSPFv3-5-ADJCHG: Process 10, Nbr 4.4.4.4 on Ethernet0/1 from LOADING to FULL, Loading Done
```

From `R3`:

```text
            OSPFv3 Router with ID (3.3.3.3) (Process ID 10)

Neighbor ID     Pri   State           Dead Time   Interface ID    Interface
4.4.4.4           1   FULL/BDR        00:00:35    2               Ethernet0/1
1.1.1.1           1   FULL/BDR        00:00:30    2               Ethernet0/0
```

Both `router-id` lines on `R4` (OSPF and OSPFv3) now read `4.4.4.4`, and `R3` sees `4.4.4.4` in `FULL/BDR` on `Ethernet0/1`.

### Why this matters

Giving `R4` its own OSPFv3 router ID took effect immediately and restored the `R3`–`R4` neighbor relationship.
