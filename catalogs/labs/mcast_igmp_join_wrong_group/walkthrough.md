# “Our screen stays blank when the live video is on”

## See the receiver’s IGMP group

Check which multicast group `R2_RECEIVER` has joined, and look at the configuration of `Ethernet0/1`.

On R2_RECEIVER:

```
show ip igmp groups
show running-config interface Ethernet0/1
```

### What you should see

(`show ip igmp groups` and `224.0.1.40` are explained in “The picture never reaches the screens in reception”.)

In `show ip igmp groups`:

```text
IGMP Connected Group Membership
Group Address    Interface                Uptime    Expires   Last Reporter   Group Accounted
239.1.1.99       Ethernet0/1              00:01:15  00:02:54  10.120.20.1
224.0.1.40       Ethernet0/0              00:01:16  00:02:43  10.120.12.1
```

In `show running-config interface Ethernet0/1` (the header lines are omitted):

```text
interface Ethernet0/1
 description receiver LAN
 ip address 10.120.20.1 255.255.255.0
 ip pim sparse-mode
 ip igmp join-group 239.1.1.99
end
```

`Ethernet0/1` is joined to `239.1.1.99`, not `239.1.1.1`. Your timers will differ.

### Why this matters

In multicast, a receiver only gets the exact group address it joined. Next, compare this with `R4_REMOTE` and check `R2_RECEIVER`’s multicast table for `239.1.1.1`.

## Check the multicast table for the group the source uses

Look up `239.1.1.1` on `R2_RECEIVER`, and check which group `R4_REMOTE` has joined on the remote receiver LAN.

On R2_RECEIVER:

```
show ip mroute 239.1.1.1
```

On R4_REMOTE:

```
show ip igmp groups
```

### What you should see

`R2_RECEIVER` shows:

```text
Group 239.1.1.1 not found
```

`R4_REMOTE` shows:

```text
IGMP Connected Group Membership
Group Address    Interface                Uptime    Expires   Last Reporter   Group Accounted
239.1.1.1        Ethernet0/3              00:01:20  00:02:45  10.120.40.1
224.0.1.40       Ethernet0/0              00:01:21  00:02:44  10.120.14.2
```

`R4_REMOTE` has joined `239.1.1.1` on `Ethernet0/3`, while `R2_RECEIVER` has not, because its join points to `239.1.1.99`.

Sometimes `R2_RECEIVER` shows a `(*, 239.1.1.1)` entry for a few minutes instead of `not found`. Its `Outgoing interface list` says `Null`, so nothing is sent to the receiver LAN.

### Why this matters

Comparing against `R4_REMOTE` confirms the intended group address (`239.1.1.1`) and shows the wrong group on `R2_RECEIVER` is the fault.

## Fix the join group

Remove the wrong join for `239.1.1.99` on `R2_RECEIVER`’s `Ethernet0/1`, add the join for `239.1.1.1`, and wait about 70 seconds.

On R2_RECEIVER:

```
configure terminal
interface Ethernet0/1
no ip igmp join-group 239.1.1.99
ip igmp join-group 239.1.1.1
end
<!-- wait 70 -->
```

### How it works

- `ip igmp join-group <group>` makes the router’s own interface join that multicast group as if a receiver on the LAN had sent an IGMP report.
- `no ip igmp join-group 239.1.1.99` removes the wrong group first so `R2_RECEIVER` does not stay joined to an unintended channel.

### What you should see

The prompt returns to `R2_RECEIVER#`, and `%SYS-5-CONFIG_I` may appear to note the configuration change.

### Why this matters

Changing only those two lines puts `R2_RECEIVER`’s `Ethernet0/1` in the same group as `R4_REMOTE`.

## Prove that it’s fixed

After waiting about 70 seconds, check the IGMP groups and the `239.1.1.1` mroute entry on `R2_RECEIVER`. (This lab does not send multicast traffic, so this state check confirms the fix.)

On R2_RECEIVER:

```
show ip igmp groups
show ip mroute 239.1.1.1
```

### What you should see

This log message appeared on its own after the change (your timestamp will differ):

```text
*Dec 31 08:31:41.851: %SYS-5-CONFIG_I: Configured from console by console
```

In `show ip igmp groups`:

```text
IGMP Connected Group Membership
Group Address    Interface                Uptime    Expires   Last Reporter   Group Accounted
239.1.1.1        Ethernet0/1              00:01:12  00:02:24  10.120.20.1
224.0.1.40       Ethernet0/0              00:02:38  00:02:28  10.120.12.2
```

In `show ip mroute 239.1.1.1` (the flag legend is omitted):

```text
(*, 239.1.1.1), 00:01:12/00:02:23, RP 10.120.1.1, flags: SJCL
  Incoming interface: Ethernet0/0, RPF nbr 10.120.12.1
  Outgoing interface list:
    Ethernet0/1, Forward/Sparse, 00:01:12/00:02:23, flags:
```

`239.1.1.99` is gone, `239.1.1.1` is now joined on `Ethernet0/1`, and `(*, 239.1.1.1)` forwards out `Ethernet0/1`.

### Why this matters

Both the IGMP membership and the multicast route entry on `R2_RECEIVER` now match the intended group `239.1.1.1`.
