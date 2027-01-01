# “Some of the routes through the core have gone missing”

## See the problem

Check the OSPF neighbor tables on both `DIST1` and `CORE1`.

On DIST1:

```
show ip ospf neighbor
```

On CORE1:

```
show ip ospf neighbor
```

### How it works

(`show ip ospf neighbor` is explained in “The new branch can’t reach head office”.)

- An `%OSPF-4-ERRRCV` log message telling you `mismatched area ID from backbone area` means the neighbor sent a Hello for area `0` (the backbone area), while this router has the same link in a different area.

### What you should see

No `%OSPF-4-ERRRCV` message prints at this point. It appears when you change the area in the next step, on `DIST1`:

```text
*Dec 31 06:28:41.319: %OSPF-4-ERRRCV: Received invalid packet: mismatched area ID from backbone area from 10.0.0.5, Ethernet0/0
```

Then `DIST1` shows:

```text
Neighbor ID     Pri   State           Dead Time   Address         Interface
2.2.2.2           1   FULL/BDR        00:00:39    10.0.0.13       Ethernet0/1
```

And `CORE1` shows:

```text
Neighbor ID     Pri   State           Dead Time   Address         Interface
22.22.22.22       1   FULL/DR         00:00:35    10.0.0.10       Ethernet0/2
2.2.2.2           1   FULL/DR         00:00:34    10.0.0.2        Ethernet0/0
```

`DIST1` only sees `2.2.2.2` on `Ethernet0/1`, not `CORE1` on `Ethernet0/0`. `CORE1` does not see `DIST1` either.

### Why this matters

Both the neighbor tables and the error log point straight to an area mismatch on `DIST1`'s `Ethernet0/0` link to `CORE1`.

## Find the area on the link to CORE1

Check the running configuration of `Ethernet0/0` on `DIST1`.

On DIST1:

```
show running-config interface Ethernet0/0
```

### How it works

- `ip ospf 10 area 1` enables OSPF process `10` directly on the interface and assigns it to area `1`. Two routers must put both ends of a shared link in the same area to become neighbors.

### What you should see

```text
interface Ethernet0/0
 description to CORE1
 no switchport
 ip address 10.0.0.6 255.255.255.252
 ip ospf 10 area 1
end
```

`Ethernet0/0` is configured in `area 1` instead of backbone `area 0`.

### Why this matters

You found the exact mismatch mentioned by the `%OSPF-4-ERRRCV` log message.

## Compare with the link to CORE2, which is in area 0

Check `DIST1`'s working uplink to `CORE2`.

On DIST1:

```
show running-config interface Ethernet0/1
```

### What you should see

```text
interface Ethernet0/1
 description to CORE2
 no switchport
 ip address 10.0.0.14 255.255.255.252
 ip ospf 10 area 0
end
```

`Ethernet0/1` uses `ip ospf 10 area 0`.

### Why this matters

This confirms `DIST1`'s core uplinks belong in area `0`.

## Put the CORE1 link back in area 0

Remove `area 1` from `Ethernet0/0` on `DIST1` and put it in `area 0`.

On DIST1:

```
configure terminal
interface Ethernet0/0
no ip ospf 10 area 1
ip ospf 10 area 0
end
<!-- wait 60 -->
```

### What you should see

While you are entering the commands, another `%OSPF-4-ERRRCV` line may print. After returning to `DIST1#`, wait about 60 seconds for the adjacency to come up.

### Why this matters

Both ends of the `DIST1`–`CORE1` link now agree on area `0`.

## Prove that it’s fixed

Check `DIST1`'s OSPF neighbors again.

On DIST1:

```
show ip ospf neighbor
```

### What you should see

These messages appeared by themselves on `DIST1`:

```text
*Dec 31 06:28:54.282: %SYS-5-CONFIG_I: Configured from console by console
*Dec 31 06:29:00.320: %OSPF-5-ADJCHG: Process 10, Nbr 1.1.1.1 on Ethernet0/0 from LOADING to FULL, Loading Done
```

And the neighbor table now shows:

```text
Neighbor ID     Pri   State           Dead Time   Address         Interface
1.1.1.1           1   FULL/DR         00:00:33    10.0.0.5        Ethernet0/0
2.2.2.2           1   FULL/BDR        00:00:34    10.0.0.13       Ethernet0/1
```

`1.1.1.1` (`CORE1`, `10.0.0.5`) is now `FULL/DR` on `Ethernet0/0`.

### Why this matters

Confirming `FULL` state on `Ethernet0/0` proves the area mismatch is gone and `DIST1` can exchange routes with `CORE1` again.
