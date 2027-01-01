# “The routine never starts when the link goes down and up”

## See the problem for yourself

Ping `AUTO_R1` (`10.90.100.1`) from `AUTOMATION_WS` to confirm basic reachability before checking the EEM applet.

On AUTOMATION_WS:

```
ping -c 2 10.90.100.1
```

### What you should see

(`ping` and `-c` are explained in “I can print, but no websites open”.)

```text
PING 10.90.100.1 (10.90.100.1): 56 data bytes
64 bytes from 10.90.100.1: seq=0 ttl=255 time=1.324 ms
64 bytes from 10.90.100.1: seq=1 ttl=255 time=1.372 ms

--- 10.90.100.1 ping statistics ---
2 packets transmitted, 2 packets received, 0% packet loss
round-trip min/avg/max = 1.324/1.348/1.372 ms
```

(Your round-trip times will differ.)

Both packets come back with `0% packet loss`, so `AUTOMATION_WS` reaches `AUTO_R1` normally.

### Why this matters

This confirms the problem is in the EEM applet configuration on `AUTO_R1`, not in network connectivity.

## Find where the fault is

Check the registered EEM policies on `AUTO_R1`, turn on EEM action CLI debugging, bounce `Loopback0`, and inspect `show logging`.

On AUTO_R1:

```
show event manager policy registered
debug event manager action cli
configure terminal
interface Loopback0
shutdown
<!-- wait 5 -->
no shutdown
end
<!-- wait 20 -->
show logging
```

### How it works

(What EEM, applets, syslog patterns, and actions are is explained in the lesson *When a router reacts by itself*. `show event manager policy registered` is explained in “No message appears when one of our links goes down”, `debug event manager action cli` in “The routine starts, but its command returns an error”, and `shutdown`, `no shutdown`, and `show logging` in “My PC takes ages to get online after I plug in” and “The log server shows nothing from this router”.)

- `debug event manager action cli` turns on debug output showing any CLI session the applet opens as `%HA_EM-6-LOG` lines. You may not see the applet’s output on the console unless debugging is on.
- Because `IF_DOWN_DIAG` has no `syslog msg` action, nothing writes a log line for the applet on its own—any `%HA_EM-6-LOG` lines you see after turning on debugging are debug output that you turned on, not output the applet writes for you.
- Wait about 5 seconds between `shutdown` and `no shutdown` so `AUTO_R1` logs the down event, and wait about 20 seconds after `end` before reading `show logging`.

### What you should see

At the top of `show event manager policy registered`:

```text
No.  Class     Type    Event Type          Trap  Time Registered           Name
1    applet    user    syslog              Off   Fri Jan 1 07:12:10 2027   IF_DOWN_DIAG
 pattern {WRONG-PATTERN}
 maxrun 20.000
 action 1.0 cli command "enable"
 action 2.0 cli command "show ip interface brief"
```

(Your registration timestamp will differ.) Below `IF_DOWN_DIAG`, `Client Policies` lists built-in system policies, including entry 3 for `CiscoTAC-1` (a known false positive—do not mistake `pattern {Traceback}` for an error):

```text
Client Policies
No.  Class     Type    Event Type          Trap  Time Registered           Name
...
3    CH        user    syslog              Off   Fri Jan 1 07:12:27 2027   CiscoTAC-1

 severity-debugging severity-normal severity-notification severity-warning severity-minor severity-major severity-critical severity-fatal severity-disaster severity-catastrophic pattern {Traceback}
 queue-priority normal maxrun 0.000
...
```

`IF_DOWN_DIAG` already includes `action 1.0 cli command "enable"` and `action 2.0 cli command "show ip interface brief"`, but its trigger is `pattern {WRONG-PATTERN}`.

After `debug event manager action cli`:

```text
Debug EEM action cli debugging is on
```

After `shutdown` (during the 5-second wait), only the interface messages appear (timestamps will differ):

```text
*Jan  1 07:14:01.095: %LINEPROTO-5-UPDOWN: Line protocol on Interface Loopback0, changed state to down
*Jan  1 07:14:01.096: %LINK-5-CHANGED: Interface Loopback0, changed state to administratively down
```

After `no shutdown` and `end` (during the 20-second wait), only the configuration and interface-up messages appear:

```text
*Jan  1 07:14:06.152: %SYS-5-CONFIG_I: Configured from console by console
*Jan  1 07:14:07.241: %LINEPROTO-5-UPDOWN: Line protocol on Interface Loopback0, changed state to up
AUTO_R1#
*Jan  1 07:14:07.241: %LINK-3-UPDOWN: Interface Loopback0, changed state to up
```

Even with debugging on, no `%HA_EM-6-LOG` lines appear. At the end of `show logging` (`Buffer logging:  level debugging, 103 messages logged`; count and timestamps will differ, leaving out earlier startup messages), those exact same five lines appear:

