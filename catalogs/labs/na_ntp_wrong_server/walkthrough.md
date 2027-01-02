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

From `show ntp status`:

```text
Clock is unsynchronized, stratum 16, no reference clock
...
loopfilter state is 'NSET' (Never set), drift is 0.000000000 s/s
```

From `show ntp associations`:

```text
  address         ref clock       st   when   poll reach  delay  offset   disp
 ~10.70.100.250   .INIT.          16      -     64     0  0.000   0.000 15937.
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

(`| include` is explained in “Which router is this switch connected to?”. Adding `source Ethernet0/2` sends the ping from that interface’s address.)

From `show running-config | include ntp`:

```text
ntp server 10.70.100.250 source Ethernet0/2
```

From `ping 10.70.100.250 source Ethernet0/2`:

```text
...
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
...
Packet sent with a source address of 10.70.100.1 
.!!!!
Success rate is 80 percent (4/5), round-trip min/avg/max = 2/2/4 ms
```

(Losing the first packet while devices learn each other’s hardware addresses is normal.)

From `show ntp status` on `NTP_SERVER`:

```text
Clock is unsynchronized, stratum 3, reference is 127.127.1.1    
...
loopfilter state is 'FREQ' (Drift being measured), drift is 0.000000000 s/s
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
show ntp associations
```

### How it works

Keeping `source Ethernet0/2` makes `R1` send its NTP packets with the address of its collector VLAN interface (`10.70.100.1`).

### What you should see

From `show running-config | include ntp`:

```text
ntp server 10.70.100.60 source Ethernet0/2
```

From `show ntp associations`:

```text
  address         ref clock       st   when   poll reach  delay  offset   disp
 ~10.70.100.60    .INIT.          16      0     64     0  0.000   0.000 15937.
```

The new address is listed and the old one is gone. `.INIT.` and `reach` `0` are normal this soon after the change. A `%SYS-5-CONFIG_I` log message may also land in the middle of your output. It only says that the configuration was changed.

### Why this matters

`R1` now points to the reachable NTP server on the lab network while preserving its intended source interface. The fix is done, and **Check My Work** passes now.

Setting the clock takes longer: the `*` can need about 15 minutes after the lab starts to appear. You can finish the lab here, or do the last step to watch it happen.

## Optional: watch R1 set its clock

You don’t need this step to finish the lab. A real time source isn’t trusted at once. Here, wait until about 17 minutes after the lab started, then check `show ntp associations`, `show ntp status`, and `show logging` on `R1`. Checking sooner can show `reach` at `0` or no `*`, even though your configuration is right.

On R1:

```
show ntp associations
show ntp status
show logging
```

### What you should see

Before `show ntp associations`, `%SYS-5-CONFIG_I` may appear by itself (timestamp will differ):

```text
*Jan  1 03:00:11.790: %SYS-5-CONFIG_I: Configured from console by console
```

From `show ntp associations` (counters and timers will differ):

```text
  address         ref clock       st   when   poll reach  delay  offset   disp
*~10.70.100.60    127.127.1.1      3     60     64     7  4.000   0.000 65.153
```

The `*` beside `~10.70.100.60` marks `NTP_SERVER` as `sys.peer`, `ref clock` is `127.127.1.1`, `st` is `3`, and `reach` is `7` instead of `0`.

From `show ntp status` (timestamp will differ):

```text
Clock is unsynchronized, stratum 4, reference is 10.70.100.60   
...
reference time is EEE198FD.D020C6D8 (03:16:13.813 UTC Fri Jan 1 2027)
...
loopfilter state is 'FREQ' (Drift being measured), drift is 0.000000000 s/s
```

`R1` now shows `stratum 4, reference is 10.70.100.60` (one stratum below `NTP_SERVER`’s stratum `3`) with a 2027 reference time. The first words of the status line depend on how long `R1` has had to settle. Yours may read `Clock is synchronized`, or it may still read `Clock is unsynchronized` with `loopfilter state is 'FREQ' (Drift being measured)`, as in the block above. Both are fine here. The status line can stay unsynchronized for a while after the `*` appears, so look for the `*` beside `10.70.100.60` in `show ntp associations` as the proof.

In `show logging` (leaving out the startup interface messages; timestamps will differ), syslog confirms `0 messages dropped` and logging to `10.70.100.50` is `link up` with `Logging Source-Interface: Ethernet0/2`, ending with `%SYS-5-CONFIG_I`:

```text
Syslog logging: enabled (0 messages dropped, 2 messages rate-limited, 0 flushes, 0 overruns, xml disabled, filtering disabled)
...
        Logging to 10.70.100.50  (udp port 514, audit disabled,
              link up),
...
        Logging Source-Interface:       VRF Name:
        Ethernet0/2                     
...
*Jan  1 03:00:11.790: %SYS-5-CONFIG_I: Configured from console by console
```

(The intervening buffer lines in `show logging` are startup messages and OSPF/track startup events.)

### Why this matters

The `*` beside `10.70.100.60` in `show ntp associations` (`*~10.70.100.60`, `ref clock` `127.127.1.1`, `st` `3`, `reach` `7`) is the proof that `R1` moved off `.INIT.`, `reach` `0`, `stratum 16`, and `'NSET'` and chose `10.70.100.60` as its time source (`sys.peer`). The clock then synchronizes to it, which can show in `show ntp status` straight away or a while later.
