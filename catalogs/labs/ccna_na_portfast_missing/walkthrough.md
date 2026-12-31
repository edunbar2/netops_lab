# “My PC takes ages to get online after I plug in”

## Read the port's spanning tree settings

Check the spanning tree details for PC1’s port (`Ethernet0/1`) and compare them with `Ethernet0/2`. Then read `Ethernet0/1`’s running settings.

On SW1:

```
show spanning-tree interface Ethernet0/1 detail
show spanning-tree interface Ethernet0/2 detail
show running-config interface Ethernet0/1
```

### How it works

Switches forward broadcasts out of every port in a VLAN. If switches are wired in a loop, frames can circle forever and flood the network. **Spanning tree** prevents loops by watching switch ports and holding a new link back while it checks for a loop. (A later lesson covers spanning tree in detail.)

- `show spanning-tree interface <port> detail` shows the spanning tree state and settings for one port.
- (`show running-config interface` is explained in “Since I moved desks, nothing works”.)

### What you should see

From `show spanning-tree interface Ethernet0/1 detail`, keeping only the key lines:

```text
 Port 2 (Ethernet0/1) of VLAN0010 is designated forwarding
   Link type is point-to-point by default
   BPDU: sent 49, received 0
```

From `show spanning-tree interface Ethernet0/2 detail`, keeping only the key lines:

```text
 Port 3 (Ethernet0/2) of VLAN0010 is designated forwarding
   The port is in the portfast mode
   Link type is point-to-point by default
   BPDU: sent 47, received 0
```

`Ethernet0/2` has the line `The port is in the portfast mode`, and `Ethernet0/1` does not. (BPDUs are spanning tree messages switches exchange to check for loops; your counts will differ.)

From `show running-config interface Ethernet0/1`, leaving out the header lines, `!`, and `end`:

```text
interface Ethernet0/1
 description PC1
 switchport access vlan 10
 switchport mode access
```

There is no `spanning-tree portfast` line on `Ethernet0/1`.

### Why this matters

`Ethernet0/2` already has PortFast turned on, while `Ethernet0/1` (PC1) does not. Next, watch how long `Ethernet0/1` takes to come up without it.

## Watch the port come up without PortFast

Restart `Ethernet0/1` and immediately run `show spanning-tree interface Ethernet0/1`. Run that same command again about 15 seconds later, and a third time about 20 seconds after that. Run each box separately, with the waits in between; running all three checks back to back can show `BLK` three times.

On SW1:

```
configure terminal
interface Ethernet0/1
shutdown
no shutdown
end
show spanning-tree interface Ethernet0/1
```

On SW1:

```
show spanning-tree interface Ethernet0/1
```

On SW1:

```
show spanning-tree interface Ethernet0/1
```

### How it works

- Running `shutdown` and then `no shutdown` restarts the port, much like unplugging and replugging a cable.
- `show spanning-tree interface Ethernet0/1` (without `detail`) prints one short row showing the port’s state under `Sts`.
- With time between checks, look for these states under `Sts`:
  - `BLK` (blocking): not forwarding user traffic yet while spanning tree checks the port.
  - `LRN` (learning): learning MAC addresses before traffic flows, still not forwarding user traffic.
  - `FWD` (forwarding): ready to carry PC1’s traffic normally.

### What you should see

Right after `no shutdown`:

```text
Vlan      Role Sts Cost Prio.Nbr Type
VLAN0010  Desg BLK 100  128.2    P2p
```

Around the second check, look for `LRN`; the exact state depends on when you sample it. A `%SYS-5-CONFIG_I` message may appear on its own. By the final check, look for `FWD`. The automated recording shows `BLK` for all three pre-fix checks because the replay does not wait between them.

PC1 cannot send traffic until `Sts` finally reaches `FWD`.

### Why this matters

You have seen the delay for yourself. Turning on PortFast lets this port skip that wait.

## Turn PortFast on

Enable PortFast on `Ethernet0/1`.

On SW1:

```
configure terminal
interface Ethernet0/1
spanning-tree portfast
end
```

### How it works

(Configuration levels and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `spanning-tree portfast` tells the switch to move an access port straight to `FWD` when it comes up, skipping the blocking and learning wait.
- Only turn PortFast on for a port connected to a single end device, such as a PC. Connecting a switch or hub to a PortFast port can cause temporary loops, so the switch prints a warning to remind you.
- PortFast only takes effect on a non-trunking (access) port.

### What you should see

Right after `spanning-tree portfast`, SW1 prints this warning (it is not an error):

```text
%Warning: portfast should only be enabled on ports connected to a single
 host. Connecting hubs, concentrators, switches, bridges, etc... to this
 interface  when portfast is enabled, can cause temporary bridging loops.
 Use with CAUTION

%Portfast has been configured on Ethernet0/1 but will only
 have effect when the interface is in a non-trunking mode.
```

### Why this matters

You changed one setting on one PC-facing port, keeping spanning tree’s wait enabled on any port that could connect to another switch.

## Prove that it's fixed

Restart `Ethernet0/1` and check its spanning tree state right away, then read its detail view and ping R1 from PC1.

On SW1:

```
configure terminal
interface Ethernet0/1
shutdown
no shutdown
end
show spanning-tree interface Ethernet0/1
show spanning-tree interface Ethernet0/1 detail
```

On PC1:

```
ping -c 4 192.168.10.1
```

### How it works

In the `Type` column, `Edge` means the switch treats the port as an edge port connected to a single end device—PortFast is active.

### What you should see

From `show spanning-tree interface Ethernet0/1` right after `no shutdown`:

```text
Vlan      Role Sts Cost Prio.Nbr Type
VLAN0010  Desg FWD 100  128.2    P2p Edge
```

`Sts` is `FWD` immediately, and `Type` now says `P2p Edge`. (`%SYS-5-CONFIG_I` may appear around these lines.)

From `show spanning-tree interface Ethernet0/1 detail`, keeping only the key lines:

```text
 Port 2 (Ethernet0/1) of VLAN0010 is designated forwarding
   The port is in the portfast mode
   Link type is point-to-point by default
   BPDU: sent 2, received 0
```

`The port is in the portfast mode` now appears on `Ethernet0/1`, matching `Ethernet0/2`.

From PC1:

```text
64 bytes from 192.168.10.1: seq=0 ttl=255 time=2.215 ms
64 bytes from 192.168.10.1: seq=1 ttl=255 time=2.170 ms
64 bytes from 192.168.10.1: seq=2 ttl=255 time=2.189 ms
64 bytes from 192.168.10.1: seq=3 ttl=255 time=2.264 ms

--- 192.168.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.170/2.209/2.264 ms
```

All four replies come back with `0% packet loss`; the round-trip times can vary.

### Why this matters

Restarting the port proves `Ethernet0/1` now enters `FWD` straight away, and the ping proves PC1 can reach its gateway.
