# “R1_ABR and R3_AREA10 never become neighbors”

## See the problem for yourself

Ping `10.20.20.101` (`SERVER_PC`) from `AREA10_PC`, then check `R1_ABR`’s OSPF neighbors. A ping with no replies takes about 13 seconds, so wait until the prompt returns.

On AREA10_PC:

```
ping -c 4 10.20.20.101
```

On R1_ABR:

```
show ip ospf neighbor
```

### What you should see

(`ping` and `-c` are explained in “I can print, but no websites open”, and `show ip ospf neighbor` in “The new branch can’t reach head office”.)

From `AREA10_PC`:

```text
PING 10.20.20.101 (10.20.20.101): 56 data bytes

--- 10.20.20.101 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

From `R1_ABR`:

```text
Neighbor ID     Pri   State           Dead Time   Address         Interface
2.2.2.2           1   FULL/DR         00:00:38    10.0.12.2       Ethernet0/0
```

`AREA10_PC` gets `100% packet loss`, and `R1_ABR` only lists `2.2.2.2` (`R2_AREA0`)—`R3_AREA10` (`3.3.3.3`) is missing.

### Why this matters

You have both a failing end-to-end test and proof that the missing neighbor is between `R1_ABR` and `R3_AREA10`.

## Find where the neighbors stop

Run `show ip ospf` on both `R1_ABR` and `R3_AREA10` to compare their area settings, then check `R3_AREA10`’s OSPF routes.

On R1_ABR:

```
show ip ospf
```

On R3_AREA10:

```
show ip ospf
show ip route ospf
```

### How it works

(What a stub area is and why every router in it must agree on the stub flag in Hello packets is explained in the lesson *Why OSPF has areas*. `show ip route ospf` is explained in “The new branch can’t reach head office”.)

- `show ip ospf` prints process-wide and per-area details:
  - `It is an area border router` marks a router touching Area `0` and at least one other area.
  - `Number of areas in this router is ... normal ... stub ... nssa` counts each area type.
  - Under each area heading, a stub area prints `It is a stub area`; a normal area omits that line.
  - `Area ranges are` lists any summary ranges advertised out of that area.

### What you should see

From `R1_ABR`’s `show ip ospf`, keeping the key lines:

```text
 Routing Process "ospf 10" with ID 1.1.1.1
 It is an area border router
 Number of areas in this router is 2. 2 normal 0 stub 0 nssa
    Area BACKBONE(0)
        Number of interfaces in this area is 2 (1 loopback)
    Area 10
        Number of interfaces in this area is 1
	Area ranges are
	   10.10.0.0/16 Passive Advertise
```

From `R3_AREA10`’s `show ip ospf`, keeping the key lines:

```text
 Routing Process "ospf 10" with ID 3.3.3.3
 Number of areas in this router is 1. 0 normal 1 stub 0 nssa
    Area 10
        Number of interfaces in this area is 3 (1 loopback)
        It is a stub area
```

From `R3_AREA10`’s `show ip route ospf`, leaving out the code legend:

```text
Gateway of last resort is not set
```

`R1_ABR` treats Area `10` as a normal area (`2 normal 0 stub 0 nssa`), while `R3_AREA10` says `It is a stub area` (`0 normal 1 stub 0 nssa`). As a result, `R3_AREA10` learns no OSPF routes at all.

### Why this matters

Because `R1_ABR` and `R3_AREA10` disagree on the stub flag for Area `10`, they reject each other’s Hellos and never form a neighbor relationship.

## Look at the area type on both ends

Check the `router ospf` section of the running configuration on both routers.

On R1_ABR:

```
show running-config | section router ospf
```

On R3_AREA10:

```
show running-config | section router ospf
```

### What you should see

(`| section` is explained in “The new branch can’t reach head office”.)

From `R1_ABR`:

```text
router ospf 10
 router-id 1.1.1.1
 area 10 range 10.10.0.0 255.255.0.0
```

From `R3_AREA10`:

```text
router ospf 10
 router-id 3.3.3.3
 area 10 stub
