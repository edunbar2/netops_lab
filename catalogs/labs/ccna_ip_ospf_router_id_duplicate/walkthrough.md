# “Nobody can reach the branch office”

## See the problem for yourself

Ask PC1 to ping PC3 (`192.168.30.100`) in the branch office. A ping with no replies takes about 13 seconds, so wait until the prompt returns.

On PC1:

```
ping -c 4 192.168.30.100
```

### What you should see

```text
PING 192.168.30.100 (192.168.30.100): 56 data bytes

--- 192.168.30.100 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

(`ping` and `-c` are explained in “I can print, but no websites open”.) All four messages are lost (`100% packet loss`).

### Why this matters

You now have a failing test to repeat after your fix.

## Find the missing neighbor

R2 connects to both R1 and R3. Ask R2 which OSPF neighbors it has formed.

On R2:

```
show ip ospf neighbor
```

### What you should see

From R2, leaving out the `Pri` (`1`) and `Dead Time` (`00:00:37`) columns so the table fits:

```text
Neighbor ID  State     Address    Interface
1.1.1.1      FULL/BDR  10.0.12.1  Ethernet0/0
```

(`show ip ospf neighbor` is explained in “The new branch can’t reach head office”.) R2 sees R1 (`1.1.1.1`) on `Ethernet0/0`, but R3 is missing.

### Why this matters

The missing neighbor relationship is between R2 and R3.

## Compare the router IDs

Check the OSPF router ID on all three routers, and read R3’s OSPF configuration.

On R1:

```
show ip ospf | include with ID
```

On R2:

```
show ip ospf | include with ID
```

On R3:

```
show ip ospf | include with ID
show running-config | section router ospf
```

### How it works

(`| include` is explained in “Which router is this switch connected to?”, and `| section` in “The new branch can’t reach head office”.)

- The **OSPF router ID** is a unique label, written like an IPv4 address (for example `1.1.1.1`), that identifies each router to its OSPF neighbors.
- Every router running OSPF must have its **own** router ID. Routers ignore a neighbor that advertises the same router ID they use themselves.
- `show ip ospf | include with ID` picks out the single line showing the router’s active OSPF process and router ID.

### What you should see

From R1:

```text
 Routing Process "ospf 1" with ID 1.1.1.1
```

From R2:

```text
 Routing Process "ospf 1" with ID 2.2.2.2
```

From R3’s `show ip ospf | include with ID`:

```text
 Routing Process "ospf 1" with ID 2.2.2.2
```

From R3’s `show running-config | section router ospf`:

```text
router ospf 1
 router-id 2.2.2.2
 network 10.0.23.0 0.0.0.3 area 0
 network 192.168.30.0 0.0.0.255 area 0
```

R3 has `router-id 2.2.2.2`—the exact same ID as R2.

### Why this matters

Because R2 and R3 share `2.2.2.2`, they cannot become OSPF neighbors.

## Give R3 its own ID

Change R3’s OSPF router ID to `3.3.3.3`. After `end`, wait about 90 seconds so R2 and R3 can become neighbors and share routes.

On R3:

```
configure terminal
router ospf 1
router-id 3.3.3.3
end
<!-- wait 90 -->
```

### How it works

(Configuration levels and `end` are explained in “I can’t reach the shared folder on the other side”, and `router ospf 1` in “The new branch can’t reach head office”.)

- `router-id 3.3.3.3` replaces the old `router-id 2.2.2.2` line inside OSPF process `1`.
- R3 has no neighbors yet, so the new ID takes effect right away. A router that already has neighbors keeps its old ID until you restart OSPF (`clear ip ospf process`) or reload it.

### What you should see

```text
R3#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
R3(config)#router ospf 1
R3(config-router)#router-id 3.3.3.3
R3(config-router)#end
*Dec 29 12:22:07.780: %OSPF-6-NEW_RTRID: New router-id will take effect immediately. If OSPF adjacencies are UP for OSPF-1 they will be reset.
```

The `%OSPF-6-NEW_RTRID` notice confirms R3 applied `3.3.3.3` immediately. Wait about 90 seconds before checking R2.

### Why this matters

Every router now has a unique OSPF ID (`1.1.1.1`, `2.2.2.2`, and `3.3.3.3`), so R2 and R3 can finally form a neighbor relationship.

## Prove that it's fixed

Check R2’s OSPF neighbors again, then repeat the ping from PC1 to PC3.

On R2:

```
show ip ospf neighbor
```

On PC1:

```
ping -c 4 192.168.30.100
```

### What you should see

A log message appeared on R2 during the wait (your timestamp will differ):

```text
*Dec 29 12:22:11.284: %OSPF-5-ADJCHG: Process 1, Nbr 3.3.3.3 on Ethernet0/1 from LOADING to FULL, Loading Done
```

From R2’s `show ip ospf neighbor`, leaving out `Pri` (`1`) and `Dead Time`:

```text
Neighbor ID  State     Address    Interface
3.3.3.3      FULL/BDR  10.0.23.2  Ethernet0/1
1.1.1.1      FULL/BDR  10.0.12.1  Ethernet0/0
```

Both `3.3.3.3` (R3) and `1.1.1.1` (R1) are in `FULL` state.

From PC1:

```text
PING 192.168.30.100 (192.168.30.100): 56 data bytes
64 bytes from 192.168.30.100: seq=0 ttl=61 time=2.881 ms
64 bytes from 192.168.30.100: seq=1 ttl=61 time=2.635 ms
64 bytes from 192.168.30.100: seq=2 ttl=61 time=2.909 ms
64 bytes from 192.168.30.100: seq=3 ttl=61 time=3.324 ms

--- 192.168.30.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.635/2.937/3.324 ms
```

All four replies return with `0% packet loss` and `ttl=61` (three routers crossed).

### Why this matters

Giving R3 its own router ID brought up the R2–R3 neighbor relationship, let OSPF share the branch route, and restored connectivity from PC1 to PC3.