```text
*Jan  1 07:14:01.095: %LINEPROTO-5-UPDOWN: Line protocol on Interface Loopback0, changed state to down
*Jan  1 07:14:01.096: %LINK-5-CHANGED: Interface Loopback0, changed state to administratively down
*Jan  1 07:14:06.152: %SYS-5-CONFIG_I: Configured from console by console
*Jan  1 07:14:07.241: %LINEPROTO-5-UPDOWN: Line protocol on Interface Loopback0, changed state to up
*Jan  1 07:14:07.241: %LINK-3-UPDOWN: Interface Loopback0, changed state to up
```

### Why this matters

`AUTO_R1` logged `%LINEPROTO-5-UPDOWN` both times `Loopback0` changed state, but `pattern {WRONG-PATTERN}` did not match those messages, so `IF_DOWN_DIAG` never fired.

## Make the fix

Replace the wrong syslog pattern in `IF_DOWN_DIAG` with `"LINEPROTO-5-UPDOWN"`. Wait about 60 seconds after `end` before proving the fix.

On AUTO_R1:

```
configure terminal
event manager applet IF_DOWN_DIAG
no event syslog pattern
event syslog pattern "LINEPROTO-5-UPDOWN"
end
<!-- wait 60 -->
```

### How it works

(`event manager applet`, `no event syslog pattern`, and `event syslog pattern "..."` are explained in “No message appears when one of our links goes down”.)

`no event syslog pattern` removes `WRONG-PATTERN`, and `event syslog pattern "LINEPROTO-5-UPDOWN"` registers the real line-protocol event pattern while leaving `action 1.0` and `action 2.0` unchanged.

### What you should see

Expect the prompt to return to `AUTO_R1#` with no errors (not captured after `end` in the recording). Wait about 60 seconds before running the next step.

### Why this matters

Matching the actual `LINEPROTO-5-UPDOWN` message lets the applet react whenever an interface’s line protocol changes state.

## Prove that it's fixed

Verify `AUTOMATION_WS` still reaches `AUTO_R1`, inspect the updated policy, bounce `Loopback0` with debugging still on, check `show logging` and `show event manager history events`, and then turn debugging off.

On AUTOMATION_WS:

```
ping -c 2 10.90.100.1
```

On AUTO_R1:

```
show event manager policy registered
configure terminal
interface Loopback0
shutdown
<!-- wait 5 -->
no shutdown
end
<!-- wait 20 -->
show logging
show event manager history events
undebug all
```

### What you should see

(`show event manager history events` and `undebug all` are explained in “The routine starts, but its command returns an error”.)

From `ping -c 2 10.90.100.1` on `AUTOMATION_WS` (times will differ):

```text
PING 10.90.100.1 (10.90.100.1): 56 data bytes
64 bytes from 10.90.100.1: seq=0 ttl=255 time=1.296 ms
64 bytes from 10.90.100.1: seq=1 ttl=255 time=1.593 ms

--- 10.90.100.1 ping statistics ---
2 packets transmitted, 2 packets received, 0% packet loss
round-trip min/avg/max = 1.296/1.444/1.593 ms
```

Before the next command on `AUTO_R1`, `%SYS-5-CONFIG_I` may appear by itself (timestamp will differ):

```text
*Jan  1 07:14:33.059: %SYS-5-CONFIG_I: Configured from console by console
AUTO_R1#
```

At the top of `show event manager policy registered`:

```text
No.  Class     Type    Event Type          Trap  Time Registered           Name
1    applet    user    syslog              Off   Fri Jan 1 07:14:33 2027   IF_DOWN_DIAG
 pattern {LINEPROTO-5-UPDOWN}
 maxrun 20.000
 action 1.0 cli command "enable"
 action 2.0 cli command "show ip interface brief"
```

(Your timestamp will differ. The `Client Policies` below still list `CiscoTAC-1` with `pattern {Traceback}`, which is a built-in policy—a known false positive, not an error.)

After `shutdown` (during the 5-second wait), the debug output that you turned on shows `IF_DOWN_DIAG` firing, running `enable`, and printing `show ip interface brief` with `Loopback0` down:

