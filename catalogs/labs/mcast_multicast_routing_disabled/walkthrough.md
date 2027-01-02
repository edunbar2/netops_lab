# “The training video never starts playing in the back office”

## See what R2 does with multicast

The receivers in the back office sit behind `R2_RECEIVER`. Check whether `R2_RECEIVER` has PIM neighbors, a multicast route for group `239.1.1.1`, and global multicast routing enabled.

On R2_RECEIVER:

```
show ip pim neighbor
show ip mroute 239.1.1.1
show running-config | include ip multicast-routing
```

### How it works

(What multicast, PIM Sparse Mode, the Rendezvous Point, and `(*,G)` shared trees do is explained in the lesson *How multicast reaches many screens*.)

- `show ip pim neighbor` lists the other routers running PIM on directly connected links.
- `Ver` is the PIM version (`v2`). `DR` stands for Designated Router, the router responsible for a shared segment; `Prio/Mode` shows its DR priority and capability letters explained in the `Mode:` legend.
- `show ip mroute 239.1.1.1` shows this router’s multicast routing table entry for group `239.1.1.1`.
- `show running-config | include ip multicast-routing` checks whether multicast forwarding is turned on for the router as a whole.

### What you should see

```text
PIM Neighbor Table
Mode: B - Bidir Capable, DR - Designated Router, N - Default DR Priority,
      P - Proxy Capable, S - State Refresh Capable, G - GenID Capable,
      L - DR Load-balancing Capable
Neighbor          Interface                Uptime/Expires    Ver   DR
Address                                                            Prio/Mode
10.120.12.1                             Ethernet0/0              00:01:15/00:01:28 v2    1 / S P G
10.120.24.2                             Ethernet0/2              00:01:14/00:01:29 v2    1 / DR S P G
```

`show ip mroute 239.1.1.1` prints:

```text
Group 239.1.1.1 not found
```

`show running-config | include ip multicast-routing` prints nothing. Your uptime and expiry timers will differ.

Notice that `R2_RECEIVER` still lists two PIM neighbors (`10.120.12.1` on `Ethernet0/0` and `10.120.24.2` on `Ethernet0/2`) even though `ip multicast-routing` is off. The warning signs are the missing `239.1.1.1` mroute entry and the missing `ip multicast-routing` line.

### Why this matters

Checking only `show ip pim neighbor` can make `R2_RECEIVER` look healthy when it is not forwarding multicast at all.

## Compare with R4, which runs multicast

`R4_REMOTE` serves the other receiver LAN. Run the same three commands on `R4_REMOTE` to see what a working router looks like.

On R4_REMOTE:

```
show running-config | include ip multicast-routing
show ip pim neighbor
show ip mroute 239.1.1.1
```

### How it works

In `show ip mroute 239.1.1.1`:

- `(*, 239.1.1.1)` is the shared-tree entry for any source (`*`) sending to `239.1.1.1`, followed by its uptime and expiry timers and the Rendezvous Point (`RP 10.120.1.1`).
- In `flags: SJCL`: `S` means Sparse mode, `J` means Join SPT, `C` means a receiver is directly connected for this group, and `L` means this router itself is joined to the group.
- `Incoming interface` is the RPF interface leading back toward the RP, and `RPF nbr` is the next-hop router on that link.
- `Outgoing interface list` shows where this router sends packets for `239.1.1.1`. `Forward/Sparse` means it is forwarding in PIM Sparse Mode.

### What you should see

```text
ip multicast-routing
```

In `show ip pim neighbor` (the `Mode:` legend is omitted):

```text
Neighbor          Interface                Uptime/Expires    Ver   DR
Address                                                            Prio/Mode
10.120.14.1                             Ethernet0/0              00:01:22/00:01:20 v2    1 / S P G
10.120.24.1                             Ethernet0/1              00:01:22/00:01:20 v2    1 / S P G
10.120.34.1                             Ethernet0/2              00:01:21/00:01:21 v2    1 / S P G
```

In `show ip mroute 239.1.1.1` (the flag legend is omitted):

```text
(*, 239.1.1.1), 00:01:22/00:02:46, RP 10.120.1.1, flags: SJCL
  Incoming interface: Ethernet0/0, RPF nbr 10.120.14.1
  Outgoing interface list:
    Ethernet0/3, Forward/Sparse, 00:01:21/00:02:46, flags:
```

`R4_REMOTE` has `ip multicast-routing` enabled, so it builds the `(*, 239.1.1.1)` entry with `Ethernet0/0` as its incoming interface and `Ethernet0/3` in its outgoing interface list.

### Why this matters

Comparing against a working peer confirms the exact global setting that `R2_RECEIVER` is missing.

## Enable multicast routing on R2

Turn on IP multicast routing globally on `R2_RECEIVER`, then wait about 70 seconds before checking again.

On R2_RECEIVER:

```
configure terminal
ip multicast-routing
end
<!-- wait 70 -->
```

### How it works

- `ip multicast-routing` is a global setting that turns on multicast forwarding for the whole router. It is off by default on Cisco IOS.
- PIM sends periodic join messages every 60 seconds, so waiting about 70 seconds gives the router time to send a join and build the `(*, 239.1.1.1)` entry.

### What you should see

The prompt returns to `R2_RECEIVER#`, and `%SYS-5-CONFIG_I` may appear to note that the configuration changed.

### Why this matters

One global command fixes the missing multicast forwarding without changing any interface settings.

## Prove that it’s fixed

After waiting about 70 seconds, check PIM neighbors and the `239.1.1.1` mroute entry on `R2_RECEIVER` again. (This lab does not send multicast traffic, so this state check is what confirms the fix.)

On R2_RECEIVER:

```
show ip pim neighbor
show ip mroute 239.1.1.1
```

### What you should see

The log message appears first (your timestamp will differ):

```text
*Dec 31 08:49:50.354: %SYS-5-CONFIG_I: Configured from console by console
```

In `show ip pim neighbor` (the `Mode:` legend is omitted):

```text
Neighbor          Interface                Uptime/Expires    Ver   DR
Address                                                            Prio/Mode
10.120.12.1                             Ethernet0/0              00:02:37/00:01:34 v2    1 / S P G
10.120.24.2                             Ethernet0/2              00:02:37/00:01:35 v2    1 / DR S P G
```

In `show ip mroute 239.1.1.1` (the flag legend is omitted):

```text
(*, 239.1.1.1), 00:01:12/00:02:30, RP 10.120.1.1, flags: SJCL
  Incoming interface: Ethernet0/0, RPF nbr 10.120.12.1
  Outgoing interface list:
    Ethernet0/1, Forward/Sparse, 00:01:12/00:02:30, flags:
```

`R2_RECEIVER` now has the `(*, 239.1.1.1)` entry pointing toward RP `10.120.1.1` via `Ethernet0/0` (`10.120.12.1`), with `Ethernet0/1` listed as `Forward/Sparse`.

### Why this matters

The multicast routing entry you saw missing at the start is now built, matching `R4_REMOTE`.
