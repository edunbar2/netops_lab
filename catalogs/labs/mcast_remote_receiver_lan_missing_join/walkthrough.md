# “The remote office screens never show the video”

## See the remote receiver’s joins

Check the IGMP groups on `R4_REMOTE` and inspect the configuration of `Ethernet0/3`, which faces the remote receiver LAN.

On R4_REMOTE:

```
show ip igmp groups
show running-config interface Ethernet0/3
```

### What you should see

(`show ip igmp groups` and `224.0.1.40` are explained in “The picture never reaches the screens in reception”.)

In `show ip igmp groups`:

```text
IGMP Connected Group Membership
Group Address    Interface                Uptime    Expires   Last Reporter   Group Accounted
224.0.1.40       Ethernet0/0              00:01:15  00:02:49  10.120.14.2
```

In `show running-config interface Ethernet0/3` (the header lines are omitted):

```text
interface Ethernet0/3
 description remote receiver LAN
 ip address 10.120.40.1 255.255.255.0
 ip pim sparse-mode
end
```

`Ethernet0/3` has `ip pim sparse-mode`, but there is no `239.1.1.1` join in `show ip igmp groups` or in the interface configuration. Your timers will differ.

### Why this matters

In PIM Sparse Mode, a router will not ask the RP for a group unless a receiver on its LAN has joined it.

## Look at the core RP mapping and PIM

Rule out core multicast problems on `R1_RP`, and compare with `R2_RECEIVER` to confirm which group is joined on the working receiver LAN.

On R1_RP:

```
show ip pim rp mapping
show ip pim neighbor
```

On R2_RECEIVER:

```
show ip igmp groups
```

### What you should see

(`show ip pim rp mapping` is explained in “Nobody can watch the live video”, and `show ip pim neighbor` in “The training video never starts playing in the back office”.)

`R1_RP` shows:

```text
PIM Group-to-RP Mappings

Group(s): 224.0.0.0/4, Static
    RP: 10.120.1.1 (?)
```

And in `show ip pim neighbor` (the `Mode:` legend is omitted):

```text
Neighbor          Interface                Uptime/Expires    Ver   DR
Address                                                            Prio/Mode
10.120.12.2                             Ethernet0/0              00:01:22/00:01:21 v2    1 / DR S P G
10.120.13.2                             Ethernet0/1              00:01:22/00:01:21 v2    1 / DR S P G
10.120.14.2                             Ethernet0/2              00:01:21/00:01:21 v2    1 / DR S P G
```

`R2_RECEIVER` shows:

```text
IGMP Connected Group Membership
Group Address    Interface                Uptime    Expires   Last Reporter   Group Accounted
239.1.1.1        Ethernet0/1              00:01:27  00:02:39  10.120.20.1
224.0.1.40       Ethernet0/0              00:01:27  00:02:33  10.120.12.1
```

`R1_RP` has all three PIM neighbors and maps `224.0.0.0/4` to `10.120.1.1`. `R2_RECEIVER` has joined `239.1.1.1` on `Ethernet0/1`, which is what `R4_REMOTE` is missing on `Ethernet0/3`.

### Why this matters

Checking the core and the working side confirms that the only missing piece is the IGMP join on `R4_REMOTE`’s `Ethernet0/3`.

## Restore the join on the remote receiver LAN

Add the join for `239.1.1.1` on `R4_REMOTE`’s `Ethernet0/3`, then wait about 70 seconds.

On R4_REMOTE:

```
configure terminal
interface Ethernet0/3
ip igmp join-group 239.1.1.1
end
<!-- wait 70 -->
```

### What you should see

(`ip igmp join-group` is explained in “Our screen stays blank when the live video is on”.)

The prompt returns to `R4_REMOTE#`, and `%SYS-5-CONFIG_I` may appear to note the configuration change.

### Why this matters

That single line makes `R4_REMOTE`’s `Ethernet0/3` request group `239.1.1.1`, matching `R2_RECEIVER`.

## Prove that it’s fixed

After waiting about 70 seconds, check `show ip igmp groups` on `R4_REMOTE` again. (This lab does not send multicast traffic, so this state check confirms the group membership.)

On R4_REMOTE:

```
show ip igmp groups
```

### What you should see

This log message appeared on its own after the change (your timestamp will differ):

```text
*Dec 31 08:37:54.685: %SYS-5-CONFIG_I: Configured from console by console
```

Then `show ip igmp groups` shows:

```text
IGMP Connected Group Membership
Group Address    Interface                Uptime    Expires   Last Reporter   Group Accounted
239.1.1.1        Ethernet0/3              00:01:12  00:02:28  10.120.40.1
224.0.1.40       Ethernet0/0              00:02:41  00:02:26  10.120.14.2
```

Group `239.1.1.1` now appears on `Ethernet0/3` with `Last Reporter` `10.120.40.1`.

### Why this matters

`R4_REMOTE` now shows the same `239.1.1.1` IGMP group state on its receiver LAN as `R2_RECEIVER` does.
