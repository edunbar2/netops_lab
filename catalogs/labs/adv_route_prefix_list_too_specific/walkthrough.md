# “The branch services never show up at other sites”

## See the problem for yourself

Check which OSPF routes `R1_CORE` has learned, and ping `R4_BRANCH`’s loopback (`10.140.4.4`) to confirm OSPF reachability works.

On R1_CORE:

```
show ip route ospf
ping 10.140.4.4
```

### What you should see

(`show ip route ospf` is explained in “The new branch can’t reach head office”.)

From `show ip route ospf` (code legends omitted):

```text
Gateway of last resort is 10.140.12.2 to network 0.0.0.0

O*E2  0.0.0.0/0 [110/1] via 10.140.12.2, 00:00:42, Ethernet0/0
      10.0.0.0/8 is variably subnetted, 10 subnets, 3 masks
O        10.140.2.2/32 [110/11] via 10.140.12.2, 00:00:42, Ethernet0/0
O        10.140.3.3/32 [110/11] via 10.140.13.2, 00:00:42, Ethernet0/1
O        10.140.4.4/32 [110/21] via 10.140.13.2, 00:00:29, Ethernet0/1
O        10.140.34.0/30 [110/20] via 10.140.13.2, 00:00:33, Ethernet0/1
O IA     10.140.100.0/22 [110/11] via 10.140.13.2, 00:00:42, Ethernet0/1
```

From `ping 10.140.4.4`:

```text
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

Your route ages and round-trip times will differ. `O IA` marks an inter-area OSPF route, and `O*E2` is the external default route. `R1_CORE` reaches `10.140.4.4`, yet none of the branch service `/24` networks (`10.140.200.0/24`, `10.140.201.0/24`, `10.140.202.0/24`) appear in the table.

### Why this matters

Reachability to `10.140.4.4` rules out a broken OSPF adjacency and points to route filtering on `R4_BRANCH`.

## See what the branch router sends into OSPF

Inspect the `CONNECTED-TO-OSPF` route map on `R4_BRANCH`, then view the prefix list it references.

On R4_BRANCH:

```
show route-map CONNECTED-TO-OSPF
show ip prefix-list BRANCH_CONNECTED
```

### How it works

(How prefix lists and route maps match prefixes is explained in the lesson *How prefix lists and route maps decide*.)

- `show route-map <name>` prints each clause’s action (`permit` or `deny`), sequence number, `Match clauses`, `Set clauses`, and match counter. `Policy routing matches` only counts policy-based routing packets, so `0 packets` is normal during route redistribution.
- `show ip prefix-list <name>` shows the entry count, each entry’s `seq` number, action (`permit` or `deny`), and prefix/length. Without `ge` or `le`, a prefix list matches only that exact length.

### What you should see

From `show route-map CONNECTED-TO-OSPF`:

```text
route-map CONNECTED-TO-OSPF, permit, sequence 10
  Match clauses:
    ip address prefix-lists: BRANCH_CONNECTED 
  Set clauses:
  Policy routing matches: 0 packets, 0 bytes
```

From `show ip prefix-list BRANCH_CONNECTED`:

```text
ip prefix-list BRANCH_CONNECTED: 1 entries
   seq 5 permit 10.140.200.1/32
