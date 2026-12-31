# “The log server shows nothing from this router”

## See where EDGE sends its messages

Check EDGE’s logging status to see where it sends log messages, then check COLLECTOR’s IP address.

On EDGE:

```
show logging
```

On COLLECTOR:

```
ip addr show eth0
```

### How it works

(`ip addr show eth0` is explained in “I can print, but no websites open”.)

- **Syslog** lets routers and switches send event log messages to a central log server over UDP port `514`. The router sends them one way and does not check whether anyone is listening.
- `show logging` displays where EDGE logs messages (console, buffer, and remote syslog server) and how many lines were sent to each.
- A Cisco log message follows the pattern `%FACILITY-SEVERITY-MNEMONIC: description`:
  - `%SYS-6-LOGGINGHOST_STARTSTOP` tells you which part of the router (`SYS`) wrote the message, a severity number (`6`), and a short label (`LOGGINGHOST_STARTSTOP`), followed by plain text.

### What you should see

From EDGE’s `show logging`, keeping only the key lines (leaving out the long `Log Buffer` list and inactive sections):

```text
Syslog logging: enabled (0 messages dropped, 2 messages rate-limited, 0 flushes, 0 overruns, xml disabled, filtering disabled)
    Trap logging: level informational, 161 message lines logged
        Logging to 192.168.50.200  (udp port 514, audit disabled,
              link up),
              16 message lines logged,
```

From COLLECTOR’s `ip addr show eth0`, showing only the `inet` line:

```text
    inet 192.168.51.200/24 scope global eth0
```

EDGE is sending syslog messages to `192.168.50.200`, while COLLECTOR’s real address is `192.168.51.200`.

### Why this matters

Because syslog does not wait for a reply, EDGE happily sends logs to the wrong address without reporting an error.

## Listen on the log server

Start a tiny temporary log listener on COLLECTOR so you can catch messages sent to UDP port `514`.

On COLLECTOR:

```
timeout 60 nc -u -l -p 514 > /tmp/syslog.txt &
```

### How it works

- `nc` (netcat) is a small networking tool. With `-u -l -p 514`, it listens (`-l`) on UDP (`-u`) port `514` (`-p 514`)—acting as a simple syslog server.
- `timeout 60` stops `nc` automatically after `60` seconds.
- `> /tmp/syslog.txt` saves any received messages into the file `/tmp/syslog.txt`.
- `&` runs the command in the background so your prompt returns right away while COLLECTOR listens.

### What you should see

The command prints nothing and gives your prompt back right away. COLLECTOR is now listening for `60` seconds.

### Why this matters

Having COLLECTOR listen before you change EDGE lets you capture real syslog packets and prove the fix worked.

## Point EDGE at the log server

Remove the wrong syslog host and add COLLECTOR’s real address (`192.168.51.200`). After `end`, wait about 65 seconds so the 60-second listener finishes and closes `/tmp/syslog.txt`.

On EDGE:

```
configure terminal
no logging host 192.168.50.200
logging host 192.168.51.200
end
<!-- wait 65 -->
```

### How it works

(`no`, configuration levels, and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `no logging host 192.168.50.200` removes the wrong destination so EDGE stops sending to it.
- `logging host 192.168.51.200` sets COLLECTOR as the syslog server.

### What you should see

```text
EDGE#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE(config)#no logging host 192.168.50.200
EDGE(config)#logging host 192.168.51.200
EDGE(config)#end
*Dec 29 12:29:32.557: %SYS-6-LOGGINGHOST_STARTSTOP: Logging to host 192.168.51.200 port 514 started - CLI initiated
```

The log message confirms EDGE started sending to `192.168.51.200` on port `514` (`%SYS-5-CONFIG_I` also appears right after). Wait about 65 seconds before checking COLLECTOR.

### Why this matters

Removing the wrong address and adding `192.168.51.200` ensures logs go only to COLLECTOR.

## Prove that it's fixed

Read the captured log file on COLLECTOR, then verify EDGE’s logging status again.

On COLLECTOR:

```
cat /tmp/syslog.txt
```

On EDGE:

```
show logging
```

### How it works

- `cat /tmp/syslog.txt` prints the contents of `/tmp/syslog.txt` to your screen.

### What you should see

From `cat /tmp/syslog.txt` (all four messages arrived with no line breaks between them, followed by the shell notice that `timeout` stopped `nc`):

```text
<190>162: *Dec 29 12:29:31.556: %SYS-6-LOGGINGHOST_STARTSTOP: Logging to host 192.168.50.200 port 514 stopped - CLI initiated<190>163: *Dec 29 12:29:32.460: %SYS-6-LOGGINGHOST_STARTSTOP: Logging to host 192.168.51.200 port 0 CLI Request Triggered<190>164: *Dec 29 12:29:32.557: %SYS-6-LOGGINGHOST_STARTSTOP: Logging to host 192.168.51.200 port 514 started - CLI initiated<189>165: *Dec 29 12:29:33.363: %SYS-5-CONFIG_I: Configured from console by console[1]+  Terminated                 timeout 60 nc -u -l -p 514 1>/tmp/syslog.txt
```

All four log messages from EDGE arrived on COLLECTOR, including `%SYS-5-CONFIG_I: Configured from console by console`. (You may also see `punt!` printed before `cat`; ignore it.)

From EDGE’s `show logging`, keeping only the key lines:

```text
    Trap logging: level informational, 165 message lines logged
        Logging to 192.168.51.200  (udp port 514, audit disabled,
              link up),
              4 message lines logged,
```

EDGE now lists only `192.168.51.200` and counts `4 message lines logged`.

### Why this matters

Seeing real messages saved in `/tmp/syslog.txt` proves EDGE is not just configured right—packets are actually reaching COLLECTOR over UDP port `514`.
