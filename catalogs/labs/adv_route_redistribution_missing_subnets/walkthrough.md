# “Other sites can’t reach any branch network”

## See the problem for yourself

Check which OSPF routes `R1_CORE` has learned and what external routes are in its OSPF database.

On R1_CORE:

```
show ip route ospf
show ip ospf database external
```

### How it works

(`show ip route ospf` is explained in “The new branch can’t reach head office”.)

- In `show ip route ospf`, `O IA` is an inter-area OSPF route, `O E2` is an external Type-2 route redistributed from outside OSPF, and `O*E2` is a candidate default external route.
- `show ip ospf database external` lists the OSPF Type-5 AS External LSAs (routes redistributed from outside OSPF, plus default routes advertised into OSPF).
- `Link State ID` and `Network Mask` name the external prefix, `Advertising Router` is the router ID of the router that injected it, and `Metric Type` and `Metric` show its external metric (`2` for `E2`, keeping the fixed seed metric).

### What you should see

From `show ip route ospf` (code legend omitted):

```text
Gateway of last resort is 10.140.12.2 to network 0.0.0.0

O*E2  0.0.0.0/0 [110/1] via 10.140.12.2, 00:00:43, Ethernet0/0
      10.0.0.0/8 is variably subnetted, 10 subnets, 3 masks
O        10.140.2.2/32 [110/11] via 10.140.12.2, 00:00:43, Ethernet0/0
O        10.140.3.3/32 [110/11] via 10.140.13.2, 00:00:42, Ethernet0/1
O        10.140.4.4/32 [110/21] via 10.140.13.2, 00:00:29, Ethernet0/1
O        10.140.34.0/30 [110/20] via 10.140.13.2, 00:00:34, Ethernet0/1
O IA     10.140.100.0/22 [110/11] via 10.140.13.2, 00:00:42, Ethernet0/1
```

From `show ip ospf database external`:

```text
            OSPF Router with ID (1.1.1.1) (Process ID 10)

		Type-5 AS External Link States

  LS age: 83
  Options: (No TOS-capability, DC, Upward)
  LS Type: AS External Link
  Link State ID: 0.0.0.0 (External Network Number )
  Advertising Router: 2.2.2.2
  LS Seq Number: 80000001
  Checksum: 0xA1FF
  Length: 36
  Network Mask: /0
	Metric Type: 2 (Larger than any link state path)
	MTID: 0 
	Metric: 1 
	Forward Address: 0.0.0.0
	External Route Tag: 10
```

`R1_CORE` only has the default route (`0.0.0.0/0` from `2.2.2.2`) as an external LSA. None of the branch networks (`10.140.200.0/24`, `10.140.201.0/24`, `10.140.202.0/24`) is in the routing table or the external database.

### Why this matters

Because the branch prefixes are absent from both the routing table and the external LSDB, `R4_BRANCH` is not injecting them into OSPF.

## Find where the redistribution is

Check the OSPF section of `R4_BRANCH`’s running configuration and list its route maps.

On R4_BRANCH:

```
show running-config | section router ospf
show route-map
```

### How it works

(Route redistribution, the `subnets` keyword, and route maps are explained in the lessons *Passing routes between protocols* and *How prefix lists and route maps decide*.)

- `show route-map` lists each route map’s action (`permit` or `deny`), sequence number, `Match clauses`, and `Set clauses`.
- `Policy routing matches: 0 packets, 0 bytes` only counts packets for policy-based routing, so `0` is normal when a route map is used for redistribution.
- On newer Cisco releases, `show running-config` omits the `subnets` keyword from `redistribute` lines because it is enabled automatically.

### What you should see

From `show running-config | section router ospf`:

```text
router ospf 10
 router-id 4.4.4.4
 redistribute static route-map CONNECTED-TO-OSPF
 network 10.140.4.4 0.0.0.0 area 0
 network 10.140.34.0 0.0.0.3 area 0
```

From `show route-map`:

```text
route-map CONNECTED-TO-OSPF, permit, sequence 10
  Match clauses:
    ip address prefix-lists: BRANCH_CONNECTED 
  Set clauses:
  Policy routing matches: 0 packets, 0 bytes
```

`CONNECTED-TO-OSPF` is set to `permit`, matching prefix list `BRANCH_CONNECTED`. The fault is in the `redistribute` line: it says `redistribute static`, not `redistribute connected`.

### Why this matters

Redistribution only copies routes from the source named in the command. Static routes and directly connected networks are different sources, so `redistribute static` skips the branch networks.

## Redistribute connected networks, not static ones

