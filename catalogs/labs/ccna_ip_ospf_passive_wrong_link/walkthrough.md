# “We added a router, but nobody can use it”

## See the problem for yourself

Wait about 40 seconds after the lab starts so OSPF has time to settle. Then ask PC1 to ping PC3 (`192.168.30.100`). A ping with no replies takes about 13 seconds.

On PC1:

```
<!-- wait 40 -->
ping -c 4 192.168.30.100
```

### What you should see

```text
PING 192.168.30.100 (192.168.30.100): 56 data bytes

--- 192.168.30.100 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

All four messages were lost (`100% packet loss`). (`ping` and `-c` are explained in “I can print, but no websites open”.)

### Why this matters

You now have a failing test to repeat after your fix.

## Look for neighbors

Check which OSPF neighbors R2 and R3 have formed.

On R2:

```
show ip ospf neighbor
```

On R3:

```
show ip ospf neighbor
```

### What you should see

From R2 (leaving out `Pri` and `Dead Time` so the table fits neatly):

```text
Neighbor ID  State     Address    Interface
1.1.1.1      FULL/BDR  10.0.12.1  Ethernet0/0
```

On R3, the command prints nothing at all. (`show ip ospf neighbor` is explained in “The new branch can’t reach head office”.)

### Why this matters

R2 already sees R1 (`1.1.1.1`), so the missing neighbor relationship is between R2 and R3.

## Look at R2's interfaces in OSPF

Inspect R2’s OSPF interfaces, zoom in on `Ethernet0/1` (the link to R3), and check R2’s OSPF settings.

On R2:

```
show ip ospf interface brief
show ip ospf interface Ethernet0/1
show ip protocols
show running-config | section router ospf
```

### How it works

(`show ip ospf interface brief`, `show ip protocols`, and `| section` are explained in “The new branch can’t reach head office”.)

- `show ip ospf interface Ethernet0/1` prints OSPF’s full details for that one interface—including its timers, neighbors, and whether it sends Hello packets.
- A **passive interface** still advertises its connected network into OSPF so other routers can reach it, but it stops sending and accepting OSPF Hello packets on that port. That suits a port facing PCs (where no router should form a neighbor), not a link between two routers.

### What you should see

From `show ip ospf interface brief`, leaving out `PID` and `Cost`:

```text
Interface  Area  IP Address/Mask  State  Nbrs F/C
Et0/1      0     10.0.23.1/30     DR     0/0
Et0/0      0     10.0.12.2/30     DR     1/1
```

Both links are already in OSPF area `0`, yet `Et0/1` has `0/0` neighbors.

From `show ip ospf interface Ethernet0/1`, keeping the key lines:

```text
Ethernet0/1 is up, line protocol is up
  Internet Address 10.0.23.1/30, Interface ID 3, Area 0
  Attached via Network Statement
  Process ID 1, Router ID 2.2.2.2, Network Type BROADCAST, Cost: 10
  Transmit Delay is 1 sec, State DR, Priority 1
  Timer intervals configured, Hello 10, Dead 40, Wait 40, Retransmit 5
    No Hellos (Passive interface)
  Neighbor Count is 0, Adjacent neighbor count is 0
```

`No Hellos (Passive interface)` tells you straight away why `Neighbor Count is 0`. The timers (`Hello 10, Dead 40`) show R2 would normally send a Hello every 10 seconds and drop a silent neighbor after 40 seconds.

From `show ip protocols`, keeping the key `ospf 1` lines:

```text
Routing Protocol is "ospf 1"
  Router ID 2.2.2.2
  Routing for Networks:
    10.0.12.0 0.0.0.3 area 0
    10.0.23.0 0.0.0.3 area 0
  Passive Interface(s):
    Ethernet0/1
  Routing Information Sources:
    Gateway         Distance      Last Update
    1.1.1.1              110      00:01:33
  Distance: (default is 110)
```

`Passive Interface(s):` lists `Ethernet0/1`.

From `show running-config | section router ospf`:

```text
router ospf 1
 router-id 2.2.2.2
 passive-interface Ethernet0/1
 network 10.0.12.0 0.0.0.3 area 0
 network 10.0.23.0 0.0.0.3 area 0
