# “The picture never reaches the screens in reception”

## See the group on the receiver LAN

Check which IGMP groups `R2_RECEIVER` knows about, look at its multicast route entry for `239.1.1.1`, and inspect `Ethernet0/1` (the port facing the reception LAN).

On R2_RECEIVER:

```
show ip igmp groups
show ip mroute 239.1.1.1
show running-config interface Ethernet0/1
```

### How it works

- `show ip igmp groups` lists the multicast groups the router has joined or heard IGMP reports for. `Last Reporter` is the IP address that last reported the group, and `Expires` counts down until the entry times out (or says `never` here while PIM is off on `Ethernet0/1`).
- `224.0.1.40` is Cisco’s Auto-RP discovery group, which IOS joins automatically on PIM interfaces. It is normal and unrelated to `239.1.1.1`.
- In `show ip mroute 239.1.1.1` (explained in “The training video never starts playing in the back office”), the `P` flag stands for `Pruned`—meaning the router has no outgoing interface to forward that group out of.

### What you should see

In `show ip igmp groups`:

```text
IGMP Connected Group Membership
Group Address    Interface                Uptime    Expires   Last Reporter   Group Accounted
239.1.1.1        Ethernet0/1              00:01:15  never     10.120.20.1
224.0.1.40       Ethernet0/0              00:01:15  00:02:51  10.120.12.2
```

In `show ip mroute 239.1.1.1` (the flag legend is omitted):

```text
(*, 239.1.1.1), 00:00:32/00:02:57, RP 10.120.1.1, flags: SJPL
  Incoming interface: Ethernet0/0, RPF nbr 10.120.12.1
  Outgoing interface list: Null
```

In `show running-config interface Ethernet0/1` (the header lines are omitted):

```text
interface Ethernet0/1
 description receiver LAN
 ip address 10.120.20.1 255.255.255.0
 ip igmp join-group 239.1.1.1
end
```

`Ethernet0/1` has the join for `239.1.1.1`, yet `show ip mroute 239.1.1.1` shows `flags: SJPL` (`P` for Pruned) and `Outgoing interface list: Null`. Looking at `Ethernet0/1`’s config shows why: `ip pim sparse-mode` is missing. Your timers will differ.

### Why this matters

Even on a LAN with no other router, an interface needs PIM enabled before multicast routing will add it to the outgoing interface list.

## Restore PIM on the receiver LAN

Add `ip pim sparse-mode` to `R2_RECEIVER`’s `Ethernet0/1`, then wait about 70 seconds for PIM state to settle.

On R2_RECEIVER:

```
configure terminal
interface Ethernet0/1
ip pim sparse-mode
end
<!-- wait 70 -->
```

### How it works

(`ip pim sparse-mode` on a link and `%PIM-5-DRCHG` are explained in “The video from head office never reaches our site”.)

Adding PIM to the receiver LAN lets IOS include `Ethernet0/1` in multicast routing and elect `R2_RECEIVER` as the DR on that segment.

### What you should see

The prompt returns to `R2_RECEIVER#`. The `%SYS-5-CONFIG_I` and `%PIM-5-DRCHG` messages appear (shown in the next step).

### Why this matters

This single command brings the receiver LAN interface into PIM Sparse Mode without altering the existing IGMP join.

## Prove that it’s fixed

After waiting about 70 seconds, check `show ip mroute 239.1.1.1` on `R2_RECEIVER` again. (This lab does not send multicast traffic, so this state check confirms the fix.)

On R2_RECEIVER:

```
show ip mroute 239.1.1.1
```

### What you should see

These log messages appeared on their own after the change (your timestamps will differ):

```text
*Dec 31 08:34:47.159: %SYS-5-CONFIG_I: Configured from console by console
*Dec 31 08:34:47.883: %PIM-5-DRCHG: DR change from neighbor 0.0.0.0 to 10.120.20.1 on interface Ethernet0/1
```

In `show ip mroute 239.1.1.1` (the flag legend is omitted):

```text
(*, 239.1.1.1), 00:01:48/00:02:51, RP 10.120.1.1, flags: SJCL
  Incoming interface: Ethernet0/0, RPF nbr 10.120.12.1
  Outgoing interface list:
    Ethernet0/1, Forward/Sparse, 00:01:10/00:02:51, flags:
```

The flags changed from `SJPL` (Pruned) to `SJCL` (Connected), and `Ethernet0/1` now appears in the outgoing interface list as `Forward/Sparse`.

### Why this matters

`R2_RECEIVER` now has complete multicast forwarding state from `Ethernet0/0` out toward `Ethernet0/1` for group `239.1.1.1`.
