# “Since I moved desks, nothing works”

## See the problem for yourself

Before you change anything, make the failure happen yourself. Ask PC2 to ping the router (`192.168.10.1`), then run the same test from PC1 to compare. A ping with no replies takes a few seconds to finish, so wait until the prompt comes back.

On PC2:

```
ping -c 4 192.168.10.1
```

On PC1:

```
ping -c 4 192.168.10.1
```

### What you should see

From PC2:

```text
PING 192.168.10.1 (192.168.10.1): 56 data bytes

--- 192.168.10.1 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

From PC1:

```text
64 bytes from 192.168.10.1: seq=0 ttl=255 time=2.683 ms
64 bytes from 192.168.10.1: seq=1 ttl=255 time=2.741 ms
64 bytes from 192.168.10.1: seq=2 ttl=255 time=2.825 ms
64 bytes from 192.168.10.1: seq=3 ttl=255 time=2.694 ms

--- 192.168.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.683/2.735/2.825 ms
```

(Round-trip times can vary. `ping`, `-c`, and reading replies are explained in “I can print, but no websites open”.) PC2 gets `100% packet loss`, while PC1 gets all four replies with `0% packet loss`.

### Why this matters

PC1 can reach the router, so the router is reachable from at least one port on SW1. You now have a failing test on PC2 to run again after your fix.

## See what the switch has learned

Both PCs plug into SW1, and SW1 connects to R1. Read SW1’s MAC table soon after the pings so you can see recently learned entries.

On SW1:

```
show mac address-table dynamic
```

### How it works

(`show` commands and the `#` prompt are explained in “I can print, but no websites open”.)

A MAC address is the link-layer address a device uses on its network port. Linux showed it with colons on the `link/ether` line in “I can print, but no websites open”. Cisco switches write the same 12 digits in three groups of four, separated by dots (like `0242.30e8.1400`).

A switch keeps a table of which MAC address lives behind each port. When traffic arrives on a port, the switch reads the sender’s MAC address and writes down that address, the port, and that port’s VLAN. It does this on its own, which is called learning.

- `show mac address-table` displays that table.
- `dynamic` shows only the entries the switch learned from live traffic.

A VLAN (virtual LAN) splits one switch into separate networks. Devices in one VLAN can’t talk to devices in another unless a router carries traffic between them. The switch keeps each VLAN’s entries separate, and a later lesson explains VLANs in more detail.

### What you should see

On SW1, `Et0/0` leads to R1, `Et0/1` leads to PC1, and `Et0/2` leads to PC2. (The exact MAC addresses will differ on your lab.)

```text
          Mac Address Table
-------------------------------------------

Vlan    Mac Address       Type        Ports
----    -----------       --------    -----
  10    0242.5996.7700    DYNAMIC     Et0/1
  10    aabb.cc00.0300    DYNAMIC     Et0/0
  20    0242.30e8.1400    DYNAMIC     Et0/2
Total Mac Addresses for this criterion: 3
```

- `Vlan` is the VLAN number the switch learned the address in.
- `Mac Address` is the device’s MAC address.
- `Type` says `DYNAMIC`, meaning SW1 learned it from traffic rather than from a hand-typed entry.
- `Ports` is the port where that traffic arrived (`Et0/1` is short for `Ethernet0/1`).

SW1 learned PC2’s address (`0242.30e8.1400`) on `Et0/2` even though no ping reply came back. Traffic from PC2, such as an ARP request when it tries to reach the router, gives SW1 a source address to learn. Look at the `Vlan` column: PC1 (`Et0/1`) and R1 (`Et0/0`) are in VLAN `10`, while PC2 (`Et0/2`) is in VLAN `20`.

### Why this matters

Because PC2’s address is learned in VLAN `20` and R1’s is in VLAN `10`, the two can’t reach each other. That explains why PC2’s ping failed while PC1’s worked.

## Compare the two ports

Check which ports belong to each VLAN on SW1, then read the settings on PC2’s port (`Ethernet0/2`).

On SW1:

```
show vlan brief
show running-config interface Ethernet0/2
```

### How it works

