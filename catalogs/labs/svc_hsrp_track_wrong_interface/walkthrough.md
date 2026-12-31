# “The primary gateway stays active when its core link drops”

## See the current gateway state

Start by testing the virtual gateway from USER_PC, then check which router currently holds the active HSRP role and what track object `10` watches on DIST1.

On USER_PC:

```
ping -c 4 10.130.10.1
```

On DIST1:

```
show standby brief
show track 10
```

### How it works

(`ping` and `-c` are explained in “I can print, but no websites open”.)

- **HSRP** (Hot Standby Router Protocol) lets two routers share one virtual gateway IP address. One router is `Active` (it forwards traffic) and the other is `Standby` (ready to take over).
- `show standby brief` lists one row per HSRP group:
  - `Interface` is the subinterface running HSRP.
  - `Grp` is the group number.
  - `Pri` is the router’s priority. The higher priority becomes `Active`.
  - `P` means preemption is turned on, so the router with the higher priority takes over right away.
  - `State`, `Active`, and `Standby` tell you which router is handling traffic and which is waiting.
  - `Virtual IP` is the shared gateway address the PCs use.
- `show track 10` shows what track object `10` watches, whether it is `Up` or `Down`, and which HSRP groups follow it.

### What you should see

From USER_PC’s `ping`:

```text
64 bytes from 10.130.10.1: seq=0 ttl=255 time=32.043 ms
64 bytes from 10.130.10.1: seq=1 ttl=255 time=15.714 ms
64 bytes from 10.130.10.1: seq=2 ttl=255 time=392.036 ms
64 bytes from 10.130.10.1: seq=3 ttl=255 time=24.405 ms

--- 10.130.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 15.714/116.049/392.036 ms
```

From DIST1:

```text
Interface   Grp  Pri P State   Active          Standby         Virtual IP
Et0/1.10    10   110 P Active  local           10.130.10.12    10.130.10.1
Et0/1.20    20   110 P Active  local           10.130.20.12    10.130.20.1
Et0/1.99    99   110 P Active  local           10.130.99.12    10.130.99.1
```

```text
Track 10
  Interface Ethernet0/0 line-protocol
  Line protocol is Up
    1 change, last change 00:04:19
  Tracked by:
    HSRP Ethernet0/1.10 10
    HSRP Ethernet0/1.20 20
    HSRP Ethernet0/1.99 99
```

- The ping succeeds because the upstream link is up right now.
- DIST1 is `Active` with priority `110` for groups `10`, `20`, and `99`, and preemption (`P`) is enabled.
- All three groups follow `Track 10`, which is currently watching `Ethernet0/0`.

### Why this matters

Everything looks healthy while all links are up. You now know which track object HSRP uses (`10`) and which port it watches (`Ethernet0/0`).

## Make the upstream link fail and see what DIST1 does

Shut down DIST1’s upstream link (`Ethernet0/2`), wait about 15 seconds, and check whether DIST1 drops its priority and steps down. Then bring `Ethernet0/2` back up and wait another 15 seconds.

On DIST1:

```
configure terminal
interface Ethernet0/2
shutdown
end
<!-- wait 15 -->
```

After waiting about 15 seconds, check the HSRP state.

On DIST1:

```
show standby brief
```

Now restore the port and wait about 15 seconds.

On DIST1:

```
configure terminal
interface Ethernet0/2
no shutdown
end
<!-- wait 15 -->
```

### What you should see

(`configure terminal`, `interface`, `shutdown`, `no shutdown`, and `end` are explained in “I can’t reach the shared folder on the other side”.)

After shutting `Ethernet0/2`, the console reports that `Ethernet0/2` went administratively down, but `show standby brief` does not change:

```text
Interface   Grp  Pri P State   Active          Standby         Virtual IP
Et0/1.10    10   110 P Active  local           10.130.10.12    10.130.10.1
Et0/1.20    20   110 P Active  local           10.130.20.12    10.130.20.1
Et0/1.99    99   110 P Active  local           10.130.99.12    10.130.99.1
```

No `%TRACK-6-STATE` message appears. DIST1 stays `Active` at priority `110` for all three groups.

### Why this matters

You have reproduced the fault. When `Ethernet0/2` fails, HSRP does not react, so traffic would keep going to a router that lost its path to the core.

## Find which interface the track follows

Check the port descriptions on DIST1 so you can compare `Ethernet0/0` (what `Track 10` watches) with the real upstream port.

On DIST1:

```
show interfaces description
```

### How it works

- `show interfaces description` prints one line per port with its status, protocol, and the text description configured on it.

### What you should see

Leaving out unused ports (`Et0/3` through `Se9/3`, which are all `admin down`):

