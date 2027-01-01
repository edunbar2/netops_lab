# “It’s set up, but the branch services still don’t show up”

## See the problem for yourself

Check the OSPF routes on `R1_CORE`, and list the route maps on `R4_BRANCH`.

On R1_CORE:

```
show ip route ospf
```

On R4_BRANCH:

```
show route-map
```

### What you should see

(`show ip route ospf` is explained in “The new branch can’t reach head office”, and `show route-map` and `O IA` / `O E2` / `O*E2` in “Other sites can’t reach any branch network”.)

From `R1_CORE` (code legend omitted):

```text
Gateway of last resort is 10.140.12.2 to network 0.0.0.0

O*E2  0.0.0.0/0 [110/1] via 10.140.12.2, 00:00:42, Ethernet0/0
      10.0.0.0/8 is variably subnetted, 10 subnets, 3 masks
O        10.140.2.2/32 [110/11] via 10.140.12.2, 00:00:42, Ethernet0/0
O        10.140.3.3/32 [110/11] via 10.140.13.2, 00:00:41, Ethernet0/1
O        10.140.4.4/32 [110/21] via 10.140.13.2, 00:00:30, Ethernet0/1
O        10.140.34.0/30 [110/20] via 10.140.13.2, 00:00:33, Ethernet0/1
O IA     10.140.100.0/22 [110/11] via 10.140.13.2, 00:00:41, Ethernet0/1
```

From `R4_BRANCH`:

```text
route-map CONNECTED-TO-OSPF, deny, sequence 10
  Match clauses:
    ip address prefix-lists: BRANCH_CONNECTED 
  Set clauses:
  Policy routing matches: 0 packets, 0 bytes
```

`R1_CORE` has no `O E2` routes for `10.140.200.0/24`, `10.140.201.0/24`, or `10.140.202.0/24`, and `CONNECTED-TO-OSPF` sequence `10` on `R4_BRANCH` is set to `deny`.

### Why this matters

Even though redistribution is configured on `R4_BRANCH`, the route map decides which routes pass through. A `deny` clause stops them before they enter OSPF.

## Find the deny

Inspect `CONNECTED-TO-OSPF` directly by name.

On R4_BRANCH:

```
show route-map CONNECTED-TO-OSPF
```

### How it works

- Adding a name to `show route-map <name>` displays only that route map, which is handy on routers that have many route maps.

### What you should see

```text
route-map CONNECTED-TO-OSPF, deny, sequence 10
  Match clauses:
    ip address prefix-lists: BRANCH_CONNECTED 
  Set clauses:
  Policy routing matches: 0 packets, 0 bytes
```

Sequence `10` matches `ip address prefix-lists: BRANCH_CONNECTED`, and its action is `deny`.

### Why this matters

Because sequence `10` denies the prefixes in `BRANCH_CONNECTED`—and there is no other `permit` clause after it—no branch network can be redistributed into OSPF.

## Allow the connected prefixes through the route map

Remove the `deny 10` clause on `R4_BRANCH` and recreate sequence `10` as `permit`. After `end`, wait about 60 seconds for OSPF to update `R1_CORE`.

On R4_BRANCH:

```
configure terminal
no route-map CONNECTED-TO-OSPF deny 10
route-map CONNECTED-TO-OSPF permit 10
match ip address prefix-list BRANCH_CONNECTED
end
<!-- wait 60 -->
```

### How it works

- `no route-map CONNECTED-TO-OSPF deny 10` deletes sequence `10` along with its `match` clause.
- `route-map CONNECTED-TO-OSPF permit 10` creates a new sequence `10` with action `permit`. `match ip address prefix-list BRANCH_CONNECTED` makes it match only the branch prefixes in that list.

### What you should see

The prompt returns to `R4_BRANCH#`. Wait about 60 seconds before verifying.

### Why this matters

Changing sequence `10` from `deny` to `permit` lets the branch connected prefixes in `BRANCH_CONNECTED` enter OSPF.

## Prove that it’s fixed

Verify `CONNECTED-TO-OSPF` on `R4_BRANCH`, then check `R1_CORE`’s OSPF routing table.

On R4_BRANCH:

```
show route-map CONNECTED-TO-OSPF
```

On R1_CORE:

```
show ip route ospf
```

### What you should see

On `R4_BRANCH`, a `%SYS-5-CONFIG_I: Configured from console by console` message may appear first; it only notes that the configuration changed. Then `show route-map CONNECTED-TO-OSPF` shows:

```text
route-map CONNECTED-TO-OSPF, permit, sequence 10
  Match clauses:
    ip address prefix-lists: BRANCH_CONNECTED 
  Set clauses:
  Policy routing matches: 0 packets, 0 bytes
```

`permit 10` now matches only the prefixes in `BRANCH_CONNECTED`, so only the branch networks are redistributed. The `deny 10` clause is gone.

From `R1_CORE` (code legend omitted):

```text
Gateway of last resort is 10.140.12.2 to network 0.0.0.0

O*E2  0.0.0.0/0 [110/1] via 10.140.12.2, 00:01:53, Ethernet0/0
      10.0.0.0/8 is variably subnetted, 13 subnets, 4 masks
O        10.140.2.2/32 [110/11] via 10.140.12.2, 00:01:53, Ethernet0/0
O        10.140.3.3/32 [110/11] via 10.140.13.2, 00:01:52, Ethernet0/1
O        10.140.4.4/32 [110/21] via 10.140.13.2, 00:01:41, Ethernet0/1
O        10.140.34.0/30 [110/20] via 10.140.13.2, 00:01:44, Ethernet0/1
O IA     10.140.100.0/22 [110/11] via 10.140.13.2, 00:01:52, Ethernet0/1
O E2     10.140.200.0/24 [110/20] via 10.140.13.2, 00:01:03, Ethernet0/1
O E2     10.140.201.0/24 [110/20] via 10.140.13.2, 00:01:03, Ethernet0/1
O E2     10.140.202.0/24 [110/20] via 10.140.13.2, 00:01:03, Ethernet0/1
```

The subnet count rises from `10` to `13`, and all three branch networks (`10.140.200.0/24`, `10.140.201.0/24`, and `10.140.202.0/24`) now appear as `O E2` routes via `10.140.13.2`.

### Why this matters

Checking both the route map and the receiving router’s OSPF table confirms the `deny` is gone and the branch networks are now advertised into OSPF.