Replace `redistribute static` with `redistribute connected` under `router ospf 10` on `R4_BRANCH`, keeping the same `CONNECTED-TO-OSPF` route map. After `end`, wait about 60 seconds for OSPF to flood the new external LSAs.

On R4_BRANCH:

```
configure terminal
router ospf 10
no redistribute static subnets route-map CONNECTED-TO-OSPF
redistribute connected subnets route-map CONNECTED-TO-OSPF
end
<!-- wait 60 -->
```

### How it works

(`configure terminal`, `no`, and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `no redistribute static subnets route-map CONNECTED-TO-OSPF` removes the wrong redistribution statement.
- `redistribute connected subnets route-map CONNECTED-TO-OSPF` copies directly connected subnet routes that match `CONNECTED-TO-OSPF` into OSPF.

### What you should see

The prompt returns to `R4_BRANCH#`. Wait about 60 seconds before checking `R1_CORE`.

### Why this matters

`R4_BRANCH` now redistributes from the connected source that actually holds its branch networks, while leaving the route map unchanged.

## Prove that it’s fixed

Check `R1_CORE`’s OSPF routes and external database again.

On R1_CORE:

```
show ip route ospf
show ip ospf database external
```

### What you should see

From `show ip route ospf` (code legend omitted):

```text
Gateway of last resort is 10.140.12.2 to network 0.0.0.0

O*E2  0.0.0.0/0 [110/1] via 10.140.12.2, 00:01:55, Ethernet0/0
      10.0.0.0/8 is variably subnetted, 13 subnets, 4 masks
O        10.140.2.2/32 [110/11] via 10.140.12.2, 00:01:55, Ethernet0/0
O        10.140.3.3/32 [110/11] via 10.140.13.2, 00:01:54, Ethernet0/1
O        10.140.4.4/32 [110/21] via 10.140.13.2, 00:01:41, Ethernet0/1
O        10.140.34.0/30 [110/20] via 10.140.13.2, 00:01:46, Ethernet0/1
O IA     10.140.100.0/22 [110/11] via 10.140.13.2, 00:01:54, Ethernet0/1
O E2     10.140.200.0/24 [110/20] via 10.140.13.2, 00:01:02, Ethernet0/1
O E2     10.140.201.0/24 [110/20] via 10.140.13.2, 00:01:02, Ethernet0/1
O E2     10.140.202.0/24 [110/20] via 10.140.13.2, 00:01:02, Ethernet0/1
```

From `show ip ospf database external` (showing the three new entries; the existing `0.0.0.0` entry from `2.2.2.2` is omitted):

```text
  LS age: 64
  Options: (No TOS-capability, DC, Upward)
  LS Type: AS External Link
  Link State ID: 10.140.200.0 (External Network Number )
  Advertising Router: 4.4.4.4
  LS Seq Number: 80000001
  Checksum: 0xB57B
  Length: 36
  Network Mask: /24
	Metric Type: 2 (Larger than any link state path)
	MTID: 0 
	Metric: 20 
	Forward Address: 0.0.0.0
	External Route Tag: 0

  LS age: 64
  Options: (No TOS-capability, DC, Upward)
  LS Type: AS External Link
  Link State ID: 10.140.201.0 (External Network Number )
  Advertising Router: 4.4.4.4
  LS Seq Number: 80000001
  Checksum: 0xAA85
  Length: 36
  Network Mask: /24
	Metric Type: 2 (Larger than any link state path)
	MTID: 0 
	Metric: 20 
	Forward Address: 0.0.0.0
	External Route Tag: 0

  LS age: 64
  Options: (No TOS-capability, DC, Upward)
  LS Type: AS External Link
  Link State ID: 10.140.202.0 (External Network Number )
  Advertising Router: 4.4.4.4
  LS Seq Number: 80000001
  Checksum: 0x9F8F
  Length: 36
  Network Mask: /24
	Metric Type: 2 (Larger than any link state path)
	MTID: 0 
	Metric: 20 
	Forward Address: 0.0.0.0
	External Route Tag: 0
```

All three branch networks (`10.140.200.0/24`, `10.140.201.0/24`, and `10.140.202.0/24`) now appear in `R1_CORE`’s routing table as `O E2` routes with metric `20` via `10.140.13.2`, and in its external LSDB advertised by `4.4.4.4`. The `LS age` and route uptime values will differ.

### Why this matters

Seeing all three `/24` prefixes in both the external LSDB and the routing table confirms that `R4_BRANCH` is redistributing them into OSPF and `R1_CORE` can reach them.