- `show vlan brief` prints a short list of the VLANs on the switch, one row per VLAN, with the ports assigned to each one.
- `show running-config` shows the switch’s current running settings. Adding `interface Ethernet0/2` shows only that one port’s section, so you don’t have to read the whole configuration.

### What you should see

From `show vlan brief` (leaving out VLAN `1`, VLANs `1002` to `1005`, and extra spaces so it fits):

```text
VLAN Name   Status  Ports
10   USERS  active  Et0/0, Et0/1
20   VOICE  active  Et0/2
99   MGMT   active
```

- `VLAN` is the number the switch uses.
- `Name` is a label for people.
- `Status` can read `active` even if no ports are listed, as for VLAN `99`.
- `Ports` lists the ports placed in that VLAN.

You will also see VLAN `1` (the default VLAN) and VLANs `1002` to `1005`, which are kept for old kinds of network. You can ignore them here.

`Et0/0` (R1) and `Et0/1` (PC1) are in VLAN `10` (`USERS`). `Et0/2` (PC2) is in VLAN `20` (`VOICE`).

From `show running-config interface Ethernet0/2` (leaving out the header lines):

```text
interface Ethernet0/2
 description PC2
 switchport access vlan 20
 switchport mode access
 spanning-tree portfast
end
```

The line `switchport access vlan 20` is what puts PC2’s port in VLAN `20`. The other lines (`description PC2`, `switchport mode access`, and `spanning-tree portfast`) are not part of the fault. A later lab explains PortFast.

### Why this matters

You have found the cause: `Ethernet0/2` is assigned to VLAN `20` instead of VLAN `10`.

## Move the port to the right VLAN

Move `Ethernet0/2` into VLAN `10`. That is the only change you need. After `end`, wait about 40 seconds before repeating PC2’s ping.

On SW1:

```
configure terminal
interface Ethernet0/2
switchport access vlan 10
end
<!-- wait 40 -->
```

### How it works

Configuration levels, prompts, `end`, and running versus saved settings work the same way as on the router in “I can’t reach the shared folder on the other side”. The new command is:

- `switchport access vlan 10` assigns the port to VLAN `10` for the single device plugged into it.

### What you should see

The prompt moves into `SW1(config)#`, then `SW1(config-if)#`, and returns to `SW1#`:

```text
SW1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
SW1(config)#interface Ethernet0/2
SW1(config-if)#switchport access vlan 10
SW1(config-if)#end
```

A `%SYS-5-CONFIG_I` message may appear on its own shortly after. It only notes that the configuration changed.

### Why this matters

You changed one line on one port. Small changes are easy to check and easy to undo: running the same commands with `20` would put it back.

## Prove that it's fixed

Repeat PC2’s ping to R1, then check SW1’s MAC address table again.

On PC2:

```
ping -c 4 192.168.10.1
```

On SW1:

```
show mac address-table dynamic
```

### What you should see

From PC2:

```text
64 bytes from 192.168.10.1: seq=0 ttl=255 time=4.504 ms
64 bytes from 192.168.10.1: seq=1 ttl=255 time=2.378 ms
64 bytes from 192.168.10.1: seq=2 ttl=255 time=2.399 ms
64 bytes from 192.168.10.1: seq=3 ttl=255 time=2.443 ms

--- 192.168.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.378/2.931/4.504 ms
```

All four replies come back with `0% packet loss`.

From SW1 (the MAC addresses can differ on your lab):

```text
          Mac Address Table
-------------------------------------------

Vlan    Mac Address       Type        Ports
----    -----------       --------    -----
  10    0242.30e8.1400    DYNAMIC     Et0/2
  10    0242.5996.7700    DYNAMIC     Et0/1
  10    aabb.cc00.0300    DYNAMIC     Et0/0
Total Mac Addresses for this criterion: 3
```

PC2’s address (`0242.30e8.1400`) on `Et0/2` is now learned in VLAN `10`, alongside PC1 (`Et0/1`) and R1 (`Et0/0`).

### Why this matters

The passing ping proves PC2 can now reach its router, and the MAC address table confirms SW1 learned PC2 in the right VLAN.
