# “Routine link and routing logs never reach our collector”

## See the trap level

Check `BR1`’s syslog settings and recent buffered messages.

On BR1:

```
show logging
```

### What you should see

(`show logging` is explained in “The log server shows nothing from this router”; severity levels `0`–`7`, facilities, and `logging trap` are explained in “We had an outage, but the log server missed it”.)

Keeping only the key lines (inactive discriminator lines, console/monitor/buffer lines, and the long `Log Buffer` list are left out):

```text
Syslog logging: enabled (0 messages dropped, 2 messages rate-limited, 0 flushes, 0 overruns, xml disabled, filtering disabled)
    Trap logging: level critical, 146 message lines logged
        Logging to 10.160.99.50  (udp port 514, audit disabled,
              link up),
              0 message lines logged, 
        Logging Source-Interface:       VRF Name:
        Ethernet0/0                     
```

In the `Log Buffer` below that header, `BR1` recorded interface and OSPF events like these:

```text
*Dec 31 17:25:20.746: %LINK-3-UPDOWN: Interface Ethernet0/0, changed state to up
*Dec 31 17:25:21.746: %LINEPROTO-5-UPDOWN: Line protocol on Interface Ethernet0/0, changed state to up
*Dec 31 17:26:01.751: %OSPF-5-ADJCHG: Process 10, Nbr 2.2.2.2 on Ethernet0/0 from LOADING to FULL, Loading Done
```

- `BR1` already sends to `10.160.99.50` over UDP port `514`, using `Ethernet0/0` as its source interface.
- `Trap logging` is set to `level critical` (severity `2`), so `BR1` only sends levels `0`, `1`, and `2`. That is why `0 message lines logged` were sent to `10.160.99.50` even though `%LINK-3-UPDOWN` (`3`), `%LINEPROTO-5-UPDOWN` (`5`), and `%OSPF-5-ADJCHG` (`5`) are all in the local buffer.

### Why this matters

A trap level of `critical` suppresses link-state and routing events before they ever leave `BR1`.

## Lower the trap level to warnings

Set `logging trap warnings` on `BR1` so it allows more than just critical alerts.

On BR1:

```
configure terminal
logging trap warnings
end
```

### How it works

- `warnings` is severity level `4`, so `logging trap warnings` sends levels `0` through `4` (including `%LINK-3-UPDOWN` at level `3`, plus warnings at level `4`).
- Levels `5` (`notifications`), `6` (`informational`), and `7` (`debugging`) are still filtered out unless you set a higher level number such as `notifications` or `informational`.

### What you should see

The prompt returns to `BR1#`.

### Why this matters

Lowering `logging trap` from `critical` (`2`) to `warnings` (`4`) lets error (`3`) and warning (`4`) messages—including `%LINK-3-UPDOWN`—through to the collector.

## Prove that it’s fixed

Check `show logging` on `BR1` again.

On BR1:

```
show logging
```

### What you should see

Keeping only the key lines:

```text
Syslog logging: enabled (0 messages dropped, 2 messages rate-limited, 0 flushes, 0 overruns, xml disabled, filtering disabled)
    Trap logging: level warnings, 146 message lines logged
        Logging to 10.160.99.50  (udp port 514, audit disabled,
              link up),
              0 message lines logged, 
        Logging Source-Interface:       VRF Name:
        Ethernet0/0                     
```

At the end of the `Log Buffer`, the configuration-change line appears:

```text
*Dec 31 17:27:21.164: %SYS-5-CONFIG_I: Configured from console by console
```

- `Trap logging` now says `level warnings`, while `Logging to 10.160.99.50` and `Ethernet0/0` remain intact.
- Notice that `0 message lines logged` did **not** increase after `%SYS-5-CONFIG_I`: that message is severity `5` (`notifications`), and `warnings` only sends `0`–`4`. To forward `%OSPF-5-ADJCHG`, `%LINEPROTO-5-UPDOWN`, and `%SYS-5-CONFIG_I` (all level `5`) in a real network, you need `logging trap notifications` or `logging trap informational`.

### Why this matters

Checking both the trap level and the severity numbers inside real log messages confirms what `BR1` will send—and keeps you from accidentally filtering out level-`5` OSPF and line-protocol events.
