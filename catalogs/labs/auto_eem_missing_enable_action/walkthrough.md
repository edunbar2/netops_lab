# “The routine starts, but its command returns an error”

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
64 bytes from 10.90.100.1: seq=0 ttl=255 time=1.202 ms
64 bytes from 10.90.100.1: seq=1 ttl=255 time=1.335 ms

--- 10.90.100.1 ping statistics ---
2 packets transmitted, 2 packets received, 0% packet loss
round-trip min/avg/max = 1.202/1.268/1.335 ms
```

(Your round-trip times will differ.)

Both packets come back with `0% packet loss`, so network reachability to `AUTO_R1` is fine.

### Why this matters

This rules out a link or routing fault and points you straight to the EEM applet on `AUTO_R1`.

## Find where the fault is

List the registered EEM policies on `AUTO_R1`, turn on EEM action CLI debugging, bounce `Loopback0` so the applet triggers, and inspect `show logging`.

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

(What EEM, applets, syslog patterns, and actions are is explained in the lesson *When a router reacts by itself*. `show event manager policy registered` is explained in “No message appears when one of our links goes down”, and `shutdown`, `no shutdown`, and `show logging` in “My PC takes ages to get online after I plug in” and “The log server shows nothing from this router”.)

- `debug event manager action cli` turns on debug messages showing each CLI session that an EEM applet opens: the prompt it receives (`OUT`), each command it sends (`IN`), the reply (`OUT`), and when the session closes (`cli_close`).
- Because this applet has no `syslog msg` action, you may not see the applet’s output on the console unless you turn debugging on. The `%HA_EM-6-LOG` lines that follow are debug output that you turned on, not output the applet writes for you.
- Wait about 5 seconds between `shutdown` and `no shutdown` so `AUTO_R1` logs the down event, then wait about 20 seconds after `end` before reading `show logging`.

### What you should see

At the top of `show event manager policy registered`:

```text
No.  Class     Type    Event Type          Trap  Time Registered           Name
1    applet    user    syslog              Off   Fri Jan 1 07:12:26 2027   IF_DOWN_DIAG
 pattern {LINEPROTO-5-UPDOWN}
 maxrun 20.000
 action 2.0 cli command "show running-config"
```

(Your registration timestamp will differ.) Below `IF_DOWN_DIAG`, `Client Policies` lists built-in system policies, including entry 3 for `CiscoTAC-1` (`Class` `CH`), where `pattern {Traceback}` is just the syslog text that policy watches for—not an error message:

```text
Client Policies
No.  Class     Type    Event Type          Trap  Time Registered           Name
...
3    CH        user    syslog              Off   Fri Jan 1 07:12:48 2027   CiscoTAC-1

 severity-debugging severity-normal severity-notification severity-warning severity-minor severity-major severity-critical severity-fatal severity-disaster severity-catastrophic pattern {Traceback}
 queue-priority normal maxrun 0.000
...
```

`IF_DOWN_DIAG` watches `LINEPROTO-5-UPDOWN`, but its only action is `action 2.0 cli command "show running-config"`—there is no `action 1.0 cli command "enable"` before it.

After `debug event manager action cli`:

```text
Debug EEM action cli debugging is on
```

After `shutdown` (during the 5-second wait), these messages appear by themselves (timestamps will differ):

```text
*Jan  1 07:14:11.471: %LINEPROTO-5-UPDOWN: Line protocol on Interface Loopback0, changed state to down
*Jan  1 07:14:11.472: %LINK-5-CHANGED: Interface Loopback0, changed state to administratively down
*Jan  1 07:14:11.481: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : CTL : cli_open called.
*Jan  1 07:14:11.582: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : AUTO_R1>
*Jan  1 07:14:11.582: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : IN  : AUTO_R1>show running-config
*Jan  1 07:14:11.697: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : show running-config
*Jan  1 07:14:11.697: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : ^
*Jan  1 07:14:11.698: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : % Invalid input detected at '^' marker.
*Jan  1 07:14:11.698: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : 
*Jan  1 07:14:11.698: 
AUTO_R1(config-if)#%HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : AUTO_R1>
*Jan  1 07:14:11.699: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : CTL : cli_close called.
*Jan  1 07:14:11.700: 
*Jan  1 07:14:11.701: tty is now going through its death sequence
```

After `no shutdown` and `end` (during the 20-second wait), the applet fires again on the `up` event and fails the same way:

```text
*Jan  1 07:14:16.529: %SYS-5-CONFIG_I: Configured from console by console
*Jan  1 07:14:17.598: %LINEPROTO-5-UPDOWN: Line protocol on Interface Loopback0, changed state to up
*Jan  1 07:14:17.598: %LINK-3-UPDOWN: Interface Loopback0, changed state to up
AUTO_R1#
*Jan  1 07:14:17.609: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : CTL : cli_open called.
*Jan  1 07:14:17.710: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : AUTO_R1>
*Jan  1 07:14:17.710: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : IN  : AUTO_R1>show running-config
*Jan  1 07:14:17.822: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : show running-config
*Jan  1 07:14:17.822: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : ^
*Jan  1 07:14:17.822: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : % Invalid input detected at '^' marker.
*Jan  1 07:14:17.823: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : 
*Jan  1 07:14:17.823: 
AUTO_R1#%HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : AUTO_R1>
*Jan  1 07:14:17.823: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : CTL : cli_close called.
*Jan  1 07:14:17.825: 
*Jan  1 07:14:17.825: tty is now going through its death sequence
```

In `show logging` (`Buffer logging:  level debugging, 143 messages logged`; count and timestamps will differ), leaving out earlier startup messages, the same `%HA_EM-6-LOG` debug lines appear at the end of the buffer. Remember that those lines are debug output that you turned on—not output the applet writes for you—and they confirm the applet opened at user EXEC (`AUTO_R1>`) and `show running-config` failed with `% Invalid input detected at '^' marker.`.

### Why this matters

The applet already matches `LINEPROTO-5-UPDOWN` and starts when the interface changes state, so the trigger is fine. It fails because an EEM CLI session starts at user EXEC (`AUTO_R1>`), where privileged `show` commands are rejected.

## Make the fix

Replace `action 2.0` so the applet enters privileged EXEC with `enable` as `action 1.0`, then runs `show ip interface brief` as `action 2.0`. Wait about 60 seconds after `end` before proving the fix.

On AUTO_R1:

```
configure terminal
event manager applet IF_DOWN_DIAG
no action 2.0
action 1.0 cli command "enable"
action 2.0 cli command "show ip interface brief"
end
<!-- wait 60 -->
```

### How it works

- `event manager applet IF_DOWN_DIAG` opens the existing applet.
- `no action 2.0` removes the old `show running-config` action.
- `action 1.0 cli command "enable"` moves the applet’s CLI session from user EXEC (`AUTO_R1>`) to privileged EXEC (`AUTO_R1#`).
- `action 2.0 cli command "show ip interface brief"` runs the diagnostic command after `enable`. Using `1.0` and `2.0` keeps the actions in order (`enable` first).

