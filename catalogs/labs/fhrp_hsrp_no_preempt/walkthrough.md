# “After the outage, the backup stays in charge”

## Reproduce the outage

Shut down `Vlan10` on `DIST1` so that `DIST2` takes over the Active role for VLAN `10`, then bring `Vlan10` back up.

On DIST1:

```
configure terminal
interface Vlan10
shutdown
end
<!-- wait 15 -->
configure terminal
interface Vlan10
no shutdown
end
<!-- wait 30 -->
```

### What you should see

The prompt returns to `DIST1#` after each block. Once `Vlan10` is back up, `DIST1` stays in `Standby` for group `10`, which is the fault you are about to fix.

## Compare the two gateway switches

Now check which switch is Active for each group.

On DIST1:

```
show standby brief
```

On DIST2:

```
show standby brief
```

### How it works

(HSRP, active and standby roles, priorities, and preemption are explained in the lesson *How two routers share one gateway*.)

- `show standby brief` lists one line per HSRP group on each interface.
- `Grp` is the HSRP group number, `Pri` is the priority (higher wins), and `P` appears only if preemption is turned on.
- `State` shows this switch's role (`Active` or `Standby`), and `Active` / `Standby` show which IP holds each role (`local` means this switch). `Virtual IP` is the shared gateway address hosts use.

### What you should see

After `Vlan10` had come back up on `DIST1`, this HSRP message appeared by itself (earlier config and link-up lines are omitted):

```text
*Dec 31 07:08:09.450: %HSRP-5-STATECHANGE: Vlan10 Grp 10 state Speak -> Standby
```

Then `show standby brief` on `DIST1` shows:

```text
                     P indicates configured to preempt.
                     |
Interface   Grp  Pri P State   Active          Standby         Virtual IP
Vl10        10   110   Standby 10.10.10.3      local           10.10.10.1
Vl20        20   90  P Standby 10.10.20.3      local           10.10.20.1
```

And on `DIST2`:

```text
                     P indicates configured to preempt.
                     |
Interface   Grp  Pri P State   Active          Standby         Virtual IP
Vl10        10   90  P Active  local           10.10.10.2      10.10.10.1
Vl20        20   110 P Active  local           10.10.20.2      10.10.20.1
```

Group `20` is healthy: `DIST2` has the higher priority (`110`) and is `Active`. On group `10`, `DIST1` has the higher priority (`110` vs `90`), yet it is stuck in `Standby`—and there is no `P` next to `110`.

### Why this matters

The missing `P` shows right away that `DIST1` is not allowed to take the Active role back for VLAN `10`.

## Find the preempt setting

Compare `Vlan10`'s running configuration on `DIST2` and `DIST1`.

On DIST2:

```
show running-config interface Vlan10
```

On DIST1:

```
show running-config interface Vlan10
```

### What you should see

`DIST2` shows:

```text
interface Vlan10
 ip address 10.10.10.3 255.255.255.0
 standby 10 ip 10.10.10.1
 standby 10 priority 90
 standby 10 preempt
 ip ospf 10 area 0
end
```

And on `DIST1`:

```text
interface Vlan10
 ip address 10.10.10.2 255.255.255.0
 standby 10 ip 10.10.10.1
 standby 10 priority 110
 ip ospf 10 area 0
end
```

`DIST2` has `standby 10 preempt`, while `DIST1` is missing that line.

### Why this matters

Without `standby 10 preempt`, a higher priority only helps during an initial election—once `DIST2` is `Active`, `DIST1` leaves it in charge when it recovers.

## Turn preempt on for DIST1

Enable preemption for HSRP group `10` on `DIST1`'s `Vlan10`.

On DIST1:

```
configure terminal
interface Vlan10
standby 10 preempt
end
<!-- wait 30 -->
```

### How it works

- `standby 10 preempt` tells `DIST1` it may take over as `Active` for group `10` whenever its priority is higher than the current `Active` switch.

Wait about 30 seconds after returning to `DIST1#`.

### What you should see

The prompt returns to `DIST1#`.

### Why this matters

One line fixes group `10` on `DIST1` without disturbing group `20` or `DIST2`.

## Prove that it’s fixed

Check `show standby brief` on `DIST1`.

On DIST1:

```
show standby brief
```

### What you should see

These messages appeared by themselves on `DIST1`:

```text
*Dec 31 07:08:28.634: %SYS-5-CONFIG_I: Configured from console by console
*Dec 31 07:08:28.959: %HSRP-5-STATECHANGE: Vlan10 Grp 10 state Standby -> Active
```

And `show standby brief` now shows:

```text
                     P indicates configured to preempt.
                     |
Interface   Grp  Pri P State   Active          Standby         Virtual IP
Vl10        10   110 P Active  local           10.10.10.3      10.10.10.1
Vl20        20   90  P Standby 10.10.20.3      local           10.10.20.1
```

Group `10` now has `P` and is `Active` on `DIST1`, while group `20` stays healthy with `DIST1` as `Standby` (`DIST2` remains `Active`).

### Why this matters

`DIST1` immediately took back VLAN `10` and will do the same after any future recovery.
