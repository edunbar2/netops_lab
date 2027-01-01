# “Something is off in the routes to our LANs”

## See the problem for yourself

Check the OSPF routes learned by `R1_CORE`, and ping `10.140.100.1` to confirm area 10 is reachable.

On R1_CORE:

```
show ip route ospf
ping 10.140.100.1
```

### What you should see

From `show ip route ospf` (codes legend omitted):

```text
Gateway of last resort is 10.140.12.2 to network 0.0.0.0

O*E2  0.0.0.0/0 [110/1] via 10.140.12.2, 00:00:44, Ethernet0/0
      10.0.0.0/8 is variably subnetted, 13 subnets, 4 masks
O IA     10.140.0.0/16 [110/11] via 10.140.13.2, 00:00:42, Ethernet0/1
O        10.140.2.2/32 [110/11] via 10.140.12.2, 00:00:44, Ethernet0/0
O        10.140.3.3/32 [110/11] via 10.140.13.2, 00:00:42, Ethernet0/1
O        10.140.4.4/32 [110/21] via 10.140.13.2, 00:00:30, Ethernet0/1
O        10.140.34.0/30 [110/20] via 10.140.13.2, 00:00:34, Ethernet0/1
O E2     10.140.200.0/24 [110/20] via 10.140.13.2, 00:00:30, Ethernet0/1
O E2     10.140.201.0/24 [110/20] via 10.140.13.2, 00:00:30, Ethernet0/1
O E2     10.140.202.0/24 [110/20] via 10.140.13.2, 00:00:30, Ethernet0/1
```

From `ping 10.140.100.1`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.140.100.1, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

(`O IA` summary routes and why an overly broad summary mask is dangerous are explained in the lessons *Why OSPF has areas* and *How prefix lists and route maps decide*.)

`R1_CORE` receives `O IA 10.140.0.0/16` from `10.140.13.2` (`R3_DIST`), which covers the entire `10.140.0.0`–`10.140.255.255` range—including addresses that live in area 0 and on `R4_BRANCH` (`10.140.200.0/24` through `10.140.202.0/24`). The ping to `10.140.100.1` succeeds (`5/5`).

### Why this matters

Even though pings to `10.140.100.1` still work, an inter-area summary of `/16` is far too wide and claims ownership of the whole `10.140.0.0/16` space.

## Find the summary on the distribution router

Inspect the `area 10 range` configuration, `show ip ospf`, and the route for `10.140.100.0` on `R3_DIST`.

On R3_DIST:

```
show running-config | include area 10 range
show ip ospf
show ip route 10.140.100.0
```

### How it works

- Under `show ip ospf`, each area section lists `Area ranges are` along with whether the summary is `Active` and set to `Advertise`.

### What you should see

From `show running-config | include area 10 range`:

```text
 area 10 range 10.140.0.0 255.255.0.0
```

From `show ip ospf` (the `Area 10` section):

```text
    Area 10
        Number of interfaces in this area is 1 (1 loopback)
	Area has no authentication
	SPF algorithm last executed 00:01:30.623 ago
	SPF algorithm executed 2 times
	Area ranges are
	   10.140.0.0/16 Active(16777215) Advertise 
```

From `show ip route 10.140.100.0`:

```text
Routing entry for 10.140.100.0/24
  Known via "connected", distance 0, metric 0 (connected, via interface)
  Routing Descriptor Blocks:
  * directly connected, via Loopback100
      Route metric is 0, traffic share count is 1
```

`R3_DIST` is actively advertising `10.140.0.0/16` (`255.255.0.0`) for area `10`, while `10.140.100.0/24` is directly connected on `Loopback100`.

### Why this matters

This pinpoints the exact configuration line creating the overly broad `O IA 10.140.0.0/16` advertisement.

## Compare with the networks in area 10

Check which interfaces belong to area `10`, and look at `R3_DIST`’s own OSPF routing table.

On R3_DIST:

```
show ip ospf interface brief
show ip route ospf
```

### What you should see

From `show ip ospf interface brief`:

```text
Interface    PID   Area            IP Address/Mask    Cost  State Nbrs F/C
Lo0          10    0               10.140.3.3/32      1     LOOP  0/0
Et0/1        10    0               10.140.34.1/30     10    BDR   1/1
Et0/0        10    0               10.140.13.2/30     10    DR    1/1
Lo100        10    10              10.140.100.1/24    1     LOOP  0/0
```

From `show ip route ospf` (codes legend omitted):

