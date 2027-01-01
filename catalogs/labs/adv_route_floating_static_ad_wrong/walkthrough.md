# “Our traffic to the branch loops back on itself”

## See the problem for yourself

Ask `R1_CORE` which route it is using to reach the branch LAN (`10.140.200.0/24`).

On R1_CORE:

```
show ip route 10.140.200.0
```

### What you should see

```text
Routing entry for 10.140.200.0/24
  Known via "static", distance 1, metric 0
  Routing Descriptor Blocks:
  * 10.140.12.2
      Route metric is 0, traffic share count is 1
```

(`show ip route <network>`, administrative distance, and floating static routes are explained in “Why does our traffic use the slow backup link?” and the lesson *Which route wins, and how to overrule it*.)

`R1_CORE` is using a `static` route with `distance 1` pointing to `10.140.12.2` (`R2_EDGE`) instead of its OSPF path through `R3_DIST` toward `R4_BRANCH`. Because `R2_EDGE` learns the branch over OSPF through `R1_CORE`, packets bounce back and forth between `R1_CORE` and `R2_EDGE`.

### Why this matters

When two sources advertise the same prefix (`10.140.200.0/24`), the lower administrative distance wins. A static route at default AD `1` always beats OSPF (AD `110`).

## Find where the fault is

List the static route lines in `R1_CORE`’s running configuration.

On R1_CORE:

```
show running-config | include ip route
```

### What you should see

```text
ip route 10.140.200.0 255.255.255.0 10.140.12.2
```

There is no administrative distance at the end of the `ip route` line, so it defaults to `1`.

### Why this matters

You found the exact line overriding OSPF. It needs an AD higher than OSPF’s `110` so it waits in reserve as a backup.

## Make the backup route float behind the dynamic path

Remove the default-AD static route and re-add it with AD `250`. After `end`, wait about 60 seconds before you check.

On R1_CORE:

```
configure terminal
no ip route 10.140.200.0 255.255.255.0 10.140.12.2
ip route 10.140.200.0 255.255.255.0 10.140.12.2 250
end
<!-- wait 60 -->
```

### What you should see

The prompt returns to `R1_CORE#`. The `%SYS-5-CONFIG_I` message may appear afterward to note that the configuration changed.

### Why this matters

AD `250` is higher than OSPF (`110`), so the static route steps aside while OSPF is healthy and stays ready if the OSPF route disappears.

## Prove that it's fixed

Check `10.140.200.0` specifically, then view `R1_CORE`’s full routing table.

On R1_CORE:

```
show ip route 10.140.200.0
show ip route
```

### How it works

(External Type 2 routes are explained in *Passing routes between protocols*.)

- In `show ip route <network>`, `type extern 2` means an OSPF External Type 2 (`E2`) route. `metric 20` is its external seed metric, and `forward metric 20` is the internal OSPF cost from `R1_CORE` to reach the advertising router (`from 4.4.4.4`, `R4_BRANCH`).
- In `show ip route`, `O E2` marks an OSPF External Type 2 route, and `O*E2` marks an OSPF External Type 2 candidate default route (`0.0.0.0/0`).

### What you should see

From `show ip route 10.140.200.0`:

```text
Routing entry for 10.140.200.0/24
  Known via "ospf 10", distance 110, metric 20, type extern 2, forward metric 20
  Last update from 10.140.13.2 on Ethernet0/1, 00:01:03 ago
  Routing Descriptor Blocks:
  * 10.140.13.2, from 4.4.4.4, 00:01:03 ago, via Ethernet0/1
      Route metric is 20, traffic share count is 1
```

From `show ip route` (omitting the `Codes:` legend):

```text
Gateway of last resort is 10.140.12.2 to network 0.0.0.0

O*E2  0.0.0.0/0 [110/1] via 10.140.12.2, 00:01:51, Ethernet0/0
      10.0.0.0/8 is variably subnetted, 13 subnets, 4 masks
C        10.140.1.1/32 is directly connected, Loopback0
O        10.140.2.2/32 [110/11] via 10.140.12.2, 00:01:51, Ethernet0/0
O        10.140.3.3/32 [110/11] via 10.140.13.2, 00:01:49, Ethernet0/1
O        10.140.4.4/32 [110/21] via 10.140.13.2, 00:01:40, Ethernet0/1
C        10.140.12.0/30 is directly connected, Ethernet0/0
L        10.140.12.1/32 is directly connected, Ethernet0/0
C        10.140.13.0/30 is directly connected, Ethernet0/1
L        10.140.13.1/32 is directly connected, Ethernet0/1
O        10.140.34.0/30 [110/20] via 10.140.13.2, 00:01:42, Ethernet0/1
O IA     10.140.100.0/22 [110/11] via 10.140.13.2, 00:01:49, Ethernet0/1
O E2     10.140.200.0/24 [110/20] via 10.140.13.2, 00:01:04, Ethernet0/1
O E2     10.140.201.0/24 [110/20] via 10.140.13.2, 00:01:40, Ethernet0/1
O E2     10.140.202.0/24 [110/20] via 10.140.13.2, 00:01:40, Ethernet0/1
```

`10.140.200.0/24` is now `Known via "ospf 10", distance 110` via `10.140.13.2` (`R3_DIST`) on `Ethernet0/1`, matching `10.140.201.0/24` and `10.140.202.0/24`. (Your route ages will differ.)

### Why this matters

All three branch networks now take the OSPF path through `R3_DIST` instead of looping back to `R2_EDGE`, while the AD `250` static route remains saved as a backup.
