# “The video from head office never reaches our site”

## See the PIM neighbors

`R1_RP` connects to `R2_RECEIVER` over `Ethernet0/0` on both routers. Check the PIM neighbor tables on both ends to see if that link is listed.

On R1_RP:

```
show ip pim neighbor
```

On R2_RECEIVER:

```
show ip pim neighbor
```

### What you should see

(`show ip pim neighbor` and its columns are explained in “The training video never starts playing in the back office”. The `Mode:` legend is omitted below.)

`R1_RP` shows:

```text
Neighbor          Interface                Uptime/Expires    Ver   DR
Address                                                            Prio/Mode
10.120.13.2                             Ethernet0/1              00:01:15/00:01:27 v2    1 / DR S P G
10.120.14.2                             Ethernet0/2              00:01:15/00:01:28 v2    1 / DR S P G
```

`R2_RECEIVER` shows:

```text
Neighbor          Interface                Uptime/Expires    Ver   DR
Address                                                            Prio/Mode
10.120.24.2                             Ethernet0/2              00:01:19/00:01:24 v2    1 / DR S P G
```

`R1_RP` has neighbors on `Ethernet0/1` and `Ethernet0/2`, and `R2_RECEIVER` has a neighbor on `Ethernet0/2`. Neither router lists the other on `Ethernet0/0`. Your uptime and expiry timers will differ.

### Why this matters

Without a PIM neighbor relationship on the link between `R1_RP` and `R2_RECEIVER`, multicast joins cannot travel across it.

## Look at the RP-facing interface on R1

Compare `Ethernet0/0` on `R1_RP` and `R2_RECEIVER` to see which side is missing PIM.

On R1_RP:

```
show running-config interface Ethernet0/0
```

On R2_RECEIVER:

```
show running-config interface Ethernet0/0
```

### What you should see

`R1_RP` shows (the header lines are omitted):

```text
interface Ethernet0/0
 description to R2_RECEIVER
 ip address 10.120.12.1 255.255.255.252
end
```

`R2_RECEIVER` shows (the header lines are omitted):

```text
interface Ethernet0/0
 description to R1_RP
 ip address 10.120.12.2 255.255.255.252
 ip pim sparse-mode
end
```

`R2_RECEIVER` already has `ip pim sparse-mode` on `Ethernet0/0`, but `R1_RP` does not.

### Why this matters

Both ends of a transit link must have PIM enabled before they can become neighbors. You have found the cause on `R1_RP`.

## Add PIM to the interface

Enable PIM Sparse Mode on `R1_RP`’s `Ethernet0/0`, then wait about 70 seconds before running the final check.

On R1_RP:

```
configure terminal
interface Ethernet0/0
ip pim sparse-mode
end
<!-- wait 70 -->
```

### How it works

- `ip pim sparse-mode` turns on PIM Sparse Mode on that one interface so it sends and answers PIM hellos on the link to `R2_RECEIVER`.
- `%PIM-5-NBRCHG` reports a PIM neighbor coming up or going down.
- `%PIM-5-DRCHG` reports a change of Designated Router (DR) on the link. With both routers at priority `1`, the higher IP address (`10.120.12.2`) wins the DR role.

### What you should see

Your timestamps will differ:

```text
*Dec 31 08:34:44.762: %PIM-5-NBRCHG: neighbor 10.120.12.2 UP on interface Ethernet0/0
*Dec 31 08:34:44.772: %PIM-5-DRCHG: DR change from neighbor 0.0.0.0 to 10.120.12.2 on interface Ethernet0/0
*Dec 31 08:34:45.679: %SYS-5-CONFIG_I: Configured from console by console
```

### Why this matters

The `%PIM-5-NBRCHG` message shows the missing neighbor coming up right away on `R1_RP` after one line of configuration.

## Prove that it’s fixed

After waiting about 70 seconds, check `show ip pim neighbor` on both routers again. (This lab does not send multicast traffic, so this state check confirms the fix.)

On R1_RP:

```
show ip pim neighbor
```

On R2_RECEIVER:

```
show ip pim neighbor
```

### What you should see

`R1_RP` shows (the `Mode:` legend is omitted):

```text
Neighbor          Interface                Uptime/Expires    Ver   DR
Address                                                            Prio/Mode
10.120.13.2                             Ethernet0/1              00:02:36/00:01:35 v2    1 / DR S P G
10.120.14.2                             Ethernet0/2              00:02:36/00:01:35 v2    1 / DR S P G
10.120.12.2                             Ethernet0/0              00:01:12/00:01:32 v2    1 / DR S P G
```

This message appeared on its own on `R2_RECEIVER` when the neighbor came up (your timestamp will differ):

```text
*Dec 31 08:34:44.760: %PIM-5-NBRCHG: neighbor 10.120.12.1 UP on interface Ethernet0/0
```

Then `show ip pim neighbor` on `R2_RECEIVER` shows (the `Mode:` legend is omitted):

```text
Neighbor          Interface                Uptime/Expires    Ver   DR
Address                                                            Prio/Mode
10.120.12.1                             Ethernet0/0              00:01:13/00:01:30 v2    1 / S P G
10.120.24.2                             Ethernet0/2              00:02:37/00:01:34 v2    1 / DR S P G
```

Both routers now list each other on `Ethernet0/0`. `R1_RP` shows `10.120.12.2` as `DR`, and `R2_RECEIVER` shows `10.120.12.1` without `DR`.

### Why this matters

The missing PIM neighbor relationship on the transit link between `R1_RP` and `R2_RECEIVER` is now up in both directions.
