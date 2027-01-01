# “No message appears when one of our links goes down”

## See the problem for yourself

Check the EEM applets registered on `DIST1` to see which syslog message `WATCH_WRONG_LINK` is waiting for.

On DIST1:

```
show event manager policy registered
```

### How it works

(What EEM, applets, syslog patterns, and actions are is explained in the lesson *When a router reacts by itself*.)

- `show event manager policy registered` lists every active EEM policy on the device:
  - `No.`, `Class`, and `Type`: the policy number, kind (`applet`), and who defined it (`user`).
  - `Event Type`: what triggers it (`syslog`).
  - `Trap`: whether an SNMP trap is sent when it runs (`Off`).
  - `Time Registered` and `Name`: when it became active and its name (`WATCH_WRONG_LINK`).
  - `pattern {...}`: the text or regular expression matched against each log message.
  - `maxrun`: the longest the applet may run, in seconds (`20.000`).
  - `action 1.0 ...`: the action it runs when triggered (here, writing a custom syslog message).

### What you should see

```text
No.  Class     Type    Event Type          Trap  Time Registered           Name
1    applet    user    syslog              Off   Thu Dec 31 17:54:25 2026  WATCH_WRONG_LINK
 pattern {Interface GigabitEthernet1/3, changed state to administratively down}
 maxrun 20.000
 action 1.0 syslog msg "ENCOR LAB: monitored uplink changed state"
```

The applet watches `GigabitEthernet1/3`, not `DIST1`’s uplink to `CORE1` (`GigabitEthernet0/0`).

### Why this matters

If the pattern names the wrong interface, the applet stays registered and never reacts when the real uplink changes state.

## Turn the uplink toward CORE1 off and on again

Shut down and re-enable `GigabitEthernet0/0`, wait about 20 seconds, and check `show logging`.

On DIST1:

```
configure terminal
interface GigabitEthernet0/0
shutdown
<!-- wait 5 -->
no shutdown
end
<!-- wait 20 -->
show logging
```

### What you should see

(`shutdown`, `no shutdown`, and `show logging` are explained in “My PC takes ages to get online after I plug in” and “The log server shows nothing from this router”.)

Right after `no shutdown`, the OSPF neighbor drops. Wait about 20 seconds after `end`; the configuration change and OSPF recovery messages appear:

```text
*Dec 31 17:56:04.468: %OSPF-5-ADJCHG: Process 10, Nbr 1.1.1.1 on GigabitEthernet0/0 from FULL to DOWN, Neighbor Down: Interface down or detached
*Dec 31 17:56:08.169: %SYS-5-CONFIG_I: Configured from console by console
*Dec 31 17:56:11.428: %OSPF-5-ADJCHG: Process 10, Nbr 1.1.1.1 on GigabitEthernet0/0 from LOADING to FULL, Loading Done
```

At the end of `show logging` (leaving out earlier startup and spanning-tree messages), those same three lines appear—with no `ENCOR LAB: monitored uplink changed state` message. Because `shutdown` and `no shutdown` ran back-to-back, no `Interface GigabitEthernet0/0, changed state to administratively down` line was logged either.

### Why this matters

You confirmed that bouncing `GigabitEthernet0/0` does not fire `WATCH_WRONG_LINK` while it watches `GigabitEthernet1/3`.

## Fix the applet so it watches the uplink toward CORE1

Replace the applet’s syslog pattern so it matches `GigabitEthernet0/0`.

On DIST1:

```
configure terminal
event manager applet WATCH_WRONG_LINK
no event syslog pattern
event syslog pattern "Interface GigabitEthernet0/0, changed state to administratively down"
end
```

### How it works

- `event manager applet WATCH_WRONG_LINK` opens the existing applet so you can edit it.
- `no event syslog pattern` removes the old trigger watching `GigabitEthernet1/3`.
- `event syslog pattern "..."` registers the new trigger watching `GigabitEthernet0/0` while keeping `action 1.0` unchanged.

### What you should see

The prompt returns to `DIST1#`.

### Why this matters

Replacing the event line changes only the monitored interface and leaves the applet name and alert action intact.

## Prove that it’s fixed

Check the registered policy, then bounce `GigabitEthernet0/0`, wait about 20 seconds, and read `show logging`.

On DIST1:

```
show event manager policy registered
configure terminal
interface GigabitEthernet0/0
shutdown
<!-- wait 5 -->
no shutdown
end
<!-- wait 20 -->
show logging
```

### What you should see

From `show event manager policy registered`:

```text
No.  Class     Type    Event Type          Trap  Time Registered           Name
1    applet    user    syslog              Off   Thu Dec 31 17:57:31 2026  WATCH_WRONG_LINK
 pattern {Interface GigabitEthernet0/0, changed state to administratively down}
 maxrun 20.000
 action 1.0 syslog msg "ENCOR LAB: monitored uplink changed state"
```

The applet is now registered with `Interface GigabitEthernet0/0, changed state to administratively down`, and `Time Registered` updated to `Thu Dec 31 17:57:31 2026`.

After bouncing `GigabitEthernet0/0` and waiting about 20 seconds, the end of `show logging` (leaving out earlier startup messages and unrelated Plug and Play notices) shows:

```text
*Dec 31 17:57:31.394: %SYS-5-CONFIG_I: Configured from console by console
*Dec 31 17:57:36.491: %OSPF-5-ADJCHG: Process 10, Nbr 1.1.1.1 on GigabitEthernet0/0 from FULL to DOWN, Neighbor Down: Interface down or detached
*Dec 31 17:57:38.733: %SYS-5-CONFIG_I: Configured from console by console
*Dec 31 17:57:43.600: %OSPF-5-ADJCHG: Process 10, Nbr 1.1.1.1 on GigabitEthernet0/0 from LOADING to FULL, Loading Done
```

Because `shutdown` and `no shutdown` ran immediately back-to-back, `DIST1` did not log `Interface GigabitEthernet0/0, changed state to administratively down`, so `ENCOR LAB: monitored uplink changed state` did not appear in `show logging` either. The registered policy output above is what confirms the applet now monitors `GigabitEthernet0/0`.

### Why this matters

Verifying `show event manager policy registered` confirms the applet now targets the right uplink (`GigabitEthernet0/0`) and keeps its custom alert message. It also shows why testing a syslog-triggered applet requires the trigger message itself to appear in the log.
