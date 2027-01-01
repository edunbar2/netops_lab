# “Only the core site can’t reach the branch LAN”

## See the problem for yourself

Check the routing table on `R1_CORE` and inspect its OSPF summary LSAs.

On R1_CORE:

```
show ip route
show ip ospf database summary
```

### How it works

(`show ip route` is explained in “I can’t reach the shared folder on the other side”, and `O IA` / `O E2` / `O*E2` in “Other sites can’t reach any branch network”.)

- `show ip ospf database summary` lists Type-3 Summary Net Link States (inter-area routes advertised by ABRs). It does not list Type-5 external routes redistributed from another source.

### What you should see

From `show ip route` (code legend omitted):

```text
Gateway of last resort is 10.140.12.2 to network 0.0.0.0

O*E2  0.0.0.0/0 [110/1] via 10.140.12.2, 00:00:42, Ethernet0/0
      10.0.0.0/8 is variably subnetted, 12 subnets, 4 masks
C        10.140.1.1/32 is directly connected, Loopback0
O        10.140.2.2/32 [110/11] via 10.140.12.2, 00:00:42, Ethernet0/0
O        10.140.3.3/32 [110/11] via 10.140.13.2, 00:00:41, Ethernet0/1
O        10.140.4.4/32 [110/21] via 10.140.13.2, 00:00:28, Ethernet0/1
C        10.140.12.0/30 is directly connected, Ethernet0/0
L        10.140.12.1/32 is directly connected, Ethernet0/0
C        10.140.13.0/30 is directly connected, Ethernet0/1
L        10.140.13.1/32 is directly connected, Ethernet0/1
O        10.140.34.0/30 [110/20] via 10.140.13.2, 00:00:33, Ethernet0/1
O IA     10.140.100.0/22 [110/11] via 10.140.13.2, 00:00:41, Ethernet0/1
O E2     10.140.201.0/24 [110/20] via 10.140.13.2, 00:00:28, Ethernet0/1
O E2     10.140.202.0/24 [110/20] via 10.140.13.2, 00:00:28, Ethernet0/1
```

From `show ip ospf database summary`:

```text
            OSPF Router with ID (1.1.1.1) (Process ID 10)

		Summary Net Link States (Area 0)

  LS age: 84
  Options: (No TOS-capability, DC, Upward)
  LS Type: Summary Links(Network)
  Link State ID: 10.140.100.0 (summary Network Number)
  Advertising Router: 3.3.3.3
  LS Seq Number: 80000001
  Checksum: 0xC077
  Length: 28
  Network Mask: /22
	MTID: 0 	Metric: 1 
```

`R1_CORE` has `O E2` routes for `10.140.201.0/24` and `10.140.202.0/24`, so branch redistribution is working—only `10.140.200.0/24` is missing from `show ip route`. (The `database summary` output shows only the inter-area route `10.140.100.0/22`, not redistributed external routes.)

### Why this matters

When two of three branch networks install on `R1_CORE` and only `10.140.200.0/24` is missing, look for a filter on `R1_CORE` itself.

## Find where the filter is

Check the OSPF section of `R1_CORE`’s running configuration and list its prefix lists.

On R1_CORE:

```
show running-config | section router ospf
show ip prefix-list
```

### How it works

(How prefix lists and inbound OSPF distribute lists work is explained in the lesson *How prefix lists and route maps decide*.)

- `show ip prefix-list` prints every IPv4 prefix list with its sequence numbers (`seq`), `permit` or `deny` action, prefix, and any length range such as `le 32` (meaning any prefix length up to `/32`).
- `distribute-list prefix <name> in` under `router ospf` stops prefixes denied by `<name>` from entering this router’s local routing table while leaving the OSPF database intact.

### What you should see

From `show running-config | section router ospf`:

```text
router ospf 10
 router-id 1.1.1.1
 network 10.140.0.0 0.0.255.255 area 0
 distribute-list prefix BLOCK_BRANCH in
```

From `show ip prefix-list`:

```text
ip prefix-list BLOCK_BRANCH: 2 entries
   seq 5 deny 10.140.200.0/24
   seq 10 permit 0.0.0.0/0 le 32
```

Sequence `5` denies `10.140.200.0/24`, and sequence `10` permits everything else (`0.0.0.0/0 le 32`).

### Why this matters

That single `distribute-list` explains why `10.140.201.0/24` and `10.140.202.0/24` are installed on `R1_CORE` while `10.140.200.0/24` is blocked.

## Remove the filter

Remove the inbound `distribute-list` under `router ospf 10` and delete the `BLOCK_BRANCH` prefix list. After `end`, wait about 60 seconds for OSPF to reinstall the route.

On R1_CORE:

```
configure terminal
router ospf 10
no distribute-list prefix BLOCK_BRANCH in
exit
no ip prefix-list BLOCK_BRANCH
end
<!-- wait 60 -->
```

### How it works

- `no distribute-list prefix BLOCK_BRANCH in` stops OSPF from filtering incoming routes into the routing table.
- `exit` steps back to global configuration mode (`R1_CORE(config)#`).
- `no ip prefix-list BLOCK_BRANCH` removes the unused prefix list cleanly.

### What you should see

The prompt returns to `R1_CORE#`. Wait about 60 seconds before checking.

### Why this matters

Removing both the reference under OSPF and the prefix list itself fixes the block and leaves no leftover filter behind.

## Prove that it’s fixed

Check `R1_CORE`’s routing table and prefix lists again.

On R1_CORE:

```
show ip route
show ip prefix-list
```

### What you should see

A `%SYS-5-CONFIG_I: Configured from console by console` message may appear first; it only notes that the configuration changed.

From `show ip route` (code legend omitted):

```text
Gateway of last resort is 10.140.12.2 to network 0.0.0.0

O*E2  0.0.0.0/0 [110/1] via 10.140.12.2, 00:01:04, Ethernet0/0
      10.0.0.0/8 is variably subnetted, 13 subnets, 4 masks
C        10.140.1.1/32 is directly connected, Loopback0
O        10.140.2.2/32 [110/11] via 10.140.12.2, 00:01:04, Ethernet0/0
O        10.140.3.3/32 [110/11] via 10.140.13.2, 00:01:04, Ethernet0/1
O        10.140.4.4/32 [110/21] via 10.140.13.2, 00:01:04, Ethernet0/1
C        10.140.12.0/30 is directly connected, Ethernet0/0
L        10.140.12.1/32 is directly connected, Ethernet0/0
C        10.140.13.0/30 is directly connected, Ethernet0/1
L        10.140.13.1/32 is directly connected, Ethernet0/1
O        10.140.34.0/30 [110/20] via 10.140.13.2, 00:01:04, Ethernet0/1
O IA     10.140.100.0/22 [110/11] via 10.140.13.2, 00:01:04, Ethernet0/1
O E2     10.140.200.0/24 [110/20] via 10.140.13.2, 00:01:04, Ethernet0/1
O E2     10.140.201.0/24 [110/20] via 10.140.13.2, 00:01:04, Ethernet0/1
O E2     10.140.202.0/24 [110/20] via 10.140.13.2, 00:01:04, Ethernet0/1
```

The subnet count rises from `12` to `13`, and `O E2 10.140.200.0/24 [110/20] via 10.140.13.2` is now installed alongside `10.140.201.0/24` and `10.140.202.0/24`. `show ip prefix-list` prints nothing because `BLOCK_BRANCH` is gone.

### Why this matters

All three branch networks are now in `R1_CORE`’s routing table, and the inbound filter is gone.
