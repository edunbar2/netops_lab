# “One of our offices lost the video”

## See the problem for yourself

Start on `R2_RECEIVER` and ask which Reverse Path Forwarding (RPF) path it would use toward the video source `SOURCE_A` (`10.120.30.100`).

On R2_RECEIVER:

```
show ip rpf 10.120.30.100
```

### How it works

(How multicast and RPF checks work is explained in the lesson *How multicast reaches many screens*.)

- `show ip rpf <source-ip>` checks which incoming interface and neighbor a router expects multicast traffic from that source to arrive on.
- `failed, no route exists` means the router found no usable multicast RPF path back toward that source.

### What you should see

```text
 failed, no route exists
```

`R2_RECEIVER` has no working RPF path to `10.120.30.100`.

### Why this matters

If the RPF check fails, a router drops multicast traffic and cannot pull the stream toward its receivers.

## Check which neighbors R2_RECEIVER can use for multicast

List the PIM neighbors on `R2_RECEIVER` to see which links can actually carry multicast.

On R2_RECEIVER:

```
show ip pim neighbor
```

### What you should see

(`show ip pim neighbor` and its columns are explained in “The training video never starts playing in the back office”. The `Mode:` legend is omitted.)

```text
Neighbor          Interface                Uptime/Expires    Ver   DR
Address                                                            Prio/Mode
10.120.12.1                             Ethernet0/0              00:01:16/00:01:26 v2    1 / S P G
```

`R2_RECEIVER` only has a PIM neighbor on `Ethernet0/0` (`10.120.12.1`, which is `R1_RP`). There is no PIM neighbor on `Ethernet0/2` (toward `R4_REMOTE`). Your timers will differ.

### Why this matters

Multicast can only follow a link that has a PIM neighbor, so any path sent across `Ethernet0/2` fails until PIM is enabled there.

## Find the unusual cost on the link toward R1_RP

Check the OSPF interface costs on `R2_RECEIVER` to see why traffic is being pushed off `Ethernet0/0`.

On R2_RECEIVER:

```
show ip ospf interface brief
```

### What you should see

(`show ip ospf interface brief` is explained in “The new branch can’t reach head office”, and `Cost` in “Traffic from DIST1 takes the long way to CORE1”.)

```text
Interface    PID   Area            IP Address/Mask    Cost  State Nbrs F/C
Lo0          10    0               10.120.2.2/32      1     LOOP  0/0
Et0/2        10    0               10.120.24.1/30     10    BDR   1/1
Et0/1        10    0               10.120.20.1/24     10    DR    0/0
Et0/0        10    0               10.120.12.2/30     500   DR    1/1
```

Look at the `Cost` column: `Et0/2` (toward `R4_REMOTE`) and `Et0/1` both have cost `10`, while `Et0/0` (toward `R1_RP`) has an inflated cost of `500`.

### Why this matters

That cost of `500` makes `Ethernet0/0` look much worse to OSPF, pushing the route back toward `SOURCE_A` onto `Ethernet0/2`—the very link with no PIM neighbor.

## Remove the cost and enable PIM on the link toward R4_REMOTE

Take `ip ospf cost 500` off `Ethernet0/0`, enable `ip pim sparse-mode` on `Ethernet0/2`, and wait about 60 seconds for the PIM neighbor to come up.

On R2_RECEIVER:

```
configure terminal
interface Ethernet0/0
no ip ospf cost 500
exit
interface Ethernet0/2
ip pim sparse-mode
end
<!-- wait 60 -->
```

### What you should see

(`no ip ospf cost` is explained in “Traffic from DIST1 takes the long way to CORE1”, and `ip pim sparse-mode` in “The video from head office never reaches our site”.)

Your prompt returns to `R2_RECEIVER#`. Wait about 60 seconds before checking; PIM neighbor messages will appear on their own (shown in the next step).

### Why this matters

Removing the artificial cost restores the normal metric on `Ethernet0/0`, and enabling PIM sparse mode on `Ethernet0/2` lets `R2_RECEIVER` form a PIM adjacency with `R4_REMOTE` too.

## Prove that it’s fixed

Check `R2_RECEIVER`’s PIM neighbor table again after waiting about 60 seconds.

On R2_RECEIVER:

```
show ip pim neighbor
show ip rpf 10.120.30.100
```

### What you should see

These log lines appeared on their own after the change (your timestamps will differ):

```text
*Dec 31 20:16:08.009: %PIM-5-NBRCHG: neighbor 10.120.24.2 UP on interface Ethernet0/2 
*Dec 31 20:16:08.019: %PIM-5-DRCHG: DR change from neighbor 0.0.0.0 to 10.120.24.2 on interface Ethernet0/2
```

Then `show ip pim neighbor` shows (the `Mode:` legend is omitted):

```text
Neighbor          Interface                Uptime/Expires    Ver   DR
Address                                                            Prio/Mode
10.120.12.1                             Ethernet0/0              00:02:25/00:01:17 v2    1 / S P G
10.120.24.2                             Ethernet0/2              00:01:02/00:01:41 v2    1 / DR S P G
```

Then `show ip rpf 10.120.30.100` shows that traffic from the source now arrives on `Ethernet0/2`, from `R4_REMOTE` (`10.120.24.2`):

```text
RPF information for ? (10.120.30.100)
  RPF interface: Ethernet0/2
  RPF neighbor: ? (10.120.24.2)
  RPF route/mask: 10.120.30.0/24
  RPF type: unicast (ospf 10)
  Doing distance-preferred lookups across tables
  RPF topology: ipv4 multicast base, originated from ipv4 unicast base
```

`R2_RECEIVER` now has PIM neighbors on both `Ethernet0/0` (`10.120.12.1`, `R1_RP`) and `Ethernet0/2` (`10.120.24.2`, `R4_REMOTE`). Your timers will differ.

### Why this matters

Both paths toward the rest of the multicast network now have active PIM neighbors, and `Ethernet0/0` is back to its normal OSPF cost instead of `500`.
