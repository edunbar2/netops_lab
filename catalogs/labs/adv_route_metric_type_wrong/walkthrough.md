# “Traffic to the branch takes an unexpected path”

## See the problem for yourself

Check the OSPF routes on `R1_CORE`, and ping `10.140.201.1` to confirm the branch service subnet is reachable.

On R1_CORE:

```
show ip route ospf
ping 10.140.201.1
```

### What you should see

From `show ip route ospf` (codes legend omitted):

```text
Gateway of last resort is 10.140.12.2 to network 0.0.0.0

O*E2  0.0.0.0/0 [110/1] via 10.140.12.2, 00:00:43, Ethernet0/0
      10.0.0.0/8 is variably subnetted, 13 subnets, 4 masks
O        10.140.2.2/32 [110/11] via 10.140.12.2, 00:00:43, Ethernet0/0
O        10.140.3.3/32 [110/11] via 10.140.13.2, 00:00:42, Ethernet0/1
O        10.140.4.4/32 [110/21] via 10.140.13.2, 00:00:33, Ethernet0/1
O        10.140.34.0/30 [110/20] via 10.140.13.2, 00:00:34, Ethernet0/1
O IA     10.140.100.0/22 [110/11] via 10.140.13.2, 00:00:42, Ethernet0/1
O E1     10.140.200.0/24 [110/40] via 10.140.13.2, 00:00:33, Ethernet0/1
O E1     10.140.201.0/24 [110/40] via 10.140.13.2, 00:00:33, Ethernet0/1
O E1     10.140.202.0/24 [110/40] via 10.140.13.2, 00:00:33, Ethernet0/1
```

From `ping 10.140.201.1`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.140.201.1, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

(The difference between `E1` and `E2` routes is explained in the lesson *Passing routes between protocols*.)

All three branch networks (`10.140.200.0/24`, `10.140.201.0/24`, and `10.140.202.0/24`) show up as `O E1` with metric `40` instead of the default `O E2` with metric `20`. The ping succeeds (`5/5`).

### Why this matters

Reachability works, so the fault is in how the external routes are classified and costed: `E1` adds the internal OSPF cost (`20`) to the seed metric (`20`), giving `40`.

## Find how the branch LAN is learned

Inspect the detailed routing entry for `10.140.201.0/24` and the external OSPF database on `R1_CORE`.

On R1_CORE:

```
show ip route 10.140.201.0
show ip ospf database external
```

### How it works

- `show ip ospf database external` lists Type-5 AS External LSAs. Each block names the `Link State ID` (the prefix), the `Advertising Router` (which router originated it), `Metric Type` (`1` or `2`), and `Metric` (the seed metric).

### What you should see

From `show ip route 10.140.201.0`:

```text
Routing entry for 10.140.201.0/24
  Known via "ospf 10", distance 110, metric 40, type extern 1
  Last update from 10.140.13.2 on Ethernet0/1, 00:00:35 ago
  Routing Descriptor Blocks:
  * 10.140.13.2, from 4.4.4.4, 00:00:35 ago, via Ethernet0/1
      Route metric is 40, traffic share count is 1
```

From `show ip ospf database external` (one of the three branch entries; `0.0.0.0` from `2.2.2.2` is the default route and is left out):

```text
  LS Type: AS External Link
  Link State ID: 10.140.201.0 (External Network Number )
  Advertising Router: 4.4.4.4
  LS Seq Number: 80000001
  Checksum: 0x2789
  Length: 36
  Network Mask: /24
	Metric Type: 1 (Comparable directly to link state metric)
	MTID: 0 
	Metric: 20 
	Forward Address: 0.0.0.0
	External Route Tag: 0
```

`10.140.200.0/24`, `10.140.201.0/24`, and `10.140.202.0/24` all come from `Advertising Router: 4.4.4.4` (`R4_BRANCH`) with `Metric Type: 1` and `Metric: 20`. (`0.0.0.0` comes from `2.2.2.2`, `R2_EDGE`, with `Metric Type: 2` and `Metric: 1`.)

### Why this matters

This confirms `R4_BRANCH` (`4.4.4.4`) is the router injecting the branch prefixes as external type 1.

## Look at the redistribution on the branch router

Check for `metric-type` under OSPF on `R4_BRANCH` and inspect the route map referenced there.