```text
Gateway of last resort is 10.140.13.1 to network 0.0.0.0

O*E2  0.0.0.0/0 [110/1] via 10.140.13.1, 00:00:52, Ethernet0/0
      10.0.0.0/8 is variably subnetted, 15 subnets, 4 masks
O        10.140.0.0/16 is a summary, 00:01:33, Null0
O        10.140.1.1/32 [110/11] via 10.140.13.1, 00:00:52, Ethernet0/0
O        10.140.2.2/32 [110/21] via 10.140.13.1, 00:00:52, Ethernet0/0
O        10.140.4.4/32 [110/11] via 10.140.34.2, 00:00:44, Ethernet0/1
O        10.140.12.0/30 [110/20] via 10.140.13.1, 00:00:52, Ethernet0/0
O E2     10.140.200.0/24 [110/20] via 10.140.34.2, 00:00:44, Ethernet0/1
O E2     10.140.201.0/24 [110/20] via 10.140.34.2, 00:00:44, Ethernet0/1
O E2     10.140.202.0/24 [110/20] via 10.140.34.2, 00:00:44, Ethernet0/1
```

Only `Lo100` (`10.140.100.1/24`) is in area `10`; `Lo0`, `Et0/0`, and `Et0/1` are all in area `0`. Also notice the line `O 10.140.0.0/16 is a summary, 00:01:33, Null0`: an ABR automatically adds a `Null0` discard route for every active summary range so traffic for unused addresses inside the summary is dropped instead of looping.

### Why this matters

Because `10.140.0.0/16` covers everything starting with `10.140`, `R3_DIST` installs a discard route for the entire `/16` and advertises that broad range into area `0`. Replacing it with `10.140.100.0/22` (`255.255.252.0`, covering `10.140.100.0` through `10.140.103.255`) narrows the summary to area `10`’s address block.

## Set the summary to the area 10 networks

Remove the `/16` range and configure `area 10 range 10.140.100.0 255.255.252.0` on `R3_DIST`. Wait about 60 seconds after returning to `R3_DIST#` before checking.

On R3_DIST:

```
configure terminal
router ospf 10
no area 10 range 10.140.0.0 255.255.0.0
area 10 range 10.140.100.0 255.255.252.0
end
<!-- wait 60 -->
```

### How it works

- `area <area> range <prefix> <mask>` tells an ABR to summarize all networks inside that area that fall within `<prefix>/<mask>` into a single Type 3 summary LSA. It uses a regular subnet mask, not a wildcard mask.

### What you should see

The prompt returns to `R3_DIST#`. Wait about 60 seconds for OSPF to withdraw the `/16` summary and flood the `/22` summary.

### Why this matters

Removing the `/16` range stops `R3_DIST` from claiming all of `10.140.0.0/16` and advertises only `10.140.100.0/22`.

## Prove that it’s fixed

Check the `area 10 range` line on `R3_DIST` and the OSPF routes on `R1_CORE`.

On R3_DIST:

```
show running-config | include area 10 range
```

On R1_CORE:

```
show ip route ospf
```

### What you should see

After waiting on `R3_DIST`, the change message appears by itself (your timestamp will differ):

```text
*Dec 31 17:16:42.291: %SYS-5-CONFIG_I: Configured from console by console
```

From `show running-config | include area 10 range`:

```text
 area 10 range 10.140.100.0 255.255.252.0
```

From `show ip route ospf` on `R1_CORE` (codes legend omitted):

```text
Gateway of last resort is 10.140.12.2 to network 0.0.0.0

O*E2  0.0.0.0/0 [110/1] via 10.140.12.2, 00:02:00, Ethernet0/0
      10.0.0.0/8 is variably subnetted, 13 subnets, 4 masks
O        10.140.2.2/32 [110/11] via 10.140.12.2, 00:02:00, Ethernet0/0
O        10.140.3.3/32 [110/11] via 10.140.13.2, 00:01:58, Ethernet0/1
O        10.140.4.4/32 [110/21] via 10.140.13.2, 00:01:46, Ethernet0/1
O        10.140.34.0/30 [110/20] via 10.140.13.2, 00:01:50, Ethernet0/1
O IA     10.140.100.0/22 [110/11] via 10.140.13.2, 00:01:03, Ethernet0/1
O E2     10.140.200.0/24 [110/20] via 10.140.13.2, 00:01:46, Ethernet0/1
O E2     10.140.201.0/24 [110/20] via 10.140.13.2, 00:01:46, Ethernet0/1
O E2     10.140.202.0/24 [110/20] via 10.140.13.2, 00:01:46, Ethernet0/1
```

`O IA 10.140.0.0/16` is gone and replaced by `O IA 10.140.100.0/22 [110/11] via 10.140.13.2`.

### Why this matters

Area `0` now receives the intended `/22` summary for area `10` instead of an overly broad `/16` that overlapped the rest of `10.140.0.0/16`.
