# “A tracked link fails, but the same router stays active”

## See the problem: the tracked link fails

Shut down DIST1’s tracked upstream port (`Ethernet0/2`), wait about 15 seconds, and check HSRP on both DIST1 and DIST2.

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

### What you should see

(`show standby brief` and its columns are explained in “The primary gateway stays active when its core link drops”.)

DIST1 logs that track object `10` went down, and groups `20` and `99` step down—but group `10` does not:

```text
*Dec 31 07:38:40.644: %TRACK-6-STATE: 10 interface Et0/2 line-protocol Up -> Down
*Dec 31 07:38:41.362: %HSRP-5-STATECHANGE: Ethernet0/1.20 Grp 20 state Active -> Speak
*Dec 31 07:38:41.418: %HSRP-5-STATECHANGE: Ethernet0/1.99 Grp 99 state Active -> Speak
*Dec 31 07:38:51.477: %HSRP-5-STATECHANGE: Ethernet0/1.20 Grp 20 state Speak -> Standby
*Dec 31 07:38:53.096: %HSRP-5-STATECHANGE: Ethernet0/1.99 Grp 99 state Speak -> Standby
```

(The `%SYS-5-CONFIG_I`, `%LINK-5-CHANGED`, and `%LINEPROTO-5-UPDOWN` lines between those messages are left out.)

From DIST1’s `show standby brief`:

```text
Interface   Grp  Pri P State   Active          Standby         Virtual IP
Et0/1.10    10   105 P Active  local           10.130.10.12    10.130.10.1
Et0/1.20    20   80  P Standby 10.130.20.12    local           10.130.20.1
Et0/1.99    99   80  P Standby 10.130.99.12    local           10.130.99.1
```

From DIST2’s `show standby brief`:

```text
Interface   Grp  Pri P State   Active          Standby         Virtual IP
Et0/1.10    10   100 P Standby 10.130.10.11    local           10.130.10.1
Et0/1.20    20   100 P Active  local           10.130.20.11    10.130.20.1
Et0/1.99    99   100 P Active  local           10.130.99.11    10.130.99.1
```

- Tracking itself works: `Et0/1.20` and `Et0/1.99` both dropped from `110` to `80` and handed off to DIST2 (`100`).
- `Et0/1.10` dropped only to `105`. Because `105` is still higher than DIST2’s `100`, DIST1 stays `Active` for VLAN `10`.

### Why this matters

Even though the upstream link is down and `Track 10` triggered, group `10` did not fail over. You have reproduced the symptom and narrowed it to group `10`.

## Bring the link back

Restore `Ethernet0/2` on DIST1 and wait about 15 seconds so the network returns to its normal state while you inspect the settings.

On DIST1:

```
configure terminal
interface Ethernet0/2
no shutdown
end
<!-- wait 15 -->
```

### What you should see

DIST1 logs that `Track 10` came back `Up`, and groups `20` and `99` move from `Standby` back to `Active`:

```text
*Dec 31 07:39:04.994: %TRACK-6-STATE: 10 interface Et0/2 line-protocol Down -> Up
*Dec 31 07:39:05.156: %HSRP-5-STATECHANGE: Ethernet0/1.20 Grp 20 state Standby -> Active
*Dec 31 07:39:05.204: %HSRP-5-STATECHANGE: Ethernet0/1.99 Grp 99 state Standby -> Active
```

### Why this matters

You should only leave an upstream link shut down while actively testing failover.

## Look at the priority settings

Check the detailed HSRP status and running configuration for `Ethernet0/1.10` on DIST1.

On DIST1:

```
show standby Ethernet0/1.10
show running-config | section Ethernet0/1.10
```

### How it works

(`| section` is explained in “The new branch can’t reach head office”.)

- `show standby <interface>` prints full HSRP details for one interface, including the standby router’s priority, the configured priority, and the **decrement** (how much priority is subtracted when a tracked object goes `Down`).

### What you should see

From `show standby Ethernet0/1.10`:

```text
Ethernet0/1.10 - Group 10
  State is Active
    2 state changes, last state change 00:04:27
  Virtual IP address is 10.130.10.1
  Active virtual MAC address is 0000.0c07.ac0a (MAC In Use)
    Local virtual MAC address is 0000.0c07.ac0a (v1 default)
  Hello time 3 sec, hold time 10 sec
    Next hello sent in 1.328 secs
  Preemption enabled
  Active router is local
  Standby router is 10.130.10.12, priority 100 (expires in 10.064 sec)
  Priority 110 (configured 110)
    Track object 10 state Up decrement 5
  Group name is "hsrp-Et0/1.10-10" (default)
  FLAGS: 1/1
```

From `show running-config | section Ethernet0/1.10`:

```text
interface Ethernet0/1.10
 description VLAN 10 gateway
 encapsulation dot1Q 10
 ip address 10.130.10.11 255.255.255.0
 ip helper-address 10.130.99.50
 standby 10 ip 10.130.10.1
 standby 10 priority 110
 standby 10 preempt
 standby 10 track 10 decrement 5
 passive-interface Ethernet0/1.10
```

- DIST1’s configured priority is `110`, and DIST2’s priority is `100`.
- `Track object 10` subtracts only `5` (`110 - 5 = 105`), which is still greater than `100`.

### Why this matters

To trigger failover, the decrement must be at least `11` (`110 - 11 = 99 < 100`). Groups `20` and `99` end at `80` after the failure, so they use a decrement of `30`. You have found the cause.

## Let the priority fall more when the link fails

Replace the decrement of `5` on `Ethernet0/1.10` with `30` to match the other groups.

On DIST1:

```
configure terminal
interface Ethernet0/1.10
no standby 10 track 10 decrement 5
standby 10 track 10 decrement 30
end
```

### How it works

- `standby <group> track <object> decrement <value>` sets how many points to subtract from the group’s priority when the tracked object goes `Down`.
- Remove the old `decrement 5` line first, then enter `decrement 30`.

### What you should see

The prompt moves to `DIST1(config-subif)#` and returns to `DIST1#` after `end`. A `%SYS-5-CONFIG_I` message may follow.

### Why this matters

Now `110 - 30 = 80`, which drops cleanly below DIST2’s priority of `100` and matches groups `20` and `99`.

## Prove that it’s fixed: fail the link again

Shut down `Ethernet0/2` again, wait about 15 seconds, and check both switches. Then restore `Ethernet0/2` and wait about 15 seconds.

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

Then bring `Ethernet0/2` back up on DIST1 and wait about 15 seconds.

On DIST1:

```
configure terminal
interface Ethernet0/2
no shutdown
end
<!-- wait 15 -->
```

### What you should see

Group `10` now steps down on DIST1 along with `20` and `99`:

```text
*Dec 31 07:39:31.207: %TRACK-6-STATE: 10 interface Et0/2 line-protocol Up -> Down
*Dec 31 07:39:32.085: %HSRP-5-STATECHANGE: Ethernet0/1.10 Grp 10 state Active -> Speak
*Dec 31 07:39:43.923: %HSRP-5-STATECHANGE: Ethernet0/1.10 Grp 10 state Speak -> Standby
```

(Messages for groups `20` and `99`, `%SYS-5-CONFIG_I`, `%LINK-5-CHANGED`, and `%LINEPROTO-5-UPDOWN` are left out.)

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
*Dec 31 07:39:52.413: %TRACK-6-STATE: 10 interface Et0/2 line-protocol Down -> Up
```

All three groups now fail over to DIST2 when `Ethernet0/2` goes down, and `Ethernet0/2` is back up.

### Why this matters

Only changing the decrement made group `10` fail over, which proves that the small decrement was the fault.
