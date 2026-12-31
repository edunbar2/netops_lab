# “My PC can’t reach its default gateway”

## Test the gateway from PC1

Start by pinging VLAN 10’s shared gateway address (`10.10.10.1`) from `PC1`.

On PC1:

```
ping -c 4 10.10.10.1
```

### What you should see

```text
PING 10.10.10.1 (10.10.10.1): 56 data bytes
64 bytes from 10.10.10.1: seq=1 ttl=255 time=2.779 ms
64 bytes from 10.10.10.1: seq=2 ttl=255 time=2.746 ms
64 bytes from 10.10.10.1: seq=3 ttl=255 time=2.494 ms

--- 10.10.10.1 ping statistics ---
4 packets transmitted, 3 packets received, 25% packet loss
round-trip min/avg/max = 2.494/2.673/2.779 ms
```

The ping actually works: `seq=1`, `seq=2`, and `seq=3` come back from `10.10.10.1` (`25%` loss happens when only the first packet drops while devices learn each other’s hardware addresses, as in “My PC can’t reach its gateway at all”). `PC1` can reach its gateway right now, so a healthy ping does not mean failover is working.

### Why this matters

Even when the active switch answers today, a fault on the backup switch stays hidden until you inspect HSRP itself—or until the primary switch fails.

## Compare the two distribution switches

Check the HSRP status on both `DIST1` and `DIST2`.

On DIST1:

```
show standby brief
```

On DIST2:

```
show standby brief
```

### How it works

(HSRP is explained in the lesson *How two routers share one gateway*, and `show standby brief` and its columns in “After the outage, the backup stays in charge”.)

- When two switches disagree on the virtual IP for the same group, they do not form an Active/Standby pair. Both become `Active` and list `unknown` under `Standby`.

### What you should see

`DIST1` shows:

```text
                     P indicates configured to preempt.
                     |
Interface   Grp  Pri P State   Active          Standby         Virtual IP
Vl10        10   110 P Active  local           unknown         10.10.10.1
Vl20        20   90  P Standby 10.10.20.3      local           10.10.20.1
```

`DIST2` shows:

```text
                     P indicates configured to preempt.
                     |
Interface   Grp  Pri P State   Active          Standby         Virtual IP
Vl10        10   90  P Active  local           unknown         10.10.10.254
Vl20        20   110 P Active  local           10.10.20.2      10.10.20.1
```

- Group `20` is healthy: `DIST2` is `Active`, `DIST1` is `Standby`, and both agree on `10.10.20.1`.
- Group `10` is split: both switches show `Active` with `Standby` as `unknown`. `DIST1` uses `10.10.10.1` (the gateway `PC1` uses), while `DIST2` uses `10.10.10.254`.

### Why this matters

That explains why `PC1`’s ping worked—`DIST1` owns `10.10.10.1` today. If `DIST1` went down, `DIST2` would only answer for `10.10.10.254`, so VLAN 10 would lose its gateway.

## Fix the virtual IP on DIST2

Replace the wrong virtual IP on `DIST2`’s `Vlan10` with `10.10.10.1`. Wait about 30 seconds after returning to `DIST2#` so HSRP finishes electing its Standby switch.

On DIST2:

```
configure terminal
interface Vlan10
no standby 10 ip 10.10.10.254
standby 10 ip 10.10.10.1
end
<!-- wait 30 -->
```

### How it works

- `no standby 10 ip 10.10.10.254` removes the wrong virtual IP from group `10`.
- `standby 10 ip 10.10.10.1` sets the shared gateway address to match `DIST1`.

### What you should see

Right after `standby 10 ip 10.10.10.1`, `DIST2` logs that group `10` dropped out of `Active` (your timestamp will differ):

```text
*Dec 31 14:44:24.819: %HSRP-5-STATECHANGE: Vlan10 Grp 10 state Active -> Disabled
```

Then the prompt returns to `DIST2#`. Wait about 30 seconds before checking.

### Why this matters

Setting group `10` on `DIST2` to `10.10.10.1` leaves `DIST1` and group `20` untouched while letting the two switches pair up for VLAN 10.

## Prove that it’s fixed

Check `show standby brief` on `DIST2`, then ping the gateway from `PC1` again.

On DIST2:

```
show standby brief
```

On PC1:

```
ping -c 4 10.10.10.1
```

### What you should see

After waiting on `DIST2`, these messages appear by themselves (your timestamps will differ):

```text
*Dec 31 14:44:26.882: %SYS-5-CONFIG_I: Configured from console by console
*Dec 31 14:44:48.237: %HSRP-5-STATECHANGE: Vlan10 Grp 10 state Speak -> Standby
```

Then `show standby brief` on `DIST2` shows:

```text
                     P indicates configured to preempt.
                     |
Interface   Grp  Pri P State   Active          Standby         Virtual IP
Vl10        10   90  P Standby 10.10.10.2      local           10.10.10.1
Vl20        20   110 P Active  local           10.10.20.2      10.10.20.1
```

And `PC1` shows:

```text
PING 10.10.10.1 (10.10.10.1): 56 data bytes
64 bytes from 10.10.10.1: seq=0 ttl=255 time=4.136 ms
64 bytes from 10.10.10.1: seq=1 ttl=255 time=2.949 ms
64 bytes from 10.10.10.1: seq=2 ttl=255 time=3.153 ms
64 bytes from 10.10.10.1: seq=3 ttl=255 time=2.624 ms

--- 10.10.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.624/3.215/4.136 ms
```

`DIST2` is now `Standby` for group `10`, recognizes `10.10.10.2` (`DIST1`) as `Active`, and shares virtual IP `10.10.10.1`. All four pings from `PC1` return (`0%` loss).

### Why this matters

Both switches now agree on the same virtual IP for VLAN 10, so `DIST2` is ready to take over `10.10.10.1` if `DIST1` fails.
