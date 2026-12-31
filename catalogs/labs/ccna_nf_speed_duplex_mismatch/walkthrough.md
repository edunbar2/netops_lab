# “My desk connection is stuck at an old speed”

## See that the PC still gets through

Before changing anything, ping R1 (`192.168.10.1`) from PC1 to see that the connection still passes traffic.

On PC1:

```
ping -c 4 192.168.10.1
```

### What you should see

```text
PING 192.168.10.1 (192.168.10.1): 56 data bytes
64 bytes from 192.168.10.1: seq=0 ttl=255 time=9.393 ms
64 bytes from 192.168.10.1: seq=1 ttl=255 time=15.746 ms
64 bytes from 192.168.10.1: seq=2 ttl=255 time=12.893 ms
64 bytes from 192.168.10.1: seq=3 ttl=255 time=27.107 ms

--- 192.168.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 9.393/16.284/27.107 ms
```

(`ping` and `-c` are explained in “I can print, but no websites open”.) All four replies come back with `0% packet loss`; round-trip times vary.

### Why this matters

Not every fault stops traffic completely. A port can stay up and pass pings while still being stuck at a slow, outdated setting.

## Compare the two PC ports

On SW1, list all ports in one table and compare the configuration of `Gi0/1` (PC1) with `Gi0/2` (PC2).

On SW1:

```
show interfaces status
show running-config interface Gi0/1
show running-config interface Gi0/2
```

### How it works

(`show running-config interface` is explained in “Since I moved desks, nothing works”.)

- **Speed** is how fast a link sends data (for example `10`, `100`, or `1000` Mb/s).
- **Duplex** is whether both ends can talk at the same time:
  - `half` duplex takes turns (one direction at a time).
  - `full` duplex sends and receives at once.
- **Automatic negotiation** lets both ends of a cable agree on the best speed and duplex automatically. Turning it off on one side can force the link onto an older setting like `10` Mb/s and `half` duplex.
- `show interfaces status` prints one summary line per port on the switch.
  - `Duplex` shows `full`, `half`, or `auto`. An `a-` in front (`a-full`) means the value was chosen by automatic negotiation rather than typed by hand.
  - `Speed` shows a fixed rate (like `10`) or `auto`.

### What you should see

From `show interfaces status`, leaving out the `Type` column (`RJ45`) and the unused `Gi1/0` to `Gi3/3` rows:

```text
Port   Name    Status     Vlan  Duplex  Speed
Gi0/0  to R1   connected  10    a-full  auto
Gi0/1  PC1     connected  10    half    10
Gi0/2  PC2     connected  10    a-full  auto
Gi0/3  unused  disabled   1     auto    auto
```

`Gi0/0` and `Gi0/2` both show `a-full` and `auto`. `Gi0/1` (PC1) shows `half` and `10`.

From `show running-config interface Gi0/1`:

```text
interface GigabitEthernet0/1
 description PC1
 switchport access vlan 10
 switchport mode access
 speed 10
 duplex half
 no negotiation auto
 spanning-tree portfast edge
end
```

From `show running-config interface Gi0/2`:

```text
interface GigabitEthernet0/2
 description PC2
 switchport access vlan 10
 switchport mode access
 negotiation auto
 spanning-tree portfast edge
end
```

`Gi0/1` has three wrong lines compared with `Gi0/2`: `speed 10`, `duplex half`, and `no negotiation auto`.

### Why this matters

Comparing the faulty port with a working neighbor port on the same switch shows the exact lines that forced PC1 onto `10` Mb/s and `half` duplex.

## Let the port negotiate again

On `Gi0/1`, remove the fixed speed and duplex and turn automatic negotiation back on, in that order. After `end`, wait about 45 seconds for the port to reset and come back up.

On SW1:

```
configure terminal
interface Gi0/1
no speed
no duplex
negotiation auto
end
<!-- wait 45 -->
```

### How it works

(`no`, configuration levels, `interface`, and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `no speed` removes `speed 10`.
- `no duplex` removes `duplex half`.
- `negotiation auto` turns automatic negotiation back on (removing `no negotiation auto`).
- On this switch, remove the fixed values before running `negotiation auto`.

### What you should see

```text
SW1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
SW1(config)#interface Gi0/1
SW1(config-if)#no speed
SW1(config-if)#no duplex
SW1(config-if)#negotiation auto
SW1(config-if)#end
```

The reset, configuration, and link-up messages appear on their own. In this recording, they’re shown just before the next `show` command, after the wait marker (your timestamps will differ):

```text
*Dec 31 00:06:01.081: %LINK-5-CHANGED: Interface GigabitEthernet0/1, changed state to reset
*Dec 31 00:06:01.263: %SYS-5-CONFIG_I: Configured from console by console
*Dec 31 00:06:03.498: %LINK-3-UPDOWN: Interface GigabitEthernet0/1, changed state to up
```

The port resets briefly, logs the configuration change, and comes back `up`.

### Why this matters

Letting both ends negotiate avoids hand-typed mismatches and lets the port pick the best shared speed and duplex automatically.

## Prove that it's fixed

Check the port summary table and the details of `Gi0/1` on SW1, then ping R1 from PC1 again.

On SW1:

```
show interfaces status
show interfaces Gi0/1
```

On PC1:

```
ping -c 4 192.168.10.1
```

### What you should see

From `show interfaces status`, leaving out `Type` (`RJ45`) and the unused `Gi1/0` to `Gi3/3` rows:

```text
Port   Name    Status     Vlan  Duplex  Speed
Gi0/0  to R1   connected  10    a-full  auto
Gi0/1  PC1     connected  10    a-full  auto
Gi0/2  PC2     connected  10    a-full  auto
Gi0/3  unused  disabled   1     auto    auto
```

`Gi0/1` now matches `Gi0/2` with `a-full` and `auto`.

From `show interfaces Gi0/1`, keeping only the key lines:

```text
GigabitEthernet0/1 is up, line protocol is up (connected)
  Description: PC1
  Auto Duplex, Auto Speed, link type is auto, media type is RJ45
     0 input errors, 0 CRC, 0 frame, 0 overrun, 0 ignored
     0 output errors, 0 collisions, 8 interface resets
     0 babbles, 0 late collision, 0 deferred
```

`Auto Duplex, Auto Speed, link type is auto` confirms automatic negotiation is active, and the error and collision counters are `0`. (`show interfaces` is explained in “I can’t reach the shared folder on the other side”.)

From PC1:

```text
PING 192.168.10.1 (192.168.10.1): 56 data bytes
64 bytes from 192.168.10.1: seq=0 ttl=255 time=12.572 ms
64 bytes from 192.168.10.1: seq=1 ttl=255 time=11.830 ms
64 bytes from 192.168.10.1: seq=2 ttl=255 time=15.625 ms
64 bytes from 192.168.10.1: seq=3 ttl=255 time=22.591 ms

--- 192.168.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 11.830/15.654/22.591 ms
```

All four replies come back with `0% packet loss`; round-trip times vary.

### Why this matters

The two `show` commands confirm automatic negotiation and zero input errors, output errors, and collisions in this snapshot. The pings prove reachability, not an increase in throughput. Neither `Auto Speed` nor the `BW` field is a measurement of actual link speed.
