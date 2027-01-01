# “R1_ABR and R3_AREA10 won’t stay neighbors”

## See the problem for yourself

Ping `10.10.10.1` from `AREA10_PC`, then check `R1_ABR`’s OSPF neighbors.

On AREA10_PC:

```
ping -c 4 10.10.10.1
```

On R1_ABR:

```
show ip ospf neighbor
```

### What you should see

(`ping` and `-c` are explained in “I can print, but no websites open”, and `show ip ospf neighbor` in “The new branch can’t reach head office”.)

From `AREA10_PC`:

```text
PING 10.10.10.1 (10.10.10.1): 56 data bytes
64 bytes from 10.10.10.1: seq=0 ttl=255 time=1.014 ms
64 bytes from 10.10.10.1: seq=1 ttl=255 time=0.973 ms
64 bytes from 10.10.10.1: seq=2 ttl=255 time=0.996 ms
64 bytes from 10.10.10.1: seq=3 ttl=255 time=1.025 ms

--- 10.10.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 0.973/1.002/1.025 ms
```

From `R1_ABR`:

```text
Neighbor ID     Pri   State           Dead Time   Address         Interface
2.2.2.2           1   FULL/DR         00:00:38    10.0.12.2       Ethernet0/0
```

`10.10.10.1` is `AREA10_PC`’s own default gateway on `R3_AREA10`, so that ping works with `0% packet loss`. The actual symptom is on `R1_ABR`: it sees `2.2.2.2` (`R2_AREA0`) on `Ethernet0/0`, but `3.3.3.3` (`R3_AREA10`) is missing.

### Why this matters

Because `AREA10_PC` can reach its own gateway, the fault is not on the user LAN—it is between `R1_ABR` and `R3_AREA10`.

## Find the link on both ends

Check the OSPF interface details on both ends of the `R1_ABR`–`R3_AREA10` link, and inspect `R3_AREA10`’s running configuration for `Ethernet0/0`.

On R3_AREA10:

```
show ip ospf interface Ethernet0/0
```

On R1_ABR:

```
show ip ospf interface Ethernet0/1
```

On R3_AREA10:

```
show running-config interface Ethernet0/0
```

### How it works

(`show ip ospf interface` is explained in “We added a router, but nobody can use it”, and `show running-config interface` in “Since I moved desks, nothing works”.)

- `Network Type` sets how OSPF discovers neighbors and its default timers on that link:
  - On Ethernet, the default is `BROADCAST`, with `Hello 10, Dead 40, Wait 40`. It sends multicast Hellos to discover neighbors automatically.
  - `NON_BROADCAST` uses `Hello 30, Dead 120, Wait 120` and expects neighbors to be configured manually rather than discovering them by multicast.
- Because the Hello and Dead timers do not match (`30`/`120` against `10`/`40`), the two ends cannot form a neighbor relationship. (The lesson *How routers become OSPF neighbors* explains why Hello checks must match.)
- A port with a long Wait timer, such as the non-broadcast port on `R3_AREA10`, can show `State WAITING` for up to 2 minutes while OSPF listens for Hellos before it picks a DR. That is normal, so if you see it, give the port a moment before you judge it. The settled state on `R3_AREA10` below is `DR`.

### What you should see

From `R3_AREA10`’s `show ip ospf interface Ethernet0/0`, keeping the key lines:

```text
Ethernet0/0 is up, line protocol is up
  Internet Address 10.0.13.2/30, Interface ID 2, Area 10
  Process ID 10, Router ID 3.3.3.3, Network Type NON_BROADCAST, Cost: 10
  Transmit Delay is 1 sec, State DR, Priority 1
  Designated Router (ID) 3.3.3.3, Interface address 10.0.13.2
  No backup designated router on this network
  Timer intervals configured, Hello 30, Dead 120, Wait 120, Retransmit 5
  Neighbor Count is 0, Adjacent neighbor count is 0
```

From `R1_ABR`’s `show ip ospf interface Ethernet0/1`, keeping the key lines:

```text
Ethernet0/1 is up, line protocol is up
  Internet Address 10.0.13.1/30, Interface ID 3, Area 10
  Process ID 10, Router ID 1.1.1.1, Network Type BROADCAST, Cost: 10
  Transmit Delay is 1 sec, State DR, Priority 1
  Designated Router (ID) 1.1.1.1, Interface address 10.0.13.1
  No backup designated router on this network
  Timer intervals configured, Hello 10, Dead 40, Wait 40, Retransmit 5
  Neighbor Count is 0, Adjacent neighbor count is 0
```

From `R3_AREA10`’s `show running-config interface Ethernet0/0`:

```text
interface Ethernet0/0
 description to R1_ABR
 ip address 10.0.13.2 255.255.255.252
 ip ospf network non-broadcast
 ip ospf 10 area 10
end
```

`R3_AREA10` has `ip ospf network non-broadcast` on `Ethernet0/0`, putting it in `NON_BROADCAST` mode with `Hello 30, Dead 120`, while `R1_ABR` uses the Ethernet default `BROADCAST` with `Hello 10, Dead 40`.

### Why this matters

This single line explains both the mismatched timers and why `R3_AREA10` has `0` neighbors, even though it has elected itself DR on a link with no other router it can hear.

## Compare the network type

Run `show ip ospf interface brief` on both routers to see every OSPF port’s state and neighbor count in one glance.

On R3_AREA10:

```
show ip ospf interface brief
```

On R1_ABR:

```
show ip ospf interface brief
```

### What you should see

(`show ip ospf interface brief` is explained in “The new branch can’t reach head office”.)

From `R3_AREA10`:

```text
Interface    PID   Area            IP Address/Mask    Cost  State Nbrs F/C
Lo0          10    10              10.10.3.3/32       1     LOOP  0/0
Et0/1        10    10              10.10.10.1/24      10    DR    0/0
Et0/0        10    10              10.0.13.2/30       10    DR    0/0
```

From `R1_ABR`:

```text
Interface    PID   Area            IP Address/Mask    Cost  State Nbrs F/C
Lo0          10    0               10.255.1.1/32      1     LOOP  0/0
Et0/0        10    0               10.0.12.1/30       10    BDR   1/1
Et0/1        10    10              10.0.13.1/30       10    DR    0/0
```

`Et0/0` on `R3_AREA10` shows `DR` and `0/0` neighbors, and `Et0/1` on `R1_ABR` shows `DR` and `0/0` neighbors. Both ends are in area `10`, yet neither forms an adjacency, because they describe the link differently.

### Why this matters

This confirms `R3_AREA10`’s `Ethernet0/0` is the only broken link; every other interface already matches its role.

## Change the network type back

Remove `ip ospf network non-broadcast` from `R3_AREA10`’s `Ethernet0/0` so it returns to the default `BROADCAST` network type and timers, then wait about 60 seconds for OSPF to form the neighbor relationship.

On R3_AREA10:

```
configure terminal
interface Ethernet0/0
no ip ospf network non-broadcast
end
<!-- wait 60 -->
```

### How it works

(`no` in front of a command is explained in “I can’t reach the shared folder on the other side”.)

- Removing `ip ospf network non-broadcast` resets `Ethernet0/0` to Ethernet’s default `BROADCAST` mode (`Hello 10, Dead 40`), matching `R1_ABR`.

### What you should see

The prompt returns to `R3_AREA10#`. Wait about 60 seconds before checking.

### Why this matters

Both ends now agree on network type, multicast discovery, and timers.

## Prove that it’s fixed

Check `R1_ABR`’s OSPF neighbors again, then ping `SERVER_PC` (`10.20.20.101`) from `AREA10_PC`.

On R1_ABR:

```
show ip ospf neighbor
```

On AREA10_PC:

```
ping -c 4 10.20.20.101
```

### What you should see

During the wait, `R1_ABR` logs the new adjacency (your timestamp will differ):

```text
*Dec 31 16:56:34.901: %OSPF-5-ADJCHG: Process 10, Nbr 3.3.3.3 on Ethernet0/1 from LOADING to FULL, Loading Done
```

From `R1_ABR`:

```text
Neighbor ID     Pri   State           Dead Time   Address         Interface
2.2.2.2           1   FULL/DR         00:00:31    10.0.12.2       Ethernet0/0
3.3.3.3           1   FULL/BDR        00:00:34    10.0.13.2       Ethernet0/1
```

From `AREA10_PC`:

```text
PING 10.20.20.101 (10.20.20.101): 56 data bytes
64 bytes from 10.20.20.101: seq=0 ttl=60 time=3.380 ms
64 bytes from 10.20.20.101: seq=1 ttl=60 time=3.643 ms
64 bytes from 10.20.20.101: seq=2 ttl=60 time=3.821 ms
64 bytes from 10.20.20.101: seq=3 ttl=60 time=3.477 ms

--- 10.20.20.101 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 3.380/3.580/3.821 ms
```

`3.3.3.3` (`R3_AREA10`) is now `FULL/BDR` on `R1_ABR`’s `Ethernet0/1`, and `AREA10_PC` reaches `SERVER_PC` with `0% packet loss`.

### Why this matters

Returning `R3_AREA10`’s `Ethernet0/0` to `BROADCAST` matched the network type and timers on both ends, restoring area `10`’s adjacency and remote reachability.
