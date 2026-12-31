# “The far monitoring PC gets none of the traffic”

## See the RSPAN VLAN on SW2

Measure what arrives on `RSPAN_ANALYZER` during a large ping from `R1`, then inspect VLAN `999` and the monitor session on `SW2`.

On RSPAN_ANALYZER:

```
cat /sys/class/net/eth0/statistics/rx_bytes
```

On R1:

```
ping 10.70.100.60 size 1000 repeat 100
```

On RSPAN_ANALYZER:

```
cat /sys/class/net/eth0/statistics/rx_bytes
```

On SW2:

```
show vlan brief
show vlan remote-span
show running-config | section monitor session
```

### How it works

(RSPAN and remote-span VLANs are explained in the lesson *Copying traffic and counting it*, `show vlan brief` in “Since I moved desks, nothing works”, and `cat /sys/class/net/eth0/statistics/rx_bytes` and extended `ping` in “My monitoring PC sees almost nothing”.)

- `show vlan remote-span` lists only VLANs that have been marked with the `remote-span` keyword so switches treat them as mirror-only VLANs.

### What you should see

`RSPAN_ANALYZER` before the ping:

```text
2764
```

`R1` shows:

```text
Type escape sequence to abort.
Sending 100, 1000-byte ICMP Echos to 10.70.100.60, timeout is 2 seconds:
!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
Success rate is 100 percent (100/100), round-trip min/avg/max = 2/2/5 ms
```

`RSPAN_ANALYZER` after the ping:

```text
2764
```

The byte count did not move at all (`2764` before, `2764` after)—zero bytes arrived during the ping.

From `SW2`’s `show vlan brief` (leaving out the `default` and legacy `fddi`/`token-ring`/`fddinet`/`trnet` rows):

```text
VLAN Name                             Status    Ports
---- -------------------------------- --------- -------------------------------
100  MGMT                             active    
200  APP                              active    Et0/1, Et0/3
999  RSPAN                            active    
```

From `show vlan remote-span`:

```text
Remote SPAN VLANs
------------------------------------------------------------------------------
```

From `show running-config | section monitor session`:

```text
monitor session 2 destination interface Et0/2
monitor session 2 source remote vlan 999 
```

VLAN `999` exists on `SW2` and session `2` references it as `source remote vlan 999`, but `show vlan remote-span` is empty.

### Why this matters

A switch treats an unmarked VLAN as a normal traffic VLAN rather than an RSPAN transport VLAN, so `SW2` refuses to deliver those mirrored copies to `Et0/2`.

## Compare with SW1’s RSPAN session

Verify the sending side on `SW1` to confirm session `2` is already copying traffic into VLAN `999`.

On SW1:

```
show monitor session all
```

### What you should see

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

(`show monitor session all` is explained in “My monitoring PC sees almost nothing”.)

`SW1`’s session `2` is a `Remote Source Session` sending copies of `Et1/0` into `Dest RSPAN VLAN : 999`, so the sender side is configured.

### Why this matters

That narrows the fault to `SW2`, where VLAN `999` is missing its `remote-span` flag.

## Mark VLAN 999 as the remote-span VLAN

Enter VLAN `999` configuration mode on `SW2` and add `remote-span`.

On SW2:

```
configure terminal
vlan 999
remote-span
end
```

### How it works

- `vlan 999` enters VLAN configuration mode (`SW2(config-vlan)#`), and `remote-span` marks VLAN `999` as a dedicated RSPAN VLAN (turning off normal MAC learning on it).

### What you should see

The prompt returns to `SW2#`, and `%SYS-5-CONFIG_I` confirms the configuration change.

### Why this matters

Both switches must agree that VLAN `999` is a remote-span VLAN before mirrored traffic crosses between them and exits `Et0/2`.

## Prove that it’s fixed

Confirm VLAN `999` now appears in `show vlan remote-span`, repeat the byte-count test during the same ping, and inspect `SW2`’s monitor session.

On SW2:

```
show vlan remote-span
```

On RSPAN_ANALYZER:

```
cat /sys/class/net/eth0/statistics/rx_bytes
```

On R1:

```
ping 10.70.100.60 size 1000 repeat 100
```

On RSPAN_ANALYZER:

```
cat /sys/class/net/eth0/statistics/rx_bytes
```

On SW2:

```
show monitor session all
```

### How it works

- On the receiving switch, `show monitor session all` labels the session `Remote Destination Session`, lists `Source RSPAN VLAN`, and shows the local analyzer port under `Destination Ports`.

### What you should see

From `SW2#show vlan remote-span`:

```text
Remote SPAN VLANs
------------------------------------------------------------------------------
999
```

`RSPAN_ANALYZER` before the ping (your baseline will vary as background traffic arrives):

```text
4264
```

`R1` shows:

```text
Type escape sequence to abort.
Sending 100, 1000-byte ICMP Echos to 10.70.100.60, timeout is 2 seconds:
!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
Success rate is 100 percent (100/100), round-trip min/avg/max = 2/2/3 ms
```

`RSPAN_ANALYZER` after the ping:

```text
207064
```

The byte count jumped from `4264` to `207064`—an increase of `202,800` bytes (compared to `0` bytes before the fix).

From `SW2#show monitor session all`:

```text
Session 2
---------
Type                     : Remote Destination Session
Source RSPAN VLAN        : 999
Destination Ports        : Et0/2
    Encapsulation        : Native
```

### Why this matters

Mirrored frames from `R1`’s ping now travel through VLAN `999` and out `SW2`’s `Et0/2` straight to `RSPAN_ANALYZER`.
