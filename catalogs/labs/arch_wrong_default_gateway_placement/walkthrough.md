# Which router is the default gateway for each VLAN?

## See which router is the VLAN 10 gateway

Check the detailed HSRP status for VLAN 10’s subinterface (`Ethernet0/1.10`) on both `DIST1` and `DIST2`.

On DIST1:

```
show standby Ethernet0/1.10
```

On DIST2:

```
show standby Ethernet0/1.10
```

### How it works

(HSRP priorities and preemption are explained in the lesson *How two routers share one gateway*, and `show standby <interface>` in “A tracked link fails, but the same router stays active”.)

- `(default 100)` means no priority command is configured, so the router uses HSRP’s default priority of `100`. `(configured 90)` means a priority of `90` was set explicitly.
- `(MAC In Use)` next to `Active virtual MAC address` marks the router currently answering for the shared gateway MAC (`0000.0c07.ac0a`, the HSRP `v1 default` for group `10`). `(MAC Not In Use)` marks the standby router.

### What you should see

`DIST1` shows:

```text
Ethernet0/1.10 - Group 10
  State is Standby
    4 state changes, last state change 00:00:56
  Virtual IP address is 10.100.10.1
  Active virtual MAC address is 0000.0c07.ac0a (MAC Not In Use)
    Local virtual MAC address is 0000.0c07.ac0a (v1 default)
  Hello time 3 sec, hold time 10 sec
    Next hello sent in 1.360 secs
  Preemption enabled
  Active router is 10.100.10.12, priority 100 (expires in 10.320 sec)
  Standby router is local
  Priority 90 (configured 90)
  Group name is "hsrp-Et0/1.10-10" (default)
  FLAGS: 0/1
```

`DIST2` shows:

```text
Ethernet0/1.10 - Group 10
  State is Active
    2 state changes, last state change 00:03:58
  Virtual IP address is 10.100.10.1
  Active virtual MAC address is 0000.0c07.ac0a (MAC In Use)
    Local virtual MAC address is 0000.0c07.ac0a (v1 default)
  Hello time 3 sec, hold time 10 sec
    Next hello sent in 0.672 secs
  Preemption enabled
  Active router is local
  Standby router is 10.100.10.11, priority 90 (expires in 11.072 sec)
  Priority 100 (default 100)
  Group name is "hsrp-Et0/1.10-10" (default)
  FLAGS: 1/1
```

(Your timers and state-change counts will differ.)

`DIST2` is `Active` for VLAN 10 with default priority `100`, while `DIST1` is `Standby` with configured priority `90`. Both already have preemption enabled.

### Why this matters

`DIST1` is meant to be the primary gateway for all VLANs (and the primary path to the WAN). Because its VLAN 10 priority is `90`, user traffic goes to `DIST2` first instead of following the same path as the other VLANs.

## Set DIST1’s priority for VLAN 10 so it wins

Raise `DIST1`’s HSRP priority for group `10` on `Ethernet0/1.10` to `110`. Wait about 30 seconds after returning to `DIST1#` so HSRP finishes electing the new Active router.

On DIST1:

```
configure terminal
interface Ethernet0/1.10
standby 10 priority 110
end
<!-- wait 30 -->
```

### How it works

- `standby 10 priority 110` sets group `10`’s priority on this subinterface to `110`, above `DIST2`’s default `100`.
- Because `Preemption enabled` is already on, `DIST1` takes over the `Active` role without needing a reboot or interface bounce.

### What you should see

The prompt returns to `DIST1#`. Wait about 30 seconds before you check.

### Why this matters

Raising VLAN 10’s priority on `DIST1` above `100` places its default gateway on the same distribution router as the rest of the campus design, keeping routing paths and failure domains consistent.

## Prove that it’s fixed

Check `show standby Ethernet0/1.10` on `DIST1` again.

On DIST1:

```
show standby Ethernet0/1.10
```

### What you should see

After waiting, these messages appeared by themselves on `DIST1` (your timestamps will differ):

```text
*Dec 31 17:24:45.637: %HSRP-5-STATECHANGE: Ethernet0/1.10 Grp 10 state Standby -> Active
*Dec 31 17:24:45.909: %SYS-5-CONFIG_I: Configured from console by console
```

Then `show standby Ethernet0/1.10` shows:

```text
Ethernet0/1.10 - Group 10
  State is Active
    5 state changes, last state change 00:00:31
  Virtual IP address is 10.100.10.1
  Active virtual MAC address is 0000.0c07.ac0a (MAC In Use)
    Local virtual MAC address is 0000.0c07.ac0a (v1 default)
  Hello time 3 sec, hold time 10 sec
    Next hello sent in 0.832 secs
  Preemption enabled
  Active router is local
  Standby router is 10.100.10.12, priority 100 (expires in 10.848 sec)
  Priority 110 (configured 110)
  Group name is "hsrp-Et0/1.10-10" (default)
  FLAGS: 1/1
```

(Your timers and state-change count will differ.)

`DIST1` now shows `State is Active`, `(MAC In Use)`, `Active router is local`, `Standby router is 10.100.10.12, priority 100`, and `Priority 110 (configured 110)`.

### Why this matters

`DIST1` is now the active default gateway for VLAN 10, with `DIST2` standing by at priority `100` if `DIST1` fails.
