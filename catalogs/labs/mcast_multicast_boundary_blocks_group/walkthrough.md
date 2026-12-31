# “The local screen gets no video but the remote one does”

## See the neighbors and the RP mapping are fine

Start on the Rendezvous Point, `R1_RP`, and rule out missing PIM neighbors or a wrong RP mapping.

On R1_RP:

```
show ip pim neighbor
show ip pim rp mapping
```

### What you should see

(`show ip pim neighbor` is explained in “The training video never starts playing in the back office”, and `show ip pim rp mapping` in “Nobody can watch the live video”.)

In `show ip pim neighbor` (the `Mode:` legend is omitted):

```text
Neighbor          Interface                Uptime/Expires    Ver   DR
Address                                                            Prio/Mode
10.120.12.2                             Ethernet0/0              00:01:15/00:01:27 v2    1 / DR S P G
10.120.13.2                             Ethernet0/1              00:01:15/00:01:27 v2    1 / DR S P G
10.120.14.2                             Ethernet0/2              00:01:14/00:01:28 v2    1 / DR S P G
```

In `show ip pim rp mapping`:

```text
PIM Group-to-RP Mappings

Group(s): 224.0.0.0/4, Static
    RP: 10.120.1.1 (?)
```

`R1_RP` has all three PIM neighbors (`R2_RECEIVER` on `Ethernet0/0`, `R3_SOURCE` on `Ethernet0/1`, and `R4_REMOTE` on `Ethernet0/2`) and maps `224.0.0.0/4` to `10.120.1.1`. Your timers will differ.

### Why this matters

Neighbors and RP mapping are healthy, so something else on `R1_RP` is stopping group `239.1.1.1` from going toward `R2_RECEIVER`.

## Look for the filter on the receiver-facing interface

Inspect `Ethernet0/0` (toward `R2_RECEIVER`), pull out any `MCAST_BOUNDARY` config lines, and check `R1_RP`’s multicast route entry for `239.1.1.1`.

On R1_RP:

```
show running-config interface Ethernet0/0
show running-config | section MCAST_BOUNDARY
show ip mroute 239.1.1.1
```

### How it works

(What a multicast boundary does is explained in the lesson *How multicast reaches many screens*, and standard access lists in “I can reach the router, but not the internet”.)

- `ip multicast boundary <name>` attaches a standard access list to an interface to decide which multicast groups are allowed to cross it.
- On the RP itself, `Incoming interface: Null, RPF nbr 0.0.0.0` is normal for a `(*,G)` shared tree entry because the RP is the root of that tree.

### What you should see

In `show running-config interface Ethernet0/0` (the header lines are omitted):

```text
interface Ethernet0/0
 description to R2_RECEIVER
 ip address 10.120.12.1 255.255.255.252
 ip pim sparse-mode
 ip multicast boundary MCAST_BOUNDARY
end
```

In `show running-config | section MCAST_BOUNDARY`:

```text
 ip multicast boundary MCAST_BOUNDARY
ip access-list standard MCAST_BOUNDARY
 10 deny 239.1.1.1
 20 permit any
```

In `show ip mroute 239.1.1.1` (the flag legend is omitted):

```text
(*, 239.1.1.1), 00:00:35/00:03:12, RP 10.120.1.1, flags: S
  Incoming interface: Null, RPF nbr 0.0.0.0
  Outgoing interface list:
    Ethernet0/2, Forward/Sparse, 00:00:35/00:03:12, flags:
```

Rule `10 deny 239.1.1.1` blocks `239.1.1.1` on `Ethernet0/0` (toward `R2_RECEIVER`). That is why `R1_RP` lists only `Ethernet0/2` (toward `R4_REMOTE`) in the outgoing interface list.

### Why this matters

You have found the exact filter stopping `R1_RP` from adding `Ethernet0/0` to the `(*, 239.1.1.1)` entry.

## Remove the boundary

Take `ip multicast boundary MCAST_BOUNDARY` off `Ethernet0/0`, step back to global configuration mode, delete the unused `MCAST_BOUNDARY` access list, and wait about 70 seconds.

On R1_RP:

```
configure terminal
interface Ethernet0/0
no ip multicast boundary MCAST_BOUNDARY
exit
no ip access-list standard MCAST_BOUNDARY
end
<!-- wait 70 -->
```

### How it works

- `no ip multicast boundary MCAST_BOUNDARY` removes the filter from `Ethernet0/0`.
- `exit` returns from interface mode to global configuration mode so `no ip access-list standard MCAST_BOUNDARY` can clean up the access list too.

### What you should see

The prompt returns to `R1_RP#`. The `%SYS-5-CONFIG_I` message appears (shown in the next step).

### Why this matters

Removing both the interface reference and the access list leaves no stale filter behind to confuse later checks.

## Prove that it’s fixed

After waiting about 70 seconds, check `show ip mroute 239.1.1.1` on both `R1_RP` and `R2_RECEIVER`. (This lab does not send multicast traffic, so this state check confirms the fix.)

On R1_RP:

```
show ip mroute 239.1.1.1
```

On R2_RECEIVER:

```
show ip mroute 239.1.1.1
```

### What you should see

This log message appeared on its own on `R1_RP` after the change (your timestamp will differ):

```text
*Dec 31 08:31:44.678: %SYS-5-CONFIG_I: Configured from console by console
```

Then `show ip mroute 239.1.1.1` on `R1_RP` shows (the flag legend is omitted):

```text
(*, 239.1.1.1), 00:01:52/00:02:54, RP 10.120.1.1, flags: S
  Incoming interface: Null, RPF nbr 0.0.0.0
  Outgoing interface list:
    Ethernet0/0, Forward/Sparse, 00:00:35/00:02:54, flags:
    Ethernet0/2, Forward/Sparse, 00:01:52/00:02:54, flags:
```

And on `R2_RECEIVER` (the flag legend is omitted):

```text
(*, 239.1.1.1), 00:02:39/00:02:21, RP 10.120.1.1, flags: SJCL
  Incoming interface: Ethernet0/0, RPF nbr 10.120.12.1
  Outgoing interface list:
    Ethernet0/1, Forward/Sparse, 00:02:38/00:02:21, flags:
```

`Ethernet0/0` now appears in `R1_RP`’s outgoing interface list alongside `Ethernet0/2`. Its uptime (`00:00:35`) is younger than `Ethernet0/2`’s (`00:01:52`) because it was only added after you removed the boundary. `R2_RECEIVER` shows `(*, 239.1.1.1)` with `Incoming interface: Ethernet0/0` and `Outgoing interface list: Ethernet0/1` (its longer uptime reflects its existing local join).

### Why this matters

`R1_RP` now includes both `R2_RECEIVER` and `R4_REMOTE` in its outgoing interface list for group `239.1.1.1`.
