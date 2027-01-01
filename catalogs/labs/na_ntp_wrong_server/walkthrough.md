# “R1’s clock never syncs up at all”

## See the problem for yourself

Check `R1`’s NTP status and associations to see why it has no reachable time server and stays at stratum `16` with no reference clock.

On R1:

```
show ntp status
show ntp associations
```

### How it works

- `show ntp status` reports whether the clock is synchronized, its stratum (`16` means unsynchronized), its reference clock, uptime, `loopfilter state` (`NSET` means never set), and polling interval.
- `show ntp associations` lists configured NTP servers:
  - `address`: the server IP (`~` marks a configured peer; `*` marks `sys.peer`, the chosen time source).
  - `ref clock`: the server’s own reference source (`.INIT.` means no response has been received yet).
  - `st`: stratum of the server.
  - `when` and `poll`: seconds since the last reply (`-` means never) and seconds between queries.
  - `reach`: an octal bitmask of the last 8 attempts (`0` means no reply ever arrived).
  - `delay`, `offset`, and `disp`: measured round-trip delay, clock offset, and dispersion.

### What you should see

From `show ntp status` (uptime and dispersion will differ):

```text
Clock is unsynchronized, stratum 16, no reference clock
nominal freq is 250.0000 Hz, actual freq is 250.0000 Hz, precision is 2**10
ntp uptime is 9500 (1/100 of seconds), resolution is 4000
reference time is 00000000.00000000 (00:00:00.000 UTC Mon Jan 1 1900)
clock offset is 0.0000 msec, root delay is 0.00 msec
root dispersion is 1.44 msec, peer dispersion is 0.00 msec
loopfilter state is 'NSET' (Never set), drift is 0.000000000 s/s
system poll interval is 8, never updated.
```

From `show ntp associations`:

```text
  address         ref clock       st   when   poll reach  delay  offset   disp
 ~10.70.100.250   .INIT.          16      -     64     0  0.000   0.000 15937.
 * sys.peer, # selected, + candidate, - outlyer, x falseticker, ~ configured
```

The clock is unsynchronized at stratum `16`, and `R1`’s only configured server (`10.70.100.250`) shows `.INIT.` and `reach` `0`.

### Why this matters

`reach` `0` means `R1` has never received a single NTP reply from `10.70.100.250`.

## Look at the address R1 was told to ask

Check the NTP line in `R1`’s running configuration and ping `10.70.100.250` from `Ethernet0/2`.

On R1:

```
show running-config | include ntp
ping 10.70.100.250 source Ethernet0/2
```

### What you should see

(`| include` is explained in “Which router is this switch connected to?”, and `ping ... source` in “IPv6 ping fails when the router has no route”.)

From `show running-config | include ntp`:

```text
ntp server 10.70.100.250 source Ethernet0/2
```

From `ping 10.70.100.250 source Ethernet0/2`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.70.100.250, timeout is 2 seconds:
Packet sent with a source address of 10.70.100.1 
.....
Success rate is 0 percent (0/5)
```

All five pings fail.

### Why this matters

`R1` keeps querying only the address you configured—it will never discover another time server on its own.

## Check the time server on the same subnet

Ping `10.70.100.60` (`NTP_SERVER`) from `R1` using `Ethernet0/2`, then verify `NTP_SERVER`’s own NTP status and master configuration.

On R1:

```
ping 10.70.100.60 source Ethernet0/2
```

On NTP_SERVER:

```
show ntp status
show running-config | include ntp master
```

### How it works

- `ntp master 3` configures `NTP_SERVER` to serve time at stratum `3` using its local clock (`127.127.1.1`). (Right after startup it can still show `Clock is unsynchronized` with `loopfilter state is 'FREQ' (Drift being measured)` until it finishes settling.)

### What you should see

From `ping 10.70.100.60 source Ethernet0/2` on `R1` (times will differ):

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.70.100.60, timeout is 2 seconds:
Packet sent with a source address of 10.70.100.1 
.!!!!
Success rate is 80 percent (4/5), round-trip min/avg/max = 2/2/4 ms
```

(Losing the first packet while devices learn each other’s hardware addresses is normal.)

From `show ntp status` on `NTP_SERVER` (uptime, timestamp, and dispersion will differ):

```text
Clock is unsynchronized, stratum 3, reference is 127.127.1.1    
nominal freq is 250.0000 Hz, actual freq is 250.0000 Hz, precision is 2**10
ntp uptime is 11500 (1/100 of seconds), resolution is 4000
reference time is EEE19533.CB4397B0 (03:00:03.794 UTC Fri Jan 1 2027)
clock offset is 0.0000 msec, root delay is 0.00 msec
root dispersion is 2.22 msec, peer dispersion is 1.20 msec
loopfilter state is 'FREQ' (Drift being measured), drift is 0.000000000 s/s
system poll interval is 16, last update was 3 sec ago.
```

From `show running-config | include ntp master` on `NTP_SERVER`:

```text
ntp master 3
```

### Why this matters

`10.70.100.60` is the real stratum-3 time server reachable on `R1`’s `Ethernet0/2` subnet.

## Point R1 at the real time server