On R4_BRANCH:

```
show running-config | include metric-type
show route-map CONNECTED-TO-OSPF
```

### How it works

(How route maps combine `match` and `set` clauses is explained in the lesson *How prefix lists and route maps decide*.)

- `show route-map <name>` shows each clause’s action (`permit` or `deny`), sequence number, `Match clauses:`, and `Set clauses:`.

### What you should see

From `show running-config | include metric-type`:

```text
 redistribute connected metric-type 1 route-map CONNECTED-TO-OSPF
```

From `show route-map CONNECTED-TO-OSPF`:

```text
route-map CONNECTED-TO-OSPF, permit, sequence 10
  Match clauses:
    ip address prefix-lists: BRANCH_CONNECTED 
  Set clauses:
  Policy routing matches: 0 packets, 0 bytes
```

`CONNECTED-TO-OSPF` has no `Set clauses:`. Instead, `metric-type 1` is configured directly on the `redistribute connected` line.

### Why this matters

Knowing the metric type comes from the `redistribute` command (not the route map) tells you exactly which line to replace—and confirms you must keep `route-map CONNECTED-TO-OSPF` so only the intended branch prefixes are redistributed.

## Remove the metric type setting

Remove the existing `redistribute connected` line and re-add it without `metric-type 1` on `R4_BRANCH`. Wait about 60 seconds after returning to `R4_BRANCH#` before checking.

On R4_BRANCH:

```
configure terminal
router ospf 10
no redistribute connected
redistribute connected subnets route-map CONNECTED-TO-OSPF
end
<!-- wait 60 -->
```

### How it works

- `no redistribute connected` removes the old line so you can replace it cleanly with `redistribute connected subnets route-map CONNECTED-TO-OSPF`, which uses the default metric type (`2`).

### What you should see

The prompt returns to `R4_BRANCH#`. Wait about 60 seconds for OSPF to update the Type-5 LSAs and recalculate routes on `R1_CORE`.

### Why this matters

Keeping the route map preserves prefix filtering while restoring OSPF’s default external metric type (`E2`).

## Prove that it’s fixed

Check `R1_CORE`’s OSPF routes and the `redistribute` line on `R4_BRANCH`.

On R1_CORE:

```
show ip route ospf
```

On R4_BRANCH:

```
show running-config | include redistribute
```

### What you should see

From `show ip route ospf` on `R1_CORE` (codes legend omitted):

```text
Gateway of last resort is 10.140.12.2 to network 0.0.0.0

O*E2  0.0.0.0/0 [110/1] via 10.140.12.2, 00:01:58, Ethernet0/0
      10.0.0.0/8 is variably subnetted, 13 subnets, 4 masks
O        10.140.2.2/32 [110/11] via 10.140.12.2, 00:01:58, Ethernet0/0
O        10.140.3.3/32 [110/11] via 10.140.13.2, 00:01:57, Ethernet0/1
O        10.140.4.4/32 [110/21] via 10.140.13.2, 00:01:48, Ethernet0/1
O        10.140.34.0/30 [110/20] via 10.140.13.2, 00:01:49, Ethernet0/1
O IA     10.140.100.0/22 [110/11] via 10.140.13.2, 00:01:57, Ethernet0/1
O E2     10.140.200.0/24 [110/20] via 10.140.13.2, 00:01:02, Ethernet0/1
O E2     10.140.201.0/24 [110/20] via 10.140.13.2, 00:01:02, Ethernet0/1
O E2     10.140.202.0/24 [110/20] via 10.140.13.2, 00:01:02, Ethernet0/1
```

After waiting on `R4_BRANCH`, the change message appears by itself (your timestamp will differ):

```text
*Dec 31 17:10:19.881: %SYS-5-CONFIG_I: Configured from console by console
```

From `show running-config | include redistribute`:

```text
 redistribute connected route-map CONNECTED-TO-OSPF
```

All three branch networks now appear on `R1_CORE` as `O E2` with metric `[110/20]` instead of `O E1 [110/40]`. Notice that `R4_BRANCH` omits the word `subnets` in `show running-config` because this IOS release includes subnets automatically.

### Why this matters

`R4_BRANCH` still redistributes only the filtered branch networks, and the core now learns them with the default `E2` external metric type (`20`).