```text
*Jan  1 07:15:40.683: %LINEPROTO-5-UPDOWN: Line protocol on Interface Loopback0, changed state to down
*Jan  1 07:15:40.683: %LINK-5-CHANGED: Interface Loopback0, changed state to administratively down
*Jan  1 07:15:40.696: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : CTL : cli_open called.
*Jan  1 07:15:40.797: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : AUTO_R1>
*Jan  1 07:15:40.798: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : IN  : AUTO_R1>enable
*Jan  1 07:15:40.910: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : AUTO_R1#
*Jan  1 07:15:40.910: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : IN  : AUTO_R1#show ip interface brief
*Jan  1 07:15:41.023: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : Interface              IP-Address      OK? Method Status                Protocol
*Jan  1 07:15:41.024: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : GigabitEthernet1       10.90.12.1      YES manual up                    up      
*Jan  1 07:15:41.024: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : GigabitEthernet2       10.90.100.1     YES manual up                    up      
*Jan  1 07:15:41.024: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : GigabitEthernet3       unassigned      YES unset  administratively down down    
*Jan  1 07:15:41.025: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : GigabitEthernet4       unassigned      YES unset  administratively down down    
*Jan  1 07:15:41.025: 
AUTO_R1(config-if)#%HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : Loopback0              10.90.1.1       YES manual administratively down down    
*Jan  1 07:15:41.026: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : AUTO_R1#
*Jan  1 07:15:41.026: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : CTL : cli_close called.
*Jan  1 07:15:41.027: 
*Jan  1 07:15:41.028: tty is now going through its death sequence
```

After `no shutdown` and `end` (during the 20-second wait), the applet fires again and prints the table with `Loopback0` back `up` / `up`:

```text
*Jan  1 07:15:45.722: %SYS-5-CONFIG_I: Configured from console by console
*Jan  1 07:15:46.810: %LINEPROTO-5-UPDOWN: Line protocol on Interface Loopback0, changed state to up
*Jan  1 07:15:46.811: %LINK-3-UPDOWN: Interface Loopback0, changed state to up
*Jan  1 07:15:46.825: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : CTL : cli_open called.
*Jan  1 07:15:46.928: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : AUTO_R1>
*Jan  1 07:15:46.928: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : IN  : AUTO_R1>enable
*Jan  1 07:15:46.939: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : AUTO_R1#
*Jan  1 07:15:46.940: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : IN  : AUTO_R1#show ip interface brief
*Jan  1 07:15:47.052: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : Interface              IP-Address      OK? Method Status                Protocol
*Jan  1 07:15:47.052: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : GigabitEthernet1       10.90.12.1      YES manual up                    up      
*Jan  1 07:15:47.052: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : GigabitEthernet2       10.90.100.1     YES manual up                    up      
*Jan  1 07:15:47.053: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : GigabitEthernet3       unassigned      YES unset  administratively down down    
*Jan  1 07:15:47.053: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : GigabitEthernet4       unassigned      YES unset  administratively down down    
*Jan  1 07:15:47.053: 
AUTO_R1#%HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : Loopback0              10.90.1.1       YES manual up                    up      
*Jan  1 07:15:47.054: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : AUTO_R1#
*Jan  1 07:15:47.054: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : CTL : cli_close called.
*Jan  1 07:15:47.055: 
*Jan  1 07:15:47.055: tty is now going through its death sequence
```

(Remember: these `%HA_EM-6-LOG` lines are debug output that you turned on, not output the applet writes for you. You may not see the applet’s output on the console unless debugging is on.)

In `show logging` (`Buffer logging:  level debugging, 165 messages logged`; count and timestamps will differ), leaving out earlier startup messages, those same `%HA_EM-6-LOG` debug lines appear at the end of the buffer.

From `show event manager history events` (job IDs and timestamps will differ):

```text
No.  Job Id Proc Status   Time of Event            Event Type        Name
1    10     Actv success  Fri Jan 1 07:14:31 2027  cli               callback: iosp_global_eem_proc 
2    11     Actv success  Fri Jan 1 07:14:32 2027  cli               callback: iosp_global_eem_proc 
3    12     Actv success  Fri Jan 1 07:14:33 2027  syslog            callback: iosp_global_eem_proc 
4    13     Actv success  Fri Jan 1 07:15:36 2027  cli               callback: iosp_global_eem_proc 
5    14     Actv success  Fri Jan 1 07:15:37 2027  cli               callback: iosp_global_eem_proc 
6    15     Actv success  Fri Jan 1 07:15:38 2027  cli               callback: iosp_global_eem_proc 
7    16     Actv success  Fri Jan 1 07:15:40 2027  syslog            applet: IF_DOWN_DIAG 
8    17     Actv success  Fri Jan 1 07:15:44 2027  cli               callback: iosp_global_eem_proc 
9    18     Actv success  Fri Jan 1 07:15:45 2027  syslog            callback: iosp_global_eem_proc 
10   19     Actv success  Fri Jan 1 07:15:46 2027  syslog            applet: IF_DOWN_DIAG 
```

The `callback: iosp_global_eem_proc` rows are normal built-in callbacks. Here the `applet: IF_DOWN_DIAG` history rows with `Actv success` **are the proof**, because nothing fired before the fix (and the applet has no syslog action, so nothing writes an applet log message on its own).

From `undebug all`:

```text
All possible debugging has been turned off
```

### Why this matters

`show event manager history events` now records `applet: IF_DOWN_DIAG` with `Actv success` on both the down and up events, proving the corrected syslog pattern triggers the applet as expected.