```

Both `network` lines are present; `passive-interface Ethernet0/1` is the fault.

### Why this matters

Because `Ethernet0/1` is passive, R2 never sends or accepts OSPF Hellos toward R3, so the two routers cannot become neighbors.

## Let OSPF speak on the link again

Remove the passive setting from `Ethernet0/1` on R2. After `end`, wait about 60 seconds so R2 and R3 can finish exchanging routes and R1 can learn them.

On R2:

```
configure terminal
router ospf 1
no passive-interface Ethernet0/1
end
<!-- wait 60 -->
```

### How it works

(`no`, configuration levels, and `end` are explained in “I can’t reach the shared folder on the other side”, and `router ospf 1` in “The new branch can’t reach head office”.)

- `no passive-interface Ethernet0/1` removes the passive setting so `Ethernet0/1` starts sending and accepting OSPF Hello packets again.

### What you should see

After `end`, `%SYS-5-CONFIG_I` notes the change, and moments later an OSPF log message appears on its own (your timestamp will differ):

```text
*Dec 29 01:21:32.015: %OSPF-5-ADJCHG: Process 1, Nbr 3.3.3.3 on Ethernet0/1 from LOADING to FULL, Loading Done
```

R2 is now `FULL` with R3 (`3.3.3.3`) on `Ethernet0/1`. Wait about 60 seconds before running the next step.

### Why this matters

Removing that one line lets OSPF speak on the R2–R3 link without changing either `network` line.

## Prove that it's fixed

Confirm that `Ethernet0/1` sends Hellos again, that R2 sees both neighbors, that R1 learned the route to R3’s LAN, and that PC1 can ping PC3.

On R2:

```
show ip ospf interface Ethernet0/1
show ip ospf neighbor
```

On R1:

```
show ip route ospf
```

On PC1:

```
ping -c 4 192.168.30.100
```

### What you should see

From R2’s `show ip ospf interface Ethernet0/1`, keeping the key lines:

```text
Ethernet0/1 is up, line protocol is up
  Internet Address 10.0.23.1/30, Interface ID 3, Area 0
  Transmit Delay is 1 sec, State BDR, Priority 1
  Designated Router (ID) 3.3.3.3, Interface address 10.0.23.2
  Backup Designated router (ID) 2.2.2.2, Interface address 10.0.23.1
  Timer intervals configured, Hello 10, Dead 40, Wait 40, Retransmit 5
    Hello due in 00:00:04
  Neighbor Count is 1, Adjacent neighbor count is 1
    Adjacent with neighbor 3.3.3.3  (Designated Router)
```

`No Hellos (Passive interface)` is gone, replaced by `Hello due in 00:00:04` (your countdown will differ), and R2 is now `BDR` next to R3 (`3.3.3.3`) as `DR`.

From R2’s `show ip ospf neighbor`, leaving out `Pri` and `Dead Time`:

```text
Neighbor ID  State     Address    Interface
3.3.3.3      FULL/DR   10.0.23.2  Ethernet0/1
1.1.1.1      FULL/BDR  10.0.12.1  Ethernet0/0
```

R2 has both neighbors in `FULL` state.

From R1’s `show ip route ospf`, leaving out the code legend:

```text
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 3 subnets, 2 masks
O        10.0.23.0/30 [110/20] via 10.0.12.2, 00:01:01, Ethernet0/0
O     192.168.30.0/24 [110/30] via 10.0.12.2, 00:00:56, Ethernet0/0
```

(`show ip route ospf` and `[110/cost]` are explained in “The new branch can’t reach head office”.) R1 now knows `192.168.30.0/24` via R2 (`10.0.12.2`).

From `ping -c 4 192.168.30.100` on PC1:

```text
PING 192.168.30.100 (192.168.30.100): 56 data bytes
64 bytes from 192.168.30.100: seq=0 ttl=61 time=3.587 ms
64 bytes from 192.168.30.100: seq=1 ttl=61 time=3.351 ms
64 bytes from 192.168.30.100: seq=2 ttl=61 time=3.643 ms
64 bytes from 192.168.30.100: seq=3 ttl=61 time=3.555 ms

--- 192.168.30.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 3.351/3.534/3.643 ms
```

All four replies come back with `0% packet loss` and `ttl=61` (three routers crossed).

### Why this matters

Checking R2, R1, and PC1 proves the R2–R3 link is speaking OSPF again, R1 received the route, and traffic works end to end.