### What you should see

The prompt returns to `AUTO_R1#` with no errors. Wait about 60 seconds before running the next step.

### Why this matters

Adding `enable` as the first action gives the applet privileged EXEC access before it runs its diagnostic command.

## Prove that it's fixed

Confirm `AUTOMATION_WS` still reaches `AUTO_R1`, check the updated applet registration, bounce `Loopback0` with debugging still on, inspect `show logging` and `show event manager history events`, and then turn debugging off.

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

### How it works

- `show event manager history events` lists recent EEM executions with their job ID, status, timestamp, event type, and policy name.
- `undebug all` turns off active debug messages when you finish testing.

### What you should see

From `ping -c 2 10.90.100.1` on `AUTOMATION_WS` (times will differ):

```text
PING 10.90.100.1 (10.90.100.1): 56 data bytes
64 bytes from 10.90.100.1: seq=0 ttl=255 time=1.215 ms
64 bytes from 10.90.100.1: seq=1 ttl=255 time=1.313 ms

--- 10.90.100.1 ping statistics ---
2 packets transmitted, 2 packets received, 0% packet loss
round-trip min/avg/max = 1.215/1.264/1.313 ms
```

Before the next command on `AUTO_R1`, `%SYS-5-CONFIG_I` may appear by itself (timestamp will differ):

```text
*Jan  1 07:14:44.419: %SYS-5-CONFIG_I: Configured from console by console
AUTO_R1#
```

At the top of `show event manager policy registered`:

```text
No.  Class     Type    Event Type          Trap  Time Registered           Name
1    applet    user    syslog              Off   Fri Jan 1 07:12:26 2027   IF_DOWN_DIAG
 pattern {LINEPROTO-5-UPDOWN}
 maxrun 20.000
 action 1.0 cli command "enable"
 action 2.0 cli command "show ip interface brief"
```

(The `Client Policies` below still list `CiscoTAC-1` with `pattern {Traceback}`; that is the pattern the built-in `CH` policy watches for, not an error message.)

After `shutdown` (during the 5-second wait), the debug output that you turned on shows `enable` succeeding and `show ip interface brief` printing the table with `Loopback0` down:

```text
*Jan  1 07:15:52.087: %LINEPROTO-5-UPDOWN: Line protocol on Interface Loopback0, changed state to down
*Jan  1 07:15:52.088: %LINK-5-CHANGED: Interface Loopback0, changed state to administratively down
*Jan  1 07:15:52.096: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : CTL : cli_open called.
*Jan  1 07:15:52.197: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : AUTO_R1>
*Jan  1 07:15:52.197: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : IN  : AUTO_R1>enable
*Jan  1 07:15:52.308: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : AUTO_R1#
*Jan  1 07:15:52.308: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : IN  : AUTO_R1#show ip interface brief
*Jan  1 07:15:52.422: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : Interface              IP-Address      OK? Method Status                Protocol
*Jan  1 07:15:52.422: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : GigabitEthernet1       10.90.12.1      YES manual up                    up      
*Jan  1 07:15:52.423: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : GigabitEthernet2       10.90.100.1     YES manual up                    up      
*Jan  1 07:15:52.423: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : GigabitEthernet3       unassigned      YES unset  administratively down down    
*Jan  1 07:15:52.423: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : GigabitEthernet4       unassigned      YES unset  administratively down down    
*Jan  1 07:15:52.424: 
AUTO_R1(config-if)#%HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : Loopback0              10.90.1.1       YES manual administratively down down    
*Jan  1 07:15:52.424: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : AUTO_R1#
*Jan  1 07:15:52.424: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : CTL : cli_close called.
*Jan  1 07:15:52.425: 
*Jan  1 07:15:52.426: tty is now going through its death sequence
```

