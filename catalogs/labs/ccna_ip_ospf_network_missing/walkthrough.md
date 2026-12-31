# “The new branch can’t reach head office”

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

The routers in this network use OSPF to share routes. Ask R1 and R2 which OSPF neighbors they have found.

On R1:

```
show ip ospf neighbor
```

On R2:

```
show ip ospf neighbor
```

### How it works

- **OSPF** (Open Shortest Path First) is a routing protocol. Routers running OSPF find their neighbors automatically and tell each other which networks they can reach, so you do not have to type static routes by hand. (The lesson “How routers pick a route” introduces this idea.)
- `show ip ospf neighbor` lists the OSPF neighbors a router has formed a relationship with.

### What you should see

On R1, the command prints nothing at all—R1 has no OSPF neighbors.

From R2 (leaving out the `Pri` and `Dead Time` columns so the table fits neatly):

```text
Neighbor ID  State    Address    Interface
3.3.3.3      FULL/DR  10.0.23.2  Ethernet0/1
```

- `Neighbor ID`: the neighbor’s OSPF router ID (`3.3.3.3`, which is R3).
- `State`: `FULL/DR` means both routers have exchanged their full link maps, and `3.3.3.3` is the Designated Router (`DR`) on that link.
- `Address`: R3’s IP address on that link (`10.0.23.2`).
- `Interface`: R2’s port leading to R3 (`Ethernet0/1`).
- The full output also shows `Pri` (priority, `1` here) and `Dead Time` (countdown before R2 drops the neighbor if it stops hearing from it, `00:00:33` here).

### Why this matters

R2 already sees R3 (`3.3.3.3`), but R1 and R2 do not see each other. Focus on the link between R1 and R2.

## Find out what OSPF covers on R1

Compare R1’s active IP addresses with what OSPF is actually configured to cover.

On R1:

```
show ip interface brief
show ip protocols
show running-config | section router ospf
show ip ospf interface brief
```

### How it works

(`show ip interface brief` is explained in “I can print, but no websites open”, and `|` in “Which router is this switch connected to?”.)

- `show ip protocols` summarizes every routing protocol running on the router, including the Router ID, the networks covered, and the default administrative distance.
- `| section` is another pipe filter. Unlike `| include` (which keeps only matching lines), `| section` prints each matching heading plus all the indented lines under it.
- `show ip ospf interface brief` lists only the interfaces where OSPF is currently active.

### What you should see

From `show ip interface brief`, showing only the active ports:

```text
Interface    IP-Address    Status  Protocol
Ethernet0/0  10.0.12.1     up      up
Ethernet0/1  192.168.10.1  up      up
Loopback0    1.1.1.1       up      up
```

`Ethernet0/0` (`10.0.12.1`) is the link to R2, and `Ethernet0/1` (`192.168.10.1`) is R1’s LAN.

From `show ip protocols`, keeping the key `ospf 1` lines:

```text
Routing Protocol is "ospf 1"
  Router ID 1.1.1.1
  Number of areas in this router is 1. 1 normal 0 stub 0 nssa
  Maximum path: 4
  Routing for Networks:
    192.168.10.0 0.0.0.255 area 0
  Routing Information Sources:
    Gateway         Distance      Last Update
  Distance: (default is 110)
```

- `Routing for Networks:` lists only `192.168.10.0 0.0.0.255 area 0`—not `10.0.12.0`.
- `Routing Information Sources:` is empty because R1 has no OSPF neighbors.
- `Distance: (default is 110)` is OSPF’s default administrative distance.

From `show running-config | section router ospf`:

```text
router ospf 1
 router-id 1.1.1.1
 network 192.168.10.0 0.0.0.255 area 0
```

From `show ip ospf interface brief`, leaving out `PID` (`1`) and `Cost` (`10`):

```text
Interface  Area  IP Address/Mask  State  Nbrs F/C
Et0/1      0     192.168.10.1/24  DR     0/0
```

- `Area`: the OSPF area number (`0`).
- `IP Address/Mask`: the port’s address and prefix length.
- `State`: the port’s OSPF role (`DR` here).
- `Nbrs F/C`: full neighbors / total neighbors counted (`0/0`).

Only `Et0/1` is active in OSPF. `Et0/0` (`10.0.12.1`) is missing.

### Why this matters