```

`CONNECTED-TO-OSPF` permits only what `BRANCH_CONNECTED` matches, and `BRANCH_CONNECTED` contains a single `/32` host entry (`10.140.200.1/32`).

### Why this matters

Because a `/32` entry matches only one exact host address and the other branch networks are absent, none of the branch `/24` subnets pass the filter into OSPF.

## Compare with the branch LANs

List the interface addresses on `R4_BRANCH` to confirm every branch service network that should be advertised.

On R4_BRANCH:

```
show ip interface brief
```

### What you should see

(`show ip interface brief` is explained in “I can print, but no websites open”.)

Active interfaces only (unassigned administratively down ports omitted):

```text
Interface              IP-Address      OK? Method Status                Protocol
Ethernet0/0            10.140.34.2     YES manual up                    up      
Ethernet0/1            10.140.200.1    YES manual up                    up      
Loopback0              10.140.4.4      YES manual up                    up      
Loopback10             10.140.201.1    YES manual up                    up      
Loopback11             10.140.202.1    YES manual up                    up      
```

Alongside the transit link (`Ethernet0/0`, `10.140.34.2`) and router loopback (`Loopback0`, `10.140.4.4`), `R4_BRANCH` carries three branch service networks: `Ethernet0/1` (`10.140.200.1`, subnet `10.140.200.0/24`), `Loopback10` (`10.140.201.1`, subnet `10.140.201.0/24`), and `Loopback11` (`10.140.202.1`, subnet `10.140.202.0/24`).

### Why this matters

You now know all three `/24` prefixes that `BRANCH_CONNECTED` needs to permit.

## Fix the first prefix-list line and restore the other two

Delete the overly specific `/32` line at `seq 5` and add the three `/24` permits, then wait about 60 seconds for OSPF to advertise them.

On R4_BRANCH:

```
configure terminal
no ip prefix-list BRANCH_CONNECTED seq 5 permit 10.140.200.1/32
ip prefix-list BRANCH_CONNECTED seq 5 permit 10.140.200.0/24
ip prefix-list BRANCH_CONNECTED seq 10 permit 10.140.201.0/24
ip prefix-list BRANCH_CONNECTED seq 15 permit 10.140.202.0/24
end
<!-- wait 60 -->
```

### How it works

- `no ip prefix-list BRANCH_CONNECTED seq 5 permit 10.140.200.1/32` removes the single `/32` rule at sequence `5`.
- `ip prefix-list ... seq <num> permit <prefix>` inserts each `/24` rule in order, spacing sequence numbers by 5 so new rules can be added between them later.

### What you should see

The prompt returns to `R4_BRANCH#`, and a `%SYS-5-CONFIG_I` message appears (your timestamp will differ). Wait about 60 seconds before checking.

### Why this matters

Fixing `BRANCH_CONNECTED` lets `CONNECTED-TO-OSPF` pass all three branch service subnets into OSPF without changing the route map itself.

## Prove that it’s fixed

Check `BRANCH_CONNECTED` on `R4_BRANCH`, then confirm all three `/24` networks appear in `R1_CORE`’s OSPF routing table.

On R4_BRANCH:

```
show ip prefix-list BRANCH_CONNECTED
```

On R1_CORE:

```
show ip route ospf
```

### What you should see

From `R4_BRANCH`:

```text
ip prefix-list BRANCH_CONNECTED: 3 entries
   seq 5 permit 10.140.200.0/24
   seq 10 permit 10.140.201.0/24
   seq 15 permit 10.140.202.0/24
```

From `R1_CORE` (code legends omitted):

```text
Gateway of last resort is 10.140.12.2 to network 0.0.0.0

O*E2  0.0.0.0/0 [110/1] via 10.140.12.2, 00:01:57, Ethernet0/0
      10.0.0.0/8 is variably subnetted, 13 subnets, 4 masks
O        10.140.2.2/32 [110/11] via 10.140.12.2, 00:01:57, Ethernet0/0
O        10.140.3.3/32 [110/11] via 10.140.13.2, 00:01:57, Ethernet0/1
O        10.140.4.4/32 [110/21] via 10.140.13.2, 00:01:44, Ethernet0/1
O        10.140.34.0/30 [110/20] via 10.140.13.2, 00:01:48, Ethernet0/1
O IA     10.140.100.0/22 [110/11] via 10.140.13.2, 00:01:57, Ethernet0/1
O E2     10.140.200.0/24 [110/20] via 10.140.13.2, 00:01:05, Ethernet0/1
O E2     10.140.201.0/24 [110/20] via 10.140.13.2, 00:00:55, Ethernet0/1
O E2     10.140.202.0/24 [110/20] via 10.140.13.2, 00:00:55, Ethernet0/1
```

Your route ages will differ. `O E2` marks an OSPF external type 2 route—redistributed into OSPF. All three `/24` branch subnets (`10.140.200.0/24`, `10.140.201.0/24`, and `10.140.202.0/24`) are now present on `R1_CORE` via `10.140.13.2`.

### Why this matters

Seeing the three `O E2` routes on `R1_CORE` proves the branch service networks are now advertised across OSPF to other sites.
