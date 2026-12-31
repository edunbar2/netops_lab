# “My monitoring PC sees almost nothing”

## See the SPAN session on SW1

Find which port connects to `R1`, inspect `SW1`’s SPAN sessions, and measure how many bytes `LOCAL_ANALYZER` receives during a large ping from `R1`.

On SW1:

```
show interfaces description
show monitor session all
```

On LOCAL_ANALYZER:

```
cat /sys/class/net/eth0/statistics/rx_bytes
```

On R1:

```
ping 10.70.100.60 size 1000 repeat 100
```

On LOCAL_ANALYZER:

```
cat /sys/class/net/eth0/statistics/rx_bytes
```

On SW1:

```
show running-config | section monitor session
```

### How it works

(Local SPAN and RSPAN are explained in the lesson *Copying traffic and counting it*, `show interfaces description` in “The primary gateway stays active when its core link drops”, and `| section` in “The new branch can’t reach head office”.)

- `show monitor session all` shows every SPAN session: `Local Session` (same switch) or `Remote Source Session` (sending into an RSPAN VLAN), plus `Source Ports`, `Destination Ports`, and `Encapsulation: Native` (frames arrive untagged on the analyzer port).
- `cat /sys/class/net/eth0/statistics/rx_bytes` reads Linux’s running counter of bytes received on `eth0`.
- `ping 10.70.100.60 size 1000 repeat 100` sends `100` large (`1000`-byte) ICMP echoes so mirrored traffic stands out clearly against background noise.

### What you should see

From `show interfaces description` (keeping the header and the five labeled ports; empty ports `Et1/1`–`Et7/3` and `Vl1` are left out):

```text
Interface                      Status         Protocol Description
Et0/0                          up             up       to R1 collector VLAN
Et0/1                          up             up       to COLLECTOR
Et0/2                          up             up       RSPAN trunk to SW2
Et0/3                          up             down     local monitor port
Et1/0                          up             up       to NTP_SERVER
```

From `show monitor session all`:

```text
Session 1
---------
Type                     : Local Session
Source Ports             : 
    Both                 : Et0/1
Destination Ports        : Et0/3
    Encapsulation        : Native


Session 2
---------
Type                     : Remote Source Session
Source Ports             : 
    Both                 : Et1/0
Dest RSPAN VLAN          : 999
```

`LOCAL_ANALYZER` before the ping:

```text
6280
```

`R1` shows:

```text
Type escape sequence to abort.
Sending 100, 1000-byte ICMP Echos to 10.70.100.60, timeout is 2 seconds:
!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
Success rate is 100 percent (100/100), round-trip min/avg/max = 2/2/3 ms
```

`LOCAL_ANALYZER` after the ping:

```text
6606
```

From `show running-config | section monitor session`:

```text
monitor session 1 source interface Et0/1
monitor session 1 destination interface Et0/3
monitor session 2 source interface Et1/0
monitor session 2 destination remote vlan 999 
```

`LOCAL_ANALYZER`’s byte count rises slightly—from `6280` to `6606`, only `326` bytes—even while broken, because session `1` copies `Et0/1` (`to COLLECTOR`), not `Et0/0` (`to R1 collector VLAN`).

### Why this matters

Checking both the byte count and the port description shows right away that session `1` is mirroring the wrong port, even though it delivers a trickle of unrelated traffic.

## Check the trunk table on SW1

Compare the description list with `show interfaces trunk` to see what appears there.

On SW1:

```
show interfaces trunk
```

### What you should see

```text
Port           Mode             Encapsulation  Status        Native vlan  
Et0/2          on               802.1q         trunking      1

Port           Vlans allowed on trunk
Et0/2          100,200,999

Port           Vlans allowed and active in management domain
Et0/2          100,200,999

Port           Vlans in spanning tree forwarding state and not pruned
Et0/2          100,200,999
```

(`show interfaces trunk` is explained in “I can’t reach the management tools”.)

Only `Et0/2` (`RSPAN trunk to SW2`) appears here. `show interfaces trunk` does **not** show `Et0/0`, the port to `R1`—you found that port with `show interfaces description`.

### Why this matters

Knowing which table shows which kind of port keeps you from mistaking `Et0/2` (the trunk to `SW2`) for `R1`’s link (`Et0/0`).

## Point the source back at SW1 Ethernet0/0

Remove `Ethernet0/1` as the source of session `1` and set `Ethernet0/0` instead.

On SW1:

```
configure terminal
no monitor session 1 source interface Ethernet0/1
monitor session 1 source interface Ethernet0/0
end
```

### How it works

- `no monitor session 1 source interface Ethernet0/1` stops copying `COLLECTOR`’s port.
- `monitor session 1 source interface Ethernet0/0` copies traffic in both directions on `R1`’s port to destination `Et0/3`.

### What you should see

The prompt returns to `SW1#`, and `%SYS-5-CONFIG_I` confirms the configuration change.

### Why this matters

Leaving session `1`’s destination (`Et0/3`) and all of session `2` unchanged isolates the fix to the single wrong source interface.

## Prove that it’s fixed

Check `show monitor session all` on `SW1`, then measure `LOCAL_ANALYZER`’s byte count across the same `R1` ping and compare how much it rises.

On SW1:

```
show monitor session all
```

On LOCAL_ANALYZER:

```
cat /sys/class/net/eth0/statistics/rx_bytes
```

On R1:

```
ping 10.70.100.60 size 1000 repeat 100
```

On LOCAL_ANALYZER:

```
cat /sys/class/net/eth0/statistics/rx_bytes
```

### What you should see

From `show monitor session all`:

```text
Session 1
---------
Type                     : Local Session
Source Ports             : 
    Both                 : Et0/0
Destination Ports        : Et0/3
    Encapsulation        : Native


Session 2
---------
Type                     : Remote Source Session
Source Ports             : 
    Both                 : Et1/0
Dest RSPAN VLAN          : 999
```

`LOCAL_ANALYZER` before the ping (your baseline will vary as background traffic arrives):

```text
9460
```

`R1` shows:

```text
Type escape sequence to abort.
Sending 100, 1000-byte ICMP Echos to 10.70.100.60, timeout is 2 seconds:
!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
Success rate is 100 percent (100/100), round-trip min/avg/max = 2/2/3 ms
```

`LOCAL_ANALYZER` after the ping:

```text
212260
```

Before the fix, the counter rose by only `326` bytes (`6280` to `6606`). After the fix, it jumps by `202,800` bytes (`9460` to `212260`)—more than 600 times as much.

### Why this matters

Comparing the byte increase before and after the fix proves `LOCAL_ANALYZER` now receives the actual `R1` traffic instead of stray background frames.