OSPF only runs on an interface if a `network` line matches its address. Because R1 has no `network` line for `10.0.12.0/30`, `Ethernet0/0` never speaks OSPF.

## Add the missing network

Add the `network` line for `10.0.12.0/30` under OSPF process `1` on R1. After `end`, wait about 60 seconds so OSPF can form the neighbor relationship and exchange routes.

On R1:

```
configure terminal
router ospf 1
network 10.0.12.0 0.0.0.3 area 0
end
<!-- wait 60 -->
```

### How it works

(Configuration levels, `end`, and running versus saved settings are explained in “I can’t reach the shared folder on the other side”.)

- `router ospf 1` enters configuration mode for OSPF process `1` (`R1(config-router)#`). `1` matches the process already running on R1.
- `network 10.0.12.0 0.0.0.3 area 0` turns on OSPF for any interface matching `10.0.12.0` with wildcard mask `0.0.0.3`, in `area 0`.
- A **wildcard mask** is the opposite of a subnet mask: a `0` bit means “must match” and a `1` bit means “can differ.” Because `/30` is `255.255.255.252`, its wildcard mask is `0.0.0.3` (matching `10.0.12.0` through `10.0.12.3`, which covers R1’s `10.0.12.1`). Likewise, `/24` uses `0.0.0.255`.
- An **area** groups routers that share one map of the links inside it. All routers in this lab use `area 0`.

### What you should see

After `end`, `%SYS-5-CONFIG_I` notes the configuration change, and moments later an OSPF log message appears on its own (your timestamp will differ):

```text
*Dec 29 01:21:27.795: %OSPF-5-ADJCHG: Process 1, Nbr 2.2.2.2 on Ethernet0/0 from LOADING to FULL, Loading Done
```

R1 has reached `FULL` state with R2 (`2.2.2.2`) on `Ethernet0/0`. Wait about 60 seconds before running the next step.

### Why this matters

Adding one `network` line brings `Ethernet0/0` into OSPF without changing R2 or R3.

## Prove that it's fixed

Verify that `Et0/0` is active in OSPF, that R1 sees R2, that R1 learned the remote routes, and that PC1 can ping PC3.

On R1:

```
show ip ospf interface brief
show ip ospf neighbor
show ip route ospf
```

On PC1:

```
ping -c 4 192.168.30.100
```

### How it works

- `show ip route ospf` shows only the routes learned through OSPF (lines starting with `O`), skipping connected, local, and static routes.

### What you should see

From R1’s `show ip ospf interface brief`, leaving out `PID` and `Cost`:

```text
Interface  Area  IP Address/Mask  State  Nbrs F/C
Et0/0      0     10.0.12.1/30     BDR    1/1
Et0/1      0     192.168.10.1/24  DR     0/0
```

`Et0/0` is now active in area `0` with `1/1` neighbor (`BDR` means Backup Designated Router).

From R1’s `show ip ospf neighbor`, leaving out `Pri` and `Dead Time`:

```text
Neighbor ID  State    Address    Interface
2.2.2.2      FULL/DR  10.0.12.2  Ethernet0/0
```

From R1’s `show ip route ospf`, leaving out the code legend:

```text
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 3 subnets, 2 masks
O        10.0.23.0/30 [110/20] via 10.0.12.2, 00:01:01, Ethernet0/0
O     192.168.30.0/24 [110/30] via 10.0.12.2, 00:01:01, Ethernet0/0
```

- `O` means learned by OSPF.
- In `[110/20]` and `[110/30]`, `110` is OSPF’s administrative distance, and `20` and `30` are the total OSPF path costs (`10` per link here).

From `ping -c 4 192.168.30.100` on PC1:

```text
PING 192.168.30.100 (192.168.30.100): 56 data bytes
64 bytes from 192.168.30.100: seq=0 ttl=61 time=3.548 ms
64 bytes from 192.168.30.100: seq=1 ttl=61 time=3.596 ms
64 bytes from 192.168.30.100: seq=2 ttl=61 time=3.362 ms
64 bytes from 192.168.30.100: seq=3 ttl=61 time=3.295 ms

--- 192.168.30.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 3.295/3.450/3.596 ms
```

All four replies come back with `0% packet loss` and `ttl=61` (crossing R3, R2, and R1).

### Why this matters

R1 now has OSPF neighbor R2 and a route to `192.168.30.0/24`, and PC1’s passing ping proves traffic travels across all three routers and back.