Remove the wrong NTP server address and point `R1` at `10.70.100.60`, keeping `source Ethernet0/2`, then verify the running configuration.

On R1:

```
configure terminal
no ntp server 10.70.100.250
ntp server 10.70.100.60 source Ethernet0/2
end
show running-config | include ntp
```

### How it works

Keeping `source Ethernet0/2` makes `R1` send its NTP packets with the address of its collector VLAN interface (`10.70.100.1`).

### What you should see

From `show running-config | include ntp`:

```text
ntp server 10.70.100.60 source Ethernet0/2
```

### Why this matters

`R1` now points to the reachable NTP server on the lab network while preserving its intended source interface.

## Wait for the clock to be set

Wait about 17 minutes (the recording waited 1020 seconds) before checking `show ntp associations`. As the lab hint notes, the time service needs about 15 to 17 minutes after the lab starts before a `*` appears beside the new address, and the synchronized status line can take about as long again.

### What you should see

Nothing needs to be typed during the wait; wait until enough time has passed for `R1` to poll `10.70.100.60` several times before moving on.

### Why this matters

Checking `show ntp associations` too early shows `reach` still at `0` or no `*`, even when the configuration is already right.

## Prove that R1 now takes its time from the time server

Check `show ntp associations`, `show ntp status`, and `show logging` on `R1`.

On R1:

```
show ntp associations
show ntp status
show logging
```

### What you should see

**Needs recording:** the current recording ends at `Clock is unsynchronized, stratum 4, reference is 10.70.100.60`, so it does not yet prove the fix. This proof section is a placeholder until a new recording lands with the lengthened wait (`show ntp associations`, wait 1500 seconds, then `show ntp associations`, `show ntp status`, and `show logging`) showing the `*` beside `10.70.100.60` and the synchronized status.

From the current recording (before synchronization completes):

Before `show ntp associations`, `%SYS-5-CONFIG_I` may appear by itself (timestamp will differ):

```text
*Jan  1 03:00:11.790: %SYS-5-CONFIG_I: Configured from console by console
R1#
```

From `show ntp associations` (counters and timers will differ):

```text
  address         ref clock       st   when   poll reach  delay  offset   disp
*~10.70.100.60    127.127.1.1      3     60     64     7  4.000   0.000 65.153
 * sys.peer, # selected, + candidate, - outlyer, x falseticker, ~ configured
```

The `*` beside `~10.70.100.60` marks `NTP_SERVER` as `sys.peer`, `ref clock` is `127.127.1.1`, `st` is `3`, and `reach` is `7` instead of `0`.

From `show ntp status` (uptime, timestamp, dispersion, and poll counters will differ):

```text
Clock is unsynchronized, stratum 4, reference is 10.70.100.60   
nominal freq is 250.0000 Hz, actual freq is 250.0000 Hz, precision is 2**10
ntp uptime is 102400 (1/100 of seconds), resolution is 4000
reference time is EEE198FD.D020C6D8 (03:16:13.813 UTC Fri Jan 1 2027)
clock offset is 0.0000 msec, root delay is 4.00 msec
root dispersion is 69.36 msec, peer dispersion is 65.15 msec
loopfilter state is 'FREQ' (Drift being measured), drift is 0.000000000 s/s
system poll interval is 64, last update was 61 sec ago.
```

`R1` now shows `stratum 4, reference is 10.70.100.60` (one stratum below `NTP_SERVER`’s stratum `3`) with a 2027 reference time. However, this recording does **not** yet reach `Clock is synchronized`: `show ntp status` still reports `Clock is unsynchronized` and `loopfilter state is 'FREQ' (Drift being measured)`. As the lab hint notes, the synchronized status line can take about as long again, and this recording stops before it appears.

In `show logging` (leaving out the startup interface messages; counts and timestamps will differ), syslog confirms `0 messages dropped` and logging to `10.70.100.50` is `link up` with `Logging Source-Interface: Ethernet0/2`, ending with `%SYS-5-CONFIG_I`:

```text
Syslog logging: enabled (0 messages dropped, 2 messages rate-limited, 0 flushes, 0 overruns, xml disabled, filtering disabled)
...
    Trap logging: level informational, 163 message lines logged
        Logging to 10.70.100.50  (udp port 514, audit disabled,
              link up),
              17 message lines logged, 
              0 message lines rate-limited, 
              0 message lines dropped-by-MD, 
              xml disabled, sequence number disabled
              filtering disabled
        Logging Source-Interface:       VRF Name:
        Ethernet0/2                     
...
*Jan  1 03:00:11.790: %SYS-5-CONFIG_I: Configured from console by console
```

(The intervening buffer lines in `show logging` are startup messages and OSPF/track startup events.)

### Why this matters

**Needs recording:** once re-recorded with the lengthened wait, this step proves the fix by showing `*` beside `10.70.100.60` and `Clock is synchronized`. The current recording shows only that `R1` moved from `.INIT.`, `reach` `0`, `stratum 16`, and `'NSET'` to selecting `*~10.70.100.60` with `reach` `7`, `stratum 4, reference is 10.70.100.60`, and `'FREQ'`.