```text
Interface                      Status         Protocol Description
Et0/0                          up             up       to DIST2
Et0/1                          up             up       to ACCESS1 trunk
Et0/1.10                       up             up       VLAN 10 gateway
Et0/1.20                       up             up       VLAN 20 gateway
Et0/1.99                       up             up       VLAN 99 gateway
Et0/2                          up             up       upstream/core
Lo0                            up             up       DIST1 loopback
```

- `Et0/0` is the link `to DIST2`, not the core.
- `Et0/2` is `upstream/core`.

### Why this matters

`Track 10` is watching `Ethernet0/0`, so dropping `Ethernet0/2` never changes its state. You have found the cause.

## Track the upstream link instead

Point `Track 10` at `Ethernet0/2` instead of `Ethernet0/0`, then wait about 15 seconds.

On DIST1:

```
configure terminal
no track 10 interface Ethernet0/0 line-protocol
track 10 interface Ethernet0/2 line-protocol
end
<!-- wait 15 -->
```

### How it works

- `track 10 interface <port> line-protocol` tells track object `10` to go `Down` whenever that port’s line protocol goes down.
- Remove the old `Ethernet0/0` line with `no` and replace it with `Ethernet0/2`. The HSRP groups keep following track object `10`, so you do not need to change the subinterfaces.

### What you should see

The prompt moves to `DIST1(config-track)#` after the `track 10` command, then returns to `DIST1#` after `end`. A `%SYS-5-CONFIG_I` message appears shortly after.

### Why this matters

Fixing the one tracked object repairs failover for all three VLAN gateways (`10`, `20`, and `99`) at once.

## Prove that it’s fixed: fail the upstream link again

Shut down `Ethernet0/2` again, wait about 15 seconds, and check both DIST1 and DIST2. Then bring `Ethernet0/2` back up and wait about 15 seconds.

On DIST1:

```
configure terminal
interface Ethernet0/2
shutdown
end
<!-- wait 15 -->
```

After waiting about 15 seconds, check both switches.

On DIST1:

```
show standby brief
```

On DIST2:

```
show standby brief
```

Finally, restore `Ethernet0/2` on DIST1 and wait about 15 seconds.

On DIST1:

```
configure terminal
interface Ethernet0/2
no shutdown
end
<!-- wait 15 -->
```

### What you should see

Right after `shutdown`, DIST1 logs that track `10` changed state and all three HSRP groups step down from `Active` to `Speak` and then `Standby`:

```text
*Dec 31 07:37:25.915: %TRACK-6-STATE: 10 interface Et0/2 line-protocol Up -> Down
*Dec 31 07:37:26.077: %HSRP-5-STATECHANGE: Ethernet0/1.20 Grp 20 state Active -> Speak
*Dec 31 07:37:27.441: %HSRP-5-STATECHANGE: Ethernet0/1.99 Grp 99 state Active -> Speak
*Dec 31 07:37:27.867: %HSRP-5-STATECHANGE: Ethernet0/1.10 Grp 10 state Active -> Speak
*Dec 31 07:37:37.487: %HSRP-5-STATECHANGE: Ethernet0/1.20 Grp 20 state Speak -> Standby
*Dec 31 07:37:37.793: %HSRP-5-STATECHANGE: Ethernet0/1.99 Grp 99 state Speak -> Standby
*Dec 31 07:37:39.422: %HSRP-5-STATECHANGE: Ethernet0/1.10 Grp 10 state Speak -> Standby
```

(The unrelated `%SYS-5-CONFIG_I`, `%LINK-5-CHANGED`, and `%LINEPROTO-5-UPDOWN` lines between those events are left out.)

From DIST1’s `show standby brief`:

```text
Interface   Grp  Pri P State   Active          Standby         Virtual IP
Et0/1.10    10   80  P Standby 10.130.10.12    local           10.130.10.1
Et0/1.20    20   80  P Standby 10.130.20.12    local           10.130.20.1
Et0/1.99    99   80  P Standby 10.130.99.12    local           10.130.99.1
```

From DIST2’s `show standby brief`:

```text
Interface   Grp  Pri P State   Active          Standby         Virtual IP
Et0/1.10    10   100 P Active  local           10.130.10.11    10.130.10.1
Et0/1.20    20   100 P Active  local           10.130.20.11    10.130.20.1
Et0/1.99    99   100 P Active  local           10.130.99.11    10.130.99.1
```

After `no shutdown`, DIST1 logs:

```text
*Dec 31 07:37:50.529: %TRACK-6-STATE: 10 interface Et0/2 line-protocol Down -> Up
```

- When `Ethernet0/2` goes down, DIST1’s priority drops from `110` to `80` (below DIST2’s `100`), so DIST2 becomes `Active` for all three groups.
- Bringing `Ethernet0/2` back up returns `Track 10` to `Up`.

### Why this matters

Testing the exact failure proves that failover works end to end and restoring `Ethernet0/2` leaves the network healthy again.