```

Only `R3_AREA10` has `area 10 stub`.

### Why this matters

You found the exact line causing the mismatch between `R1_ABR` and `R3_AREA10`.

## Remove the stub setting on the area 10 router

Remove `area 10 stub` from `R3_AREA10` so Area `10` matches `R1_ABR`, then wait about 60 seconds for the neighbor relationship and routes to come up.

On R3_AREA10:

```
configure terminal
router ospf 10
no area 10 stub
end
<!-- wait 60 -->
```

### How it works

(`router ospf` is explained in “The new branch can’t reach head office”, and `no` in “I can’t reach the shared folder on the other side”.)

- `no area 10 stub` turns Area `10` back into a normal area on `R3_AREA10`, matching `R1_ABR` and allowing full inter-area and external routes into Area `10`.

### What you should see

The prompt returns to `R3_AREA10#`. Wait about 60 seconds before checking.

### Why this matters

With both routers agreeing that Area `10` is a normal area, their Hellos now match.

## Prove that it’s fixed

Check `R1_ABR`’s OSPF neighbors, `R3_AREA10`’s OSPF routes, and repeat the ping from `AREA10_PC` to `SERVER_PC` (`10.20.20.101`).

On R1_ABR:

```
show ip ospf neighbor
```

On R3_AREA10:

```
show ip route ospf
```

On AREA10_PC:

```
ping -c 4 10.20.20.101
```

### How it works

- In `show ip route ospf`, `O IA` means an OSPF **inter-area** route learned from another area through an ABR, and `O E2` means an OSPF **external type 2** route redistributed from outside OSPF (its cost stays fixed across the area).

### What you should see

During the wait, `R1_ABR` and `R3_AREA10` both log `FULL` adjacency (your timestamps will differ):

```text
*Dec 31 16:59:46.004: %OSPF-5-ADJCHG: Process 10, Nbr 3.3.3.3 on Ethernet0/1 from LOADING to FULL, Loading Done
```

From `R1_ABR`:

```text
Neighbor ID     Pri   State           Dead Time   Address         Interface
2.2.2.2           1   FULL/DR         00:00:32    10.0.12.2       Ethernet0/0
3.3.3.3           1   FULL/DR         00:00:30    10.0.13.2       Ethernet0/1
```

From `R3_AREA10`, leaving out the code legend:

```text
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 11 subnets, 3 masks
O IA     10.0.12.0/30 [110/20] via 10.0.13.1, 00:00:57, Ethernet0/0
O IA     10.0.24.0/30 [110/30] via 10.0.13.1, 00:00:57, Ethernet0/0
O IA     10.20.20.0/24 [110/40] via 10.0.13.1, 00:00:57, Ethernet0/0
O IA     10.255.1.1/32 [110/11] via 10.0.13.1, 00:00:57, Ethernet0/0
O IA     10.255.2.2/32 [110/21] via 10.0.13.1, 00:00:57, Ethernet0/0
O IA     10.255.4.4/32 [110/31] via 10.0.13.1, 00:00:57, Ethernet0/0
      172.16.0.0/24 is subnetted, 1 subnets
O E2     172.16.100.0 [110/20] via 10.0.13.1, 00:00:57, Ethernet0/0
```

From `AREA10_PC`:

```text
PING 10.20.20.101 (10.20.20.101): 56 data bytes
64 bytes from 10.20.20.101: seq=0 ttl=60 time=3.857 ms
64 bytes from 10.20.20.101: seq=1 ttl=60 time=3.445 ms
64 bytes from 10.20.20.101: seq=2 ttl=60 time=3.509 ms
64 bytes from 10.20.20.101: seq=3 ttl=60 time=3.558 ms

--- 10.20.20.101 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 3.445/3.592/3.857 ms
```

`R1_ABR` now sees `3.3.3.3` in `FULL/DR`, `R3_AREA10` learns all the `O IA` routes (including `10.20.20.0/24`) plus `O E2 172.16.100.0`, and `AREA10_PC` reaches `SERVER_PC` with `0% packet loss`.

### Why this matters

Removing `area 10 stub` on `R3_AREA10` aligned both ends on Area `10`’s type, restoring the adjacency, routing table, and reachability.
