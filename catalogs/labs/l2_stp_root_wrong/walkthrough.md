# “One of our links won’t carry one group’s traffic”

## See the problem

Check which switch is the spanning-tree root bridge for VLAN `10` on `ACC1`, and then look at the ports on `DIST2`.

On ACC1:

```
show spanning-tree vlan 10
```

On DIST2:

```
show spanning-tree vlan 10
```

### How it works

(Spanning tree, root bridge election, and the `Desg`, `FWD`, and `Edge` columns are explained in the lesson *How spanning tree prevents loops* and in “My PC takes ages to get online after I plug in”.)

- `show spanning-tree vlan 10` shows spanning tree only for VLAN `10`.
- `Root ID` shows the winning root bridge. If this switch won, it says `This bridge is the root`.
- `Bridge ID` shows this switch's own priority and MAC address.
- `sys-id-ext 10` means the switch adds the VLAN number (`10`) to its base priority (`0 + 10 = 10`, or default `32768 + 10 = 32778`).
- `Altn BLK` is a blocked port: spare path, not used for this VLAN's traffic.

### What you should see

From `ACC1`:

```text
VLAN0010
  Spanning tree enabled protocol rstp
  Root ID    Priority    10
             Address     aabb.cc00.0700
             This bridge is the root
             Hello Time   2 sec  Max Age 20 sec  Forward Delay 15 sec

  Bridge ID  Priority    10     (priority 0 sys-id-ext 10)
             Address     aabb.cc00.0700
             Hello Time   2 sec  Max Age 20 sec  Forward Delay 15 sec
             Aging Time  300 sec

Interface           Role Sts Cost      Prio.Nbr Type
------------------- ---- --- --------- -------- --------------------------------
Et0/0               Desg FWD 100       128.1    P2p
Et0/2               Desg FWD 100       128.3    P2p Edge
Po12                Desg FWD 100       128.65   P2p
```

From `DIST2`:

```text
VLAN0010
  Spanning tree enabled protocol rstp
  Root ID    Priority    10
             Address     aabb.cc00.0700
             Cost        200
             Port        3 (Ethernet0/2)
             Hello Time   2 sec  Max Age 20 sec  Forward Delay 15 sec

  Bridge ID  Priority    32778  (priority 32768 sys-id-ext 10)
             Address     aabb.cc00.0600
             Hello Time   2 sec  Max Age 20 sec  Forward Delay 15 sec
             Aging Time  300 sec

Interface           Role Sts Cost      Prio.Nbr Type
------------------- ---- --- --------- -------- --------------------------------
Et0/2               Root FWD 100       128.3    P2p
Et0/3               Altn BLK 100       128.4    P2p
```

`ACC1` says `This bridge is the root`, and its base priority is `0`. On `DIST2`, `Et0/3` (the link to `ACC2`) is `Altn BLK`, so that link carries none of VLAN `10`'s traffic.

### Why this matters

An access switch should not be the root bridge for a campus VLAN. The paths are built toward the root, so with the root at the edge, the blocked port lands on a link between the distribution and access layers.

## Find the setting on ACC1

Look for any spanning-tree lines in `ACC1`'s running configuration.

On ACC1:

```
show running-config | include spanning-tree
```

### What you should see

```text
spanning-tree mode rapid-pvst
spanning-tree extend system-id
spanning-tree vlan 10 priority 0
 spanning-tree portfast
 spanning-tree bpduguard enable
```

`spanning-tree vlan 10 priority 0` is configured globally on `ACC1`. (The last two indented lines belong to an interface configuration.)

### Why this matters

`0` is the lowest possible priority, so `ACC1` beats every other switch in VLAN `10`.

## Compare with the distribution switch

Check `DIST1` to see what priority the distribution layer uses for VLAN `10`.

On DIST1:

```
show spanning-tree vlan 10
```

### What you should see

```text
VLAN0010
  Spanning tree enabled protocol rstp
  Root ID    Priority    10
             Address     aabb.cc00.0700
             Cost        100
             Port        4 (Ethernet0/3)
             Hello Time   2 sec  Max Age 20 sec  Forward Delay 15 sec

  Bridge ID  Priority    4106   (priority 4096 sys-id-ext 10)
             Address     aabb.cc00.0500
             Hello Time   2 sec  Max Age 20 sec  Forward Delay 15 sec
             Aging Time  300 sec

Interface           Role Sts Cost      Prio.Nbr Type
------------------- ---- --- --------- -------- --------------------------------
Et0/2               Desg FWD 100       128.3    P2p
Et0/3               Root FWD 100       128.4    P2p
```

`DIST1` has base priority `4096` (`4106` with `sys-id-ext 10`) and currently treats `ACC1` (`aabb.cc00.0700`) as the root through `Et0/3`.

### Why this matters

`DIST1`’s base priority of `4096` is lower than the default `32768` that `DIST2` uses, so removing the forced `priority 0` from `ACC1` is enough to let `DIST1` win again.

