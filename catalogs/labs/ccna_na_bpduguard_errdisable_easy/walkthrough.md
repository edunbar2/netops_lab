# “My desk port died after I plugged in a small switch”

## See the problem for yourself

Ask PC1 to ping its gateway (`192.168.10.1`). A ping with no replies takes about 13 seconds to finish, so wait until the prompt returns.

On PC1:

```
ping -c 4 192.168.10.1
```

### What you should see

```text
PING 192.168.10.1 (192.168.10.1): 56 data bytes

--- 192.168.10.1 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

(`ping` and `-c` are explained in “I can print, but no websites open”.) All four messages are lost (`100% packet loss`).

### Why this matters

Always repeat the failure before you fix it. Later, the same test proves that your fix worked.

## Test the PC that works

PC2 is plugged straight into SW1 and uses the same gateway (`192.168.10.1`).

On PC2:

```
ping -c 4 192.168.10.1
```

### What you should see

```text
PING 192.168.10.1 (192.168.10.1): 56 data bytes
64 bytes from 192.168.10.1: seq=0 ttl=255 time=3.632 ms
64 bytes from 192.168.10.1: seq=1 ttl=255 time=1.843 ms
64 bytes from 192.168.10.1: seq=2 ttl=255 time=1.783 ms
64 bytes from 192.168.10.1: seq=3 ttl=255 time=1.703 ms

--- 192.168.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.703/2.240/3.632 ms
```

All four replies return with `0% packet loss`.

### Why this matters

SW1, the router, and the link between them all work. That leaves the path from PC1 through `DESK_SW` to SW1.

## Look for a port that was turned off

Check whether SW1 shut any port off automatically.

On SW1:

```
show interfaces status err-disabled
```

### How it works

(`show interfaces status` is explained in “My desk connection is stuck at an old speed”.)

- Adding `err-disabled` filters the list to ports the switch turned off by itself, and adds a `Reason` column showing what triggered it.
- A port in the `err-disabled` state is one the switch has shut down on its own to protect the network. It stays off until someone turns it back on.

### What you should see

Leaving out the empty `Err-disabled Vlans` column and extra spaces so it fits:

```text
Port   Name     Status        Reason
Et0/1  DESK_SW  err-disabled  bpduguard
```

`Et0/1` (short for `Ethernet0/1`, connected to `DESK_SW`) is `err-disabled`, and `Reason` says `bpduguard`.

### Why this matters

Nobody typed a command to turn this port off, and the cable isn’t broken. SW1 shut the port down to protect the network, and tells you why.

## Find out why it happened

Look at the running settings on `Ethernet0/1`.

On SW1:

```
show running-config interface Ethernet0/1
```

### How it works

(`show running-config interface` is explained in “Since I moved desks, nothing works”, and spanning tree and PortFast in “My PC takes ages to get online after I plug in”.)

- **BPDUs** (Bridge Protocol Data Units) are small messages switches exchange to find loops and decide which ports forward or block. Regular PCs do not send BPDUs, so receiving one means a switch is plugged into the port.
- **BPDU Guard** (`spanning-tree bpduguard enable`) is a safety feature often paired with PortFast on PC ports. If a BPDU arrives on that port, BPDU Guard puts it into `err-disabled` with reason `bpduguard` so an unexpected switch cannot cause a loop.

### What you should see

Leaving out the header lines and `!`:

```text
interface Ethernet0/1
 description DESK_SW
 switchport access vlan 10
 switchport mode access
 spanning-tree portfast
 spanning-tree bpduguard enable
end
```

`Ethernet0/1` still has `spanning-tree portfast` and `spanning-tree bpduguard enable`—settings meant for a single PC, not a switch.

### Why this matters

When `DESK_SW` was plugged in, it sent BPDUs toward SW1. BPDU Guard did its job and turned `Ethernet0/1` off.

## Set the port up for a switch

IT approved `DESK_SW`, so `Ethernet0/1` is no longer a PC port. Remove both settings and restart the port.

On SW1:

```
configure terminal
interface Ethernet0/1
no spanning-tree bpduguard enable
no spanning-tree portfast
shutdown
no shutdown
end
<!-- wait 45 -->
```

### How it works

(Configuration levels, `no`, and `end` are explained in “I can’t reach the shared folder on the other side”, and `shutdown` and `no shutdown` in “My PC takes ages to get online after I plug in”.)

- Removing BPDU Guard and PortFast alone does not bring an `err-disabled` port back up. `shutdown` followed by `no shutdown` resets it.

### What you should see

```text
SW1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
SW1(config)#interface Ethernet0/1
SW1(config-if)#no spanning-tree bpduguard enable
SW1(config-if)#no spanning-tree portfast
SW1(config-if)#shutdown
SW1(config-if)#no shutdown
SW1(config-if)#end
```

### Why this matters

If you only bounced the port, the next BPDU from `DESK_SW` would shut it right back off. Fix the cause first, then reset the port. In your own job, check that a switch is approved before doing this—if not, unplug it and leave BPDU Guard on.

## Check that the port stays on

Wait about 45 seconds, then check `show interfaces status err-disabled` again.

On SW1:

```
show interfaces status err-disabled
```

### What you should see

During the wait, `%SYS-5-CONFIG_I`, `%LINK-3-UPDOWN` (to `up`), and `%LINEPROTO-5-UPDOWN` (to `up`) appear on their own.

Then `show interfaces status err-disabled` prints nothing at all—only the `SW1#` prompt returns. That means no port is `err-disabled`.

### Why this matters

`DESK_SW` is still plugged in, yet the port stays up because BPDU Guard is no longer watching it. Waiting about 45 seconds also gives spanning tree time to finish checking the link without PortFast.

## Prove that it’s fixed

Run the same ping you started with from PC1 to its gateway (`192.168.10.1`).

On PC1:

```
ping -c 4 192.168.10.1
```

### What you should see

```text
PING 192.168.10.1 (192.168.10.1): 56 data bytes
64 bytes from 192.168.10.1: seq=0 ttl=255 time=3.448 ms
64 bytes from 192.168.10.1: seq=1 ttl=255 time=1.922 ms
64 bytes from 192.168.10.1: seq=2 ttl=255 time=1.743 ms
64 bytes from 192.168.10.1: seq=3 ttl=255 time=1.800 ms

--- 192.168.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.743/2.228/3.448 ms
```

All four replies return with `0% packet loss`.

### Why this matters

The user cares that their PC works. This ping tests the whole path from PC1 through `DESK_SW` and SW1 to R1.
