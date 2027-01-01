# “COLLECTOR never sees any of R1’s messages”

## See the problem

Check which `logging host` line is in R1’s running configuration, then read R1’s logging status.

On R1:

```
show running-config | include logging host
show logging
```

### How it works

(`show logging`, `logging host`, and syslog are explained in “The log server shows nothing from this router”, and `| include` in “Which router is this switch connected to?”.)

- `Logging Source-Interface` in `show logging` tells you which router interface sends the syslog packets (`Ethernet0/2` here).
- The counter under `Logging to` tracks how many message lines were sent to that specific destination address. When you switch to a new server, that counter starts again at zero.

### What you should see

From `show running-config | include logging host`:

```text
logging host 10.70.100.250
```

From `show logging` (keeping only the key lines; inactive discriminator lines, console/monitor/buffer lines, and the long `Log Buffer` list are left out):

```text
Syslog logging: enabled (0 messages dropped, 2 messages rate-limited, 0 flushes, 0 overruns, xml disabled, filtering disabled)
    Trap logging: level informational, 162 message lines logged
        Logging to 10.70.100.250  (udp port 514, audit disabled,
              link up),
              16 message lines logged, 
        Logging Source-Interface:       VRF Name:
        Ethernet0/2                     
```

R1 is sending logs to `10.70.100.250` on UDP port `514`, and has already sent `16` message lines there.

### Why this matters

Because syslog uses UDP without waiting for a reply, R1 never reports an error even if nothing is listening at `10.70.100.250`.

## Check the collector’s address

Display the IP addresses on COLLECTOR to compare them with R1’s `logging host` line.

On COLLECTOR:

```
ip addr
```

### How it works

- `ip addr` (short for `ip addr show`, explained in “I can print, but no websites open”) lists every network interface on the host along with its IP address.

### What you should see

Keeping only the `eth0` line (the loopback, link-layer, lifetime, and IPv6 lines are left out):

```text
2921: eth0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UNKNOWN qlen 1000
    inet 10.70.100.50/24 scope global eth0
```

COLLECTOR’s address is `10.70.100.50`, not `10.70.100.250`.

### Why this matters

You have found the cause: R1 is sending its log messages to the wrong host address.

## Check the collector subnet is reachable

Ping COLLECTOR from R1 before changing the logging configuration.

On R1:

```
ping 10.70.100.50
```

### What you should see

```text
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 2/2/3 ms
```

All five pings succeed, so routing to `10.70.100.50` works.

### Why this matters

Confirming reachability rules out a routing or interface fault between R1 and COLLECTOR.

## Point the logs at the collector

Remove the wrong `logging host` entry and add `10.70.100.50`. Then wait about 30 seconds before verifying.

On R1:

```
configure terminal
no logging host 10.70.100.250
logging host 10.70.100.50
end
<!-- wait 30 -->
```

### What you should see

Right after `end`, R1 logs that it started sending messages to `10.70.100.50`:

```text
*Dec 31 07:30:56.549: %SYS-6-LOGGINGHOST_STARTSTOP: Logging to host 10.70.100.50 port 514 started - CLI initiated
```

Wait about 30 seconds before checking `show logging`.

### Why this matters

Removing `10.70.100.250` stops R1 from sending copies to the wrong address, and adding `10.70.100.50` directs logs to COLLECTOR.

## Prove that it’s fixed

Check `show logging` on R1 to confirm the new destination and its message counter.

On R1:

```
show logging
```

### What you should see

Keeping only the key lines (inactive discriminator lines, console/monitor/buffer lines, and the long `Log Buffer` list are left out):

```text
Syslog logging: enabled (0 messages dropped, 2 messages rate-limited, 0 flushes, 0 overruns, xml disabled, filtering disabled)
    Trap logging: level informational, 166 message lines logged
        Logging to 10.70.100.50  (udp port 514, audit disabled,
              link up),
              4 message lines logged, 
        Logging Source-Interface:       VRF Name:
        Ethernet0/2                     
```

- `Logging to` now lists only `10.70.100.50` on UDP port `514`, with `link up`.
- The counter for `10.70.100.50` shows `4 message lines logged` (the stop/start and config-change events recorded right after the fix).

### Why this matters

R1 is now targeting COLLECTOR’s real address (`10.70.100.50`) and actively counting messages sent to it.
