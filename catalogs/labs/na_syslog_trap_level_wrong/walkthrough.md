# “Our log server only gets the most serious alerts”

## See the problem

Read R1’s logging status and search its running configuration for the `logging trap` line.

On R1:

```
show logging
show running-config | include logging trap
```

### How it works

(`show logging` is explained in “The log server shows nothing from this router”, and severity levels `0`–`7`, facilities, and `logging trap` in “We had an outage, but the log server missed it”.)

- In `show logging`, the line under `Logging to` says `link down` when the router has not sent messages to that server yet (or the trap filter is blocking them), and `link up` once it sends.
- Severity `0` (`emergencies`) is the highest urgency, so `logging trap emergencies` drops levels `1` through `7`—including everyday change and link messages (`5` and `6`).

### What you should see

From `show logging` (keeping only the key lines; inactive discriminator lines, console/monitor/buffer lines, and the long `Log Buffer` list are left out):

```text
Syslog logging: enabled (0 messages dropped, 2 messages rate-limited, 0 flushes, 0 overruns, xml disabled, filtering disabled)
    Trap logging: level emergencies, 145 message lines logged
        Logging to 10.70.100.50  (udp port 514, audit disabled,
              link down),
              0 message lines logged, 
        Logging Source-Interface:       VRF Name:
        Ethernet0/2                     
```

From `show running-config | include logging trap`:

```text
logging trap emergencies
```

- R1 is already pointed at the right server (`10.70.100.50`).
- `Trap logging` is set to `level emergencies`, and `0 message lines logged` have been sent to `10.70.100.50` (`link down`).

### Why this matters

Even though the server address is right, `emergencies` blocks all normal operational events. You have found the cause.

## Set the trap level back to informational

Raise the allowed detail to `informational` (level `6`), so R1 sends levels `0` through `6` and holds back only `7` (`debugging`). Then wait about 10 seconds.

On R1:

```
configure terminal
logging trap informational
end
<!-- wait 10 -->
```

### What you should see

The prompt returns to `R1#`. Wait about 10 seconds before checking `show logging`.

### Why this matters

`informational` captures warnings, errors, link changes, and configuration changes without flooding the collector with debugging output.

## Prove that it’s fixed

Check `show logging` on R1 again.

On R1:

```
show logging
```

### What you should see

Right after the change, R1 logs the configuration change (`%SYS-5-CONFIG_I`) and that logging started (`%SYS-6-LOGGINGHOST_STARTSTOP`):

```text
*Dec 31 07:33:38.111: %SYS-5-CONFIG_I: Configured from console by console
*Dec 31 07:33:39.111: %SYS-6-LOGGINGHOST_STARTSTOP: Logging to host 10.70.100.50 port 514 started - CLI initiated
```

From `show logging` (keeping only the key lines; inactive discriminator lines, console/monitor/buffer lines, and the long `Log Buffer` list are left out):

```text
Syslog logging: enabled (0 messages dropped, 2 messages rate-limited, 0 flushes, 0 overruns, xml disabled, filtering disabled)
    Trap logging: level informational, 147 message lines logged
        Logging to 10.70.100.50  (udp port 514, audit disabled,
              link up),
              1 message lines logged, 
        Logging Source-Interface:       VRF Name:
        Ethernet0/2                     
```

- `Trap logging` now says `level informational`.
- The destination status changed from `link down` to `link up`, and the sent counter rose from `0` to `1`.

### Why this matters

Changing only `logging trap` allowed a level-`6` operational message to be sent to `10.70.100.50`, proving that the restrictive trap level was the fault.
