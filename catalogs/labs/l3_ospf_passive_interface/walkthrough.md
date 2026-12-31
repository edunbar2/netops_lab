# “DIST2 and CORE2 aren’t neighbors even though the link is up”

## See the problem

Check which OSPF neighbors `CORE2` currently sees.

On CORE2:

```
show ip ospf neighbor
```

### What you should see

(`show ip ospf neighbor` is explained in “The new branch can’t reach head office”.)

```text
Neighbor ID     Pri   State           Dead Time   Address         Interface
11.11.11.11       1   FULL/DR         00:00:39    10.0.0.14       Ethernet0/1
1.1.1.1           1   FULL/BDR        00:00:30    10.0.0.1        Ethernet0/0
```

`CORE2` has `FULL` adjacencies with `11.11.11.11` and `1.1.1.1`, but `DIST2` is missing.

### Why this matters

This confirms the missing neighbor relationship before you look at `DIST2`'s configuration.

## Check which uplinks DIST2 runs OSPF on

Check `DIST2`'s OSPF interfaces and neighbor counts.

On DIST2:

```
show ip ospf interface brief
```

### What you should see

(`show ip ospf interface brief` is explained in “The new branch can’t reach head office”.)

```text
Interface    PID   Area            IP Address/Mask    Cost  State Nbrs F/C
Et0/0        10    0               10.0.0.10/30       10    DR    1/1
Et0/1        10    0               10.0.0.18/30       10    DR    0/0
Vl10         10    0               10.10.10.3/24      1     DR    0/0
Vl20         10    0               10.10.20.3/24      1     DR    0/0
```

`Et0/0` has `1/1` neighbors. `Et0/1` (`10.0.0.18/30`) is in OSPF process `10`, area `0`, yet has `0/0` neighbors.

### Why this matters

The `network` statements already cover `Et0/1`, so something else is stopping it from forming a neighbor on that link.

## Find the OSPF settings on DIST2

Read the `router ospf` block in `DIST2`'s running configuration.

On DIST2:

```
show running-config | section router ospf
```

### How it works

(`| section` is explained in “The new branch can’t reach head office”, and passive interfaces in “We added a router, but nobody can use it”.)

- `passive-interface default` makes every interface passive unless you make an exception with `no passive-interface <interface>`.

### What you should see

```text
router ospf 10
 router-id 22.22.22.22
 passive-interface default
 no passive-interface Ethernet0/0
 network 10.0.0.0 0.0.0.255 area 0
 network 10.10.10.0 0.0.0.255 area 0
 network 10.10.20.0 0.0.0.255 area 0
```

Only `Ethernet0/0` has `no passive-interface`. `Ethernet0/1` is still passive, so `DIST2` sends no OSPF Hellos on it.

### Why this matters

A passive uplink can never form an OSPF neighbor relationship, even when the interface is up and addressed properly.

## Compare with DIST1, which works

Check the same section on `DIST1` to confirm the expected pattern.

On DIST1:

```
show running-config | section router ospf
```

### What you should see

```text
router ospf 10
 router-id 11.11.11.11
 passive-interface default
 no passive-interface Ethernet0/0
 no passive-interface Ethernet0/1
 network 10.0.0.0 0.0.0.255 area 0
 network 10.10.10.0 0.0.0.255 area 0
 network 10.10.20.0 0.0.0.255 area 0
```

`DIST1` exempts both `Ethernet0/0` and `Ethernet0/1` from `passive-interface default`.

### Why this matters

This confirms `Ethernet0/1` should be non-passive while user VLAN interfaces stay passive.

## Stop the passive setting on the CORE2 uplink

Add the exception for `Ethernet0/1` under `router ospf 10` on `DIST2`.

On DIST2:

```
configure terminal
router ospf 10
no passive-interface Ethernet0/1
end
<!-- wait 60 -->
```

### How it works

(`no passive-interface` is explained in “We added a router, but nobody can use it”.)

Wait about 60 seconds after returning to `DIST2#` for OSPF to exchange Hellos and reach `FULL`.

### What you should see

The prompt returns to `DIST2#`.

### Why this matters

`DIST2` can now send and receive OSPF Hellos on `Ethernet0/1` without changing any other interface.

## Prove that it’s fixed

Run the neighbor check on `CORE2` again.

On CORE2:

```
show ip ospf neighbor
```

### What you should see

This message appeared by itself on `CORE2`:

```text
*Dec 31 06:31:30.944: %OSPF-5-ADJCHG: Process 10, Nbr 22.22.22.22 on Ethernet0/2 from LOADING to FULL, Loading Done
```

And the neighbor table now shows:

```text
Neighbor ID     Pri   State           Dead Time   Address         Interface
22.22.22.22       1   FULL/BDR        00:00:35    10.0.0.18       Ethernet0/2
11.11.11.11       1   FULL/DR         00:00:30    10.0.0.14       Ethernet0/1
1.1.1.1           1   FULL/BDR        00:00:31    10.0.0.1        Ethernet0/0
```

`22.22.22.22` (`DIST2`, `10.0.0.18`) is now `FULL/BDR` on `CORE2`'s `Ethernet0/2`.

### Why this matters

You repeated your first check and proved the missing adjacency between `DIST2` and `CORE2` is now up.