## Remove the low priority

Delete the `priority 0` line on `ACC1`.

On ACC1:

```
configure terminal
no spanning-tree vlan 10 priority 0
end
<!-- wait 60 -->
```

### How it works

- `no spanning-tree vlan 10 priority 0` removes the manual priority so `ACC1` returns to the default base priority of `32768`.

After returning to `ACC1#`, wait about 60 seconds for spanning tree to recalculate.

### What you should see

The prompt returns to `ACC1#`. A `%SYS-5-CONFIG_I` message may appear.

### Why this matters

You only removed the wrong override on `ACC1`, leaving the distribution layer's priority untouched.

## Prove that it’s fixed

Check VLAN `10` spanning tree on `ACC1`, `DIST1`, `DIST2`, and `ACC2`.

On ACC1:

```
show spanning-tree vlan 10
```

On DIST1:

```
show spanning-tree vlan 10
```

On DIST2:

```
show spanning-tree vlan 10
```

On ACC2:

```
show spanning-tree vlan 10
```

### What you should see

A `%SYS-5-CONFIG_I` message may appear on `ACC1` first. Then `ACC1` shows:

```text
VLAN0010
  Spanning tree enabled protocol rstp
  Root ID    Priority    4106
             Address     aabb.cc00.0500
             Cost        100
             Port        1 (Ethernet0/0)
             Hello Time   2 sec  Max Age 20 sec  Forward Delay 15 sec

  Bridge ID  Priority    32778  (priority 32768 sys-id-ext 10)
             Address     aabb.cc00.0700
             Hello Time   2 sec  Max Age 20 sec  Forward Delay 15 sec
             Aging Time  300 sec

Interface           Role Sts Cost      Prio.Nbr Type
------------------- ---- --- --------- -------- --------------------------------
Et0/0               Root FWD 100       128.1    P2p
Et0/2               Desg FWD 100       128.3    P2p Edge
Po12                Desg FWD 100       128.65   P2p
```

`DIST1` shows:

```text
VLAN0010
  Spanning tree enabled protocol rstp
  Root ID    Priority    4106
             Address     aabb.cc00.0500
             This bridge is the root
             Hello Time   2 sec  Max Age 20 sec  Forward Delay 15 sec

  Bridge ID  Priority    4106   (priority 4096 sys-id-ext 10)
             Address     aabb.cc00.0500
             Hello Time   2 sec  Max Age 20 sec  Forward Delay 15 sec
             Aging Time  300 sec

Interface           Role Sts Cost      Prio.Nbr Type
------------------- ---- --- --------- -------- --------------------------------
Et0/2               Desg FWD 100       128.3    P2p
Et0/3               Desg FWD 100       128.4    P2p
```

`DIST2` shows:

```text
VLAN0010
  Spanning tree enabled protocol rstp
  Root ID    Priority    4106
             Address     aabb.cc00.0500
             Cost        100
             Port        3 (Ethernet0/2)
             Hello Time   2 sec  Max Age 20 sec  Forward Delay 15 sec

  Bridge ID  Priority    32778  (priority 32768 sys-id-ext 10)
             Address     aabb.cc00.0600
             Hello Time   2 sec  Max Age 20 sec  Forward Delay 15 sec
             Aging Time  300 sec

Interface           Role Sts Cost      Prio.Nbr Type
------------------- ---- --- --------- -------- --------------------------------
Et0/2               Root FWD 100       128.3    P2p
Et0/3               Desg FWD 100       128.4    P2p
```

And `ACC2` shows:

```text
VLAN0010
  Spanning tree enabled protocol rstp
  Root ID    Priority    4106
             Address     aabb.cc00.0500
             Cost        200
             Port        1 (Ethernet0/0)
             Hello Time   2 sec  Max Age 20 sec  Forward Delay 15 sec

  Bridge ID  Priority    32778  (priority 32768 sys-id-ext 10)
             Address     aabb.cc00.0800
             Hello Time   2 sec  Max Age 20 sec  Forward Delay 15 sec
             Aging Time  300 sec

Interface           Role Sts Cost      Prio.Nbr Type
------------------- ---- --- --------- -------- --------------------------------
Et0/0               Root FWD 100       128.1    P2p
Po12                Altn BLK 100       128.65   P2p
```

`DIST1` now says `This bridge is the root`, and `ACC1` is back to base priority `32768` (`32778` with `sys-id-ext 10`). `Et0/3` on `DIST2` is `Desg FWD`, so the link to `ACC2` carries VLAN `10` again. One port is still blocked, `Po12` on `ACC2`. That is expected: the switches form a ring, so spanning tree has to block one port, and now it is on the spare link between the two access switches.

### Why this matters

VLAN `10` now elects the distribution switch as its root bridge, and both links from the distribution layer to the access layer carry its traffic.