After `no shutdown` and `end` (during the 20-second wait), the applet runs again and prints the table with `Loopback0` back `up` / `up`:

```text
*Jan  1 07:15:57.113: %SYS-5-CONFIG_I: Configured from console by console
*Jan  1 07:15:58.197: %LINEPROTO-5-UPDOWN: Line protocol on Interface Loopback0, changed state to up
*Jan  1 07:15:58.197: %LINK-3-UPDOWN: Interface Loopback0, changed state to up
*Jan  1 07:15:58.205: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : CTL : cli_open called.
*Jan  1 07:15:58.306: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : AUTO_R1>
*Jan  1 07:15:58.306: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : IN  : AUTO_R1>enable
*Jan  1 07:15:58.423: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : AUTO_R1#
*Jan  1 07:15:58.424: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : IN  : AUTO_R1#show ip interface brief
*Jan  1 07:15:58.538: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : Interface              IP-Address      OK? Method Status                Protocol
*Jan  1 07:15:58.538: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : GigabitEthernet1       10.90.12.1      YES manual up                    up      
*Jan  1 07:15:58.539: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : GigabitEthernet2       10.90.100.1     YES manual up                    up      
*Jan  1 07:15:58.539: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : GigabitEthernet3       unassigned      YES unset  administratively down down    
*Jan  1 07:15:58.539: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : GigabitEthernet4       unassigned      YES unset  administratively down down    
*Jan  1 07:15:58.539: 
AUTO_R1#%HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : Loopback0              10.90.1.1       YES manual up                    up      
*Jan  1 07:15:58.539: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : OUT : AUTO_R1#
*Jan  1 07:15:58.540: %HA_EM-6-LOG: IF_DOWN_DIAG : DEBUG(cli_lib) : : CTL : cli_close called.
*Jan  1 07:15:58.540: 
*Jan  1 07:15:58.540: tty is now going through its death sequence
```

(Remember: these `%HA_EM-6-LOG` lines are debug output that you turned on, not output the applet writes for you. You may not see the applet’s output on the console unless debugging is on.)

In `show logging` (`Buffer logging:  level debugging, 205 messages logged`; count and timestamps will differ), leaving out earlier startup messages, those same `%HA_EM-6-LOG` lines appear at the end of the buffer.

From `show event manager history events` (job IDs and timestamps will differ):

```text
No.  Job Id Proc Status   Time of Event            Event Type        Name
1    15     Actv success  Fri Jan 1 07:14:42 2027  cli               callback: iosp_global_eem_proc 
2    16     Actv success  Fri Jan 1 07:14:43 2027  cli               callback: iosp_global_eem_proc 
3    17     Actv success  Fri Jan 1 07:14:44 2027  syslog            callback: iosp_global_eem_proc 
4    18     Actv success  Fri Jan 1 07:15:48 2027  cli               callback: iosp_global_eem_proc 
5    19     Actv success  Fri Jan 1 07:15:49 2027  cli               callback: iosp_global_eem_proc 
6    20     Actv success  Fri Jan 1 07:15:50 2027  cli               callback: iosp_global_eem_proc 
7    21     Actv success  Fri Jan 1 07:15:52 2027  syslog            applet: IF_DOWN_DIAG 
8    22     Actv success  Fri Jan 1 07:15:56 2027  cli               callback: iosp_global_eem_proc 
9    23     Actv success  Fri Jan 1 07:15:57 2027  syslog            callback: iosp_global_eem_proc 
10   24     Actv success  Fri Jan 1 07:15:58 2027  syslog            applet: IF_DOWN_DIAG 
```

The `callback: iosp_global_eem_proc` rows are normal built-in system callbacks. The `applet: IF_DOWN_DIAG` rows show `Actv success`, **but that history row alone is not enough proof**, because the applet also triggered and ran before the fix. The real proof is the debug output: before the fix, `show running-config` failed with `% Invalid input detected at '^' marker.`; after adding `enable`, `show ip interface brief` ran and printed the interface table.

From `undebug all`:

```text
All possible debugging has been turned off
```

### Why this matters

Comparing the debug output before and after the fix proves that `action 1.0 cli command "enable"` promotes the applet to `AUTO_R1#`, so `show ip interface brief` executes cleanly instead of failing at user EXEC.
